#!/usr/bin/env python3
"""Fetch a Xiaohongshu note (text + every image) via the Kimi Browser Extension daemon.

Usage:
    python3 fetch_xhs.py <url> --out ./note [--session NAME] [--keep-webp] [--max-wait 40]

Writes:
    <out>/note.json      metadata + ordered image list (with local filenames)
    <out>/images/*.jpg   every image, in the note's own order, 01..NN
    <out>/raw/*.webp     originals (only with --keep-webp)

Prints a human-readable summary on stdout and exits non-zero on failure.

The daemon must be running on $WEBBRIDGE_ADDR (default http://127.0.0.1:10086).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

DAEMON_BIN = os.path.join(
    os.path.expanduser("~"),
    ".kimi-webbridge",
    "bin",
    "kimi-webbridge" + (".exe" if os.name == "nt" else ""),
)
DEFAULT_PORT = 10086
DAEMON = f"http://127.0.0.1:{DEFAULT_PORT}"
UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)

# --------------------------------------------------------------------------- #
# daemon plumbing
# --------------------------------------------------------------------------- #


def daemon_info():
    """Status JSON from the CLI; {} when the binary is missing or silent."""
    if not os.path.exists(DAEMON_BIN):
        return {}
    try:
        out = subprocess.run(
            [DAEMON_BIN, "status"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        ).stdout
        return json.loads(out.strip().splitlines()[-1])
    except (OSError, subprocess.SubprocessError, IndexError, ValueError):
        return {}


def resolve_daemon():
    """WEBBRIDGE_ADDR wins; otherwise start the daemon if needed and use its port."""
    env = os.environ.get("WEBBRIDGE_ADDR")
    if env:
        return env.rstrip("/")
    info = daemon_info()
    if info and not info.get("running"):
        subprocess.run(
            [DAEMON_BIN, "start"],
            capture_output=True,
            text=True,
            timeout=40,
            check=False,
        )
        info = daemon_info()
    return f"http://127.0.0.1:{info.get('port') or DEFAULT_PORT}"


def daemon(action, args=None, session="xhs-digest", timeout=90):
    body = json.dumps(
        {"action": action, "args": args or {}, "session": session}
    ).encode("utf-8")
    req = urllib.request.Request(
        DAEMON + "/command", data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            envelope = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        hint = (
            "\nInstall or reconnect the Kimi Browser Extension: "
            "https://www.kimi.com/products/kimi-webbridge"
            if not os.path.exists(DAEMON_BIN)
            else "\nThe daemon did not answer; read `kimi-webbridge status` for its address."
        )
        raise SystemExit(f"[daemon] cannot reach {DAEMON} ({exc}).{hint}")
    if not envelope.get("ok"):
        err = envelope.get("error") or {}
        code, msg = err.get("code", "?"), err.get("message", "?")
        hint = ""
        if code == "extension_not_connected":
            hint = (
                "\nThe daemon is fine; the browser side is not connected. "
                "Ask the user to open the Kimi side panel and enable local agent remote control."
            )
        raise SystemExit(f"[daemon] {code}: {msg}{hint}")
    return envelope["data"]


def evaluate(js, session):
    data = daemon("evaluate", {"code": js}, session)
    value = data.get("value")
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


# --------------------------------------------------------------------------- #
# extraction
# --------------------------------------------------------------------------- #

EXTRACT_JS = r"""
(() => {
  const state = window.__INITIAL_STATE__;
  if (!state || !state.note || !state.note.noteDetailMap) {
    return JSON.stringify({ok: false, reason: "no __INITIAL_STATE__.noteDetailMap"});
  }
  const map = state.note.noteDetailMap;
  const ids = Object.keys(map).filter(k => k);
  const pathId = (location.pathname.match(/\/(?:explore|discovery\/item)\/([0-9a-f]{24})/) || [])[1];
  const id = (pathId && map[pathId]) ? pathId : ids[0];
  const entry = map[id];
  const n = entry && entry.note;
  if (!n) return JSON.stringify({ok: false, reason: "note missing from state", id: id});

  const imgs = (n.imageList || []).map((im, i) => ({
    index: i,
    url: String(im.urlDefault || im.url || "").replace(/^http:/, "https:"),
    width: im.width || null,
    height: im.height || null
  })).filter(x => x.url);

  const it = n.interactInfo || {};
  return JSON.stringify({
    ok: true,
    noteId: n.noteId || id,
    url: location.href,
    type: n.type || "normal",
    title: (n.title || "").trim(),
    desc: (n.desc || "").trim(),
    author: (n.user && (n.user.nickname || n.user.nickName)) || "",
    authorId: (n.user && (n.user.userId || n.user.user_id)) || "",
    time: n.time || null,
    ipLocation: n.ipLocation || "",
    tags: (n.tagList || []).map(t => t.name).filter(Boolean),
    stats: {
      like: it.likedCount || "",
      collect: it.collectedCount || "",
      comment: it.commentCount || "",
      share: it.shareCount || ""
    },
    isVideo: !!(n.video && (n.video.media || n.video.videoId)),
    imageCount: imgs.length,
    images: imgs
  });
})()
"""


def wait_for_note(session, max_wait=40.0):
    """Poll until the note detail state is populated; return the extracted payload."""
    deadline = time.time() + max_wait
    last = None
    while time.time() < deadline:
        try:
            data = evaluate(EXTRACT_JS, session)
        except SystemExit:
            raise
        except (
            OSError,
            ValueError,
            RuntimeError,
        ):  # page mid-navigation -> realm destroyed
            data = {"ok": False, "reason": "evaluate failed"}
        last = data
        count = data.get("imageCount", 0) if isinstance(data, dict) else 0
        if (
            isinstance(data, dict)
            and data.get("ok")
            and isinstance(count, int)
            and count > 0
        ):
            return data
        if isinstance(data, dict) and data.get("ok") and data.get("isVideo"):
            return data
        time.sleep(1.0)
    detail = (last or {}).get("reason", "timeout")
    page = ""
    try:
        page = evaluate(
            "JSON.stringify({title: document.title, text: (document.body.innerText||'').slice(0,300)})",
            session,
        )
    except (OSError, ValueError, RuntimeError):
        page = ""
    raise SystemExit(
        f"[extract] note content did not appear within {max_wait:.0f}s ({detail}).\n"
        f"Page snapshot: {page}\n"
        "Common causes: not logged in, note deleted/private, captcha, or the tab was closed."
    )


# --------------------------------------------------------------------------- #
# images
# --------------------------------------------------------------------------- #


def download(url, dest):
    req = urllib.request.Request(
        url, headers={"Referer": "https://www.xiaohongshu.com/", "User-Agent": UA}
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        blob = resp.read()
    if len(blob) < 1024:
        raise RuntimeError(f"suspiciously small response ({len(blob)} bytes)")
    with open(dest, "wb") as fh:
        fh.write(blob)
    return len(blob)


IMG_LIMITS = ["-limit", "memory", "256MiB", "-limit", "disk", "1GiB"]


def converter():
    for name in ("magick", "convert"):
        if shutil.which(name):
            return lambda src, dst, n=name: [n, *IMG_LIMITS, src, "-quality", "92", dst]
    if shutil.which("ffmpeg"):
        return lambda src, dst: [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            src,
            "-q:v",
            "3",
            dst,
        ]
    return None


def to_jpg(src, dst):
    make = converter()
    if not make:
        return False
    try:
        subprocess.run(
            make(src, dst),
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=180,
        )
        return os.path.exists(dst) and os.path.getsize(dst) > 1024
    except (OSError, subprocess.SubprocessError):
        return False


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("url")
    ap.add_argument("--out", default="./xhs-note")
    ap.add_argument("--session", default="xhs-digest")
    ap.add_argument("--group-title", default="阅读小红书笔记")
    ap.add_argument("--keep-webp", action="store_true")
    ap.add_argument("--max-wait", type=float, default=40.0)
    args = ap.parse_args()

    global DAEMON
    DAEMON = resolve_daemon()

    out = os.path.abspath(args.out)
    img_dir = os.path.join(out, "images")
    raw_dir = os.path.join(out, "raw")
    os.makedirs(img_dir, exist_ok=True)
    if args.keep_webp:
        os.makedirs(raw_dir, exist_ok=True)

    # 1. open the note --------------------------------------------------------
    nav = daemon(
        "navigate",
        {"url": args.url, "newTab": True, "group_title": args.group_title},
        args.session,
    )
    work_id = (nav or {}).get("workId")
    note = wait_for_note(args.session, args.max_wait)

    if note.get("isVideo"):
        raise SystemExit(
            "[extract] this is a VIDEO note, not an image note: only the cover exists as an "
            "image. Tell the user, and offer to summarise the caption only."
        )

    # 2. download every image -------------------------------------------------
    images = note["images"]
    failures = []
    for i, im in enumerate(images, 1):
        stem = f"img_{i:02d}"
        webp = os.path.join(raw_dir if args.keep_webp else out, stem + ".webp")
        jpg = os.path.join(img_dir, stem + ".jpg")
        try:
            download(im["url"], webp)
        except (OSError, ValueError, RuntimeError):
            time.sleep(1.0)
            try:
                download(im["url"], webp)
            except (OSError, ValueError, RuntimeError) as exc:
                failures.append((i, str(exc)))
                continue
        if not to_jpg(webp, jpg):
            shutil.copyfile(webp, os.path.join(img_dir, stem + ".webp"))
            jpg = os.path.join(img_dir, stem + ".webp")
        else:
            if not args.keep_webp:
                os.remove(webp)
        im["local"] = os.path.relpath(jpg, out)
        im["bytes"] = os.path.getsize(jpg)

    note["downloaded"] = sum(1 for im in images if im.get("local"))
    note["failures"] = failures

    # 3. persist --------------------------------------------------------------
    with open(os.path.join(out, "note.json"), "w", encoding="utf-8") as fh:
        json.dump(note, fh, ensure_ascii=False, indent=2)

    # 4. report ---------------------------------------------------------------
    sized = [f"{im['width']}x{im['height']}" for im in images if im.get("width")]
    print("=" * 66)
    print(f"title      : {note['title'] or '(empty)'}")
    print(f"author     : {note['author']}   ip: {note.get('ipLocation') or '-'}")
    print(f"noteId     : {note['noteId']}")
    print(
        f"stats      : 赞{note['stats']['like'] or '-'} 藏{note['stats']['collect'] or '-'} "
        f"评{note['stats']['comment'] or '-'}"
    )
    print(
        f"caption    : {len(note['desc'])} chars"
        f"{'  <-- EMPTY: content lives entirely in the images' if not note['desc'] else ''}"
    )
    print(
        f"images     : {note['downloaded']}/{note['imageCount']} downloaded"
        f"{'  (' + sized[0] + ')' if sized else ''}"
    )
    print(f"tags       : {', '.join(note['tags']) or '-'}")
    print(f"output     : {out}")
    if work_id:
        print(f"workId     : {work_id}")
    print("=" * 66)
    if failures:
        print(f"!! {len(failures)} image(s) failed: {failures}", file=sys.stderr)
        print(
            "   CDN links carry an expiry timestamp; re-run soon instead of reusing them.",
            file=sys.stderr,
        )
        return 1
    print(
        "Next: Read every file in images/ in order, then build digest.html from "
        "assets/digest.html in this skill"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Fetch a WeChat public-account article through Kimi Browser Extension (WebBridge).

Opens the article in the user's real browser, extracts the ordered text/image
blocks, downloads every image at original resolution, expands animated GIFs
into viewable still frames, and writes:

    <outdir>/article.json   ordered blocks + metadata
    <outdir>/article.md     readable reconstruction with local image links
    <outdir>/imgs/NN.ext    one file per image, numbered in document order

Usage:
    python fetch_wechat.py <url> [--outdir DIR] [--session NAME]
                           [--group-title TITLE] [--port N] [--no-navigate]

Exit code 0 on success. Prints a summary the agent can act on: how many images
landed, and the exact paths to Read next.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_reconfigure = getattr(sys.stdout, "reconfigure", None)
if callable(_reconfigure):
    _reconfigure(encoding="utf-8", errors="replace")

DAEMON_BIN = (
    Path.home()
    / ".kimi-webbridge"
    / "bin"
    / ("kimi-webbridge.exe" if os.name == "nt" else "kimi-webbridge")
)
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

# Walks text nodes in document order inside the article container, breaking a
# text run at every block-level boundary and at every <img>. Inline tags keep
# flowing, so section/span-heavy layouts lose nothing, and nothing is emitted
# twice the way a flat querySelectorAll would.
EXTRACT_JS = r"""
(() => {
  const pick = (sels) => {
    for (const s of sels) {
      const e = document.querySelector(s);
      if (e && e.innerText && e.innerText.trim()) return e.innerText.trim();
    }
    return '';
  };
  const c = document.querySelector('.rich_media_content')
         || document.querySelector('#js_content');
  if (!c) {
    return JSON.stringify({
      ok: false, reason: 'content_missing',
      title: document.title,
      bodyLen: (document.body ? document.body.innerText.length : 0),
      head: (document.body ? document.body.innerText.slice(0, 200) : '')
    });
  }
  // Block-level tags end the current text run; everything else (span, strong,
  // a, font ...) keeps flowing into it. Walking text nodes rather than elements
  // is what keeps WeChat's section/span-heavy layouts from losing lines.
  const BLOCK = /^(P|DIV|SECTION|ARTICLE|HEADER|FOOTER|MAIN|ASIDE|H1|H2|H3|H4|H5|H6|UL|OL|LI|DL|DT|DD|TABLE|THEAD|TBODY|TR|TD|TH|BLOCKQUOTE|PRE|FIGURE|FIGCAPTION|HR|ADDRESS)$/;
  const SKIP = /^(SCRIPT|STYLE|NOSCRIPT|SVG)$/;
  const blocks = [];
  let buf = '';
  const clean = (s) => s.replace(/\u00a0/g, ' ')
                       .replace(/[ \t]+/g, ' ')
                       .replace(/ *\n */g, '\n')
                       .replace(/\n{3,}/g, '\n\n')
                       .trim();
  const flush = () => {
    const t = clean(buf);
    if (t) blocks.push({ k: 't', v: t });
    buf = '';
  };
  const filter = {
    acceptNode: (n) =>
      n.nodeType === 1 && SKIP.test(n.tagName)
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT
  };
  const walker = document.createTreeWalker(
    c, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, filter
  );
  let node = walker.nextNode();
  while (node) {
    if (node.nodeType === 3) {
      buf += node.nodeValue;
    } else {
      const tag = node.tagName;
      if (tag === 'IMG') {
        flush();
        const src = node.getAttribute('data-src') || node.currentSrc || node.src || '';
        if (src) blocks.push({
          k: 'img', src: src,
          w: +(node.getAttribute('data-w') || node.naturalWidth || 0),
          h: +(node.getAttribute('data-h') || node.naturalHeight || 0),
          alt: node.getAttribute('alt') || ''
        });
      } else if (tag === 'BR') {
        buf += '\n';
      } else if (BLOCK.test(tag)) {
        flush();
      }
    }
    node = walker.nextNode();
  }
  flush();
  return JSON.stringify({
    ok: true,
    title: pick(['#activity-name', '.rich_media_title', 'h1']),
    account: pick(['#js_name', '.rich_media_meta_nickname', '.profile_nickname']),
    date: pick(['#publish_time', '.rich_media_meta_text']),
    author: pick(['#js_author_name']),
    url: location.href,
    blocks: blocks
  });
})()
"""

READY_JS = (
    "(()=>{const c=document.querySelector('.rich_media_content')"
    "||document.querySelector('#js_content');"
    "return JSON.stringify({ready:!!c,len:c?c.innerText.length:0});})()"
)


def log(msg):
    print(msg, flush=True)


def daemon_info():
    """Return the daemon's status dict (port, extension_connected, ...)."""
    if not DAEMON_BIN.exists():
        return {}
    try:
        out = subprocess.run(
            [str(DAEMON_BIN), "status"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        ).stdout
        return json.loads(out.strip().splitlines()[-1])
    except (OSError, subprocess.SubprocessError, IndexError, ValueError):
        return {}


def ensure_daemon():
    """Start the daemon if nothing is listening; it is a no-op when already up."""
    info = daemon_info()
    if DAEMON_BIN.exists() and not info.get("running"):
        try:
            subprocess.run(
                [str(DAEMON_BIN), "start"],
                capture_output=True,
                text=True,
                timeout=40,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            # 启动失败时 daemon_info() 会返回空状态，调用方随后会看到连接错误。
            pass
        info = daemon_info()
    return info


def call(action, args, session, port, timeout=90):
    body = json.dumps({"action": action, "args": args, "session": session}).encode(
        "utf-8"
    )
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/command",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        payload = json.loads(r.read().decode("utf-8"))
    if not payload.get("ok"):
        err = payload.get("error") or {}
        raise RuntimeError(f"{err.get('code')}: {err.get('message')}")
    return payload.get("data") or {}


def abs_url(src):
    if src.startswith("//"):
        return "https:" + src
    if src.startswith("http"):
        return src
    return "https://" + src.lstrip("/")


def original_size(url):
    """WeChat serves /640 as a resized variant; /0 returns the original."""
    u = url.split("#")[0]
    if "/640?" in u:
        return u.replace("/640?", "/0?")
    if u.endswith("/640"):
        return u[:-4] + "/0"
    return u


def sniff_ext(blob, fallback="png"):
    if blob[:3] == b"GIF":
        return "gif"
    if blob[:4] == b"\x89PNG":
        return "png"
    if blob[:2] == b"\xff\xd8":
        return "jpg"
    if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        return "webp"
    return fallback


def fetch_image(job):
    """Try original resolution first, then the served size. Returns (n, path|None)."""
    n, src, outdir = job
    candidates = []
    hi = original_size(src)
    for u in (hi, src.split("#")[0]):
        if u and u not in candidates:
            candidates.append(u)
    for url in candidates:
        for _ in range(2):
            try:
                req = urllib.request.Request(
                    url,
                    headers={"Referer": "https://mp.weixin.qq.com/", "User-Agent": UA},
                )
                blob = urllib.request.urlopen(req, timeout=45).read()
            except (OSError, ValueError):
                blob = b""
            if len(blob) >= 700:  # shorter responses are error stubs / placeholders
                ext = sniff_ext(blob)
                path = outdir / f"{n:02d}.{ext}"
                path.write_bytes(blob)
                return n, path, len(blob)
    return n, None, 0


def magick_bin():
    for name in ("magick", "convert"):
        p = shutil.which(name)
        if p:
            return p
    return None


def run_capture(cmd, timeout):
    """Best-effort subprocess; return stdout, or "" when the tool fails."""
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def page_state(session, port):
    """Readiness probe; {} while the page is still navigating or not reachable."""
    try:
        data = call("evaluate", {"code": READY_JS}, session, port, timeout=30)
        return json.loads(data.get("value") or "{}")
    except (OSError, ValueError, RuntimeError):
        return {}


def expand_gif(path):
    """Write still frames beside an animated GIF so Read can see it."""
    exe = magick_bin()
    if not exe:
        return []
    made = []
    limits = ["-limit", "memory", "256MiB", "-limit", "disk", "1GiB"]
    info = (
        run_capture([exe, "identify", *limits, str(path)], timeout=60)
        .strip()
        .splitlines()
    )
    frames = len(info)
    if frames <= 1:
        return []
    picks = {"frame_last": frames - 1, "frame_mid": max(0, frames // 2)}
    for label, idx in picks.items():
        out = path.with_name(f"{path.stem}_{label}.png")
        run_capture(
            [exe, *limits, f"{path}[{idx}]", "-coalesce", str(out)], timeout=120
        )
        if out.exists() and out.stat().st_size > 500:
            made.append(out)
    return made


def to_markdown(meta, blocks, img_names):
    lines = [f"# {meta.get('title') or '未命名文章'}", ""]
    for label, key in (("公众号", "account"), ("署名", "author"), ("发布时间", "date")):
        if meta.get(key):
            lines.append(f"- {label}：{meta[key]}")
    if meta.get("url"):
        lines.append(f"- 原文链接：{meta['url']}")
    lines += ["", "---", ""]
    n = 0
    for b in blocks:
        if b["k"] == "img":
            n += 1
            name = img_names.get(n)
            if name:
                lines += [f"![图 {name.stem}](imgs/{name.name})", ""]
        elif b["k"] == "code":
            lines += ["```text", b["v"], "```", ""]
        else:
            text = b["v"]
            lines += [text, ""]
    return "\n".join(lines).rstrip() + "\n"


TREE_RE = re.compile(r"^[├└│┌┐┘┬┴┼─]")


def merge_tree_blocks(blocks):
    """Fold consecutive tree-drawing lines into one code block so a directory
    tree stays readable instead of becoming ten loose paragraphs."""
    out, i = [], 0
    while i < len(blocks):
        b = blocks[i]
        if b["k"] == "t" and TREE_RE.match(b["v"]):
            j, run = i, []
            while (
                j < len(blocks)
                and blocks[j]["k"] == "t"
                and TREE_RE.match(blocks[j]["v"])
            ):
                run.append(blocks[j]["v"])
                j += 1
            if len(run) >= 2:
                out.append({"k": "code", "v": "\n".join(run)})
                i = j
                continue
        out.append(b)
        i += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--outdir", default="wechat-article")
    ap.add_argument("--session", default="wechat-digest")
    ap.add_argument("--group-title", default="微信文章阅读")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--no-navigate", action="store_true")
    ap.add_argument("--no-images", action="store_true")
    args = ap.parse_args()

    info = ensure_daemon()
    port = args.port or info.get("port") or 10086
    if info and info.get("extension_connected") is False:
        log("ERROR: 浏览器扩展未连接。请在 Kimi 侧边栏启用本地代理控制后重试。")
        return 2

    outdir = Path(args.outdir).expanduser().resolve()
    imgdir = outdir / "imgs"
    imgdir.mkdir(parents=True, exist_ok=True)

    work_id = None
    if not args.no_navigate:
        log(f"→ 打开页面（session={args.session}）")
        try:
            nav = call(
                "navigate",
                {"url": args.url, "newTab": True, "group_title": args.group_title},
                args.session,
                port,
            )
            work_id = (nav or {}).get("workId")
        except (OSError, ValueError, RuntimeError) as e:
            log(f"ERROR: navigate 失败：{e}")
            log(
                "提示：确认 Kimi 浏览器扩展已安装并连接：https://www.kimi.com/products/kimi-webbridge"
            )
            return 2

    # WeChat renders the body after the shell; poll until the container fills in.
    ready = False
    for _ in range(30):
        st = page_state(args.session, port)
        if st.get("ready") and st.get("len", 0) > 200:
            ready = True
            break
        time.sleep(1)
    if not ready:
        log("WARN: 正文容器一直为空，可能被验证页拦截，继续尝试提取。")

    log("→ 提取正文结构")
    data = call("evaluate", {"code": EXTRACT_JS}, args.session, port)
    raw = data.get("value") if isinstance(data, dict) else None
    if not raw:
        log("ERROR: 提取失败，evaluate 没有返回值。")
        return 2
    art = json.loads(raw)
    if not art.get("ok"):
        log(
            f"ERROR: 找不到正文容器（{art.get('reason')}）。页面标题：{art.get('title')}"
        )
        log(f"页面开头：{art.get('head', '')[:120]}")
        log("提示：可能遇到环境异常/验证页，先在浏览器里确认页面能正常阅读。")
        return 2

    blocks = art["blocks"]
    img_slots = [i for i, b in enumerate(blocks) if b["k"] == "img"]
    log(f"   标题：{art.get('title')}")
    log(f"   段落块：{sum(1 for b in blocks if b['k'] == 't')}　图片：{len(img_slots)}")

    img_names = {}
    if img_slots and not args.no_images:
        log(f"→ 下载 {len(img_slots)} 张图片（原图优先）")
        jobs = []
        for n, idx in enumerate(img_slots, start=1):
            blocks[idx]["src"] = abs_url(blocks[idx]["src"])
            jobs.append((n, blocks[idx]["src"], imgdir))
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(fetch_image, jobs))
        gifs = []
        for n, path, size in results:
            idx = img_slots[n - 1]
            if path is None:
                log(f"   [{n:02d}] 下载失败")
                continue
            img_names[n] = path
            log(f"   [{n:02d}] {path.name}  {size // 1024} KB")
            if path.suffix == ".gif":
                gifs.append(path)
        for g in gifs:
            frames = expand_gif(g)
            for f in frames:
                log(f"   GIF 抽帧 → {f.name}")

    (outdir / "article.json").write_text(
        json.dumps(
            {
                "meta": {
                    k: art.get(k) for k in ("title", "account", "author", "date", "url")
                },
                "blocks": blocks,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    md = to_markdown(art, merge_tree_blocks(blocks), img_names)
    (outdir / "article.md").write_text(md, encoding="utf-8")

    log("")
    log(f"完成：{outdir / 'article.md'}（{len(md)} 字符）")
    log(f"图片目录：{imgdir}")
    if work_id:
        log(f"workId：{work_id}（标签页生命周期收尾时用）")
    log(
        "下一步：按顺序 Read 每张图片，确认内容后按 assets/digest.html 写 digest.html。"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Fetch a linux.do (Discourse) topic — every post, in reading order — via WebBridge.

Usage:
    python3 fetch_linuxdo.py <url> --out ./linuxdo-topic [--max-posts N] [--no-images]

Writes:
    <out>/topic.json   metadata + posts (text blocks, links, local image names)
    <out>/topic.md     reading-order transcript, images inline
    <out>/imgs/NN.ext  post images, numbered in reading order

Discourse JSON is fetched inside the browser tab, so the Cloudflare cookie the
browser already holds is used. Prints a summary plus the workId on stdout.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

DAEMON_BIN = (
    Path.home()
    / ".kimi-webbridge"
    / "bin"
    / ("kimi-webbridge.exe" if os.name == "nt" else "kimi-webbridge")
)
DEFAULT_PORT = 10086
UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
PAGE_SIZE = 20

BLOCK_TAGS = {
    "p",
    "div",
    "li",
    "tr",
    "blockquote",
    "section",
    "details",
    "summary",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "aside",
}
SKIP_TAGS = {"script", "style", "iframe", "svg", "noscript"}


def log(msg):
    print(msg, flush=True)


# --------------------------------------------------------------------------- #
# daemon plumbing
# --------------------------------------------------------------------------- #


def daemon_info():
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


def call(action, args, session, port, timeout=120):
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
        code, msg = err.get("code", "?"), err.get("message", "?")
        hint = ""
        if code == "extension_not_connected":
            hint = (
                "\n守护进程正常，是浏览器扩展没连上。请在 Kimi 侧边栏启用本地代理控制。"
            )
        raise RuntimeError(f"{code}: {msg}{hint}")
    return payload.get("data") or {}


def evaluate(js, session, port):
    data = call("evaluate", {"code": js}, session, port)
    value = data.get("value")
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


FETCH_JS = (
    "fetch(__URL__,{credentials:'include',headers:{'Accept':'application/json'}})"
    ".then(function(r){return r.json()})"
    ".then(function(d){return JSON.stringify(d)})"
    ".catch(function(e){return JSON.stringify({fetch_error:e.message})})"
)


def fetch_json(url, session, port):
    js = FETCH_JS.replace("__URL__", json.dumps(url))
    data = evaluate(js, session, port)
    if not isinstance(data, dict):
        raise TypeError(f"返回的不是 JSON：{str(data)[:200]}")
    if data.get("fetch_error"):
        raise RuntimeError(data["fetch_error"])
    return data


# --------------------------------------------------------------------------- #
# cooked HTML -> blocks
# --------------------------------------------------------------------------- #


class PostParser(HTMLParser):
    """Turn Discourse `cooked` HTML into ordered text/code/image blocks."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.imgs = []
        self.links = []
        self.buf = []
        self.pre = None
        self.skip = 0
        self.lightbox = None

    def flush_text(self):
        raw = "".join(self.buf)
        self.buf = []
        for para in re.split(r"\n{2,}", raw):
            text = "\n".join(ln.rstrip() for ln in para.strip().splitlines()).strip()
            if text:
                self.blocks.append({"k": "t", "v": text})

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in SKIP_TAGS:
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "pre":
            self.flush_text()
            self.pre = []
            return
        if tag == "br":
            self.buf.append("\n")
        elif tag in BLOCK_TAGS:
            self.buf.append("\n\n")
        elif tag == "a":
            href = a.get("href") or ""
            cls = a.get("class") or ""
            if "lightbox" in cls.split() and href:
                self.lightbox = abs_url(href)
            elif href.startswith("http") and href not in self.links:
                self.links.append(href)
        elif tag == "img":
            src = a.get("src") or ""
            if "emoji" in src or "avatar" in src:
                return
            if self.lightbox:
                return
            if src:
                self.flush_text()
                src = abs_url(src)
                self.blocks.append({"k": "img", "src": src})
                self.imgs.append(src)

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag == "pre":
            code = "".join(self.pre or []).strip("\n")
            if code.strip():
                self.blocks.append({"k": "code", "v": code})
            self.pre = None
            return
        if tag == "a" and self.lightbox:
            src, self.lightbox = self.lightbox, None
            if src:
                self.flush_text()
                self.blocks.append({"k": "img", "src": src})
                self.imgs.append(src)
        elif tag in BLOCK_TAGS:
            self.buf.append("\n\n")

    def handle_data(self, data):
        if self.skip or self.lightbox:
            return
        if self.pre is not None:
            self.pre.append(data)
        else:
            self.buf.append(data)

    def close(self):
        super().close()
        self.flush_text()


def abs_url(src):
    if src.startswith("//"):
        return "https:" + src
    if src.startswith("http"):
        return src
    if src.startswith("/"):
        return "https://linux.do" + src
    return src


def parse_post(raw):
    p = PostParser()
    p.feed(raw.get("cooked") or "")
    p.close()
    return {
        "number": raw.get("post_number"),
        "id": raw.get("id"),
        "user": raw.get("username") or "",
        "created_at": raw.get("created_at") or "",
        "likes": raw.get("like_count") or 0,
        "reads": raw.get("reads") or 0,
        "reply_to": raw.get("reply_to_post_number"),
        "blocks": p.blocks,
        "links": p.links,
    }


# --------------------------------------------------------------------------- #
# images
# --------------------------------------------------------------------------- #


def sniff_ext(blob):
    if blob[:3] == b"GIF":
        return "gif"
    if blob[:4] == b"\x89PNG":
        return "png"
    if blob[:2] == b"\xff\xd8":
        return "jpg"
    if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        return "webp"
    return "bin"


def original_variant(src):
    """Discourse serves thumbnails as optimized/<path>/<sha>_2_690x75.png;
    the full-size file sits at original/<path>/<sha>.png."""
    m = re.match(r"^(https://[^/]+)/optimized/(.+?)/([^/]+?)_\d+_\d+x\d+(\.\w+)$", src)
    return f"{m.group(1)}/original/{m.group(2)}/{m.group(3)}{m.group(4)}" if m else None


def fetch_image(job):
    n, src, imgdir = job
    candidates = [u for u in (original_variant(src), src) if u]
    for url in candidates:
        for _ in range(2):
            try:
                req = urllib.request.Request(
                    url, headers={"Referer": "https://linux.do/", "User-Agent": UA}
                )
                blob = urllib.request.urlopen(req, timeout=60).read()
            except (OSError, ValueError):
                blob = b""
            if len(blob) >= 700:
                path = imgdir / f"{n:02d}.{sniff_ext(blob)}"
                path.write_bytes(blob)
                return n, path, len(blob)
    return n, None, 0


# --------------------------------------------------------------------------- #
# markdown
# --------------------------------------------------------------------------- #


def fmt_date(iso):
    return (iso or "")[:10]


def to_markdown(meta, posts):
    lines = [f"# {meta['title'] or '未命名帖子'}", ""]
    lines.append(f"> **来源**：{meta['url']}")
    lines.append(
        f"> **楼主**：{meta['author'] or '-'} | **发布于**：{fmt_date(meta['created_at'])}"
    )
    floors = f"{meta['fetched']} 条"
    if meta["posts_count"] != meta["target"]:
        floors += f"（posts_count {meta['posts_count']}，楼号跳号为已删除楼层）"
    lines.append(
        f"> **楼层**：{floors} | **浏览**：{meta['views']} | **点赞**：{meta['like_count']}"
    )
    if meta.get("tags"):
        lines.append(f"> **标签**：{'、'.join(meta['tags'])}")
    lines += ["", "---", ""]

    for p in posts:
        head = f"## #{p['number']} @{p['user']}"
        tail = " · ".join(
            x
            for x in (
                fmt_date(p["created_at"]),
                f"👍 {p['likes']}" if p["likes"] else "",
                f"回复 #{p['reply_to']}" if p.get("reply_to") else "",
            )
            if x
        )
        if tail:
            head += f" · {tail}"
        lines += [head, ""]
        for b in p["blocks"]:
            if b["k"] == "img":
                if b.get("local"):
                    lines += [f"![](imgs/{b['local']})", ""]
                else:
                    lines += [f"（图片未能下载：{b['src']}）", ""]
            elif b["k"] == "code":
                lines += ["```text", b["v"], "```", ""]
            else:
                lines += [b["v"], ""]
        if p["links"]:
            lines += ["相关链接：" + " ".join(p["links"]), ""]
        lines += ["---", ""]
    return "\n".join(lines).rstrip() + "\n"


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #


def topic_id(url):
    m = re.search(r"/t/(?:[^/]+/)?(\d+)", url)
    if not m:
        raise SystemExit(f"[url] 无法从链接提取 topic id：{url}")
    return int(m.group(1))


def tag_names(tags):
    """Discourse returns tags as strings in some responses and as objects in others."""
    out = []
    for t in tags or []:
        name = t.get("name") if isinstance(t, dict) else t
        if name:
            out.append(str(name))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--out", default="./linuxdo-topic")
    ap.add_argument("--session", default="linuxdo-digest")
    ap.add_argument("--group-title", default="Linux.do 帖子阅读")
    ap.add_argument("--max-posts", type=int, default=0, help="0 = 全部")
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()

    info = ensure_daemon()
    port = args.port or info.get("port") or DEFAULT_PORT
    if info and info.get("extension_connected") is False:
        log("ERROR: 浏览器扩展未连接。请在 Kimi 侧边栏启用本地代理控制后重试。")
        return 2

    tid = topic_id(args.url)
    out = Path(args.out).expanduser().resolve()
    imgdir = out / "imgs"
    imgdir.mkdir(parents=True, exist_ok=True)

    log(f"→ 打开帖子（session={args.session}）")
    try:
        nav = call(
            "navigate",
            {"url": args.url, "newTab": True, "group_title": args.group_title},
            args.session,
            port,
        )
    except (OSError, ValueError, RuntimeError) as e:
        log(f"ERROR: navigate 失败：{e}")
        return 2
    work_id = (nav or {}).get("workId")

    log("→ 读取首帖与元数据")
    api = f"https://linux.do/t/topic/{tid}.json?page=0"
    try:
        first = fetch_json(api, args.session, port)
    except (OSError, ValueError, RuntimeError, TypeError) as e:
        log(f"ERROR: 取数失败：{e}")
        return 2

    if not first.get("title"):
        snapshot = evaluate(
            "JSON.stringify({title:document.title,text:(document.body.innerText||'').slice(0,300)})",
            args.session,
            port,
        )
        log(f"ERROR: 返回里没有帖子内容。页面：{snapshot}")
        log("提示：可能是 Cloudflare 验证、帖子已删除或无权限。")
        return 2

    meta = {
        "title": first.get("title"),
        "url": f"https://linux.do/t/topic/{tid}",
        "author": (first.get("details") or {})
        .get("created_by", {})
        .get("username", ""),
        "created_at": first.get("created_at") or "",
        "posts_count": first.get("posts_count") or 0,
        "views": first.get("views") or 0,
        "like_count": first.get("like_count") or 0,
        "tags": tag_names(first.get("tags")),
    }

    by_id = {}
    by_num = {}

    def absorb(posts_raw):
        added = 0
        for raw in posts_raw:
            num = raw.get("post_number")
            if num is None or num in by_num:
                continue
            if args.max_posts and len(by_num) >= args.max_posts:
                return added
            post = parse_post(raw)
            by_num[num] = post
            if post["id"] is not None:
                by_id[post["id"]] = post
            added += 1
        return added

    stream = list(((first.get("post_stream") or {}).get("stream")) or [])
    absorb((first.get("post_stream") or {}).get("posts") or [])

    # `stream` lists every visible post id; posts_count excludes deleted or
    # moderator-only posts, so it can disagree with the real post numbers.
    target = len(stream) or meta["posts_count"]
    meta["target"] = target

    # Discourse: page=0 is the first 20; page>=2 continues, page=1 repeats.
    page = 2
    while len(by_num) < target and not (
        args.max_posts and len(by_num) >= args.max_posts
    ):
        if page > 500:
            break
        try:
            data = fetch_json(
                f"https://linux.do/t/topic/{tid}.json?page={page}", args.session, port
            )
        except (OSError, ValueError, RuntimeError) as e:
            log(f"WARN: page {page} 取数失败：{e}")
            break
        posts = (data.get("post_stream") or {}).get("posts") or []
        if not posts:
            break
        if absorb(posts) == 0:
            break
        page += 1

    # Gap filler: the stream lists every post id, so pull whatever pagination missed.
    missing = [pid for pid in stream if pid not in by_id]
    if (
        missing
        and len(by_num) < target
        and not (args.max_posts and len(by_num) >= args.max_posts)
    ):
        log(f"→ 补齐 {len(missing)} 条分页漏掉的帖子")
        for i in range(0, len(missing), 50):
            chunk = missing[i : i + 50]
            query = "&".join(f"post_ids[]={pid}" for pid in chunk)
            try:
                data = fetch_json(
                    f"https://linux.do/t/topic/{tid}/posts.json?{query}",
                    args.session,
                    port,
                )
            except (OSError, ValueError, RuntimeError) as e:
                log(f"WARN: 批量补取失败：{e}")
                break
            absorbed = absorb(
                ((data or {}).get("post_stream") or {}).get("posts") or []
            )
            if not absorbed:
                break

    posts = [by_num[n] for n in sorted(by_num)]

    # images: global reading-order numbering
    slots = []
    for p in posts:
        for b in p["blocks"]:
            if b["k"] == "img":
                slots.append(b)
    if slots and not args.no_images:
        log(f"→ 下载 {len(slots)} 张图片")
        jobs = [(n, b["src"], imgdir) for n, b in enumerate(slots, 1)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(fetch_image, jobs))
        failed = 0
        for n, (_, path, size) in enumerate(results, 1):
            if path is None:
                failed += 1
                log(f"   [{n:02d}] 下载失败 {slots[n - 1]['src']}")
                continue
            slots[n - 1]["local"] = path.name
            log(f"   [{n:02d}] {path.name}  {size // 1024} KB")
        if failed:
            log(f"   {failed} 张图片下载失败，文档里保留原链接")
    elif slots:
        log(f"→ 跳过 {len(slots)} 张图片（--no-images）")

    meta["fetched"] = len(posts)
    with open(out / "topic.json", "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "posts": posts}, fh, ensure_ascii=False, indent=1)
    md = to_markdown(meta, posts)
    (out / "topic.md").write_text(md, encoding="utf-8")

    op_chars = sum(len(b["v"]) for b in posts[0]["blocks"] if b["k"] in ("t", "code"))
    log("=" * 66)
    log(f"title      : {meta['title']}")
    log(f"author     : {meta['author']}   date: {fmt_date(meta['created_at'])}")
    log(
        f"posts      : {meta['fetched']}/{target}"
        f"{'  <-- 有缺失，重跑或检查网络' if meta['fetched'] < target else ''}"
    )
    if meta["posts_count"] != target:
        log(
            f"             posts_count={meta['posts_count']}（删除帖不计入连续编号，以实际帖子为准）"
        )
    log(f"engagement : 浏览 {meta['views']}  点赞 {meta['like_count']}")
    log(f"first post : {op_chars} chars (首帖正文，通常承载主体内容)")
    log(f"tags       : {', '.join(meta['tags']) or '-'}")
    log(f"output     : {out}")
    if work_id:
        log(f"workId     : {work_id}")
    log("=" * 66)
    log(
        "下一步：通读 topic.md，按需 Read 图片，再按 assets/digest.html 写 digest.html。"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

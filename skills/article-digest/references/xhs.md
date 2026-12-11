# 小红书：取数、页序与 HTML 精读

脚本在真实浏览器里打开笔记，从 `window.__INITIAL_STATE__` 读结构化数据，下载全部图片并转成 jpg。结构化数据里的图片顺序即发布顺序，通常无需校对。

## 判读产出

```
<out>/note.json                           # 标题、作者、时间、IP、互动数、标签、有序图片记录
<out>/images/img_01.jpg ... img_NN.jpg    # 按发布顺序，编号即页序
```

终端摘要里有三个字段必须看：

- `images: 17/17 downloaded` —— 数量必须等于 `imageCount`。少一张就是有图下载失败（CDN 链接过期），重跑。
- `caption: 0 chars <-- EMPTY` —— 正文为空。**这是长图笔记的常态，不是失败**，文档里要如实写"正文区无文字"。
- `title` 为空时，从第一张图里取标题。

## 页序校对

优先信 `__INITIAL_STATE__`。只有手工 DOM 兜底时才有克隆污染：swiper loop 会在首尾复制节点，实测 17 图的笔记 DOM 返回 19 个 URL，第 1 个是末页克隆、第 2 个才是封面，直接按序下载会得到"从结论页开始"的倒序。

```python
# urls 为 DOM 顺序的原始 URL 列表
if len(urls) > 2 and urls[0] == urls[-2] and urls[1] == urls[-1]:
    urls = urls[1:]                                  # 掐掉开头的克隆
seen, ordered = set(), []
for u in urls:                                       # 去重且保序
    if u not in seen:
        seen.add(u); ordered.append(u)
```

不依赖代码的自检：**跨页连续性**。末页常是一句被切断的话，下一页接着说完。读第一张时若见到半句话、且第二张像是封面，顺序就错了。修正后数量应等于 `imageCount`，不符时以 `__INITIAL_STATE__` 为准。

## 写文档时

模板是 `../assets/digest.html`，拷到 `./xhs-<slug>/digest.html`，与 `images/` 同级。`KICKER` 写「小红书 · 图文笔记精读」；`BYLINE` 填作者、发布时间、IP、互动数（赞/藏/评，缺的写 `-`）；`FORM` 写 `共 N 张图，正文 M 字`，正文为空时写成 `共 N 张图，正文区无文字`。

- 按图数量复制 `.page` 块，编号 P00…P(N-1) 连续，图片路径 `images/img_01.jpg`。逐页解读写"这一页承担什么功能、说什么、如何与前后衔接"，**不要把图上的字抄一遍**。
- 笔记是"一页一句"的线性呈现，章节按主题压成几节；只有 2–3 张图且内容已在章节里讲清时，可以不加 gallery，用 `figure` 就地插图。
- 页脚 `SOURCE` 写「原笔记：小红书 @作者 ·《标题》」。

自检：

```bash
grep -o 'images/img_[0-9]*\.jpg' digest.html | sort | uniq -c   # 每张恰好一次，数量等于 imageCount
grep -n '{{\|<!-- BLOCK' digest.html                            # 应为空
```

## 取数细节（脚本失效或页面改版时读）

**数据路径**（2026 版 Web 端已验证）：

```
window.__INITIAL_STATE__.note.noteDetailMap          // {noteId: {note, comments, ...}}
  noteDetailMap[noteId].note.noteId                  // 24 位十六进制
  .note.title / .note.desc                           // desc 可能为 ""（长图笔记）
  .note.type                                         // "normal" | "video"
  .note.user.nickname / .note.time / .note.ipLocation
  .note.tagList[].name
  .note.interactInfo.likedCount                      // 字符串："19"，collect/comment 同理
  .note.imageList[]                                  // 按顺序、无重复；.urlDefault/.url/.urlPre 多为 http，需改 https
  .note.video                                        // 视频笔记才有
```

`noteDetailMap` 里常有一个空字符串 key（`""`），遍历时必须过滤，否则取到空条目。

**DOM 兜底选择器**：`#detail-title`、`#detail-desc .note-text`、`.author-wrapper .username`、`.bottom-container .date`、`.like-wrapper .count`、`.collect-wrapper .count`、`.chat-wrapper .count`、`.swiper-slide img`。

**下载**：必须带 `Referer: https://www.xiaohongshu.com/` 和桌面版 Chrome UA，否则 403 或空文件。URL 里的 `/202610222010/` 是带时效的签名，几小时后失效，取数后立刻下载。只认 `!nd_dft_wlteh_webp_3` 后缀，去掉或换规格会返回 0 字节；正文页 1080×1800 的清晰度足够读字，不必追更高规格。

**转码**（`Read` 读图前）：

```bash
magick in.webp -quality 92 out.jpg                    # ImageMagick 7
convert in.webp -quality 92 out.jpg                   # ImageMagick 6（会打印 deprecation 警告）
ffmpeg -y -loglevel error -i in.webp -q:v 3 out.jpg   # 无 ImageMagick 时
```

正文级 1080×1800 直接读即可；示意图、流程图、表格截图字号更小，按整图比例估算区域（图上位置 ×1.667 得像素坐标）裁剪放大，一张密集图常需裁 1–2 次。

## 故障排查

| 情况 | 处理 |
|---|---|
| 正文为空 | 正常现象，全部信息在图中，文档里显式写明 |
| 视频笔记 | `note.type == "video"`，`imageList` 只有封面。告知用户只能处理标题/文案/封面，不假装读到视频内容 |
| 图片下载失败 / 数量不足 | CDN 带时效，重跑脚本，别复用旧 `note.json` 的 URL |
| `extension_not_connected` | 请用户在 Kimi 侧边栏启用本地代理控制 |
| 连接被拒 | 脚本已自动 `start`；仍失败说明端口被占，按 kimi-webbridge 的 Listen address 挪端口，不要问用户 |
| 超时且页面出现"无法浏览" / "请登录" | 登录态问题。把页面标题与可见文本回给用户，请其登录或确认链接 |
| 图片数少于正文暗示的页数 | 可能被截断或多图分页，回页面确认 `imageList` 长度 |

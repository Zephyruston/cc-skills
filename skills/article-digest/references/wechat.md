# 公众号：产出判读与文档要点

抓取脚本在新标签页打开文章（`--session` 决定标签分组，`--group-title` 是用户看到的中文组名，默认"微信文章阅读"），轮询等正文容器填充，按文档顺序提取文本块与图片，再把图片 URL 的 `/640` 换成 `/0` 取原图、带 Referer 绕防盗链。

## 判读产出

| 文件 | 用途 |
|---|---|
| `article.md` | 通读用。正文顺序还原，图片就地插入为 `![](imgs/NN.png)` |
| `article.json` | 需要精确字段时读（`meta` + `blocks`，`k` 为 `t` / `img`） |
| `imgs/NN.ext` | 按文档顺序编号的原图 |
| `imgs/NN_frame_last.png` | 动图抽帧，供 `Read` 查看 |

先完整读一遍 `article.md` 再动笔。这一步别跳——图片是补充而不是替代。图片 URL 被截断时不要从日志里手抄，统一读 `article.json` 里的完整 `src`。

## 动图与长截图

- GIF：读 `NN_frame_last.png`；末帧接近空白时改读 `NN_frame_mid.png`。
- 密集文字的长截图：切成四块再逐块读，整图字太小会漏：

  ```bash
  magick imgs/09.png -crop 2x2@ +repage imgs/09_part_%d.png
  ```

- 装饰性图标、二维码、品牌头图：一句话定性即可，不必展开。

## 写文档时

模板是 `../assets/digest.html`，写到 `./wechat-<slug>/digest.html`，与 `imgs/` 同级，图片路径用 `imgs/NN.ext`。

- 原文的小节编号（01/02/03）和标题保留，方便对照；`KICKER` 写「公众号 · 文章精读」，`BYLINE` 填公众号名、发布时间，`SOURCE` 填原文链接与署名。
- 底部互动图（点分享 / 点收藏 / 点在看 / 点点赞）和栏目头图属于装饰，不放进 gallery；图片多时可以用一张小表说明每张图是什么，或只用 `figure` 放有信息量的几张。
- 用户明确要"连图片一起看"时，gallery 仍按 `imgs/` 序号逐页写，编号必须对得上文件。
- 自检：

  ```bash
  grep -o 'imgs/[0-9]*' digest.html | sort -u          # 列出引用到的图，逐个核对文件存在
  grep -n '{{\|<!-- BLOCK' digest.html                 # 应为空
  ```

## 故障排查

| 现象 | 处理 |
|---|---|
| `extension_not_connected` | 守护进程正常、扩展没连上。让用户在 Kimi 侧边栏处理，不要重试刷屏 |
| 连接被拒 / 不是 `ok` 信封 | 脚本已自动 `start`。仍失败说明端口被别的程序占用，按 kimi-webbridge 的 Listen address 挪端口并重连扩展 |
| 正文容器为空（`content_missing`） | 多半是环境异常页或验证页。让用户先在浏览器里确认文章能正常阅读 |
| 图片下载失败 | 脚本已带 Referer 并做双 URL 回退；仍失败就重跑，微信图片链接有时效 |
| `article.md` 缺段 | 检查是否落在懒加载区域，滚动页面后重跑 |
| 选择器失效（页面改版） | 只改脚本里的 `EXTRACT_JS`，其余逻辑不用动 |

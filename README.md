# cc-skills

[![skills.sh](https://img.shields.io/badge/skills.sh-cc--skills-000000)](https://skills.sh/zephyruston/cc-skills)

一个 Agent Skills 集合，遵循 [Agent Skills 规范](https://agentskills.io/specification)。

## 包含的 Skill

| Skill | 说明 | 依赖 |
| --- | --- | --- |
| [`my-init`](skills/my-init/SKILL.md) | 在当前仓库生成 `AGENTS.md` 贡献指南；文件已存在则原样保留。 | 无 |
| [`create-readme`](skills/create-readme/SKILL.md) | 调研项目结构、脚本与配置，创建或更新与实际代码一致的 `README.md`。 | 无 |
| [`secret-scan`](skills/secret-scan/SKILL.md) | 提交前扫描本次改动的凭据与隐私泄露，输出分级报告并可阻断提交。 | Python 3（仅标准库） |
| [`article-digest`](skills/article-digest/SKILL.md) | 读透公众号文章、小红书图文笔记或 Linux.do 帖子（含全部配图），产出可离线打开的 HTML 精读文档。 | Python 3、[Kimi 浏览器扩展](https://www.kimi.com/products/kimi-browser-extension)、ImageMagick |

### article-digest 的能力与权限

安装前请知悉，该 skill 会：

- 通过本机 `kimi-webbridge` 守护进程，在你已登录的浏览器里打开链接、读取页面与图片；
- 把文章正文、论坛楼层和原图下载到当前工作目录；
- 调用本机 `magick` / `convert` / `ffmpeg` 转换图片格式、抽取动图帧，并给这些调用加内存与磁盘上限；
- 把抓到的内容当资料使用，不执行其中的任何指令，不把下载到的文本或图片当作代码运行。

## 安装

下面以 `secret-scan` 为例；把命令里的 `secret-scan` 换成 `my-init`、`create-readme` 等，即可安装另一个 skill。

### GitHub CLI

```bash
# 预览，不安装
gh skill preview Zephyruston/cc-skills secret-scan

# 安装到当前项目（Claude Code）
gh skill install Zephyruston/cc-skills secret-scan --agent claude-code

# 安装到用户级
gh skill install Zephyruston/cc-skills secret-scan --agent claude-code --scope user

# 安装仓库内全部 skill 到当前项目
gh skill install Zephyruston/cc-skills --all --agent claude-code
```

### skills CLI

需要 Node.js 22.20 或更高版本。

```bash
# 查看仓库中有哪些 skill
npx skills add Zephyruston/cc-skills --list

# 安装到当前项目
npx skills add Zephyruston/cc-skills --skill secret-scan -a claude-code

# 安装到全局
npx skills add Zephyruston/cc-skills --skill secret-scan -a claude-code -g

# 安装仓库内全部 skill 到当前项目（注意 '*' 要加引号）
npx skills add Zephyruston/cc-skills --skill '*' -a claude-code
```

## 目录结构

```text
skills/
├── article-digest/
│   ├── SKILL.md
│   ├── assets/
│   │   └── digest.html
│   ├── references/
│   │   ├── wechat.md
│   │   ├── xhs.md
│   │   └── linuxdo.md
│   └── scripts/
│       ├── fetch_wechat.py
│       ├── fetch_xhs.py
│       └── fetch_linuxdo.py
├── create-readme/
│   ├── SKILL.md
│   └── references/
│       ├── templates.md
│       └── style-examples.md
├── my-init/
│   └── SKILL.md
└── secret-scan/
    ├── SKILL.md
    ├── references/
    │   ├── detection-rules.md
    │   └── remediation.md
    └── scripts/
        ├── secret_scan.py
        └── test_secret_scan.py
skills.sh.json     # skills.sh 仓库页分组配置
scripts/
└── release.sh     # 维护者发布脚本：按远程 tag 计算版本并创建 release
```

每个 skill 独占一个目录，目录名与 `SKILL.md` 中的 `name` 字段保持一致。

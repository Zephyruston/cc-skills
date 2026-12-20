# README 风格示例

以下 4 个例子根据公开示例 README 整理，给出结构拆解、写法要点和少量示意片段。徽章、链接、图片和项目名称都是版式示意，实际使用时只换成当前仓库里真实存在的内容。

## 例 1：轻量 CLI 工具

参考对象：`run-on-output`（Node.js 命令行工具）。

**结构**

1. 居中头部：图标 + 项目名 + 斜体一句话定位 + 徽章 + 锚点导航。
2. 开头一段：说明工具做什么、适合什么场景。
3. `Features`：每条用「**能力名** - 具体说明」。
4. `Installation`：全局安装 + 免安装运行（`npx`）两种方式。
5. `Usage`：按场景分组的简短示例，每条示例前有粗体说明。
6. 命令行参数：一个代码块给出完整 usage 与参数列表。
7. `Examples`：按工作流分组（开发、CI/CD、容器、API），命令里用注释说明意图。

**可借鉴**

- 场景化示例比只列参数更好用：每条命令前用一句话说清"什么时候用"。
- 参数说明集中放进代码块，保持可复制、对齐工整。
- 提示框只放一个真正省事的技巧（比如命令别名）。
- 定位句短而具体，不写"强大、灵活、一站式"。

**示意片段**

````markdown
<div align="center">
  <img src="icon.png" width="96" alt="<项目名> logo">

  # <项目名>
  *<一句话说明工具用途>*

  [![Build Status](<CI 徽章>)](<CI 链接>)
  [![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

  [Features](#features) • [Installation](#installation) • [Usage](#usage) • [Examples](#examples)
</div>

<一段话说明它是什么、给谁用。>

## Features

- **<能力名>** - <具体说明>
- **<能力名>** - <具体说明>

## Installation

```bash
npm install -g <package>
```

Or use without installing:

```bash
npx <package> [options] <command> [args...]
```

## Usage

**<场景说明>:**

```bash
<package> -s "<匹配文本>" -m "<提示信息>" <command>
```

> [!TIP]
> <一个能少打字的别名或快捷方式。>

## Examples

**<工作流名称>**

```bash
# <这条命令的用途>
<package> -s "<文本>" -r "<触发命令>" <command>
```
````

## 例 2：完整应用 / 示例项目

参考对象：`serverless-chat-langchainjs`（带界面和部署流程的示例应用）。

**结构**

1. 居中头部：logo + 项目名 + 多排徽章（运行环境、文档、视频、CI、许可证）+ 锚点导航 + 演示 GIF。
2. 开头摘要：一段话说明用了哪些技术、解决什么问题。
3. 首屏提示：用 `[!TIP]` 给新读者一条不费力就能试的路径。
4. `Overview`：架构图 + 按组件分点说明，每个组件写清代码在哪个目录。
5. `Features`：粗体关键词开头的短列表。
6. `Getting started`：多种上手方式（本地环境、Codespaces、dev container），前置工具用列表列出，克隆步骤配截图。
7. `Run the sample`：部署与本地运行分开写；每个流程用编号步骤 + 命令，关键步骤配结果截图。
8. 结尾：`Resources`、`FAQ`、`Troubleshooting`、`Guidance` 等按需保留，大多是指向独立文档的链接。

**可借鉴**

- 首屏让人马上看到成品：演示 GIF 或架构图紧跟头部。
- 有多种运行方式时用多个 `###` 小节分开，读者可按自己的条件选。
- 编号步骤写清"运行什么命令、会看到什么结果、下一步做什么"。
- 长说明放 `docs/`，README 只留入口和最短路径。
- `[!NOTE]`、`[!TIP]`、`[!IMPORTANT]` 用于提示限制、省事路径和前置条件，不滥用。

**示意片段**

````markdown
> [!TIP]
> New to <领域>? <不依赖外部条件的快速体验路径> without <前置条件>.

## Overview

<示例应用整体怎么工作>

<div align="center">
  <img src="./docs/images/architecture.png" alt="Application architecture" width="640px" />
</div>

This application is made from multiple components:

- <组件 A>，代码位于 `<目录>`。
- <组件 B>，代码位于 `<目录>`。

## Run the sample

### Deploy to <平台>

1. Open a terminal and navigate to the root of the project.
2. Authenticate by running `<cli> login`.
3. Run `<cli> up` to deploy the application.

### Run locally

```bash
<安装依赖>
<启动命令>
```

> [!NOTE]
> <这一步可能遇到的限制或耗时说明。>
````

## 例 3：示例集合 / 索引型仓库

参考对象：`serverless-recipes-javascript`（多个独立示例的合集）。

**结构**

1. 居中头部：图标 + 标题 + 徽章 + 锚点导航。
2. 开头摘要：这个仓库收集了什么、每个示例怎么用。
3. `[!NOTE]` 解释可能不熟悉的核心概念，并链接到外部学习资料。
4. `Why ...?`：用一段具体场景说明为什么需要它。
5. `Prerequisites`：账号、工具等前置条件。
6. `Getting started`：多种环境准备方式放在可折叠的 `<details>` 中，默认只展开最快的一种。
7. `Run the samples`：一个带注释的命令块覆盖通用步骤。
8. 索引用表格：图标、示例名、耗时、视频、博客，每一行链接到对应目录。
9. `Resources`、`Troubleshooting`、`Getting Help` 等，按需保留。

**可借鉴**

- 仓库内容多时，首屏给"最快跑通一个"的路径，完整列表放表格。
- 多个并列的上手方式用 `<details>` 折叠，避免首屏被环境说明占满。
- 通用运行步骤只写一次，具体示例的差异留给各子目录的 README。
- 概念解释用提示框而不是大段背景介绍。

**示意片段**

````markdown
<details open>
<summary><h3>Use <最快方式></h3></summary>

<简要说明，配一条命令或一个入口。>

</details>

<details>
<summary><h3>Use your local environment</h3></summary>

You need to install the following tools:

- [<工具>](<链接>)
- [<工具>](<链接>)

</details>

## Run the samples

```bash
# Open the sample directory
cd samples/<sample-name>

# Install dependencies
npm install
```

Once setup is completed, you can run the sample with `<start command>`.

## Samples list

| | Sample | Deployment Time | Video | Blog |
| --- | --- | --- | --- | --- |
| <img src="./samples/<name>/icon.png" width="32px"/> | [<示例名称>](./samples/<name>) | <时长> | - | - |
````

## 例 4：功能丰富的 CLI / 服务

参考对象：`smoke`（基于文件的 mock server）。

**结构**

1. 标题 + 徽章 + 引用块一句话定位 + 演示 GIF + 一句口语化钩子。
2. `Basic mock example`：3 步跑通——启动命令、创建文件、`curl` 验证；文件内容就地给出。
3. `Features`：先用一段话概括设计理念，再列具体能力。
4. `Installation`：一条安装命令。
5. `Usage`：先指向仓库内的示例目录，再给完整 CLI usage 代码块。
6. 按概念分小节（文件命名、路由、查询参数、模板、JavaScript mock、代理、录制、中间件、CORS……），每节先给规则，再给文件或命令示例，最后给预期结果。
7. 高级用法单独成节，末尾放迁移说明和同类工具链接。

**可借鉴**

- 上手门槛低的工具，用"三步最小示例"代替长篇介绍。
- 复杂规则用"规则 + 示例文件 + 预期输出"讲清楚，示例要能直接运行。
- CLI 参数、文件格式等放在带语言的代码块里，便于复制。
- 有版本迁移或行为变更时单独写一节，并标明旧写法的兼容方式。
- 同类工具只放在末尾作为补充选择，不抢主线。

**示意片段**

````markdown
# <项目名>

[徽章]

> <一句话定位>

![demo](./docs/demo.gif)

Just drop a bunch of files in a folder and you're ready to go!

### Basic example

1. Start the server: `<command>`
2. Create a file named `<file>`:
    ```json
    {
      "message": "hello world!"
    }
    ```
3. Test it: `curl http://localhost:3000/<route>`

### Features

**<项目名>** is <一句话说明设计理念>:

- <能力 1>
- <能力 2>

## Installation

```bash
npm install -g <package>
```

## Usage

See [some example mocks](test/mocks) to quickly get a grasp of the syntax and possibilities.

```text
Usage: <command> [<folder>] [options]

Options:
  -p, --port <num>   Server port   [default: 3000]
  -h, --host <host>  Server host   [default: "localhost"]
```
````

## 共性提炼

| 位置 | 建议写法 | 来自示例 |
| --- | --- | --- |
| 头部 | logo + 项目名 + 一句话定位 + 少量真实徽章 + 可选的锚点导航 | 例 1、2、3 |
| 首屏视觉 | 有演示 GIF、截图或架构图就靠前放，让读者马上看到成品 | 例 2、4 |
| 开头摘要 | 2–3 句话说清是什么、给谁用、解决什么问题 | 全部 |
| 快速开始 | 安装命令 + 最小可运行示例，最好三步内跑通 | 例 1、4 |
| 功能列表 | 粗体能力名 + 具体说明，避免形容词堆砌 | 例 1、2 |
| 参数 / 选项 | 代码块或表格，标明默认值与必填项 | 例 1、4 |
| 多路径上手 | 用多个小节或 `<details>` 分开，默认展开最快的一种 | 例 2、3 |
| 长内容 | 详细规则配示例与预期输出；更长的内容放 `docs/` 或子目录 README | 例 2、3、4 |
| 提示框 | 只放真正的坑、前置条件或省事技巧 | 全部 |
| 结尾 | 资源链接、FAQ、故障排查、相关项目，按实际需要保留 | 全部 |

**不要照搬的部分**：示例里的长段贡献指南、商标声明、行为准则、社区横幅是大型开源项目的模板要求；普通项目在 README 里链接到独立文件即可，不复制整段正文。徽章、截图、徽标和统计数据也必须换成当前项目真实存在的内容。
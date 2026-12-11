# Repository Guidelines

## 项目结构

- `skills/<name>/SKILL.md`：一个 skill 一个目录，目录名必须与 frontmatter 的 `name` 完全一致。
- skill 目录内可选 `scripts/`、`references/`、`assets/`：分别放可执行脚本、按需加载的文档、模板和资源。
- `skills.sh.json`：控制 skills.sh 仓库页的分组展示；新增 skill 需要分组时在这里登记。
- `scripts/release.sh`：发布脚本，按远程 tag 计算版本、校验并创建 release（见「发布流程」）。
- `README.md`：维护 skill 列表和两种安装方式的命令。
- `LICENSE`：MIT。

## 新增与维护 skill

1. 新建 `skills/<name>/`，名称只用小写字母、数字和连字符，不能以连字符开头或结尾。
2. 按 Agent Skills 规范填写 frontmatter：必填 `name`、`description`，并补 `license: MIT`；`description` 要写清“做什么”和“何时使用”。
3. `SKILL.md` 控制在 500 行以内，长内容拆到 `references/`。
4. 在 `README.md` 的 Skills 表格中增加一行。
5. 如需在 skills.sh 页面分组，把 skill slug 加入 `skills.sh.json` 的 `groupings`。
6. 修改已有 skill 时，同步更新它的 `description`、README 条目和分组配置，避免元数据不一致。

## 校验与测试

```bash
gh skill publish --dry-run                 # 校验命名、目录名、frontmatter
scripts/release.sh --dry-run minor         # 预览下一个版本并跑上面的校验
gh skill preview <owner>/<repo> <skill>    # 不安装，先看内容
npx skills add <owner>/<repo> --list       # 确认 skills CLI 能发现
```

新增或修改后至少运行 `gh skill publish --dry-run`。发布前在临时目录实际安装一次，确认 `gh skill install` 和 `npx skills add` 都能拿到新内容。

### Python 脚本

新增或修改 `.py` 后，提交前用 Astral 工具链跑完这三项，全部通过：

```bash
uvx ruff check .                              # lint
uvx ruff format --check --exclude '*.md' .    # 格式检查
uvx ty check .                                # 类型检查
```

需要格式化时用 `uvx ruff format --exclude '*.md' .`。不要省略 `--exclude`：`ruff format` 会连 Markdown 里的 Python 代码块一起重排，产生无关 diff。

## 发布流程

- 提交信息使用 Conventional Commits，例如 `feat: add <skill>`、`fix: ...`、`docs: ...`。
- 版本规则：新增 skill 升 minor，修 skill / 脚本 / 文档升 patch，破坏性结构变更升 major。
- 发布统一走 `scripts/release.sh`。它要求工作区干净、在 `main` 上、HEAD 已等于 `origin/main`，会先 `git fetch --tags origin`，按**远程**已有 tag 算下一个版本，再调 `gh skill publish --tag <版本>`：

```bash
scripts/release.sh minor            # 发布
scripts/release.sh --dry-run patch  # 只打印下一个版本并校验，不发布
```

- 手工发布时，以下两条必须遵守（都踩过坑）：
  1. 先 `git fetch --tags origin` 再选版本。本地 tag 列表可能落后于远程，按本地列表推算会重复已发布的版本。
  2. 不要先 `git tag` / `git push <tag>`。`gh skill publish --tag` 会自己创建 annotated tag 和 release；提前建 tag 会让 publish 报 `tag already exists`。
- 脚本不负责 `git push`，推送 main 是前置条件。
- 发布后两种安装方式都要验证：`gh skill install` 解析最新 release，`npx skills add` 走默认分支或锁文件；用 `gh release list --limit 1 --json tagName --jq '.[0].tagName'` 确认 Latest 指向新版本。
- 发布前确认仓库 topics 包含 `agent-skills`，否则会影响 GitHub 侧的可发现性（脚本会警告）。

## 提交与 PR

- 提交信息（subject 与 body）一律用英文，Conventional Commits 类型前缀也用小写英文；中文只出现在代码注释、文档与 PR 描述里。
- 一个 PR 只新增或修改一个 skill，说明用途、触发场景和验证命令。
- 不提交密钥、token、个人路径和本地调研文档（见 `.gitignore`）。
- 不覆盖他人正在修改的 skill；冲突时保留双方意图再合并。

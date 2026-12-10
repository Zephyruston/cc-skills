# Repository Guidelines

## 项目结构

- `skills/<name>/SKILL.md`：一个 skill 一个目录，目录名必须与 frontmatter 的 `name` 完全一致。
- 可选目录：`scripts/` 放可执行脚本，`references/` 放按需加载的文档，`assets/` 放模板和资源。
- `skills.sh.json`：控制 skills.sh 仓库页的分组展示；新增 skill 需要分组时在这里登记。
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
gh skill preview <owner>/<repo> <skill>    # 不安装，先看内容
npx skills add <owner>/<repo> --list       # 确认 skills CLI 能发现
```

新增或修改后至少运行 `gh skill publish --dry-run`。发布前在临时目录实际安装一次，确认 `gh skill install` 和 `npx skills add` 都能拿到新内容。

## 发布流程

- 提交信息使用 Conventional Commits，例如 `feat: add <skill>`、`fix: ...`、`docs: ...`。
- 推送后创建 semver tag（如 `v1.1.0`），运行 `gh skill publish --tag v1.1.0`，或在 GitHub 基于该 tag 创建 release。
- `gh skill install` 默认解析最新 release；`npx skills add` 走默认分支或锁文件。发布后两种方式都要验证。
- 发布前确认仓库 topics 包含 `agent-skills`，否则会影响 GitHub 侧的可发现性。

## 提交与 PR

- 一个 PR 只新增或修改一个 skill，说明用途、触发场景和验证命令。
- 不提交密钥、token、个人路径和本地调研文档（见 `.gitignore`）。
- 不覆盖他人正在修改的 skill；冲突时保留双方意图再合并。

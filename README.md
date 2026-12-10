# cc-skills

[![skills.sh](https://img.shields.io/badge/skills.sh-cc--skills-000000)](https://skills.sh/zephyruston/cc-skills)

一个 Agent Skills 集合，遵循 [Agent Skills 规范](https://agentskills.io/specification)。

## 包含的 Skill

| Skill | 说明 |
| --- | --- |
| [`my-init`](skills/my-init/SKILL.md) | 在当前仓库生成 `AGENTS.md` 贡献指南；文件已存在则原样保留。 |
| [`secret-scan`](skills/secret-scan/SKILL.md) | 提交前扫描本次改动的凭据与隐私泄露，输出分级报告并可阻断提交。 |

## 安装

### GitHub CLI

```bash
# 预览，不安装
gh skill preview Zephyruston/cc-skills my-init

# 安装到当前项目（Claude Code）
gh skill install Zephyruston/cc-skills my-init --agent claude-code

# 安装到用户级
gh skill install Zephyruston/cc-skills my-init --agent claude-code --scope user
```

### skills CLI

需要 Node.js 22.20 或更高版本。

```bash
# 查看仓库中有哪些 skill
npx skills add Zephyruston/cc-skills --list

# 安装到当前项目
npx skills add Zephyruston/cc-skills --skill my-init -a claude-code

# 安装到全局
npx skills add Zephyruston/cc-skills --skill my-init -a claude-code -g
```

## 目录结构

```text
skills/
└── my-init/
    └── SKILL.md
skills.sh.json     # skills.sh 仓库页分组配置
```

每个 skill 独占一个目录，目录名与 `SKILL.md` 中的 `name` 字段保持一致。

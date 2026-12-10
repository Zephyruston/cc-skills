# cc-skills

[![skills.sh](https://skills.sh/b/Zephyruston/cc-skills)](https://skills.sh/Zephyruston/cc-skills)

A small collection of Agent Skills, following the [Agent Skills specification](https://agentskills.io/specification).

## Skills

| Skill | Description |
| --- | --- |
| [`my-init`](skills/my-init/SKILL.md) | 在当前仓库生成 `AGENTS.md` 贡献指南；文件已存在则原样保留。 |

## Install

### GitHub CLI

```bash
# Preview without installing
gh skill preview Zephyruston/cc-skills my-init

# Install into the current project for Claude Code
gh skill install Zephyruston/cc-skills my-init --agent claude-code

# Install for the current user
gh skill install Zephyruston/cc-skills my-init --agent claude-code --scope user
```

### skills CLI

```bash
# List available skills
npx skills add Zephyruston/cc-skills --list

# Install into the current project
npx skills add Zephyruston/cc-skills --skill my-init -a claude-code

# Install globally
npx skills add Zephyruston/cc-skills --skill my-init -a claude-code -g
```

## Layout

```text
skills/
└── my-init/
    └── SKILL.md
skills.sh.json     # skills.sh repository page grouping
```

Each skill lives in its own directory, and the directory name matches the `name` field in `SKILL.md`.

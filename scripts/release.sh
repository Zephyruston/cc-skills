#!/usr/bin/env bash
# 发布脚本：从远程 tag 计算下一个 semver 版本，校验后交给 gh skill publish 建 tag 和 release。
#
#   scripts/release.sh patch          # 修 skill / 文档
#   scripts/release.sh minor          # 新增 skill
#   scripts/release.sh major          # 破坏性结构变更
#   scripts/release.sh --dry-run minor  # 只打印下一个版本并跑校验，不发布
#
# 为什么不让调用方自己 git tag：
#   1. 本地 tag 可能落后于远程，按本地列表算版本会撞上已存在的远程 tag；
#   2. gh skill publish --tag 会自己创建 tag 和 release，先 git tag 会报 "tag already exists"。
set -euo pipefail

usage() {
  sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 2
}

die() {
  echo "release: $*" >&2
  exit 1
}

bump=""
dry_run=0
for arg in "$@"; do
  case "$arg" in
    patch | minor | major) bump="$arg" ;;
    --dry-run) dry_run=1 ;;
    -h | --help) usage ;;
    *) usage ;;
  esac
done
[ -n "$bump" ] || usage

cd "$(dirname "$0")/.."

command -v gh >/dev/null || die "gh not found"
git rev-parse --git-dir >/dev/null 2>&1 || die "not a git repository"

# 只允许从干净的 main 发布，避免 tag 打到未提交或未推送的提交上。
[ -z "$(git status --porcelain)" ] || die "working tree is not clean; commit or stash first"

branch=$(git rev-parse --abbrev-ref HEAD)
[ "$branch" = "main" ] || die "release from main, currently on '$branch'"

git fetch --tags --prune origin >/dev/null

head=$(git rev-parse HEAD)
upstream=$(git rev-parse origin/main)
[ "$head" = "$upstream" ] || die "HEAD ($head) != origin/main ($upstream); push main first"

latest=$(git tag -l 'v*' --sort=-v:refname | head -n 1)
latest=${latest:-v0.0.0}
[[ "$latest" =~ ^v([0-9]+)\.([0-9]+)\.([0-9]+)$ ]] || die "cannot parse latest tag '$latest'"
major=${BASH_REMATCH[1]}
minor=${BASH_REMATCH[2]}
patch=${BASH_REMATCH[3]}

case "$bump" in
  major) major=$((major + 1)); minor=0; patch=0 ;;
  minor) minor=$((minor + 1)); patch=0 ;;
  patch) patch=$((patch + 1)) ;;
esac

next="v$major.$minor.$patch"

if git rev-parse -q --verify "refs/tags/$next" >/dev/null ||
  [ -n "$(git ls-remote --tags origin "refs/tags/$next")" ]; then
  die "$next already exists locally or on origin; check remote tags with: git fetch --tags"
fi

topics=$(gh repo view --json repositoryTopics --jq '.repositoryTopics[].name' 2>/dev/null || true)
if ! grep -qx 'agent-skills' <<<"$topics"; then
  echo "release: warning: repository topic 'agent-skills' is missing; GitHub discovery will suffer" >&2
fi

echo "release: $latest -> $next ($bump)"
gh skill publish --dry-run

if [ "$dry_run" -eq 1 ]; then
  echo "release: dry run, would publish $next"
  exit 0
fi

# gh skill publish --tag 自己创建 annotated tag 和 GitHub release，不要再 git tag。
gh skill publish --tag "$next"

git fetch --tags origin >/dev/null
latest_tag=$(gh release list --limit 1 --json tagName --jq '.[0].tagName')
gh release view "$next" --json tagName,url --jq '"release: \(.tagName) \(.url)"'
echo "release: latest=$latest_tag"
if [ "$latest_tag" != "$next" ]; then
  echo "release: warning: latest release is $latest_tag, expected $next" >&2
fi

echo "release: done. Verify install paths:"
echo "  gh skill install <owner>/cc-skills <skill> --agent claude-code"
echo "  npx skills add <owner>/cc-skills --list"

#!/bin/sh
# 安装 git pre-commit 钩子：提交前扫描私人信息。
#
#   sh tools/install-hooks.sh            # 公开模式（严格，用于脱敏版 / 待公开仓库）
#   sh tools/install-hooks.sh --private  # 私人模式（用于完整版本地仓库）
#
# 私人模式差异（见 tools/sanitize.py :: cmd_check）：
#   · 豁免 .tdocs/ 与 TDocs-Index.md —— 那是完整版的固有组成
#   · 只检查本次新增行，既有历史不重复拦
#   · 首次提交自动放行，无需 --no-verify
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
[ -d .git ] || { echo "✗ 不是 git 仓库，先执行: git init"; exit 1; }

MODE="--private"
[ "$1" = "--private" ] || MODE=""
[ -z "$MODE" ] && MODE=""

mkdir -p .git/hooks
cat > .git/hooks/pre-commit <<HOOK
#!/bin/sh
# 提交前检查私人信息。规则与 tools/sanitize.py 打包脱敏同源。
exec python3 "\$(git rev-parse --show-toplevel)/tools/sanitize.py" --check $MODE
HOOK
chmod +x .git/hooks/pre-commit

if [ -n "$MODE" ]; then
  echo "✓ pre-commit 已安装【私人模式】→ .git/hooks/pre-commit"
  echo "  适用：完整版本地仓库（含 .tdocs 与 TDocs-Index.md）"
  echo "  豁免完整版固有凭证库，只拦新增泄露"
else
  echo "✓ pre-commit 已安装【公开模式】→ .git/hooks/pre-commit"
  echo "  适用：脱敏版 / 准备推公开仓库"
  echo "  严格拦截一切私人信息"
fi
echo "  跳过单次检查: git commit --no-verify"

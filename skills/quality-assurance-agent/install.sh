#!/usr/bin/env sh
set -eu

skill_root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
cli="$skill_root/scripts/qa_agent.py"

if [ -n "${PYTHON:-}" ]; then
  python_bin="$PYTHON"
elif command -v python3 >/dev/null 2>&1; then
  python_bin=python3
elif command -v python >/dev/null 2>&1; then
  python_bin=python
else
  echo "python3/python not found in PATH" >&2
  exit 1
fi

skills_path=""
force=""
# 规范名 claude-code（与 npx skills 等生态工具一致）；claude 保留为旧别名
target="claude-code"

while [ $# -gt 0 ]; do
  case "$1" in
    --skills-path)
      if [ $# -lt 2 ]; then
        echo "--skills-path requires a value" >&2
        exit 1
      fi
      skills_path=$2
      shift 2
      ;;
    --force)
      force="--force"
      shift
      ;;
    --target)
      if [ $# -lt 2 ]; then
        echo "--target requires a value" >&2
        exit 1
      fi
      target=$2
      # 旧名 claude 归一为 claude-code
      case "$target" in
        claude) target="claude-code" ;;
      esac
      shift 2
      ;;
    --help|-h)
      cat <<'EOF'
Usage: ./install.sh [--target claude-code|codex] [--skills-path PATH] [--force]

For macOS, Linux, and Windows Git Bash / MSYS / WSL.
On native Windows CMD / PowerShell, use install.ps1 instead.

  --target claude-code|codex  Install into Claude Code or Codex skills dir
                              (default claude-code; legacy name "claude" still accepted)
  --skills-path PATH   Install into a custom skills directory
  --force              Overwrite an existing installation

This script only copies skill files into the target skills directory. It does
not modify your shell profile (~/.bashrc, ~/.zshrc, ~/.bash_profile).

Preferred install methods, no clone required:
  npx skills add mikiyi/ming-qa-pro -g
  /plugin marketplace add mikiyi/ming-qa-pro
EOF
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 1
      ;;
  esac
done

# 用位置参数数组传参：旧实现把参数拼进一个字符串再不加引号展开，
# 路径里带空格（/Users/me/My Skills、C:/Program Files/...）会被拆成多个参数，
# 安装直接失败或装到错误的位置。
set -- install-skill --target "$target"
if [ -n "$skills_path" ]; then
  set -- "$@" --path "$skills_path"
fi
if [ -n "$force" ]; then
  set -- "$@" "$force"
fi

"$python_bin" "$cli" "$@"

if [ -n "$skills_path" ]; then
  destination_root="$skills_path"
elif [ "$target" = "claude-code" ]; then
  destination_root="$HOME/.claude/skills"
elif [ -n "${CODEX_HOME:-}" ]; then
  destination_root="$CODEX_HOME/skills"
else
  destination_root="$HOME/.codex/skills"
fi

printf 'Install complete.\n'
printf 'Skills installed to: %s\n' "$destination_root"
printf 'Next: open your agent and say\n'
printf '      use quality-assurance-agent to run acceptance testing on <your module>\n'
printf '      the skill runs the CLI itself -- no command to type by hand.\n'

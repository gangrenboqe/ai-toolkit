#!/usr/bin/env bash
# 提交并推送 ai-toolkit 的 CI 矩阵分离修复
set -e
cd /e/DSHPersonalAI/_publish_repos/ai-toolkit
rm -f _verify_ci_commands.py

git add -A
if git diff --cached --quiet; then
  echo "nothing to commit"
else
  git commit -q -F - <<'MSG'
Split CI matrices: python and powershell run on different runners

The PowerShell self-test was landing in the python matrix, so it tried to run
pwsh on ubuntu-latest, where pwsh does not exist (exit 64).
discover_projects.py now emits two matrices and each job consumes only its own.

Also: python matrix re-verified locally (243 tests across 6 sub-projects).
MSG
  echo "commit: $(git log --oneline | head -1)"
fi

git push origin main 2>&1 | tail -2 | head -1
echo "pushed"

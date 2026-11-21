#!/usr/bin/env bash
# Safe, repeatable OpenEvidence India publishing for Linux/macOS/Git Bash.
set -euo pipefail
OWNER='Hari5681'
REPO='openevidence-india'
FULL="$OWNER/$REPO"
URL="https://github.com/$FULL.git"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
for command_name in git gh; do
  command -v "$command_name" >/dev/null || { echo "Install $command_name first." >&2; exit 1; }
done
if ! gh auth status >/dev/null 2>&1; then
  gh auth login --hostname github.com --git-protocol https --web
fi
LOGIN="$(gh api user --jq .login)"
if [[ "$LOGIN" != "$OWNER" ]]; then
  echo "GitHub CLI login is $LOGIN, expected $OWNER. Stop to prevent publishing to another account." >&2
  exit 1
fi
[[ -d .git ]] || git init -b main
if [[ "$(git branch --show-current)" != 'main' ]]; then
  echo 'This directory is not on main; refusing to change branches.' >&2
  exit 1
fi
git config --local user.name >/dev/null 2>&1 || git config --local user.name "$OWNER"
git config --local user.email >/dev/null 2>&1 || git config --local user.email '143798979+Hari5681@users.noreply.github.com'
git add -- README.md LICENSE .gitignore .env.example Dockerfile requirements.txt requirements-dev.txt requirements-prod.txt app docs tests scripts .github
if ! git diff --cached --quiet; then
  git commit -m 'feat: publish OpenEvidence India evidence intelligence MVP'
fi
if git remote | grep -qx 'origin'; then
  REMOTE="$(git remote get-url origin)"
  if [[ "$REMOTE" != "$URL" && "$REMOTE" != "git@github.com:$FULL.git" ]]; then
    echo "Unexpected origin: $REMOTE. No changes made to remote." >&2
    exit 1
  fi
fi
if ! gh repo view "$FULL" --json name >/dev/null 2>&1; then
  if git remote | grep -qx 'origin'; then
    gh repo create "$FULL" --public --source . --push
  else
    gh repo create "$FULL" --public --source . --remote origin --push
  fi
else
  if ! git remote | grep -qx 'origin'; then git remote add origin "$URL"; fi
  git push -u origin main
fi
printf 'Published: https://github.com/%s\nActions: https://github.com/%s/actions\n' "$FULL" "$FULL"

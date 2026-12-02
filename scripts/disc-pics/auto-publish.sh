#!/usr/bin/env bash
# Watches the Disc Diver site files and publishes any changes automatically.
# Loaded by launchd (com.juddy.disc-publish): runs on every change AND every 15 min,
# so a failed push is retried even if nothing else changes. Logs to ~/Library/Logs/juddy.
# On failure it pops a macOS notification (at most once an hour) so it can't fail silently.
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../.." && pwd)"
BR="claude/photobooth-disc-pics-vueawx"
LOG="$HOME/Library/Logs/juddy"; mkdir -p "$LOG"; exec >> "$LOG/auto-publish.log" 2>&1
FAILFILE="$LOG/auto-publish.failing"
ts(){ date '+%F %T'; }
notify(){ /usr/bin/osascript -e "display notification \"$1\" with title \"Disc Diver site\" sound name \"Basso\"" >/dev/null 2>&1 || true; }
fail(){ echo "[$(ts)] FAILED: $1"
  if [ ! -f "$FAILFILE" ] || [ -n "$(find "$FAILFILE" -mmin +60 2>/dev/null)" ]; then
    notify "Publishing failed: $1. New discs/pages are NOT live yet."; touch "$FAILFILE"; fi
  exit 0; }
recovered(){ [ -f "$FAILFILE" ] && { rm -f "$FAILFILE"; notify "Publishing is working again."; }; true; }

cd "$REPO" || fail "repo folder missing"
sleep 2
# clear stale locks only when no other git process is running
pgrep -qx git || rm -f .git/index.lock .git/*.lock .git/refs/heads/*.lock 2>/dev/null
CUR="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)"
[ "$CUR" = "$BR" ] || fail "repo is on branch $CUR, not $BR"
GIT_ID=(); git config user.email >/dev/null 2>&1 || GIT_ID=(-c user.name="juddy" -c user.email="juddy@localhost")

git add docs disc-pics-data/sheet.csv disc-pics-data/inventory.csv disc-pics-data/photos 2>/dev/null
if ! git diff --cached --quiet 2>/dev/null; then
  git "${GIT_ID[@]}" commit -m "Auto-publish $(date '+%Y-%m-%d %H:%M')" >/dev/null 2>&1 || fail "commit failed"
fi

# nothing waiting to go out? done (this also catches commits left over from an earlier failed push)
git fetch origin "$BR" --quiet 2>/dev/null || true
if [ "$(git rev-list --count "origin/$BR..HEAD" 2>/dev/null || echo 1)" = "0" ]; then
  recovered; echo "[$(ts)] nothing to publish"; exit 0
fi

for d in 0 2 4 8 16; do sleep "$d"
  git fetch origin "$BR" --quiet 2>/dev/null || true
  # --autostash: unrelated half-edited files (labels, outreach ledger...) no longer block the rebase.
  # If the rebase hits a real conflict, abort (that also restores the stashed edits).
  git "${GIT_ID[@]}" rebase --autostash "origin/$BR" --quiet 2>/dev/null || git rebase --abort 2>/dev/null || true
  if git push origin "HEAD:$BR" --quiet 2>/dev/null; then
    echo "[$(ts)] PUBLISHED"; recovered; exit 0
  fi
done
fail "could not push to GitHub (offline, or a conflict needs a hand)"

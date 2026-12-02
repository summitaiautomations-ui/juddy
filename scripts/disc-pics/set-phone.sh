#!/usr/bin/env bash
# Switch the phone number customers text on discdiver.com (all pages) in one go.
#   scripts/disc-pics/set-phone.sh 763-496-4851        # any format; US numbers
# Auto-publish picks up the change within a minute.
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: $0 NEW_NUMBER"; exit 1; }
DOCS="$(cd "$(dirname "$0")/../../docs" && pwd)"
new=$(echo "$1" | tr -cd '0-9'); new=${new#1}
[ ${#new} -eq 10 ] || { echo "need a 10-digit US number"; exit 1; }
cur=$(grep -ohE 'sms:\+1[0-9]{10}|PHONE="\+1[0-9]{10}"' "$DOCS"/*.html | grep -oE '[0-9]{10}$|[0-9]{10}"' | tr -d '"' | sort | uniq -c | sort -rn | awk 'NR==1{print $2}')
[ -n "$cur" ] || { echo "couldn't find the current number"; exit 1; }
[ "$cur" = "$new" ] && { echo "already $new"; exit 0; }
c1="${cur:0:3}"; c2="${cur:3:3}"; c3="${cur:6:4}"; n1="${new:0:3}"; n2="${new:3:3}"; n3="${new:6:4}"
for f in "$DOCS"/*.html; do
  sed -i '' -e "s/+1$cur/+1$new/g" -e "s/$c1-$c2-$c3/$n1-$n2-$n3/g" -e "s/($c1) $c2-$c3/($n1) $n2-$n3/g" "$f"
done
left=$(grep -lE "$cur|$c1-$c2-$c3" "$DOCS"/*.html || true)
echo "switched $c1-$c2-$c3 -> $n1-$n2-$n3"; [ -z "$left" ] || echo "check these, old number still appears: $left"

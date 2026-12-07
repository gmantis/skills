#!/usr/bin/env bash
# Publish this skill to a GitHub skills repo (default gmantis/skills, folder "travel").
# Refuses to push if the skill contains anything from the private denylist or looks like
# a passport / NRIC number or an email address.
#
# Usage: bash publish.sh "commit message"
# Env:   REPO=owner/name  DEST=folder  DENYLIST=path (one regex per line, private, never published)
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
REPO="${REPO:-gmantis/skills}"
DEST="${DEST:-travel}"
DENYLIST="${DENYLIST:-$SKILL_DIR/../../../.publish-denylist}"
MSG="${1:-travel skill: update}"
WORK="${TMPDIR:-/tmp}/publish-$(basename "$REPO")"

echo "== privacy scan of $SKILL_DIR"
fail=0
scan() { if grep -rInE --exclude-dir=__pycache__ "$1" "$SKILL_DIR"; then fail=1; fi; }
scan '\b[STFGM][0-9]{7}[A-Z]\b'          # Singapore NRIC / FIN
scan '\b[EK][0-9]{7}[A-Z]\b'             # Singapore passport
scan '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}'   # email addresses
if [ -f "$DENYLIST" ]; then
  while IFS= read -r pat; do
    [ -z "$pat" ] || [ "${pat:0:1}" = "#" ] && continue
    scan "$pat"
  done < "$DENYLIST"
else
  echo "warning: no denylist at $DENYLIST (names, booking codes); only pattern checks ran" >&2
fi
if [ "$fail" -ne 0 ]; then echo "ABORT: personal data found above; fix it before publishing." >&2; exit 1; fi

echo "== syncing to $REPO/$DEST"
if [ -d "$WORK/.git" ]; then git -C "$WORK" pull --ff-only -q; else gh repo clone "$REPO" "$WORK" -- -q; fi
rm -rf "${WORK:?}/$DEST"
mkdir -p "$WORK/$DEST"
(cd "$SKILL_DIR" && tar --exclude=__pycache__ -cf - .) | (cd "$WORK/$DEST" && tar -xf -)
cd "$WORK"
if ! git config user.email >/dev/null; then   # use the GitHub noreply identity, never a real address
  read -r GH_ID GH_LOGIN < <(gh api user --jq '"\(.id) \(.login)"')
  git config user.name "$GH_LOGIN"; git config user.email "${GH_ID}+${GH_LOGIN}@users.noreply.github.com"
fi
git add -A "$DEST"
if git diff --cached --quiet; then echo "nothing to publish"; exit 0; fi
git diff --cached --stat
git commit -q -m "$MSG"
git push -q
echo "published: https://github.com/$REPO/tree/HEAD/$DEST"

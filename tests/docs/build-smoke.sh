#!/bin/sh
# Run from the repository root with real Pandoc, LaTeX, and Git available.
set -eu
root=$(pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/company1-docs-smoke.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
cp -R tests/data/samples_data/docs-build/docs "$work/docs"
(
  cd "$work"
  git init -q
  git config user.name "Fictional Writer"
  git config user.email writer@example.invalid
  git config commit.gpgsign false
  git config tag.gpgsign false
  git add docs
  git commit -qm "Fictional documentation fixture"
  while IFS="$(printf '\t')" read -r name date message; do
    GIT_COMMITTER_DATE="$date" git tag -a "$name" -m "$message"
  done < "$root/tests/data/samples_data/docs-build/smoke-tags.tsv"
  sh "$root/scripts/build-docs.sh"
  test -s public/example.pdf
)
mkdir -p reports/docs-smoke
cp "$work/public/example.pdf" reports/docs-smoke/revision-table.pdf
cp tests/data/samples_data/docs-build/smoke-tags.tsv reports/docs-smoke/expected-tags.tsv
echo "Real Pandoc smoke build passed; inspect reports/docs-smoke/revision-table.pdf"

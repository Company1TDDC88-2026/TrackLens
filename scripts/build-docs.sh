#!/bin/sh
# Run from the repository root. Only folders with 00-index.md are documents.
# Within a document folder, only 00-index.md and files named NN-*.md
# (NN = 00-99) are included, in name order. README.md is ignored quietly;
# any other .md file is ignored with a warning.
set -eu
export LC_ALL=C

script_dir=$(cd "$(dirname "$0")" && pwd)
filter="$script_dir/table-rules.lua"
preamble="$script_dir/latex-preamble.tex"
for f in "$filter" "$preamble"; do
  [ -f "$f" ] || { echo "Missing $f" >&2; exit 1; }
done

git rev-parse --show-toplevel >/dev/null
command -v pandoc >/dev/null
work=$(mktemp -d "${TMPDIR:-/tmp}/company1-docs.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
mkdir "$work/pdf"
built=0

for dir in docs/*/; do
  [ -f "${dir}00-index.md" ] || continue
  name=$(basename "$dir")
  # Accept a plain or quoted identifier from the opening YAML front matter.
  id=$(awk '
    NR == 1 { if ($0 != "---") exit; next }
    /^---[[:space:]]*$/ { exit }
    /^document_id:/ {
      sub(/^document_id:[[:space:]]*/, "")
      gsub(/["\047]/, "")
      sub(/[[:space:]]*$/, "")
      print tolower($0); exit
    }
  ' "${dir}00-index.md")
  case "$id" in
    ''|*[!a-z0-9_-]*)
      echo "Invalid or missing document_id in ${dir}00-index.md" >&2
      exit 1 ;;
  esac

  # Report Markdown files that do not follow the NN-*.md naming rule, so a
  # misnamed chapter is not dropped from the PDF without notice.
  for file in "$dir"*.md; do
    [ -e "$file" ] || continue
    case $(basename "$file") in
      [0-9][0-9]-*.md|README.md) ;;
      *) echo "Warning: ${file} is not named NN-*.md and is not included" >&2 ;;
    esac
  done

  cp -R "$dir" "$work/$name"

  # Store Git output first so Git failures cannot be hidden by a pipe.
  # The date is the committer date of the tagged commit, not the tag's own date.
  git for-each-ref --sort='*committerdate' \
    --format='%(objecttype)%09%(refname:strip=2)%09%(*committerdate:short)%09%(taggername)%09%(contents:lines=1)' \
    "refs/tags/$id-v*" > "$work/tags"
  awk -F '\t' -v prefix="$id-v" '
    function escape(value, result, i, char) {
      result = ""
      for (i = 1; i <= length(value); i++) {
        char = substr(value, i, 1)
        if (index("\\|*_`[]<>&", char)) result = result sprintf("&#%d;", code(char))
        else result = result char
      }
      return result
    }
    function code(char) {
      return char == "\\" ? 92 : char == "|" ? 124 : char == "*" ? 42 : \
        char == "_" ? 95 : char == "`" ? 96 : char == "[" ? 91 : \
        char == "]" ? 93 : char == "<" ? 60 : char == ">" ? 62 : 38
    }
    BEGIN {
      print "| Version | Date | Author | Change |"
      print "|---|---|---|---|"
    }
    $1 == "tag" && index($2, prefix) == 1 && length($2) > length(prefix) {
      change = $5
      for (i = 6; i <= NF; i++) change = change " " $i
      printf "| %s | %s | %s | %s |\n", escape(substr($2, length(prefix)+1)), $3, escape($4), escape(change)
    }
  ' "$work/tags" > "$work/table.md"

  # 00-index.md matches the pattern, so the glob is never empty.
  for file in "$work/$name"/[0-9][0-9]-*.md; do
    awk -v table="$work/table.md" '
      /^::: revision-table[[:space:]]*$/ {
        while ((getline line < table) > 0) print line
        close(table); skip=1; next
      }
      skip && /^:::[[:space:]]*$/ { skip=0; next }
      !skip { print }
      END { if (skip) exit 1 }
    ' "$file" > "$file.tmp"
    mv "$file.tmp" "$file"
  done

  set -- "$work/$name/00-index.md"
  for file in "$work/$name"/[0-9][0-9]-*.md; do
    [ "$file" = "$work/$name/00-index.md" ] || set -- "$@" "$file"
  done
  pandoc "$@" --toc --number-sections --resource-path="$dir:.:assets" \
    --columns=10 \
    --lua-filter="$filter" \
    -H "$preamble" \
    -V papersize=a4 \
    -V geometry:margin=2.5cm \
    -V fontsize=11pt \
    -o "$work/pdf/$name.pdf"
  built=$((built + 1))
done

if [ "$built" -eq 0 ]; then
  echo "No documents found: expected docs/<name>/00-index.md." >&2
  exit 1
fi
mkdir -p public
cp "$work/pdf/"*.pdf public/
echo "Built $built document(s) in public/"
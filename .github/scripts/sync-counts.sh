#!/usr/bin/env bash
# sync-counts.sh — Count actual entries in each category file and update README tables
# Usage: bash .github/scripts/sync-counts.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CATEGORIES_DIR="$REPO_ROOT/categories"
README="$REPO_ROOT/README.md"
README_EN="$REPO_ROOT/README.en.md"

# update_readme <readme_file>
# For each categories/*.md that appears in the readme, replaces the count.
# Pattern matched:
#   | [any text](categories/FILENAME.md) | any desc | OLD_NUMBER+ |
# Uses awk for safe in-place replacement (handles | in content correctly).
# ---------------------------------------------------------------------------
update_readme() {
  local readme="$1"
  local tmp
  tmp="$(mktemp)"

  # Build an awk script that processes all files in one pass
  local awk_script=""
  for category_file in "$CATEGORIES_DIR"/*.md; do
    local filename
    filename="$(basename "$category_file")"

    # Skip if this file is not referenced in the readme
    if ! grep -q "categories/${filename}" "$readme"; then
      continue
    fi

    local count
    count="$(awk -f "$REPO_ROOT/.github/scripts/catalog-rows.awk" "$category_file" | wc -l | tr -d ' ')"
    local fpath="categories/${filename}"

    # Apply replacement: find lines containing the category path, replace trailing count
    awk_script="${awk_script}
    index(\$0, \"${fpath}\") > 0 && match(\$0, /[0-9]+\\+ \\|[[:space:]]*\$/) {
      printf \"%s${count}+ |\\n\", substr(\$0, 1, RSTART-1)
      next
    }"
  done

  # If no entries to update, just copy and return
  if [[ -z "$awk_script" ]]; then
    return
  fi

  awk "${awk_script}
  { print }" "$readme" > "$tmp" && mv "$tmp" "$readme"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
echo "[sync-counts] Updating README.md ..."
update_readme "$README"

echo "[sync-counts] Updating README.en.md ..."
update_readme "$README_EN"

echo "[sync-counts] Done."

# Output one tools/language pair per catalog entry. Header names determine columns.
# Blank lines are allowed between rows in the existing catalog.
function trim(value) {
    sub(/^[[:space:]]+/, "", value)
    sub(/[[:space:]]+$/, "", value)
    return value
}

FNR == 1 || /^## / { columns = 0 }
/^\|/ {
    row = $0
    gsub(/\\\|/, "", row)
    fields = split(row, cells, /[|]/)
    first = trim(cells[2])

    if (first == "이름" || first == "레포") {
        columns = fields
        tool = 0
        lang = 0
        for (i = 2; i < fields; i++) {
            if (trim(cells[i]) == "도구") tool = i
            if (trim(cells[i]) == "언어") lang = i
        }
        next
    }
    if (row ~ /^\|[-: |]+\|[[:space:]]*$/) next

    if (!columns || fields != columns || trim(cells[fields]) != "") {
        printf "::error file=%s,line=%d::Catalog row does not match its table header\n", FILENAME, FNR > "/dev/stderr"
        invalid = 1
        next
    }

    printf "%s|%s\n", (tool ? trim(cells[tool]) : ""), (lang ? trim(cells[lang]) : "")
}

END { exit invalid }

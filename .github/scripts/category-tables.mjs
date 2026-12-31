import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ENTRY_HEADERS = [
  '| 이름 | 도구 | 설명 | 언어 | 레포 |',
  '| Name | Tools | Description | Language | Repo |',
];
const ENTRY_SEPARATOR = '|------|------|------|------|------|';
const ENTRY_SECTION = /^## (?:🔧 Skills|🤖 Agents|⚡ Commands|🪝 Hooks)$/u;
const BLOCK_START = /^(?:#{1,6}\s|>|<|[-+*]\s|\d+[.)]\s|(?:-{3,}|\*{3,}|_{3,})$)/;
const isSeparator = cell => /^:?-+:?$/.test(cell);

function cells(line) {
  if (!line.startsWith('|') || !line.endsWith('|') || line.endsWith('\\|')) return [];
  return line.slice(1, -1).split(/(?<!\\)\|/).map(cell => cell.trim());
}

function inspect(content) {
  const lines = content.split(/\r?\n/);
  const tables = [];
  const headings = new Map();
  const errors = [];
  let section = -1;
  let table;
  let fence;
  let comment = false;

  for (let index = 0; index < lines.length; index++) {
    const line = lines[index].trim();
    if (comment || line.startsWith('<!--')) {
      comment = !line.includes('-->');
      table = undefined;
      continue;
    }
    if (fence) {
      const end = line.match(/^(`{3,}|~{3,})$/);
      if (end && end[0][0] === fence[0] && end[0].length >= fence.length) fence = undefined;
      continue;
    }
    const opening = line.match(/^(`{3,}|~{3,})/);
    if (opening) {
      fence = opening[0];
      table = undefined;
      continue;
    }

    if (/^##\s/.test(line)) {
      section = index;
      headings.set(line, index);
    }
    if (!line.startsWith('|') && !line.endsWith('|')) {
      if (table && line && !BLOCK_START.test(line)) {
        errors.push(`line ${index + 1}: leave a blank line before prose following a table`);
      }
      table = undefined;
      continue;
    }

    const row = cells(line);
    if (table) {
      if (row.length && row.every(isSeparator)) {
        errors.push(`line ${index + 1}: leave a blank line before a separate table`);
      } else if (row.length !== table.width) {
        errors.push(`line ${index + 1}: expected ${table.width} cells, found ${row.length}`);
      }
      table.end = index + 1;
      continue;
    }

    const separator = cells(lines[index + 1]?.trim() ?? '');
    if (!row.length || row.length !== separator.length || !separator.every(isSeparator)) {
      errors.push(`line ${index + 1}: table row needs a continuous table with a matching header and separator`);
      continue;
    }
    const entry = ENTRY_HEADERS.some(header => cells(header).join('|') === row.join('|'));
    if (ENTRY_SECTION.test(lines[section]?.trim() ?? '') && !tables.some(previous => previous.section === section) && !entry) {
      errors.push(`line ${index + 1}: the first table in this section needs the five category columns`);
    }
    table = { section, entry, width: row.length, end: index + 2 };
    tables.push(table);
    index++;
  }
  return { lines, errors, tables, headings };
}

export function validateCategory(content) {
  return inspect(content).errors;
}

function escapeCell(value) {
  return String(value).replace(/\r\n?|\n/g, ' ').replace(/\\?\|/g, '\\|');
}

export function insertCategoryEntry(content, heading, entry) {
  const { lines, errors, tables, headings } = inspect(content);
  if (errors.length) throw new Error(errors.join('\n'));

  const cells = [entry.name, entry.tools, entry.description, entry.language, `[${entry.repoName}](${entry.url})`];
  const row = `| ${cells.map(escapeCell).join(' | ')} |`;
  const section = headings.get(heading);
  if (section === undefined) {
    const separator = content.endsWith('\n\n') ? '' : content.endsWith('\n') ? '\n' : '\n\n';
    return `${content}${separator}${heading}\n\n${ENTRY_HEADERS[0]}\n${ENTRY_SEPARATOR}\n${row}\n`;
  }
  const table = tables.findLast(candidate => candidate.section === section && candidate.entry);
  if (table) {
    lines.splice(table.end, 0, row);
  } else {
    lines.splice(section + 1, 0, '', ENTRY_HEADERS[0], ENTRY_SEPARATOR, row, '');
  }
  return lines.join(content.includes('\r\n') ? '\r\n' : '\n');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  for (const file of process.argv.slice(2)) {
    for (const error of validateCategory(fs.readFileSync(file, 'utf8'))) {
      console.error(`${file}:${error}`);
      process.exitCode = 1;
    }
  }
}

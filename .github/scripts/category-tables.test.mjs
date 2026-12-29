import assert from 'node:assert/strict';
import test from 'node:test';
import { insertCategoryEntry, validateCategory } from './category-tables.mjs';

const heading = '## 🔧 Skills';
const table = `${heading}

| 이름 | 도구 | 설명 | 언어 | 레포 |
| --- | --- | --- | --- | --- |
| one | CC | one description | 한국어 | [one](https://example.com/one) |
`;
const entry = {
  name: 'two',
  tools: 'CX',
  description: 'first | second\nline',
  language: '영+한',
  repoName: 'two',
  url: 'https://example.com/two',
};

test('reports a detached row even when it has five cells', () => {
  assert.match(validateCategory(table + '\n| two | CX | desc | 영+한 | link |\n')[0], /continuous table/);
});

test('rejects missing and extra cells and a mismatched separator', () => {
  assert.match(validateCategory(table + '| two | CX | 영+한 | link |\n')[0], /expected 5 cells, found 4/);
  assert.match(validateCategory(table + '| two | CX | desc | extra | 영+한 | link |\n')[0], /expected 5 cells, found 6/);
  assert.match(validateCategory(table.replace('| --- | --- | --- | --- | --- |', '| --- | --- | --- | --- |'))[0], /matching header/);
});

test('requires the category schema and permits existing auxiliary table shapes', () => {
  const summary = '| Repo | Summary |\n| --- | --- |\n| one | text |\n';
  assert.deepEqual(validateCategory(summary + '\n' + table), []);
  assert.match(validateCategory(heading + '\n\n' + summary)[0], /five category columns/);
  assert.deepEqual(validateCategory(table.replace('이름 | 도구 | 설명 | 언어 | 레포', 'Name | Tools | Description | Language | Repo')), []);
});

test('allows blank lines between different tables and ignores fenced examples', () => {
  const example = '\n```markdown\n| example | only |\n```\n';
  const other = '\n## 🤖 Agents\n\n| 이름 | 도구 | 설명 | 언어 | 레포 |\n| --- | --- | --- | --- | --- |\n';
  assert.deepEqual(validateCategory(table + example + other), []);
  assert.deepEqual(validateCategory(table + '\n| Repo | Notes |\n| --- | --- |\n| next | text |\n'), []);
  assert.match(validateCategory(table + table.split('\n').slice(2).join('\n'))[0], /blank line before a separate table/);
});

test('inserts into the selected table ahead of an auxiliary table or following section', () => {
  const tail = '\n| Repo | Description |\n| --- | --- |\n| another | text |\n\n## 🤖 Agents\n';
  const expected = '| two | CX | first \\| second line | 영+한 | [two](https://example.com/two) |\n';
  const updated = insertCategoryEntry(table + tail, heading, entry);
  assert.equal(updated, table + expected + tail);
  assert.deepEqual(validateCategory(updated), []);
  assert.throws(() => insertCategoryEntry(table + '\n| broken |\n', heading, entry), /continuous table/);
});

test('inserts a complete table if the section or table is missing', () => {
  for (const content of ['# Category\n', `# Category\n\n${heading}\n\nA paragraph.\n`]) {
    const updated = insertCategoryEntry(content, heading, entry);
    assert.equal(updated.split(heading).length, 2);
    assert.match(updated, /\| two \| CX/);
    assert.deepEqual(validateCategory(updated), []);
  }
});

test('appends at the end when a section contains two entry tables', () => {
  const continuation = '\n' + table.split('\n').slice(2).join('\n').replace('| one |', '| another |');
  const updated = insertCategoryEntry(table + continuation, heading, entry);
  assert.ok(updated.indexOf('| another |') < updated.indexOf('| two |'));
  assert.deepEqual(validateCategory(updated), []);
});

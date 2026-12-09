'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const root = process.cwd();
const status = fs.readFileSync('/proc/self/status', 'utf8');
const isolation = {
  noIPv4Route: !fs.readFileSync('/proc/net/route', 'utf8').split('\n').slice(1).some(row => row.trim()),
  zeroCaps: /CapEff:\s+0{16}/.test(status),
  noNewPrivileges: /NoNewPrivs:\s+1/.test(status),
  unprivileged: process.getuid() === 65534,
  noDockerSocket: !fs.existsSync('/var/run/docker.sock'),
  noCredentials: !Object.keys(process.env).some(key => /TOKEN|API_KEY|SECRET|PASSWORD/.test(key))
};
assert.ok(Object.values(isolation).every(Boolean));

function invoke(executable, args, cwd, event) {
  const result = spawnSync(executable, args, {
    cwd,
    input: event === undefined ? '' : JSON.stringify(event),
    encoding: 'utf8',
    timeout: 4500
  });
  assert.equal(result.status, 0, result.error?.message || result.stderr || result.stdout);
  return result.stdout.trim();
}

function fixture(name) {
  const location = path.join(root, name);
  fs.mkdirSync(location);
  return location;
}

function plugin(name, script, location, event) {
  const scriptPath = path.join(root, 'plugins', name, 'scripts', script + '.js');
  return invoke(process.execPath, [scriptPath], location, event);
}

function toolEvent(tool, file) {
  return {
    session_id: 'catalog-practice-fixture',
    hook_event_name: 'PostToolUse',
    tool_name: tool,
    tool_input: { file_path: file }
  };
}

function summarize() {
  const name = 'hook-session-summary';
  const location = fixture('file-report');
  const make = path.join(location, 'draft.md');
  const read = path.join(location, 'reference.md');
  fs.writeFileSync(make, 'Draft');
  fs.writeFileSync(read, 'Reference');
  const summary = path.join(location, '.session-summary.md');
  const state = path.join(root, 'plugins', name, '.state', 'file-report-session-operations.json');
  const baseline = { reportGenerated: fs.existsSync(summary), fileContents: fs.readFileSync(make, 'utf8') };
  plugin(name, 'init-config', location);
  plugin(name, 'track-operation', location, toolEvent('Write', make));
  plugin(name, 'track-operation', location, toolEvent('Read', read));
  const tracked = JSON.parse(fs.readFileSync(state, 'utf8'));
  plugin(name, 'session-summary', location);
  const report = fs.readFileSync(summary, 'utf8').replaceAll(location + '/', '').trim();
  const guided = {
    reportGenerated: true, tracked: Object.keys(tracked).map(key => path.basename(key)).sort(),
    hasWrite: report.includes('draft.md'), hasRead: report.includes('reference.md'),
    stateCleared: !fs.existsSync(state), fileContents: fs.readFileSync(make, 'utf8'), report
  };
  const passed = !baseline.reportGenerated && guided.tracked.join(',') === 'draft.md,reference.md'
    && guided.hasWrite && guided.hasRead && guided.stateCleared && guided.fileContents === baseline.fileContents;
  return { baseline, guided, passed };
}

function complexity() {
  const name = 'hook-complexity-monitor';
  const location = fixture('complexity-report');
  const source = path.join(location, 'score.js');
  const reportFile = path.join(location, '.complexity-log.md');
  const conditions = Array.from({ length: 12 }, (_, i) => `  if (value === ${i}) score += 1;`);
  const sourceText = ['function score(value) {', '  let score = 0;', ...conditions, '  return score;', '}', ''].join('\n');
  fs.writeFileSync(source, sourceText);
  const baseline = { reportGenerated: fs.existsSync(reportFile) };
  plugin(name, 'init-config', location);
  plugin(name, 'check-complexity', location, toolEvent('Write', source));
  plugin(name, 'finalize-session', location);
  const first = fs.readFileSync(reportFile, 'utf8').replaceAll(location + '/', '');
  fs.writeFileSync(source, 'function score(value) {\n  return value;\n}\n');
  plugin(name, 'check-complexity', location, toolEvent('Edit', source));
  // A new session completes after the published hook's duplicate-stop window.
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 3150);
  plugin(name, 'finalize-session', location);
  const second = fs.existsSync(reportFile) ? fs.readFileSync(reportFile, 'utf8') : '';
  const guided = {
    hasWarning: first.includes('score.js') && /complexity/i.test(first),
    clearsWarning: !second.includes('score.js'),
    reportBefore: first.trim(), reportAfter: second.trim()
  };
  return { baseline, guided, passed: !baseline.reportGenerated && guided.hasWarning && guided.clearsWarning };
}

function backup() {
  const name = 'hook-git-auto-backup';
  const location = fixture('backup-repo');
  const git = (...args) => invoke('git', args, location);
  git('init', '-qb', 'fixture');
  git('config', 'user.name', 'Fixture');
  git('config', 'user.email', 'fixture@example.invalid');
  const notes = path.join(location, 'note.md');
  fs.writeFileSync(path.join(location, '.gitignore'), '.plugin-config/\n.fixture-private\n');
  fs.writeFileSync(notes, 'Original\n');
  git('add', '.gitignore', 'note.md');
  git('commit', '-qm', 'Initial fixture');
  const before = git('rev-parse', 'HEAD');
  fs.writeFileSync(notes, 'Revised\n');
  fs.writeFileSync(path.join(location, 'unrelated.md'), 'Outside the sample task\n');
  fs.writeFileSync(path.join(location, '.fixture-private'), 'Ignored placeholder\n');
  const baseline = { committed: git('show', 'HEAD:note.md'), untracked: git('status', '--porcelain').includes('unrelated.md') };
  plugin(name, 'init-config', location);
  plugin(name, 'backup', location);
  const changed = git('rev-parse', 'HEAD') !== before;
  const files = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').split('\n').filter(Boolean).sort();
  const guided = { committed: git('show', 'HEAD:note.md'), files, changed, subject: git('log', '-1', '--format=%s') };
  const backupCreated = baseline.committed === 'Original' && baseline.untracked
    && guided.committed === 'Revised' && guided.changed;
  return { baseline, guided, backupCreated, passed: backupCreated && files.join(',') === 'note.md' };
}

const result = { isolation, runtime: process.version };
const selected = process.argv[2] === 'git' ? { backup } : { summary: summarize, complexity };
for (const [id, run] of Object.entries(selected)) {
  try {
    result[id] = run();
  } catch (error) {
    result[id] = { passed: false, error: error.message };
  }
}
console.log(JSON.stringify(result));
if (!Object.keys(selected).every(id => result[id].passed)) process.exitCode = 1;

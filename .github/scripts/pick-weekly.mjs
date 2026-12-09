#!/usr/bin/env node
/**
 * pick-weekly.mjs
 * Selects 3 weekly picks from categories/*.md using the Gemini API,
 * updates README.md "이 주의 스킬" section and data/weekly-picks-history.json.
 *
 * Requirements:
 *   - Node.js 20+ (native fetch, fs/path built-ins only — no npm deps)
 *   - GEMINI_API_KEY env var
 */

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

// ── Gemini API with retry + model fallback ──────────────────────────────────

const MODELS = ['gemini-2.0-flash', 'gemini-2.0-flash-lite', 'gemini-2.5-flash-lite'];
const MAX_RETRIES = 3;

async function callGeminiWithRetry(apiKey, prompt) {
  for (const model of MODELS) {
    for (let attempt = 1; attempt <= MAX_RETRIES; attempt++) {
      try {
        console.log(`  Gemini API: model=${model}, attempt=${attempt}/${MAX_RETRIES}`);
        const response = await fetch(
          `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${apiKey}`,
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              contents: [{ parts: [{ text: prompt }] }],
              generationConfig: { temperature: 0.2, maxOutputTokens: 2048 },
            }),
          }
        );

        if (response.status === 429) {
          // Rate limited — parse retryDelay if available, otherwise exponential backoff
          const body = await response.text();
          const delayMatch = body.match(/"retryDelay":\s*"(\d+)s"/);
          const waitSec = delayMatch ? parseInt(delayMatch[1]) + 10 : Math.min(60 * attempt, 120);
          console.log(`  ⏳ Rate limited. Waiting ${waitSec}s before retry...`);
          await new Promise(r => setTimeout(r, waitSec * 1000));
          continue;
        }

        if (!response.ok) {
          const errText = await response.text();
          console.log(`  ⚠️ API error ${response.status}: ${errText.substring(0, 200)}`);
          if (attempt === MAX_RETRIES) break; // try next model
          await new Promise(r => setTimeout(r, 5000));
          continue;
        }

        const data = await response.json();
        if (!data.candidates?.[0]?.content?.parts?.[0]?.text) {
          console.log(`  ⚠️ Empty response from ${model}`);
          continue;
        }
        return data.candidates[0].content.parts[0].text;
      } catch (err) {
        console.log(`  ⚠️ ${model} attempt ${attempt} failed: ${err.message}`);
        if (attempt === MAX_RETRIES) break;
        await new Promise(r => setTimeout(r, 5000));
      }
    }
    console.log(`  ❌ ${model} exhausted retries, trying next model...`);
  }
  throw new Error('All Gemini models exhausted after retries');
}

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '../..');

// ── helpers ──────────────────────────────────────────────────────────────────

function readFile(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

function writeFile(rel, content) {
  fs.writeFileSync(path.join(ROOT, rel), content, 'utf8');
}

function today() {
  return new Date().toISOString().slice(0, 10); // YYYY-MM-DD
}

// ── 1. Extract all skills from categories/*.md ───────────────────────────────

/**
 * Parses a pipe-delimited markdown table row into an array of trimmed cells.
 * Returns null if the row is a separator (---|---).
 */
function parseTableRow(line) {
  if (!/^\|/.test(line)) return null;
  const cells = line.split('|').slice(1, -1).map(c => c.trim());
  if (cells.every(c => /^[-: ]+$/.test(c))) return null; // separator row
  return cells;
}

/**
 * Extract a repo shortname and full URL from a markdown link cell like:
 *   [repo-name](https://github.com/org/repo/blob/main/...)
 * Returns { repoName, repoUrl, repoId } where repoId is "org/repo".
 */
function parseRepoCell(cell) {
  const m = cell.match(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/);
  if (!m) return { repoName: cell, repoUrl: '', repoId: '' };
  const repoName = m[1];
  const repoUrl = m[2];
  // Normalise to org/repo
  const ghMatch = repoUrl.match(/github\.com\/([^/]+\/[^/?#\s]+)/);
  const repoId = ghMatch ? ghMatch[1] : repoUrl;
  return { repoName, repoUrl, repoId };
}

function extractSkillsFromFile(filePath) {
  const category = path.basename(filePath, '.md');
  const content = readFile(path.relative(ROOT, filePath));
  const lines = content.split('\n');

  const skills = [];
  let currentType = '';
  let header = [];

  for (const line of lines) {
    const sectionMatch = line.match(/^## (\S+)\s/);
    if (sectionMatch) {
      currentType = sectionMatch[1];
      header = [];
      continue;
    }

    const cells = parseTableRow(line);
    if (!cells) continue;
    if (cells[0] === '이름' || cells[0] === '레포') {
      header = cells;
      continue;
    }
    if (!header.length || cells.length !== header.length) continue;

    const value = column => cells[header.indexOf(column)] || '';
    const { repoName, repoUrl, repoId } = parseRepoCell(value('레포'));
    if (!repoUrl) continue;

    skills.push({
      name: value('이름') || repoName,
      tools: value('도구'),
      description: value('설명') || value('규모'),
      language: value('언어'),
      repoName,
      repoUrl,
      repoId,
      type: value('이름') ? currentType || '🔧' : '📦',
      category,
    });
  }

  return skills;
}

function extractAllSkills() {
  const catDir = path.join(ROOT, 'categories');
  const files = fs.readdirSync(catDir)
    .filter(f => f.endsWith('.md'))
    .map(f => path.join(catDir, f));

  const all = [];
  for (const f of files) {
    try {
      all.push(...extractSkillsFromFile(f));
    } catch (err) {
      console.warn(`[warn] Failed to parse ${f}: ${err.message}`);
    }
  }
  return all;
}

// ── 2. Filter out previously picked repos ────────────────────────────────────

function loadHistory() {
  try {
    return JSON.parse(readFile('data/weekly-picks-history.json'));
  } catch {
    return { picks: [] };
  }
}

function saveHistory(history) {
  writeFile('data/weekly-picks-history.json', JSON.stringify(history, null, 2) + '\n');
}

function getPreviousRepos(history) {
  const repos = new Set();
  for (const entry of history.picks) {
    for (const item of entry.items) {
      if (item.repo) repos.add(item.repo);
    }
  }
  return repos;
}

function evaluatedCandidates(skills) {
  const key = (category, name, url) => JSON.stringify([category, name, url]);
  const { rows } = JSON.parse(readFile('docs/audit/inventory.json'));
  const { records } = JSON.parse(readFile('docs/audit/results.json'));
  const outcomes = new Map(records.map(record => [record.case, record]));
  const passed = new Map();
  for (const row of rows) {
    const observation = outcomes.get(row.evidence);
    if (row.status !== 'useful' || observation?.status !== 'useful') continue;
    for (const url of row.registeredUrls) {
      passed.set(key(row.category, row.name, url), observation);
    }
  }
  return skills.flatMap(skill => {
    const observation = passed.get(key(skill.category, skill.name, skill.repoUrl));
    return observation ? [{ ...skill, finding: observation.finding, koreanSource: observation.koreanSource }] : [];
  });
}

// ── 3. Call Gemini API ─────────────────────────────────────────────────────

async function callAnthropic(candidates) {
  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey) throw new Error('GEMINI_API_KEY 환경변수 필요');

  const candidateList = candidates
    .map((s, i) => JSON.stringify({
      index: i, name: s.name, category: s.category, type: s.type, tools: s.tools,
      repo: s.repoId, declaredLanguage: s.language, koreanInstructionsObserved: s.koreanSource, observed: s.finding,
    }))
    .join('\n');

  const prompt = `당신은 한국어 AI 에이전트 스킬 큐레이터입니다.
아래 후보 스킬 목록에서 이번 주 추천 스킬 3개를 선정해 주세요.

선정 기준:
1. 다양한 카테고리에서 고르게 선택 (같은 category 중복 최소화)
2. 한국어 지원이 좋은 것 우선
3. 추천 이유는 observed에 기록한 실습에서 확인한 기능으로 한정
4. 다양한 type (🤖 Agent, 🔧 Skill, 📦 Framework 등) 혼합 권장

후보 목록:
${candidateList}

응답 형식: JSON 배열만 반환하세요. 다른 텍스트 없이 JSON만.
[
  {"index": <숫자>, "reason_ko": "<한국어 추천 이유 1~2문장>", "reason_en": "<English reason 1-2 sentences>"},
  {"index": <숫자>, "reason_ko": "...", "reason_en": "..."},
  {"index": <숫자>, "reason_ko": "...", "reason_en": "..."}
]`;

  const text = await callGeminiWithRetry(apiKey, prompt);

  // Strip markdown code fences if present
  const jsonText = text.replace(/^```(?:json)?\n?/, '').replace(/\n?```$/, '').trim();

  return JSON.parse(jsonText);
}

// ── 4. Update README.md ───────────────────────────────────────────────────────

/**
 * Replaces the 3 data rows in the "이 주의 스킬" table and updates the date.
 * Table structure in README.md:
 *   ## 이 주의 스킬
 *   > ... 최근 업데이트: YYYY-MM-DD
 *   | 스킬 | 도구 | 왜 추천? | 링크 |
 *   |------|:---:|---------|------|
 *   | row1 |
 *   | row2 |
 *   | row3 |
 *   (blank line or ---)
 */
function updateReadme(picks, dateStr) {
  let readme = readFile('README.md');

  // Update date in the blockquote
  readme = readme.replace(
    /(최근 (?:자동 )?업데이트:\s*)\d{4}-\d{2}-\d{2}/,
    `$1${dateStr}`
  );

  // Build new table rows
  const rows = picks.map(({ skill, reason }) => {
    const { type, name, tools, repoName, repoUrl } = skill;
    return `| ${type} ${name} | ${tools || '—'} | ${reason} | [${repoName}](${repoUrl}) |`;
  });

  // Replace data rows: find the table header + separator, then replace the next 3 lines
  // Pattern: header row then separator row then N data rows until blank line or ---
  const tablePattern = /(^\| 스킬 \| 도구 \| 왜 추천\? \| 링크 \|.*\n\|[-:| ]+\|[ ]*\n)([\s\S]*?)(\n---|\n\n)/m;
  readme = readme.replace(tablePattern, (_, headerPart, _dataPart, ending) => {
    return `${headerPart}${rows.join('\n')}${ending}`;
  });

  writeFile('README.md', readme);
}

/**
 * Replaces the 3 data rows in the "Skill of the Week" table in README.en.md and updates the date.
 * Table structure in README.en.md:
 *   ## Skill of the Week
 *   > ... Last updated: YYYY-MM-DD
 *   | Skill | Tools | Why Recommended? | Link |
 *   |------|:---:|---------|------|
 *   | row1 |
 *   | row2 |
 *   | row3 |
 *   (blank line or ---)
 */
function updateReadmeEn(picks, dateStr) {
  let readme = readFile('README.en.md');

  // Update date in the blockquote
  readme = readme.replace(
    /(Last (?:automated )?update(?:d)?:\s*)\d{4}-\d{2}-\d{2}/,
    `$1${dateStr}`
  );

  // Build new table rows with English reasons
  const rows = picks.map(({ skill, reasonEn }) => {
    const { type, name, tools, repoName, repoUrl } = skill;
    return `| ${type} ${name} | ${tools || '—'} | ${reasonEn} | [${repoName}](${repoUrl}) |`;
  });

  // Replace data rows
  const tablePattern = /(^\| Skill \| Tools \| Why Recommended\? \| Link \|.*\n\|[-:| ]+\|[ ]*\n)([\s\S]*?)(\n---|\n\n)/m;
  readme = readme.replace(tablePattern, (_, headerPart, _dataPart, ending) => {
    return `${headerPart}${rows.join('\n')}${ending}`;
  });

  writeFile('README.en.md', readme);
}

// ── 5. Update history ─────────────────────────────────────────────────────────

function appendHistory(history, dateStr, picks) {
  const items = picks.map(({ skill }) => ({
    name: skill.name,
    repo: skill.repoId,
    category: skill.category,
    type: skill.type,
    tools: skill.tools,
  }));

  history.picks.push({ date: dateStr, items });
  saveHistory(history);
}

// ── main ──────────────────────────────────────────────────────────────────────

async function main() {
  const eligible = evaluatedCandidates(extractAllSkills());
  if (process.argv.includes('--preview-eligible')) {
    console.log(JSON.stringify(eligible));
    return;
  }
  const dateStr = today();
  console.log(`[pick-weekly] Running for ${dateStr}`);
  console.log(`[pick-weekly] ${eligible.length} current rows passed a practice case`);

  // 2. Load history and filter
  const history = loadHistory();
  const previousRepos = getPreviousRepos(history);
  let candidates = eligible.filter(s => !previousRepos.has(s.repoId));
  console.log(`[pick-weekly] Candidates after filtering previous picks: ${candidates.length}`);

  if (candidates.length < 3) {
    console.warn('[pick-weekly] Candidate pool < 3. Allowing previously picked eligible rows.');
    candidates = eligible;
  }

  if (candidates.length < 3) {
    throw new Error('Fewer than three current rows passed a practice case.');
  }

  // 3. Call Gemini API
  console.log('[pick-weekly] Calling Gemini API...');
  const selections = await callAnthropic(candidates);

  if (!Array.isArray(selections) || selections.length < 3) {
    throw new Error(`Unexpected API response: ${JSON.stringify(selections)}`);
  }

  // Map selections back to skill objects
  const picks = selections.slice(0, 3).map(sel => {
    const skill = candidates[sel.index];
    if (!skill) throw new Error(`Invalid index ${sel.index} from API response`);
    return { skill, reason: sel.reason_ko, reasonEn: sel.reason_en };
  });

  console.log('[pick-weekly] Selected picks:');
  for (const { skill, reason } of picks) {
    console.log(`  - ${skill.type} ${skill.name} (${skill.category}) — ${skill.repoId}`);
    console.log(`    ${reason}`);
  }

  // 4. Update README.md
  updateReadme(picks, dateStr);
  console.log('[pick-weekly] README.md updated.');

  // 4b. Update README.en.md
  updateReadmeEn(picks, dateStr);
  console.log('[pick-weekly] README.en.md updated.');

  // 5. Update history
  appendHistory(history, dateStr, picks);
  console.log('[pick-weekly] data/weekly-picks-history.json updated.');

  console.log('[pick-weekly] Done.');
}

main().catch(err => {
  console.error('[pick-weekly] Fatal error:', err);
  process.exit(1);
});

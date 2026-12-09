const form = document.querySelector("#practice-form");
const output = document.querySelector("#practice-output");
const message = document.querySelector("#practice-status");
const coverage = document.querySelector("#practice-coverage");
const goalControl = form.elements.goal;
const toolControl = form.elements.agent;
const koreanControl = form.elements.korean;
const tools = {
  CC: "Claude Code", CX: "Codex", GC: "Gemini CLI", CR: "Cursor",
  OC: "OpenCode", CP: "GitHub Copilot", WS: "Windsurf",
};
const levels = ["영향 적음", "전달과 편의", "재작업 방지", "큰 오류 방지"];
const statuses = {
  useful: "텍스트 실습 기준 충족",
  failed: "실습 기준 미충족",
  limited: "일부 기준 충족",
};
const needs = {
  baseline: "이 과제는 기본 모델도 충족",
  repeat: "같은 업무를 반복할 때 검토",
  uncertain: "추가 실습 필요",
};

function append(parent, tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return parent.appendChild(element);
}

function link(parent, label, target) {
  append(parent, "a", label).href = target;
}

function detail(parent, label, value) {
  const list = parent.querySelector("dl") || append(parent, "dl");
  append(list, "dt", label);
  append(list, "dd", value);
}

function showResult(parent, label, result) {
  const details = append(parent, "details");
  append(details, "summary", label);
  append(details, "pre", result);
}

function copyButton(parent, label, field) {
  const button = append(parent, "button", label);
  button.type = "button";
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(field.value);
      message.textContent = "프롬프트를 복사했습니다.";
    } catch {
      field.focus();
      field.select();
      message.textContent = "프롬프트를 선택했습니다. 복사 단축키를 누르세요.";
    }
  });
}

function setUp([goals, cases, results, inventory]) {
  const records = new Map(results.records.map(record => [record.case, record]));
  const rows = new Map();
  for (const row of inventory.rows.filter(row => row.evidence)) {
    const existing = rows.get(row.evidence);
    rows.set(row.evidence, existing
      ? {...existing, claimedTools: [...new Set([...existing.claimedTools, ...row.claimedTools])]}
      : row);
  }

  const testedGoals = goals.filter(goal => records.has(goal.firstCase));
  testedGoals.forEach(goal => { append(goalControl, "option", goal.title).value = goal.id; });
  const initialGoal = new URLSearchParams(location.search).get("goal");
  if (testedGoals.some(goal => goal.id === initialGoal)) goalControl.value = initialGoal;
  const counts = inventory.counts;
  const native = inventory.rows.filter(row => row.executionKind?.startsWith("native_")).length;
  const textOnly = inventory.rows.filter(row => row.executionKind === "text_agent").length;
  coverage.textContent = `등록 ${inventory.rows.length}개 · 기준 충족 ${counts.useful || 0}개 · 일부 기준 충족 ${counts.limited || 0}개 · 기준 미충족 ${counts.failed || 0}개 · 실행 보류 ${counts.blocked || 0}개 · 대기 ${counts.queued || 0}개. 이 중 실제 도구로 재현 ${native}개, 텍스트로만 실습 ${textOnly}개.`;
  coverage.hidden = false;
  Object.entries(tools).forEach(([code, name]) => { append(toolControl, "option", name).value = code; });
  form.hidden = false;
  const render = () => {
    const goal = testedGoals.find(candidate => candidate.id === goalControl.value);
    const related = cases.filter(example => {
      const row = rows.get(example.case);
      const record = records.get(example.case);
      return example.goal === goal.id
        && (!toolControl.value || row.claimedTools.includes(toolControl.value))
        && (!koreanControl.checked || record.koreanSource);
    });
    output.replaceChildren();
    const baseline = append(output, "article", undefined, "practice-card");
    append(baseline, "h3", "먼저 기본 프롬프트로 해보기");
    append(baseline, "p", `${goal.useCase} · 중요도 ${goal.importance}/3 (${levels[goal.importance]})`);
    const label = append(baseline, "label", "복사해서 쓸 프롬프트");
    label.htmlFor = "start-prompt";
    const prompt = append(baseline, "textarea");
    prompt.id = "start-prompt";
    prompt.rows = 5;
    prompt.readOnly = true;
    prompt.value = goal.firstPrompt;
    copyButton(baseline, "프롬프트 복사", prompt);
    detail(baseline, "성공 기준", goal.success);
    detail(baseline, "건너뛸 때", goal.skip);
    const baselineRecord = records.get(goal.firstCase);
    const baselineCase = cases.find(example => example.case === goal.firstCase);
    const comparison = append(baseline, "details");
    append(comparison, "summary", "기본 모델로 비교한 입력과 답 보기");
    detail(comparison, "비교 입력", baselineCase.fixture);
    append(comparison, "pre", baselineRecord.baseline);

    const suitable = related.filter(example => records.get(example.case).status === "useful");
    const suitability = example => {
      const record = records.get(example.case);
      return Number(record.need === "repeat") * 2 + Number(record.executionKind?.startsWith("native_") || false);
    };
    suitable.sort((a, b) => suitability(b) - suitability(a));
    const top = suitable.slice(0, 3);
    const other = related.filter(example => !top.includes(example));
    const candidateGroup = top.length ? append(output, "section") : null;
    if (candidateGroup) append(candidateGroup, "h3", "기준을 충족한 선택지");
    const otherGroup = other.length ? append(output, "details", undefined, "other-practice") : null;
    if (otherGroup) append(otherGroup, "summary", `다른 실습 기록 ${other.length}개 보기`);
    for (const example of [...top, ...other]) {
      const row = rows.get(example.case);
      const record = records.get(example.case);
      const card = append(top.includes(example) ? candidateGroup : otherGroup, "article", undefined, "practice-card");
      append(card, "h4", row.name);
      card.id = `case-${example.case}`;
      const status = record.executionKind?.startsWith("native_") && record.status === "useful"
        ? "실제 도구로 재현" : statuses[record.status];
      append(card, "p", `${status} · ${needs[record.need]}`);
      detail(card, "관찰 결과", record.finding);
      detail(card, "근거 범위", record.executionKind === "native_artifact"
        ? "격리 환경에서 실제 도구 사용 결과를 대조"
        : record.executionKind === "native_workflow"
        ? "기본 모델과 공개 지침의 답을 비교하고, 격리 환경에서 절차를 재현"
        : "같은 과제를 기본 모델과 공개 지침으로 한 번씩 비교");
      detail(card, "사용 조건", record.limit);
      detail(card, "카탈로그에 적힌 도구", row.claimedTools.map(code => tools[code] || code).join(", ") || "미기재");
      detail(card, "한국어 지침", record.koreanSource ? "실습 원문에서 확인" : "실습에서 미확인");
      const batch = results.batches?.[record.batch];
      if (batch) {
        const trace = append(card, "details");
        append(trace, "summary", "실습 환경과 기록 번호");
        detail(trace, "모델", batch.model);
        detail(trace, "기록", `${record.batch} · ${batch.recordedAt.slice(0, 10)}`);
        detail(trace, "시간 기준", "실행 시간과 토큰 사용량은 같은 묶음의 합계입니다. 과제 하나의 시간이나 비용으로 환산할 수 없습니다.");
      }
      if (record.nativeEvidence?.modes?.guided?.output) {
        showResult(card, "격리 환경에서 실행한 결과 보기", record.nativeEvidence.modes.guided.output);
      }
      const references = append(card, "p", undefined, "practice-links");
      const source = example.sourceUrl || `https://github.com/${example.repo}/blob/${example.revision}/${example.path}#L${example.ranges[0][0]}`;
      if (new URL(source).protocol === "https:") link(references, "실습에 사용한 원문", source);
      const sample = append(card, "details");
      append(sample, "summary", "실습 예시와 성공 기준 보기");
      const fixture = append(sample, "textarea");
      fixture.rows = 5;
      fixture.readOnly = true;
      fixture.setAttribute("aria-label", `${row.name} 실습 입력`);
      fixture.value = example.fixture;
      copyButton(sample, "이 예시 복사", fixture);
      detail(sample, "성공 기준", example.criteria);
      showResult(card, "기본 모델의 답 보기", record.baseline);
      showResult(card, "스킬 지침을 적용한 답 보기", record.guided);
    }
    message.textContent = top.length
      ? `이 조건에서 기준을 충족한 선택지 ${top.length}개를 표시합니다. 도구 호환 정보는 카탈로그에서 가져왔습니다.`
      : other.length
        ? "이 조건에서 기준을 충족한 선택지는 아직 없습니다. 기본 프롬프트와 다른 실습 기록은 볼 수 있습니다."
        : "이 도구와 언어 조건에 맞는 실습 결과가 아직 없습니다. 위 기본 프롬프트는 사용할 수 있습니다.";
  };
  goalControl.addEventListener("change", () => {
    const url = new URL(location.href);
    url.searchParams.set("goal", goalControl.value);
    if (url.hash.startsWith("#case-")) url.hash = "practice";
    history.replaceState(null, "", url);
  });
  form.addEventListener("change", render);
  render();
  if (location.hash.startsWith("#case-")) {
    const card = document.getElementById(location.hash.slice(1));
    if (card) {
      const group = card.closest(".other-practice");
      if (group) group.open = true;
      card.tabIndex = -1;
      card.focus();
    }
  }
}

Promise.all(["goals", "cases", "results", "inventory"].map(async name => {
  const response = await fetch(`audit/${name}.json`);
  if (!response.ok) throw new Error(response.status);
  return response.json();
})).then(setUp).catch(() => {
  form.hidden = true;
  message.textContent = "실습 결과를 불러오지 못했습니다. 아래 카테고리 목록을 이용하세요.";
});

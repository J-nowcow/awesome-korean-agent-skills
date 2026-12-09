const form = document.querySelector("#practice-form");
const output = document.querySelector("#practice-output");
const message = document.querySelector("#practice-status");
const goalControl = form.elements.goal;
const toolControl = form.elements.agent;
const koreanControl = form.elements.korean;
const tools = { CC: "Claude Code", CX: "Codex", GC: "Gemini CLI", CR: "Cursor", OC: "OpenCode" };
const levels = ["낮음", "일상", "반복 업무", "중요 업무"];
const statuses = {
  useful: "텍스트 실습 기준 충족",
  failed: "실습 기준 미충족",
  limited: "일부 기능 실습",
};
const needs = {
  baseline: "첫 시도는 기본 프롬프트",
  repeat: "같은 형식이 반복될 때 검토",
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

function setUp([goals, cases, results, inventory]) {
  const records = new Map(results.records.map(record => [record.case, record]));
  const rows = new Map(inventory.rows.filter(row => row.evidence).map(row => [row.evidence, row]));

  goals.forEach(goal => { append(goalControl, "option", goal.title).value = goal.id; });
  Object.entries(tools).forEach(([code, name]) => { append(toolControl, "option", name).value = code; });
  form.hidden = false;
  const render = () => {
    const goal = goals.find(candidate => candidate.id === goalControl.value);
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
    const copy = append(baseline, "button", "프롬프트 복사");
    copy.type = "button";
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(prompt.value);
        message.textContent = "프롬프트를 복사했습니다.";
      } catch {
        prompt.focus();
        prompt.select();
        message.textContent = "프롬프트를 선택했습니다. 복사 단축키를 누르세요.";
      }
    });
    detail(baseline, "성공 기준", goal.success);
    detail(baseline, "건너뛸 때", goal.skip);
    const baselineRecord = records.get(goal.firstCase);
    showResult(baseline, "같은 과제의 기본 모델 출력 보기", baselineRecord.baseline);

    related.sort((a, b) => Number(records.get(a.case).status === "failed") - Number(records.get(b.case).status === "failed"));
    for (const example of related) {
      const row = rows.get(example.case);
      const record = records.get(example.case);
      const card = append(output, "article", undefined, "practice-card");
      append(card, "h3", row.name);
      card.id = `case-${example.case}`;
      append(card, "p", `${statuses[record.status]} · ${needs[record.need]}`);
      detail(card, "관찰 결과", record.finding);
      detail(card, "근거 범위", "같은 과제를 기본 모델과 공개 지침으로 한 번씩 비교");
      detail(card, "사용 조건", record.limit);
      detail(card, "카탈로그에 적힌 도구", row.claimedTools.map(code => tools[code] || code).join(", ") || "미기재");
      detail(card, "실습 한국어", record.koreanSource ? "원문에 한국어 지침 확인" : "한국어 지침은 확인하지 않음");
      const references = append(card, "p", undefined, "practice-links");
      link(references, "실습에 사용한 원문", `https://github.com/${example.repo}/blob/${example.revision}/${example.path}#L${example.ranges[0][0]}`);
      showResult(card, "실습 입력과 성공 기준 보기 (영어)", `${example.fixture}\n\n${example.criteria}`);
      showResult(card, "관찰한 결과 보기", record.guided);
    }
    message.textContent = related.length
      ? `실습 기록 ${related.length}개. 도구 호환 정보는 카탈로그에서 가져왔습니다.`
      : "이 도구와 언어 조건에 맞는 실습 결과가 아직 없습니다. 위 기본 프롬프트는 사용할 수 있습니다.";
  };
  form.addEventListener("change", render);
  render();
}

Promise.all(["goals", "cases", "results", "inventory"].map(async name => {
  const response = await fetch(`audit/${name}.json`);
  if (!response.ok) throw new Error(response.status);
  return response.json();
})).then(setUp).catch(() => {
  form.hidden = true;
  message.textContent = "실습 결과를 불러오지 못했습니다. 아래 카테고리 목록을 이용하세요.";
});

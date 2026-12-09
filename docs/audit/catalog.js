const form = document.querySelector("#catalog-form");
const count = document.querySelector("#catalog-count");
const list = document.querySelector("#catalog-rows");
const pages = document.querySelector(".pages");
const previous = document.querySelector("#catalog-prev");
const next = document.querySelector("#catalog-next");
const pageSize = 25;
const states = new Map(Array.from(form.elements.status.options, option => [option.value, option.textContent]));
const execution = {
  text_agent: "텍스트 실습",
  native_workflow: "텍스트 실습과 실제 도구 재현",
  native_artifact: "격리 환경에서 실제 도구 실행",
};

function append(parent, tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  return parent.appendChild(element);
}

function link(parent, text, url) {
  append(parent, "a", text).href = url;
}

async function load(name) {
  const response = await fetch(`${name}.json`);
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

Promise.all(["inventory", "sources", "cases", "results"].map(load)).then(([inventory, sources, cases, results]) => {
  const sourceById = new Map(sources.rows.map(source => [source.id, source]));
  const caseById = new Map(cases.map(example => [example.case, example]));
  const recordById = new Map(results.records.map(record => [record.case, record]));
  const params = new URLSearchParams(location.search);
  form.elements.search.value = params.get("q") || "";
  if (states.has(params.get("status"))) form.elements.status.value = params.get("status");
  let page = 0;

  function render() {
    const search = form.elements.search.value.trim().toLocaleLowerCase();
    const status = form.elements.status.value;
    const rows = inventory.rows.filter(row => (!status || status === row.status) &&
      [row.name, row.type, row.category, row.id].some(value => value.toLocaleLowerCase().includes(search)));
    const pageCount = Math.ceil(rows.length / pageSize);
    const start = page * pageSize;
    list.replaceChildren();
    list.start = start + 1;
    for (const row of rows.slice(start, start + pageSize)) {
      const source = sourceById.get(row.id);
      const example = caseById.get(row.evidence);
      const record = recordById.get(row.evidence);
      const entry = append(list, "li", "");
      append(entry, "strong", row.name);
      const evidence = execution[row.executionKind];
      append(entry, "p", [row.category, row.type, states.get(row.status), evidence].filter(Boolean).join(" · "));
      const finding = row.blocker || record?.finding;
      if (finding) append(entry, "p", finding);
      if (source?.revision) {
        const facts = [
          `고정 버전 ${source.revision.slice(0, 12)}`,
          source.commitDate && `저장소 커밋 ${source.commitDate.slice(0, 10)}`,
          source.license || "라이선스 미확인",
          source.archived && "보관된 저장소",
        ];
        append(entry, "p", facts.filter(Boolean).join(" · "));
      }
      const references = append(entry, "p", "");
      link(references, "카탈로그에 실린 위치", `https://github.com/J-nowcow/awesome-korean-agent-skills/blob/main/${row.row}`);
      if (example) {
        references.append(" · ");
        link(references, "과제와 실습 답변", `../?goal=${encodeURIComponent(example.goal)}#case-${encodeURIComponent(example.case)}`);
      } else if (source?.repo && source.revision) {
        references.append(" · ");
        const root = `https://github.com/${source.repo}`;
        link(references, "확인한 버전", `${root}/tree/${source.revision}`);
      }
    }
    count.textContent = rows.length
      ? `${inventory.rows.length}개 중 ${rows.length}개 · ${start + 1}–${Math.min(start + pageSize, rows.length)}번째`
      : "조건에 맞는 항목이 없습니다. 검색어를 줄이거나 평가 결과를 전체로 바꿔 보세요.";
    pages.hidden = pageCount <= 1;
    previous.disabled = page === 0;
    next.disabled = page + 1 >= pageCount;
  }

  function move(offset) {
    page += offset;
    render();
    count.tabIndex = -1;
    count.focus();
  }

  form.hidden = false;
  form.addEventListener("submit", event => {
    event.preventDefault();
    page = 0;
    render();
    const url = new URL(location.href);
    for (const [key, value] of [["q", form.elements.search.value.trim()], ["status", form.elements.status.value]]) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    history.replaceState(null, "", url);
  });
  previous.addEventListener("click", () => move(-1));
  next.addEventListener("click", () => move(1));
  render();
}).catch(() => {
  form.hidden = true;
  count.textContent = "평가 기록을 불러오지 못했습니다. 아래 링크에서 데이터를 열 수 있습니다.";
});

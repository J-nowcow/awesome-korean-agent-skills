# 작업별 정적 안내와 검색 검증

PR 검토, 경계값 테스트, 한국어 품의서 작성 안내를 HTML로 열 수 있습니다. 각 페이지에서 바로 쓸 프롬프트와 예상 결과를 확인하세요. 같은 가상 과제를 기본 모델과 공개 지침으로 어떻게 풀었는지도 볼 수 있습니다.

## 공개 사이트와 초안 비교

2026-12-10 KST에 공개 사이트를 HTTP로 확인했습니다. GitHub Pages 설정은 `main`의 `/docs`를 배포합니다.

| 확인 항목 | 공개 사이트 | 초안에 적용한 변경 |
| --- | --- | --- |
| 작업별 안내 | 홈에 카테고리 링크가 있습니다. `tasks/`와 `audit/method.html`은 404입니다. | 홈에서 작업별 HTML 3개를 바로 열 수 있습니다. |
| 주소와 메타데이터 | 프로젝트 루트와 `index.html`이 모두 200입니다. 두 주소의 대표 URL은 프로젝트 루트입니다. | 각 안내의 대표 URL, 한국어 제목, 설명, 공유 메타데이터를 첫 HTML 응답에 넣었습니다. |
| 사이트맵 | 프로젝트 사이트맵은 홈 1개와 `lastmod`, `changefreq`, `priority`를 제공합니다. | 홈과 안내 3개의 대표 URL을 나열합니다. 갱신일은 생성하지 않습니다. |
| 공유 이미지 | 공개 홈은 200인 `og-image.svg`를 참조합니다. 공개 `og-image.png`는 404입니다. | 기반 커밋에서 제공하는 1200×630 PNG를 안내에도 연결했습니다. 로컬 HTTP에서 200을 확인했습니다. |

호스트의 `/robots.txt`는 `/norobots/`를 차단하고 호스트의 `/sitemap.xml`을 가리킵니다. 그 사이트맵에는 이 프로젝트가 없습니다. 프로젝트의 `robots.txt`는 200으로 열리지만 호스트 크롤러 정책은 호스트 루트 파일이 정합니다. 기존 프로젝트 파일과 검증 파일 `google169180d0cc9f9d04.html`을 보존했습니다. 호스트 저장소와 Search Console은 편집 범위 밖입니다. [Google robots.txt 규격](https://developers.google.com/crawling/docs/robots-txt/robots-txt-spec)

공개 `how-it-works.html`, `how-it-works.en.html`, `architecture.html`, `trends.html`은 각자의 대표 URL에서 200을 반환했습니다. 기존 URL에 손대지 않았습니다. 사이트맵은 스킬 탐색의 시작점인 홈과 작업 안내를 담습니다. `#practice` 같은 홈 내부 이동 주소와 원본 JSON은 페이지 목록에 넣지 않았습니다. [Google 사이트맵 안내](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)

초기 응답에 본문과 일반 HTML 링크를 배치했습니다. Google 검색의 생성형 AI 기능은 검색 색인을 사용합니다. 이 안내에는 추가 구조화 데이터, 별점, AI 전용 파일이 필요하지 않습니다. [Google 생성형 AI 검색 가이드](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide) · [Google JavaScript 검색 안내](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)

## 작업 안내 갱신

홈의 작업 선택 영역에는 세 안내로 가는 HTML 링크가 있습니다. 실습 내용이 바뀌면 `docs/audit/cases.json`과 `docs/audit/results.json`을 수정한 뒤 `python3 seo/generate.py`를 실행합니다. 안내 문구는 `seo/generate.py`에서 고칩니다.

안내 하나가 과제 ID 하나를 읽습니다. ID를 바꾸면 새 과제가 같은 요청을 다루는지 확인하고 생성기의 연결을 갱신합니다. 한국어 문구를 바꿨다면 푸시 전에 공통 사전 검토 게이트를 마칩니다.

## 로컬 검증

저장소 루트에서 실행합니다.

```sh
python3 seo/generate.py
python3 seo/generate.py --check
xmllint --noout docs/sitemap.xml
preview_dir="$(mktemp -d)"
ln -s "$PWD/docs" "$preview_dir/awesome-korean-agent-skills"
python3 -m http.server 8877 --bind 127.0.0.1 --directory "$preview_dir"
```

다른 셸에서 홈 링크를 포함한 HTTP 검사를 실행합니다.

```sh
python3 -B seo/check.py http://127.0.0.1:8877/awesome-korean-agent-skills/ --home-links
```

이 검사는 JavaScript를 실행하지 않고 HTML에서 제목, 설명, 대표 URL, 답변과 예시를 읽습니다. 안내의 내부 링크와 사이트맵 URL, 공유 PNG도 검사합니다. 공개 지침 원문 링크 3개는 각각 HTTP 200을 확인했습니다. PR 검토의 원문 링크는 저장소 이름이 변경돼 GitHub가 같은 파일과 커밋의 새 주소로 연결합니다.

기반 커밋 `22f4dff`의 평가 기록으로 두 번 생성해 파일 해시가 일치했습니다. 임시 평가에서 날짜와 관찰을 바꾸면 안내에 반영됐고, 같은 과제 ID가 두 개면 파일을 쓰기 전에 생성이 중단됐습니다. 통합한 홈에서 세 작업별 링크를 열어 `--home-links`를 통과했습니다. Orca의 320 × 760px 화면에서 경계값 답변과 예시를 가로 스크롤 없이 확인했습니다.

## 배포 후 확인

공개 주소에서 같은 HTTP 검사를 실행해 GitHub Pages가 4개 대표 URL, 공유 이미지와 실습 근거를 실제로 제공하는지 확인합니다.

```sh
python3 -B seo/check.py https://j-nowcow.github.io/awesome-korean-agent-skills/ --home-links
```

Pages 배포 이력과 확인 대상 커밋을 대조합니다. 공유 서비스가 읽은 제목·설명·이미지는 공개 응답을 받은 뒤 확인할 수 있습니다. 소유자가 기존 Search Console 속성에서 프로젝트 사이트맵 처리 및 URL 검사를 할 수 있습니다. 검색엔진의 대표 URL 선택, 색인, 검색 노출과 AI 답변 인용 여부는 로컬 검증에서 확인할 수 없습니다.

[← 목록으로](../README.md)

# Git & 워크플로우


<!-- CAT_STATS:START -->
> 📦 **31개 항목** · 자동 갱신: 2026-12-29
<!-- CAT_STATS:END -->
> 커밋, PR, 워크트리, 브랜칭 전략

## 🤖 Agents

| 이름 | 도구 | 설명 | 언어 | 레포 |
|------|------|------|------|------|
| git-master | CC | 원자적 커밋, 스타일 감지, 리베이스·히스토리 | 영+한 | [oh-my-claudecode](https://github.com/Yeachan-Heo/oh-my-claudecode/blob/main/agents/git-master.md) |

| run-gemini-cli | GC | Gemini CLI를 GitHub 액션으로 실행 | 영+한 | [run-gemini-cli](https://github.com/google-github-actions/run-gemini-cli) |
| spec-kitty | CC/GC/CX/CP/OC/WS | AI 코딩 에이전트 워크플로우 관리 | 영+한 | [spec-kitty](https://github.com/spec-kitty/spec-kitty) |
| thinkrail |  | AI 코딩 에이전트 IDE | 영+한 | [thinkrail](https://github.com/JetBrains/thinkrail) |
| LoopForge | CC | 코딩 에이전트 워크플로우 자동화 | 영+한 | [LoopForge](https://github.com/Tencent/LoopForge) |
| jevmem | CC/CX/OC | AI 코드 에이전트의 규칙 및 메모 관리 | 영+한 | [jevmem](https://github.com/Avinash-jetwani/jevmem) |
| spec-kitty | CC/GC | AI 코딩 에이전트 워크플로우 관리 CLI | 영+한 | [spec-kitty](https://github.com/open-kitty/spec-kitty) |
| docs-ai | CC/GC | AI 코딩 에이전트 규칙집 | 영+한 | [docs-ai](https://github.com/frandika06/docs-ai) |
## 🔧 Skills

| 이름 | 도구 | 설명 | 언어 | 레포 |
|------|------|------|------|------|
| commit-push-pr | CC | 커밋→푸시→PR 한 번에 | 한국어 | [my-claude-code-asset](https://github.com/jh941213/my-claude-code-asset/tree/main/skills/commit-push-pr) |
| project-session-manager | CC | 워크트리 기반 이슈·PR 개발 환경 관리 | 영+한 | [oh-my-claudecode](https://github.com/Yeachan-Heo/oh-my-claudecode/tree/main/skills/project-session-manager) |

| cherry-studio |  | AI 생산성 스튜디오 및 300+ 어시스턴트 | 다국어(KO) | [cherry-studio](https://github.com/CherryHQ/cherry-studio) |
| ChernyCode | CC/CX | AI 코딩 생산성 팁 모음 | 영+한 | [ChernyCode](https://github.com/meleantonio/ChernyCode) |
| dont-git-afraid | CC | Git 사용법을 쉽게 알려주는 AI 에이전트 스킬 | 한국어 | [dont-git-afraid](https://github.com/rubric-dev/dont-git-afraid) |
| cognee |  | AI 에이전트용 오픈소스 AI 메모리 플랫폼 | 다국어(KO) | [cognee](https://github.com/topoteretes/cognee) |
| agent-resources | CC/CX | 다양한 AI 에이전트용 재사용 가능한 워크플로우 모음 | 영+한 | [agent-resources](https://github.com/jcottam/agent-resources) |
| delegate-skills | CC | 코딩 작업을 AI 에이전트에게 위임 | 영+한 | [delegate-skills](https://github.com/amElnagdy/delegate-skills) |
| gentle-ai | CC | AI 코딩 에이전트 환경 설정 및 스킬 관리 | 영+한 | [gentle-ai](https://github.com/Gentleman-Programming/gentle-ai) |
| yozm-vibe | GC | Git 커밋 및 PR 리뷰 자동화 | 영+한 | [yozm-vibe](https://github.com/wapj/yozm-vibe) |
| status-panel | CC | Claude Code 세션 옆 상태 패널 | 영+한 | [status-panel](https://github.com/LizeLing/status-panel) |
| spec-superflow |  | AI 기반 프로그래밍 워크플로우 플러그인 | 영+한 | [spec-superflow](https://github.com/MageByte-Zero/spec-superflow) |
| cursor-project-rules | CX | Cursor AI 코딩 규칙 세트 관리 | 영+한 | [cursor-project-rules](https://github.com/Chauhanfatih/cursor-project-rules) |
| commit-lite | CC | 직접 호출(/commit-lite)하면 스테이징한 변경으로 Conventional Commits 형식 한국어 커밋 메시지를 작성하고 로컬에 커밋(푸시 안 함) | 한국어 | [claude-code-korean-starter-free](https://github.com/myangbodanny/claude-code-korean-starter-free/tree/main/skills/commit-lite) |
## ⚡ Commands

| 이름 | 도구 | 설명 | 언어 | 레포 |
|------|------|------|------|------|
| git-commit | CC | Conventional Commits 1.0.0 스마트 커밋 | 한국어 | [claude-integration](https://github.com/m16khb/claude-integration/blob/main/plugins/git-workflows/commands/git-commit.md) |
| git-worktree | CC | worktree 안전 관리 (add/remove/list/sync) | 한국어 | [claude-integration](https://github.com/m16khb/claude-integration/blob/main/plugins/git-workflows/commands/git-worktree.md) |
| worktree-start / worktree-cleanup | CC | 병렬 개발용 Worktree 생성 + PR 후 정리 | 영+한 | [claude-forge](https://github.com/sangrokjung/claude-forge/tree/main/commands) — worktree-start.md, worktree-cleanup.md |

| spec-kitty | CC/GC | AI 코딩 에이전트 워크플로우 CLI | 영+한 | [spec-kitty](https://github.com/Priivacy-ai/spec-kitty) |
| cursor-rules | CX/CP | Cursor AI 코딩 어시스턴트 규칙 모음 | 영+한 | [cursor-rules](https://github.com/AndreRatzenberger/cursor-rules) |
| rosetta | CC/GC | AI 코딩 에이전트용 엔지니어링 거버넌스 프레임워크 | 영+한 | [rosetta](https://github.com/griddynamics/rosetta) |
## 🪝 Hooks

| 이름 | 도구 | 설명 | 언어 | 레포 |
|------|------|------|------|------|
| hook-git-auto-backup | CC | 세션 종료 시 자동 git 커밋 백업 | 영+한 | [claude-code-marketplace](https://github.com/Dev-GOM/claude-code-marketplace/tree/main/plugins/hook-git-auto-backup) |

| claude-reflect | CC | Claude Code의 학습 및 스킬 관리를 위한 시스템 | 영+한 | [claude-reflect](https://github.com/BayramAnnakov/claude-reflect) |

| agentic-os | CC | AI 코딩 에이전트 거버넌스 프레임워크 | 영+한 | [agentic-os](https://github.com/KbWen/agentic-os) |

| obsidian-mind | CC/GC/OC | AI 코딩 에이전트의 지속적인 기억을 위한 Obsidian 볼트 | 영+한 | [obsidian-mind](https://github.com/breferrari/obsidian-mind) |

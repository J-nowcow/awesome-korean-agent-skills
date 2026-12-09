# Awesome Korean Agent Skills

<img align="right" src="docs/mascot.webp" width="168" height="168" alt="Robot holding index cards"/>

Browse AI coding agent skills, agents, rules, and hooks with Korean support, organized by function.

[Development](#development-skills) · [Daily & Productivity](#daily--productivity-skills) · [Comprehensive Repos](#comprehensive-repos)

[한국어](README.md) · [Browse the website](https://j-nowcow.github.io/awesome-korean-agent-skills/) · [Contribute](contributing.md)

GitHub Actions automates skill discovery, link checks, and weekly picks. [How it works](docs/how-it-works.en.md) · [CC0 license](LICENSE) · [Awesome](https://awesome.re)

[Start with a task](https://j-nowcow.github.io/awesome-korean-agent-skills/#practice) to try a prompt for PR review, writing tests, or drafting an approval memo. [Practice audit and results](audit/README.md)

---

## Skill of the Week

> Updated weekly. Curated by AI agents based on Korean support, active maintenance, and practicality. Last updated: 2026-12-07

| Skill | Tools | Why Recommended? | Link |
|------|:---:|---------|------|
| 📦 Korea Agent Map | — | This is a useful guide for understanding the status of AI agent utilization by Korean services, offering high practicality with daily rankings of various agent skills. Good Korean support enhances accessibility. | [Korea Agent Map](https://koreaagentmap.com) |
| 🔧 reverse-engineer-anything | CX | This is a practical skill that helps analyze and infer application functionalities. With Korean guidance provided, it is useful for Korean users and enables in-depth analysis in the security domain. | [REA](https://github.com/morluto/rea/tree/main/.agents/skills/reverse-engineer-anything) |
| 🔧 Claude-BugHunter | CC | This is a Claude code skill bundle for bug hunting and red teaming, offering practical assistance to security professionals. It's a practical skill supporting various security-related tasks. | [Claude-BugHunter](https://github.com/elementalsouls/Claude-BugHunter) |

---

## Development Skills

| Category | Description | Items |
|----------|------|:-------:|
| [Code Review](categories/code-review.md) | Code quality, security, maintainability review | 22+ |
| [Testing & TDD](categories/testing.md) | Test-driven development, E2E, coverage | 11+ |
| [Security Audit](categories/security.md) | OWASP, AWS Well-Architected, secret detection | 10+ |
| [Project Initialization](categories/project-init.md) | Framework scaffolding, spec & plan setup | 24+ |
| [Debugging & Build Errors](categories/debugging.md) | Root cause analysis, language-specific build resolvers | 11+ |
| [Documentation](categories/documentation.md) | Technical doc generation, Korean docs, code maps | 22+ |
| [Git & Workflow](categories/git-workflow.md) | Commits, PRs, worktrees, branching strategies | 27+ |
| [Refactoring & Code Cleanup](categories/refactoring.md) | Dead code removal, tech debt, simplification | 5+ |
| [Multi-Agent Orchestration](categories/multi-agent.md) | Parallel & sequential agent coordination automation | 50+ |
| [AI & Prompt Engineering](categories/ai-prompt.md) | Prompt optimization, cross-model collaboration, self-learning | 9+ |
| [Web Frontend](categories/web-frontend.md) | React, Next.js, Tailwind, UI/UX | 21+ |
| [Backend](categories/backend.md) | NestJS, FastAPI, API design, DB | 8+ |
| [Performance Optimization](categories/performance.md) | Profiling, caching, bundle size | 5+ |
| [Game Development](categories/game-dev.md) | Unity, Blender, C# | 13+ |
| [DevOps & Deployment](categories/devops.md) | CI/CD, releases, monitoring, session management | 17+ |

## Daily & Productivity Skills

| Category | Description | Items |
|----------|------|:-------:|
| [Korean Life Services](categories/korean-services.md) | SRT/KTX, parcel tracking, lotto, KBO, KakaoTalk | 13+ |
| [Communication](categories/communication.md) | Email & Slack triage, notification settings | 3+ |
| [Content & Media](categories/content-media.md) | Card news, image generation, YouTube subtitles | 34+ |
| [Writing & Korean Language](categories/korean-writing.md) | AI style transfer, spell checking, technical docs | 12+ |
| [Office & Documents](categories/office-docs.md) | Word, Excel, PPT, PDF, HWP | 16+ |
| [Research & Web](categories/research-web.md) | Web search, scraping, Markdown conversion | 35+ |

## Comprehensive Repos

| Category | Description |
|----------|------|
| [Frameworks (All-in-One)](categories/frameworks.md) | Install once to set up agents, skills, and hooks all at once |
| [Comprehensive Skill Collections](categories/collections.md) | Skills from multiple domains gathered in a single repo |
| [Guides & Tutorials](categories/guides.md) | Skill usage guides, Claude Code guides, learning resources |
| [Utility Tools](categories/utilities.md) | Rule conversion & management tools, Korean language support tools |

---

## What Are AI Agent Skills?

AI agent skills are **instruction files that teach AI coding assistants new capabilities**. Written in Markdown (`SKILL.md`), they are automatically loaded and used by the AI when needed.

**How they work:**
1. **Discover** — The AI checks available skill names and descriptions from the skill list
2. **Load** — When a relevant task is detected, it reads the full instructions
3. **Execute** — Performs the task according to the instructions

Beyond skills, there are various other forms, and this list classifies all of them by function:

| Icon | Type | Description |
|:---:|------|------|
| 🔧 | **Skill** | Task-specific instructions. Auto-loaded when a relevant task is detected |
| 🤖 | **Agent** | Expert persona. Invoked explicitly by the user |
| ⚡ | **Command** | Slash command. Executed directly by the user |
| 🪝 | **Hook** | Event trigger. Runs automatically under specific conditions |

> Note: See the Korean guide at [heilcheng/awesome-agent-skills](https://github.com/heilcheng/awesome-agent-skills) for more details.

---

## Tool Compatibility

The `SKILL.md` format is converging as a de facto industry standard. The same skill file can be shared across multiple tools.

| Tool | Code | Config Location | SKILL.md Compatible |
|------|:---:|-----------|:---:|
| Claude Code | CC | `.claude/skills/` | O |
| Gemini CLI | GC | `.gemini/skills/` | O |
| OpenAI Codex CLI | CX | `~/.codex/skills/` | O |
| GitHub Copilot | CP | `.github/skills/` | O |
| OpenCode | OC | `.opencode/skills/` | O |
| Cursor | CR | `.cursor/rules/` | X (proprietary format) |
| Windsurf | WS | `.windsurf/rules/` | △ |

---

## Source Types

| Source | Meaning |
|------|------|
| `Official` | Provided directly by the tool maker |
| `Partner` | Authorized or collaborative with the tool maker |
| `Community` | Created by individuals or teams |

## Language Labels

| Label | Meaning |
|------|------|
| `Korean` | Skill content is in Korean |
| `EN+KO` | English-based, with Korean README provided |
| `Multi(KO)` | Multi-language auto-detection, includes Korean |

---

## 🤖 Automation

This repo is automatically maintained by GitHub Actions-based AI agents.

| Workflow | Schedule | Role |
|---|---|---|
| skill-scout | Daily and weekly | Discover · classify · add new skills |
| link-checker | Daily | Detect · remove dead links |
| weekly-picks | Weekly | Rotate "Skill of the Week" |
| sync-counts | Daily | Update item counts and statistics |

See [here](docs/how-it-works.en.md) for detailed operation principles.

---

## Contributing

Please read [contributing.md](contributing.md). Let's build the Korean AI coding skill ecosystem together!

If you discover a new skill, open a PR. For category suggestions, open an Issue.

# Awesome Korean Agent Skills

[한국어](README.md) · [Website](https://j-nowcow.github.io/awesome-korean-agent-skills/) · [Contribute](#contributing)

Find skills and configuration for working with AI agents in Korean. Browse by task, from reviewing code to proofreading Korean text or looking up local services. The catalog covers tools such as Claude Code, Codex, and Gemini CLI. Alongside skills, which give an agent instructions for a task, it lists agents, commands, rules, and hooks.

## Find a skill

- **Review a code change.** See [Code Review](categories/code-review.md) for `code-reviewer` in Claude Code.
- **Check Korean spelling.** See [Writing & Korean Language](categories/korean-writing.md) for `grammar-checker` in Claude Code, Cursor, or Windsurf.
- **Look up a KBO score.** See [Korean Life Services](categories/korean-services.md) for `KBO 경기` in Claude Code, Codex, or OpenCode.

Category pages use five columns: **이름** (name), **도구** (tools), **설명** (description), **언어** (language), and **레포** (repository). Check the tool and language columns, then follow the repository link to the source and installation instructions. `영+한` marks English skill content with a Korean README.

[Browse categories](#categories) · [Install a skill](#installation) · [Skill of the Week](#skill-of-the-week)

## Categories

### Development Skills

| Category | Entries |
|---|---:|
| [Code Review](categories/code-review.md) | 23+ |
| [Testing & TDD](categories/testing.md) | 12+ |
| [Security Audit](categories/security.md) | 10+ |
| [Debugging & Build Errors](categories/debugging.md) | 11+ |
| [Project Initialization](categories/project-init.md) | 26+ |
| [Git & Workflow](categories/git-workflow.md) | 30+ |
| [Refactoring & Code Cleanup](categories/refactoring.md) | 5+ |
| [Multi-Agent Orchestration](categories/multi-agent.md) | 51+ |
| [AI & Prompt Engineering](categories/ai-prompt.md) | 9+ |
| [Web Frontend](categories/web-frontend.md) | 22+ |
| [Backend](categories/backend.md) | 9+ |
| [Performance Optimization](categories/performance.md) | 6+ |
| [Game Development](categories/game-dev.md) | 13+ |
| [DevOps & Deployment](categories/devops.md) | 17+ |
| [Documentation](categories/documentation.md) | 23+ |

### Daily & Productivity Skills

| Category | Entries |
|---|---:|
| [Writing & Korean Language](categories/korean-writing.md) | 15+ |
| [Office & Documents](categories/office-docs.md) | 17+ |
| [Korean Life Services](categories/korean-services.md) | 17+ |
| [Communication](categories/communication.md) | 3+ |
| [Content & Media](categories/content-media.md) | 39+ |
| [Research & Web](categories/research-web.md) | 36+ |

### Collections and Guides

- [Frameworks](categories/frameworks.md) for setting up agents, skills, and hooks together
- [Skill Collections](categories/collections.md) for repositories covering several tasks
- [Guides & Tutorials](categories/guides.md) for tool setup and examples
- [Utilities](categories/utilities.md) for converting or managing rules

## Installation

1. Match the tool code to your setup. `CC` is Claude Code, `CX` is Codex, and `GC` is Gemini CLI. The other codes are `CP` (GitHub Copilot), `OC` (OpenCode), `CR` (Cursor), and `WS` (Windsurf).
2. Check the language label. `한국어` marks content written in Korean. `다국어(KO)` marks multilingual support that includes Korean. Check the source for English content or separate Korean documentation.
3. Open the repository link and follow the maintainer’s instructions for that entry and tool. Check the required versions, commands, and requested permissions before installing.

## Skill of the Week

> Weekly picks consider Korean support, maintenance activity, and practical use. Last updated: 2026-12-28

| Skill | Tools | Why Recommended? | Link |
|------|:---:|---------|------|
| 🤖 build-error-resolver | CC | A practical debugging skill that fixes build and TS errors in various languages with minimal changes. It has good Korean support, making it useful for domestic developers. | [everything-claude-code](https://github.com/affaan-m/everything-claude-code/blob/main/agents/build-error-resolver.md) |
| 🔧 draw-diagram | CC | A useful documentation skill that generates various diagrams like architecture, ERD, and AWS in Draw.io XML format. It is highly practical and has good Korean support. | [roboco-io/plugins](https://github.com/roboco-io/plugins/tree/main/plugins/development/skills/draw-diagram) |
| 🔧 team-orchestrator | CC | A multi-agent skill that automates team formation, task distribution, dependency management, and result aggregation, making it practical for complex project management. It has good Korean support. | [claude-forge](https://github.com/sangrokjung/claude-forge/tree/main/skills/team-orchestrator) |

[Past picks](data/weekly-picks-history.json)

## Contributing

Follow the [contribution guide](contributing.md) to submit a skill in a pull request. Use [Issues](https://github.com/J-nowcow/awesome-korean-agent-skills/issues) to suggest a category.

## Maintenance and history

[How the automation works](docs/how-it-works.en.md) · [Changelog](CHANGELOG.md) · [Catalog statistics](README.md#-통계-한눈에) · [Trends](docs/trends.md) · [CC0 license](LICENSE)

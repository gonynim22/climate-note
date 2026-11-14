# CLAUDE.md

## 답변 언어

- **모든 답변은 반드시 한국어로 작성할 것(영어가 꼭 필요한 경우는 제외).**

Project instructions live in [`AGENTS.md`](AGENTS.md).

`AGENTS.md` is the source of truth for:

- development commands
- module responsibilities
- data preservation rules
- security coding rules
- UI behavior constraints
- testing expectations

Follow `AGENTS.md` unless it conflicts with a direct user request or higher-priority system/developer instructions.

The import below loads `AGENTS.md` into every Claude Code session automatically.

@AGENTS.md

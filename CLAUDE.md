# CLAUDE.md

## 답변 언어

- **모든 답변은 반드시 한국어로 작성할 것(영어가 꼭 필요한 경우는 제외).**

## Codex 함께 쓰기(2026-11-25 사용자 결정)

일을 나눠 동시에 진행할 때, 이 PC의 Codex CLI(`codex`, GPT 구독)에 맞는 몫이 있으면 **그 몫은 Codex가 맡는다.** 매번 쓸 필요는 없다. 나눌 일이 없거나 몇 번의 도구 호출로 끝나는 일이면 쓰지 않는다. Codex는 `AGENTS.md`를 읽으므로 같은 규칙을 따른다.

- **Codex에 맞는 몫**(지금 내가 고치는 파일과 겹치지 않는 독립 작업):
  - 코드 검토: 큰 묶음의 최종 검토를 나눌 때 한 몫(다른 관점이나 다른 파일 묶음). Claude 검토자와 따로 돌리고 두 결과를 함께 판정한다.
  - 진단·조사: 여러 갈래를 동시에 살필 때 한 갈래(원인 찾기, 자료 조사, 대안 비교처럼 읽기 위주인 일).
  - 그림: 정부대전 그림은 지금 규칙대로 Codex(`gpt-6.2-sol` / medium).
  - 떨어진 구현 과제: 다른 파일만 건드리는 과제는 별도 작업 폴더(worktree)에서.
- **맡기지 않는 일**: push·태그·Release·main 합치기, 실사용 AppData·DB·salt 접근, 내가 지금 고치는 파일과 겹치는 수정.
- **모델**: 코드·검토·조사는 `gpt-6.2-astra` / `xhigh`. 그림은 `gpt-6.2-sol` / `medium`.
- **부르는 법**(도구 셸, 요청서는 stdin): `codex exec --ephemeral -m gpt-6.2-astra -c model_reasoning_effort="xhigh" -s read-only -C <폴더> -o <결과.md> < <요청서.md>`. 파일을 써야 하면 별도 작업 폴더에서 `-s workspace-write`로 연다. 설정 기본값(`danger-full-access`·묻지 않음)으로 돌리지 않는다.
- **기록 안 남기기**(2026-11-29 사용자 결정): 그림을 포함한 모든 `codex exec`에 `--ephemeral`을 붙인다. 결과는 `-o` 파일과 작업 폴더로 받고 지난 대화를 이어 하지 않는다. 기록을 남기면 그림 한 장이 C의 `~/.codex`에 네 번(원본 PNG, 대화 기록에 두 번, 기록 DB) 쌓인다. 그림은 결과 폴더로 복사하게 요청한다. 원본 PNG는 `~/.codex/generated_images`에 하나 남는다.
- **동시 실행**: 백그라운드로 띄우고 기다리는 동안 내 일을 한다. 단 quick·full·release나 무거운 평가와는 겹치지 않게 한다(CPU를 나눠 써서 묶기 시험이 120초 한도를 넘는다).
- **결과 다루기**: Codex의 결과는 보고일 뿐 증거가 아니다. 코드와 시험으로 확인한 뒤 알리고, 사용자에게는 Codex가 한 일과 내가 한 일을 구분해 말한다.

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

# 정부대전 팀 표를 얼굴로 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 체력 줄 아래 팀 표(노란 네모 셋)를 팀 순서대로 얼굴 셋으로 바꾼다. 지금 사람은 금테, 진 사람은 흑백+빨간 X로 보인다(앱·웹 체험판).

**Architecture:** `team.TeamBout.lineup`이 자리마다 (캐릭터, 상태)를 내고, `flow.Game.hud_marks`가 그것을 넘긴다(이름 `marks`는 그대로, 뜻만 바뀐다). `hud.Hud._side`는 테 상자와 `Portrait(out=...)`를 낸다. `render.ScenePainter`와 체험판 template은 out 얼굴을 흑백으로 그리고 가라앉힌 뒤 X를 얹는다.

**Tech Stack:** Python 3.13, PySide6, pytest; 체험판은 pyodide + canvas JS(추적 안 하는 output 폴더).

**Spec:** `docs/superpowers/specs/2026-11-20-ministry-fighter-team-faces-design.md`

## Global Constraints

- 칸 11×11 도트(테 1 + 얼굴 9×9), 사이 1. 왼쪽 x 66·78·90, y 14. 오른쪽은 `VIEW_W − x − 11`. 시계 틀(x 103~)에 닿지 않는다.
- 테 색: 지금 `GOLD`, 그 밖 `INK`. 진 사람: 흑백 얼굴 + 검정 알파 70 가라앉힘 + `TRAIL`(#e2483d) X 두 줄.
- 1대1(marks None)은 팀 칸을 그리지 않는다. 보스 쪽은 lineup 길이만큼(한 칸).
- 표시 전용이다. 저장·대회 규칙·판정은 바꾸지 않는다.
- 실행: 작업 폴더에서 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`. 빌드는 하지 않는다.

## Review Focus

- **판 사이 2초(다음 사람이 아직 안 나온 때)**: 진 사람은 바로 out으로 보이고, 다음 사람은 wait로 남는다. 다음 판이 시작돼야 now가 된다(과제 1 시험).
- **겨루기가 끝난 화면**: 결과 화면에서는 hud_marks가 None이라 팀 칸이 없다. 끝내는 판의 결과 그림 동안 진 쪽은 모두 out이다(과제 1 시험).
- **같은 캐릭터를 두 번 고른 팀**(연습·시험 자료): 상태는 자리 번호로 정한다(과제 1 시험).
- **일러스트 얼굴이 없는 캐릭터**(도트 머리로 그리는 길): out이면 그 길에도 X가 그려진다(과제 3 시험).
- **오른쪽 팀**: 거울 자리와 마주 보는 얼굴(facing −1), 1번이 이름판 옆(과제 2 시험).

---

### Task 1: lineup과 흐름

**Files:**
- Modify: `ministry_fighter/team.py`(`TeamBout.lineup`)
- Modify: `ministry_fighter/flow.py`(`hud_marks`)
- Test: `tests/test_ministry_fighter_team.py`, `tests/test_ministry_fighter_flow.py`(기존 hud_marks 기대값 두 곳)

**Interfaces:**
- Produces
  - `TeamBout.lineup(side: int) -> tuple[tuple[str, str], ...]`
    - 자리마다 (캐릭터 id, "now"|"wait"|"out")를 낸다.
    - 규칙은 `marks`와 같다. 나갈 수 없음 → out, 지금 자리이면서 나갈 수 있음 → now, 그 밖 → wait.
  - `Game.hud_marks() -> tuple | None`: `(bout.lineup(0), bout.lineup(1))`

- [ ] 시험(team)
  - 첫 판: 왼쪽 (now, wait, wait).
  - 왼쪽 첫 사람이 진 판이 끝난 직후(다음 판 전): 왼쪽 (out, wait, wait).
  - 다음 판: (out, now, wait).
  - 겨루기가 끝나 왼쪽이 진 뒤: 왼쪽 모두 out.
  - 같은 캐릭터 둘: 자리 번호로 정한다.
  - start (1, 0): 왼쪽 (out, now, wait).
  - 보스 한 명: (("boss_finance", "now"),).
- [ ] flow 시험의 기대값을 lineup 꼴로 바꾼다. 예: `((("climate","now"),...), ...)`
- [ ] RED를 본 뒤 구현하고 GREEN을 본 뒤 커밋한다.

### Task 2: hud 얼굴 칸

**Files:**
- Modify: `ministry_fighter/hud.py`
  - `Portrait.out: bool = False`
  - `_side` 팀 표
  - `layout`이 marks None이면 팀 칸 없음
  - 머리말
- Test: `tests/test_ministry_fighter_hud.py`
  - 기존 `test_team_has_three_slots_a_side`·`test_a_boss_side_shows_one_team_slot`을 새 모양으로 바꾼다.

**Interfaces:**
- Consumes: Task 1의 lineup 꼴(marks)
- Produces
  - `hud.TEAM_X, TEAM_Y, TEAM_SIZE, TEAM_GAP = 66, 14, 11, 1`
  - `Portrait(x, y, w, h, character_id, facing, shade=None, out=False)`
  - 팀 칸 얼굴의 Portrait는 w = h = 9다(큰 얼굴 칸 21과 가른다).

- [ ] 시험
  - 3대3 marks: 왼쪽 팀 칸 Portrait 셋이 x 67·79·91, y 15, 9×9, facing 1, out은 (True, False, False).
  - 오른쪽은 x가 `VIEW_W − 67 − 9` 등 거울이고 facing −1이다.
  - 테 상자: 지금 사람 자리에 GOLD 11×11, 나머지 INK.
  - marks None이면 팀 칸 Portrait가 없다(큰 얼굴 둘만).
  - 보스 쪽 lineup 하나면 한 칸.
  - 모든 팀 칸 상자가 x + w ≤ 103(왼쪽), 오른쪽은 ≥ 121.
- [ ] RED를 본 뒤 구현한다. 노란 네모 상자와 TEAM_ON 등 상수는 지운다(다른 곳에서 안 쓰는지 grep으로 확인).
- [ ] GREEN을 본 뒤 커밋한다.

### Task 3: render 흑백·X

**Files:**
- Modify: `ministry_fighter/render.py`
  - `ScenePainter._paint_faces`: out이면 흑백(캐시 키에 out)·가라앉힘·X
  - `_hud`의 도트 머리 길: out이면 X
- Test: `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: Task 2의 `Portrait.out`
- Produces: `render.OUT_SHADE_ALPHA = 70`, `render.OUT_CROSS = hud.TRAIL`

- [ ] 시험(실제 시트·얼굴, k=3)
  - out 얼굴 칸 화소의 채도: X 선을 뺀 화소는 r==g==b ± 가라앉힘 오차 안이다.
  - 빨간 X 화소(#e2483d에 가까운 색)가 대각선에 있다.
  - 같은 자리의 wait 얼굴은 색이 있다.
  - 일러스트 얼굴이 없는 경우(face가 None이 되게 바꿔 끼움): out이면 X 화소가 있다.
- [ ] RED를 본 뒤 구현하고 GREEN을 본 뒤 커밋한다.

### Task 4: 체험판

**Files**(추적 안 함): `output/design/ministry-fighter-20261113/web/glue.py`(portraits에 out), `template.html`(두 그리기 자리)

- [ ] glue `_layout`의 portraits 항목 끝에 `f.out`을 더한다.
- [ ] template 두 곳(작은 캔버스의 도트 머리, 키운 화면의 일러스트 얼굴)에서 out이면 다음을 그린다. 줄바꿈은 LF를 유지한다.
  - 흑백(`ctx.filter = "grayscale(1)"`)
  - 검정 알파 70/255 가라앉힘
  - #e2483d X(선 굵기 max(2, scale·2/3))
- [ ] `rebuild_local.sh` 뒤 로컬 브라우저에서 3대3 겨루기 화면을 보고 확인한다(대회 시작 → 한 판 지게 해 out이 보이게, 또는 glue로 lineup을 바꿔 끼워 그린다).

### Task 5: 문서·검사·그림·검토

- [ ] `docs/UI_PATTERNS.md` 정부대전 절과 `docs/MINISTRY_FIGHTER.md`(필요하면)에 팀 표 한 줄을 적는다. 작업 기록 새 절을 쓴다.
- [ ] quick --tests: team·flow·hud·render·screens·window·app 시험.
- [ ] 실제 창 3대3 그림 두 장(첫 판, 한 명 진 뒤)을 `output/design/ministry-fighter-team-faces-20261120/`에 둔다.
- [ ] 최종 검토(fable)를 한 뒤 기록하고 커밋한다.

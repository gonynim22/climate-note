# 보스 말풍선과 받아치기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 보스 회전 첫 판의 겨루기 앞 연출에서 보스가 진화 장면과 같은 대사를 두 줄 말풍선으로 말하고, 우리 편 첫 사람이 보스별 받아치기를 한 줄 말풍선으로 답한다(번개 없음).

**Architecture:** `prelude.Prelude`에 말풍선 차례(`speakers`)를 무대 변신에도 붙일 수 있게 하고, 변신 없는 새 종류 `talk`를 더한다. 자료는 `edition.json` 보스 항목의 `replies`, `content`가 검사해 `Edition.boss_replies`로 넘긴다. `flow._fight`가 보스 회전이면 대사 둘을 골라 `TeamBout(talk=...)`로 넘기고, `hud`는 번개 없이 말풍선만(여러 줄) 그린다.

**Tech Stack:** Python 3.13, pytest(+pytest-qt), 규칙 쪽은 Qt 없이.

**Spec:** `docs/superpowers/specs/2026-11-27-ministry-fighter-boss-talk-design.md`

## Global Constraints

- 규칙 쪽(`prelude`·`team`·`match`·`content`)은 Qt·시계·난수를 쓰지 않는다. 무작위는 쓰지 않는다(`random` import 금지).
- 앞 연출 길이는 움직임 끄기와 무관하다. 겨루는 화면 48틱/초.
- 받아치기는 한 줄, `RIVAL_LINE_MAX`(14자) 안. 보스 대사 `line`은 바꾸지 않는다.
- 보스 말풍선 연출에는 번개·섬광·불티·화면 흔들림이 없다. 맞수 연출은 그대로.
- 일정 DB·Export·salt·설정 키·게임 저장 형식은 바꾸지 않는다.
- 웹 체험판은 로컬로만 다시 묶는다(게시 금지).
- 시험: 과제마다 바꾼 파일의 시험만 `.venv` python으로, 끝에 `tools/verify.py quick --tests <바꾼 시험 파일들>` 한 번.

## Review Focus

1. 보스에게 지고 **순서 바꾸기** 뒤 다시 겨루기: 받아치는 사람은 바뀐 순서의 첫 사람이어야 한다 → Task 4 `test_boss_talk_reply_follows_the_reordered_first_fighter`.
2. 내 팀 첫 사람이 원래 모습 기획처·재경부(보스의 바탕): 자기 진화형에게 답한다(자료에 있는 대사) → Task 4 `test_boss_talk_when_my_first_is_the_boss_base`.
3. 3:1 보스전 둘째 판(첫 사람이 진 뒤): 말풍선이 다시 나오지 않는다 → Task 3 `test_boss_talk_only_on_the_first_round`.
4. 움직임 끄기: 길이는 같고 두 줄이 처음부터 다 보인다 → Task 2 `test_boss_bubble_without_motion_shows_both_lines_whole`.
5. `replies`가 없는 옛 연도판·시험용 작은 자료: 보스 말풍선만, 받아치기 없이 끝까지 돈다 → Task 3 `test_talk_with_one_speaker`.

---

### Task 1: 자료 — `replies` 읽기와 검사, 40줄 넣기

**Files:**
- Modify: `ministry_fighter/content.py` (`Edition`, `_bosses`, `load` 쪽 `Edition(...)` 만들기)
- Modify: `ministry_fighter/data/2026/edition.json` (두 보스에 `replies`)
- Test: `tests/test_ministry_fighter_content.py`

**Interfaces:**
- Produces: `Edition.boss_replies: dict` — 보스 식별자 → `{캐릭터 식별자: 받아치기}`(`replies`가 없는 보스는 빠짐). 이름 `BOSS_REPLIES_KEY = "replies"`는 두지 않고 문자열 그대로.

- [ ] **Step 1: 실패하는 시험**

```python
def test_shipped_bosses_have_a_reply_from_every_fighter(edition):
    for boss in ("boss_finance", "boss_budget"):
        replies = edition.boss_replies[boss]
        assert set(replies) == set(edition.fighters)
        assert all(line.strip() and len(line) <= content.RIVAL_LINE_MAX for line in replies.values())
    assert edition.boss_replies["boss_finance"]["finance"] == "제 주판이 더 빠릅니다!"
    assert edition.boss_replies["boss_budget"]["sme"] == "결재 늦으면 납기 놓쳐요!"

@pytest.mark.parametrize("change, message", [
    (lambda r: r.pop("climate"), "받아치기"),            # 한 명 빠짐
    (lambda r: r.update(nobody="안녕하세요!"), "받아치기"),  # 명단 밖
    (lambda r: r.update(climate="가" * 15), "받아치기"),   # 14자 넘음
    (lambda r: r.update(climate="  "), "받아치기"),        # 빈 글
])
def test_bad_boss_replies_are_content_errors(tmp_edition, change, message): ...
    # 지금 맞수 자료 오류 시험과 같은 방식(복사한 연도판 edition.json을 고쳐 load → ContentError, 메시지에 message)

def test_bosses_without_replies_still_load(tmp_edition): ...
    # replies를 지운 연도판 → load 성공, edition.boss_replies에 그 보스 없음
```
(`tmp_edition`은 이 파일의 맞수 오류 시험이 쓰는 연도판 복사 방식을 그대로 쓴다. 없으면 같은 방식으로 픽스처를 만든다.)

- [ ] **Step 2: 실패 확인** — `.\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_content.py -k "replies or reply" -q` → 속성 없음으로 FAIL.

- [ ] **Step 3: 구현**
  - `_bosses`가 넷째 사전 `replies`를 돌려준다(`(bosses, lines, bases, replies)`, 부르는 곳 고침). 항목에 `"replies"`가 있으면: dict이고, 키 집합이 명단(`roster`) 전체와 같고, 값이 비지 않은 `RIVAL_LINE_MAX`자 안의 글. 틀리면 `problems.append(f"edition.json: 진화 보스 {ident}의 받아치기가 …")`(빠진·남는 식별자 또는 넘는 글을 메시지에).
  - `Edition`에 `boss_replies: dict = field(default_factory=dict)` (주석: 보스 식별자 → {캐릭터 → 받아치기}, 보스 말풍선 설계 6절).
  - `edition.json` 두 보스 항목에 설계 6.1 표의 40줄을 그대로(`"replies": {"budget": "...", ...}`, 키는 명단 순서).

- [ ] **Step 4: 통과 확인** — 같은 명령 PASS, 그리고 `tests/test_ministry_fighter_content.py` 전체 PASS.

- [ ] **Step 5: 커밋** — `git commit -m "feat(ministry-fighter): 보스 받아치기 자료(replies 40줄)와 검사"`

### Task 2: 앞 연출 규칙 — 말풍선 차례·두 줄 나누기·효과음

**Files:**
- Modify: `ministry_fighter/prelude.py`
- Modify: `ministry_fighter/sfx.py` (새 소리 `speak`)
- Test: `tests/test_ministry_fighter_prelude.py`, `tests/test_ministry_fighter_sfx.py`

**Interfaces:**
- Produces (모두 `prelude`):
  - 상수 `TALK_TICKS = 180`, `TALK_FIRST, TALK_SECOND, TALK_END = 15, 110, 175`, `EVOLVE_TALK_TICKS = 285`, `EVOLVE_TALK_FIRST, EVOLVE_TALK_SECOND, EVOLVE_TALK_END = 120, 215, 280`.
  - `evolve(side: int, base: Character | None, talk: tuple = ()) -> Prelude` — talk는 `((자리, 대사), ...)` 0~2개, 말하는 순서대로. talk가 있으면 길이 `EVOLVE_TALK_TICKS`.
  - `talk(speakers: tuple) -> Prelude` — 종류 `"talk"`, 길이 `TALK_TICKS`. speakers 1~2개, 둘이면 자리가 0·1 하나씩(아니면 `ValueError`).
  - `split_line(line: str) -> tuple[str, ...]` — `len(line) <= RIVAL_LINE_MAX`면 `(line,)`, 아니면 `". "` 뒤에서 둘로(첫 줄은 마침표까지), 없으면 가운데에 가장 가까운 띄어쓰기에서 둘로(띄어쓰기는 버림).
  - `speech(prelude, tick, motion) -> tuple | None` — 지금처럼 `(자리, 보일 글)`. talk·evolve+talk도 다룬다.
  - `bubble_lines(line: str, shown: str) -> tuple[str, ...]` — `split_line(line)`의 줄 나눔대로 보일 글을 줄마다 잘라 돌려준다(아직 안 나온 줄은 빈 글로 넣지 않는다).
  - `sounds`: talk·evolve+talk의 말풍선 시작 틱에 `("speak",)`; evolve의 `EVOLVE_SWAP` 틱 `("transform",)`은 그대로.
  - `sfx.NAMES`에 `"speak"` 추가(맨 끝), `PRIORITY["speak"] = 2`.

- [ ] **Step 1: 실패하는 시험**

```python
def test_talk_timeline():
    show = prelude.talk(((1, "여기까지 오셨군요. 이제 제대로 셈해 봅시다."), (0, "제 주판이 더 빠릅니다!")))
    assert show.kind == "talk" and show.length == 180
    assert prelude.speech(show, 14, True) is None
    assert prelude.speech(show, 15, True) == (1, "여")
    assert prelude.speech(show, 109, True)[0] == 1
    assert prelude.speech(show, 110, True) == (0, "제")
    assert prelude.speech(show, 175, True) is None
    assert prelude.pose(show, 1, 20)[0] == "win" and prelude.pose(show, 0, 20)[0] == "idle"
    assert prelude.pose(show, 0, 120)[0] == "win" and prelude.pose(show, 1, 120)[0] == "idle"

def test_evolve_with_talk_speaks_after_the_glow_starts_to_fade(edition):
    show = prelude.evolve(1, edition.characters["budget"], ((1, "이 대회의 마지막 결재는 제가 합니다."), (0, "그 결재, 제가 올렸죠!")))
    assert show.length == 285
    assert prelude.speech(show, 119, True) is None and prelude.speech(show, 120, True) == (1, "이")
    assert prelude.speech(show, 215, True)[0] == 0 and prelude.speech(show, 280, True) is None
    assert prelude.look(show, 1, 104) is edition.characters["budget"] and prelude.look(show, 1, 105) is None

def test_evolve_without_talk_is_unchanged(edition):
    assert prelude.evolve(1, edition.characters["budget"]).length == prelude.EVOLVE_TICKS == 150

def test_talk_with_one_speaker():
    show = prelude.talk(((1, "이 대회의 마지막 결재는 제가 합니다."),))
    assert prelude.speech(show, 110, True) is None and prelude.pose(show, 0, 120)[0] == "idle"

def test_split_line():
    assert prelude.split_line("제 주판이 더 빠릅니다!") == ("제 주판이 더 빠릅니다!",)
    assert prelude.split_line("여기까지 오셨군요. 이제 제대로 셈해 봅시다.") == ("여기까지 오셨군요.", "이제 제대로 셈해 봅시다.")
    assert prelude.split_line("이 대회의 마지막 결재는 제가 합니다.") == ("이 대회의 마지막 결재는", "제가 합니다.")

def test_bubble_lines_follow_the_split():
    line = "여기까지 오셨군요. 이제 제대로 셈해 봅시다."
    assert prelude.bubble_lines(line, "여기") == ("여기",)
    assert prelude.bubble_lines(line, "여기까지 오셨군요. 이") == ("여기까지 오셨군요.", "이")
    assert prelude.bubble_lines(line, line) == ("여기까지 오셨군요.", "이제 제대로 셈해 봅시다.")

def test_boss_bubble_without_motion_shows_both_lines_whole():
    line = "여기까지 오셨군요. 이제 제대로 셈해 봅시다."
    show = prelude.talk(((1, line), (0, "제 주판이 더 빠릅니다!")))
    assert prelude.speech(show, 15, False) == (1, line)

def test_talk_sounds():
    show = prelude.talk(((1, "이 대회의 마지막 결재는 제가 합니다."), (0, "그 결재, 제가 올렸죠!")))
    assert [t for t in range(show.length) if prelude.sounds(show, t)] == [15, 110]
    assert prelude.sounds(show, 15) == ("speak",)

def test_talk_needs_both_sides_when_two():
    with pytest.raises(ValueError):
        prelude.talk(((1, "가"), (1, "나")))
```
`test_ministry_fighter_sfx.py`의 이름 목록 시험에 `"speak"`(맨 끝)·우선 2를 더하고, 앞 연출 소리 집합 시험(`heard`)에 `"speak"`가 들어가게 고친다.

- [ ] **Step 2: 실패 확인** — `.\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_prelude.py tests/test_ministry_fighter_sfx.py -q` → FAIL.

- [ ] **Step 3: 구현**
  - `Prelude.length`: rival → `RIVAL_TICKS`, talk → `TALK_TICKS`, evolve → speakers가 있으면 `EVOLVE_TALK_TICKS` 아니면 `EVOLVE_TICKS`.
  - `_speaking`을 종류별 (시작 틱, 끝 틱) 표로: rival `(15, 80, 145)`, talk `(15, 110, 175)`, evolve+talk `(120, 215, 280)`. speakers가 하나면 둘째 구간은 없음.
  - `pose`·`look`·`speech`는 지금 모양 그대로 `_speaking`을 따른다.
  - `sfx._speak`: `_taunt`의 '톡톡' 두 음만(잡음 없음), 길이 약 0.2초.
  - 모듈 머리말 주석에 talk 종류와 evolve+talk를 한 줄씩.

- [ ] **Step 4: 통과 확인** — 같은 명령 PASS.

- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 앞 연출 보스 말풍선 차례(talk·변신 뒤 말풍선)와 speak 소리`

### Task 3: 3대3 겨루기 — 첫 판에 보스 말풍선 붙이기

**Files:**
- Modify: `ministry_fighter/team.py`
- Test: `tests/test_ministry_fighter_team.py`

**Interfaces:**
- Consumes: `prelude.evolve(side, base, talk)`, `prelude.talk(speakers)` (Task 2).
- Produces: `TeamBout(..., evolve=None, talk: tuple = ())` — talk는 첫 판 앞 연출의 말풍선 `((자리, 대사), ...)`. 첫 판만: evolve가 있으면 `prelude.evolve(1, base, talk)`, 없고 talk가 있으면 `prelude.talk(talk)`. 둘째 판부터는 지금처럼 맞수만.

- [ ] **Step 1: 실패하는 시험**

```python
def test_boss_talk_after_evolve_on_the_first_round(edition): 
    # TeamBout(... evolve=budget, talk=((1, 보스 대사), (0, 받아치기))) → match.prelude.kind == "evolve", length 285
def test_boss_talk_without_evolve_on_retry(edition):
    # evolve=None, talk=... → kind "talk", length 180
def test_boss_talk_only_on_the_first_round(edition):
    # 첫 판에서 왼쪽이 지게 몰아 다음 판으로 → 새 match.prelude is None
```
(첫 판 넘기기는 `test_evolve_prelude_only_on_the_first_round`와 같은 방식.)

- [ ] **Step 2: 실패 확인** — `pytest tests/test_ministry_fighter_team.py -k boss_talk -q` → FAIL(`talk` 인자 없음).
- [ ] **Step 3: 구현** — `__init__`에 `talk=()`, `self._talk`; `_prelude`의 첫 분기를 위 규칙으로(쓴 뒤 `self._evolve`·`self._talk` 모두 비움). 머리말 주석 한 줄.
- [ ] **Step 4: 통과 확인** — `pytest tests/test_ministry_fighter_team.py -q` PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 보스 회전 첫 판에 보스 말풍선 붙이기`

### Task 4: 대회 흐름 — 대사 고르기

**Files:**
- Modify: `ministry_fighter/flow.py` (`_fight`)
- Test: `tests/test_ministry_fighter_flow.py`

**Interfaces:**
- Consumes: `Edition.boss_lines`, `Edition.boss_replies` (Task 1), `TeamBout(talk=...)` (Task 3).
- Produces: 보스 회전이면 `talk = ((1, boss_lines[boss]), (0, reply))`, reply가 없으면 `((1, boss_lines[boss]),)`. boss는 `saved.opponent[0]`, 받아치는 사람은 `saved.team[0]`(겨루기는 늘 0번 자리부터 시작).

- [ ] **Step 1: 실패하는 시험** (이 파일의 보스 회전 시험 방식대로 대회를 보스 회전까지 놓는다)

```python
def test_boss_round_first_fight_has_the_boss_talk(edition):
    # 앞 회전 승리로 들어온 보스 회전 → bout.match.prelude.kind == "evolve",
    # speakers == ((1, edition.boss_lines[boss]), (0, edition.boss_replies[boss][saved.team[0]]))
def test_boss_round_retry_has_talk_without_evolve(edition):
    # 보스에게 지고 다시 겨루기 → kind == "talk", 같은 두 대사
def test_boss_talk_reply_follows_the_reordered_first_fighter(edition):
    # 지고 순서 바꾸기로 첫 사람을 바꾼 뒤 다시 → 받아치기 = 새 첫 사람의 대사
def test_boss_talk_when_my_first_is_the_boss_base(edition):
    # 내 팀 첫 사람이 budget이고 상대가 boss_budget → 받아치기 "그 결재, 제가 올렸죠!"
def test_regular_rounds_have_no_boss_talk(edition):
    # 1~4회전 첫 판 prelude는 None 또는 rival
```
- [ ] **Step 2: 실패 확인** — `pytest tests/test_ministry_fighter_flow.py -k boss_talk -q` → FAIL.
- [ ] **Step 3: 구현** — `_fight`에서 `saved.is_boss`일 때 위 규칙으로 talk를 만들어 `TeamBout(..., talk=talk)`. 저장에서 이어 하기도 `_fight`를 지나므로 따로 할 것 없음(시험 하나로 확인: 저장 이어 하기 → kind "talk").
- [ ] **Step 4: 통과 확인** — `pytest tests/test_ministry_fighter_flow.py -q` PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 보스 회전에서 보스 대사·받아치기 고르기`

### Task 5: 그리기 — 번개 없는 여러 줄 말풍선

**Files:**
- Modify: `ministry_fighter/hud.py` (`prelude_layers`, `_bubble`)
- Test: `tests/test_ministry_fighter_hud.py`

**Interfaces:**
- Consumes: `prelude.speech`, `prelude.bubble_lines`, `prelude.split_line` (Task 2).
- Produces: 상수 `BUBBLE_LINE = 7`(둘째 줄부터 한 줄 더할 때 늘어나는 높이). 여러 줄 말풍선은 아래 끝(`BUBBLE_TOP + BUBBLE_H`)을 그대로 두고 위로 자란다(두 줄이면 위 끝 29, 팀 얼굴 칸 아래 끝 25보다 아래).

- [ ] **Step 1: 실패하는 시험**

```python
def test_boss_talk_has_no_bolt(edition):
    # talk·evolve+talk의 말풍선 틱에 prelude_layers 상자 가운데 번개 색 상자(지금 번개 시험이 가려내는 방식)가 없다
def test_boss_bubble_is_two_lines_and_stays_on_screen(edition, swap):
    # 다 나온 틱(TALK_SECOND - 1): 글 두 개가 split_line과 같고, 모든 말풍선 상자가 0 ≤ x, x+w ≤ VIEW_W,
    # y ≥ TEAM_Y + TEAM_SIZE, 아래 끝 == BUBBLE_TOP + BUBBLE_H + 꼬리
def test_boss_bubble_width_fits_the_longer_line(edition):
    # 폭 = max(text_width(줄)) + 2*BUBBLE_PAD — 글이 나오는 동안 바뀌지 않는다
def test_reply_bubble_is_one_line_over_my_fighter(edition):
def test_evolve_talk_keeps_the_aura_and_adds_the_bubble(edition):
    # evolve+talk 130틱(움직임 켬): 말풍선 글이 있고, 기운 층도 지금처럼(EVOLVE 끝 전까지)
```
- [ ] **Step 2: 실패 확인** — `pytest tests/test_ministry_fighter_hud.py -k "boss_talk or boss_bubble or reply_bubble or evolve_talk" -q` → FAIL.
- [ ] **Step 3: 구현**
  - `prelude_layers`: rival → 지금 그대로(번개 + 말풍선). talk → 말풍선만. evolve → 움직임 켬이면 기운, 그리고 말풍선(speakers가 있을 때).
  - `_bubble`: 말하는 사람의 대사(`dict(show.speakers)[side]`)를 `split_line`으로 나눠 폭은 가장 긴 줄로, 높이 `BUBBLE_H + (줄 수 - 1) * BUBBLE_LINE`, 위 끝 `BUBBLE_TOP - (줄 수 - 1) * BUBBLE_LINE`. 글은 `bubble_lines(line, words)`의 줄마다 `Text` 하나(줄 간격 `BUBBLE_LINE`). 테두리·대표색 아랫줄·꼬리는 아래 끝 기준 그대로.
  - 맞수 말풍선 시험(`test_rival_bubble_*`)이 그대로 통과해야 한다(한 줄이면 지금과 같은 상자).
- [ ] **Step 4: 통과 확인** — `pytest tests/test_ministry_fighter_hud.py -q` PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 보스 말풍선 그리기(두 줄, 번개 없음)`

### Task 6: 계약·체험판·영상·검증

**Files:**
- Modify: `docs/MINISTRY_FIGHTER.md`(앞 연출 절에 보스 말풍선·받아치기, `replies` 자료), `docs/work/2026-11-13-ministry-fighter.md`(새 절)
- 체험판 로컬 묶기(저장소 밖 `rebuild_local.sh`) — 새 소리 `speak`가 체험판에서도 나는지 확인

- [ ] **Step 1:** 앱 그리기 확인 — `tools/dev_ministry_fighter_review.py`(또는 앞 연출 영상 만든 도구)로 재경부 첫 판(변신+말풍선), 기획처 첫 판, 다시 겨루기(말풍선만) 영상 셋을 소리와 함께 만든다. 두 줄 말풍선이 이름판·팀 얼굴 칸을 가리지 않는지 틱 140·200·250 그림으로 본다.
- [ ] **Step 2:** 체험판 로컬 묶기 → 미리보기에서 보스 회전까지 가기 어려우면 앞 연출 확인판(자유 대전 미리보기)으로 talk 연출 하나 확인, 콘솔 파이썬 오류 0.
- [ ] **Step 3:** 계약·작업 기록 갱신.
- [ ] **Step 4:** `.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_ministry_fighter_content.py tests/test_ministry_fighter_prelude.py tests/test_ministry_fighter_sfx.py tests/test_ministry_fighter_team.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_sound.py tests/test_ministry_fighter_match.py` → passed, 실행 ID를 작업 기록에.
- [ ] **Step 5:** 균형 도구 숫자 변화 없음: 앞 연출은 판 시계를 멈추므로 `tests/test_ministry_fighter_match.py`의 기존 앞 연출 시계 시험이 통과하면 된다(따로 돌리지 않음).
- [ ] **Step 6:** 커밋 — `docs(ministry-fighter): 보스 말풍선 계약·기록`

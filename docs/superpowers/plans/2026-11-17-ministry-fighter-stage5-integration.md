# 「정부대전 2026」 5단계 ② 구현 계획: 앱에 붙이기·정리·release

> **상태(2026-11-17):** 사용자 검토 뒤 "버전은 나중에 올려줘. 게임 몇 판 실제로 해보고 결정할게" → 버전 올리기를 과제 9에서 빼고 과제 10의 버전 관문으로 옮겼다. 실행은 Native.
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **관문이 셋 있다: 과제 3(아이콘·새 화면 시안), 과제 8(문구·그림 전체 훑어보기), 과제 10 단계 3(사용자가 게임을 몇 판 해 본 뒤 버전 결정)에서 사용자가 고르거나 승인한 뒤에만 다음으로 간다.**

**목표:** 게임 안에 남은 두 화면(보스 패배 난이도 안내·우리 기관 고르기)과 미룬 사소를 끝내고, 기후노트 주머니에 등록해 배포 EXE(`release`)까지 만든다. 사용자 훑어보기를 마치면 main에 합칠 수 있는 상태가 이 계획의 끝이다(합치기·push는 사용자가 요청할 때만).

**구조:**
- 게임 안(과제 1~5) → 시안 관문(과제 3) → 앱에 붙이기(과제 6~7, `src/`·`build.spec`·하네스를 처음 바꾼다) → 훑어보기 관문(과제 8) → 문서(과제 9) → `full`·최종 검토·버전 관문·`release`·교대 실행(과제 10).
- 훑어보기와 사용자가 해 본 뒤의 말로 문구가 바뀔 수 있고 EXE 이름이 버전을 따르므로, `release`는 버전 관문 뒤에 한 번만 돈다.
- 게임 저장 형식(`savefile.SAVE_VERSION = 1`)은 그대로다. 새 값은 기존 필드 `home`에 들어가는 `"none"` 하나뿐이다.

**기술:** Python 3.13, PySide6 6.11.2, pytest, PyInstaller. 새 의존성 없음.

**설계 문서:** [게임 설계](../specs/2026-11-12-ministry-fighter-design.md) 2절(위험·훑어보기), 3절 2번(우리 기관 고르기), 3절 난이도 줄(보스 패배 안내, 2026-11-17 결정), 9절(저장·초기화), 10절(앱에 붙이는 방식·수명 표), 11절(구조·보안 규칙), 12절(검증), 14절 5단계. [진화 보스 설계](../specs/2026-11-15-ministry-fighter-evolved-bosses-design.md), [엔딩 설계](../specs/2026-11-16-ministry-fighter-ending-design.md), [오프닝 설계](../specs/2026-11-15-ministry-fighter-opening-design.md). 미룬 사소의 원문은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '미해결과 인계'.

## Global Constraints

- 일정 DB(v19)·Export(v4)·salt·암호문·자동백업·`app_settings` 키를 바꾸지 않는다. 새 설정 키를 만들지 않는다. 게임 저장은 PC 이동 파일·자동백업에 넣지 않는다(설계 9절).
- 게임 저장 형식 `SAVE_VERSION = 1` 그대로. 이 계획 전에 만든 저장도 그대로 읽고 이어 한다.
- `random`을 import하지 않는다. 문자열을 넣는 변수·상수 이름을 `ip`로 끝내지 않는다. `bare except`·이유 없는 `except/pass` 금지. 앱 코드(`src/`·`screen_text/`·`ministry_fighter/`)에서 `ssl`, `hashlib.pbkdf2_hmac`·`scrypt`·`new`를 쓰지 않는다([보안 코딩](../../CODING_STANDARDS.md)).
- `ui_main`에 게임 전용 분기를 넣지 않는다. 공용 연결(`MiniAppSpec`·`optional_mini_apps`)만 넓힌다(설계 10절).
- 승인된 겉모습·배색·자세·그림·기술 이름·능력치는 바꾸지 않는다. 굽기 `tools/dev_ministry_fighter_bake.py --check`가 0이어야 한다. 균형 시험(`tests/test_ministry_fighter_cpu.py`)은 그대로 통과해야 한다.
- 시험은 `app_dir` 격리 합성 데이터에서만. hover를 합성하는 시험은 `WA_DontShowOnScreen`.
- 검증은 가볍게(사용자 결정 2026-11-14): 과제마다 바꾼 파일의 시험만. `src/`·`build.spec`·`tools/verify.py`·`tools/smoke_release.py`를 바꾸는 과제 6·7은 그 공용 파일의 관련 시험도 함께 돌린다. `full`과 PowerShell `release`는 과제 10에서 한 번.
- 작업은 브랜치 `ministry-fighter`(작업 폴더 `.claude/worktrees/ministry-fighter`)에서만. main 병합·push 금지(사용자가 요청할 때만, 그때도 AGENTS.md '저장소' 절의 커밋 지정 push).
- Git Bash에서는 `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe`만 쓴다(그냥 `python`은 멈춘다). `release`·일반 빌드는 PowerShell에서.
- 커밋 꼬리: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 보스 패배 안내가 뜨는 때 | 보통·어려움에서 **같은 보스 회전에 두 번째로 진(비긴) 결과 화면부터** | 한 번 지는 것은 보스의 몫이다. 처음 진 판부터 띄우면 잔소리가 된다 |
| 안내 모양 | 결과 화면 메뉴 위 한 줄 `보스가 버거우면 난이도를 한 단계 낮춰 보세요` + 메뉴에 `난이도 낮추기 · 쉬움`(어려움이면 `· 보통`) 줄을 `다시 겨루기` 바로 아래에 더한다. 커서는 그대로 `다시 겨루기` | 안내만 있으면 멈춤 메뉴를 찾아가야 한다. 고르면 한 단계 낮추고 같은 보스와 바로 다시 겨룬다 |
| 패배 수 기억 | 메모리 전용(창을 닫거나 앱을 끄면 0부터). 이기거나 새 대회·난이도를 낮추면 0 | 저장 형식을 바꾸지 않는다 |
| 우리 기관 묻는 때 | `home`이 없는(None) 저장에서 **`새 대회`를 처음 고를 때** 팀 짜기 앞에 한 번. 제목 메뉴의 `우리 기관 · <약칭>` 줄로 언제든 바꾼다 | 오프닝·제목 앞에 끼우면 처음 켠 사람이 게임을 보기도 전에 묻는다 |
| `고르지 않음` 저장값 | `home = "none"`(`progress.HOME_NONE`). None은 '아직 묻지 않음' | 저장 형식(문자열 또는 null)을 바꾸지 않고 둘을 가른다 |
| 명단에 없는 `home` | 읽을 때 None으로(다시 묻는다). 시작을 막지 않는다 | 연도판에서 부처 이름이 바뀌는 경우(설계 6절) |
| 우리 기관 고르기 화면 | 팀 짜기와 같은 20칸 선택판 + 맨 아래 한 줄 넓은 칸 `고르지 않음`(21번째 칸) | 새 화면 틀을 만들지 않는다. 모양은 과제 3 관문에서 본다 |
| 커서가 먼저 놓이는 곳 | 팀 짜기·연습 고르기 모두 우리 기관 칸 | 설계 3절 '다음부터 그 캐릭터에 커서' |
| 아이콘 시안 | 셋. 쓰지 않은 색 계열: 금색 `#FFD43B→#E67700`, 자홍 `#E64980→#A61E4D`, 남색 `#4C6EF5→#2B2F77`. 모양은 맞댄 두 주먹·번개 방패·별 트로피 가운데 시안마다 하나(사용자가 섞어 고를 수 있다) | 사용 중인 청록·파랑·초록·보라·주황과 겹치지 않고 빨강은 쓰지 않는다(AGENTS.md 아이콘 규칙) |
| 주머니 타일 | `app_id="ministry_fighter"`, 제목 `정부대전\n2026`, 접근 이름 `정부대전 2026 실행`, 설명 `부처 대항 2D 격투 미니게임` | 화면 글자 따기 등록과 같은 모양 |
| 초기화 확인 문구 | 등록된 선택형 앱이 `reset_note`를 내면 `… 영구적으로 삭제됩니다.` 다음 줄에 `정부대전 2026 진행 기록도 함께 지워집니다.` | 설계 9절·미르내 설계 '지워지는 것을 나열하면 게임도 알린다' |
| 초기화 때 지우기 실패 | 파일마다 지우고 실패는 오류 종류만 `app_error`에 남긴다. 초기화는 성공 그대로 | 지우기를 막는 잠금이면 이름 바꾸기도 막힌다. 남는 위험은 문서에 적는다 |
| 미룬 사소 가운데 고치는 것 | 과제 4·5의 목록(화면·문구에 보이거나 저장·자료를 망가뜨릴 수 있는 것) | 나머지(성능·도구 표시·주석 수준)는 작업 기록에 남긴다 |
| 버전 | **사용자 결정(2026-11-17): 나중에.** 사용자가 게임을 몇 판 해 본 뒤 정한다(과제 10 단계 3 관문). 그때까지 `APP_VERSION`은 v4.9 그대로이고, 그 전의 빌드는 놀이·확인용이지 배포 EXE가 아니다 | 제 추천은 v5.0이었다(새 미니게임이 들어가는 큰 변화) |
| `full` 시간 한도 | 과제 10에서 `full`을 한 번 돌려 pytest 단계가 1,500초를 넘거나 1,800초 한도에 걸리면 `full`의 pytest 단계 한도만 3,600초로 올린다 | 스무 명 균형 시험이 코어 수에 따라 길어진다(5단계 ① 최종 검토 I2). 시험을 줄이는 것보다 한도가 안전하다 |
| EXE 크기 | 재기만 한다. 115MB를 넘으면 멈추고 사용자에게 묻는다 | AGENTS.md '100MB 전후' 기준. 엔딩 설계 어림 약 106MB |

## Review Focus

- **초기화 성공 때 한 번도 열지 않은 게임의 저장**: 그 실행에서 게임을 열지 않았어도 디스크의 게임 저장이 지워지고, 열었던 창은 지운 뒤에 저장을 다시 만들지 않는다. → 과제 6 단계 1.
- **잠금 화면 위의 게임**: 대전 도중 PIN 잠금이면 게임 창이 숨고 비활성이며 저장되고, 풀고 다시 열면 멈춤 메뉴에서 그 판이 이어진다. → 과제 6 단계 1.
- **다른 프로그램이 저장 파일을 잡고 있을 때**: 좋은 `save.json`이 `save.corrupt-n.json`으로 밀려나지 않고, 그 실행에서는 저장하지 않고 논다. → 과제 5 단계 1.
- **다음 연도판에서 우리 기관 부처가 없어짐**: 명단에 없는 `home`이 든 저장도 시작을 막지 않고 우리 기관을 다시 묻는다. → 과제 2 단계 1.
- **게임을 걷어낸 빌드**: `ministry_fighter/` 폴더가 없으면 `build.spec`이 게임 자료를 묶지 않고, 라이선스 창에서 Neo둥근모가 빠지고, 주머니가 지금 모양이다. → 과제 7 단계 1.

---

### Task 1 (과제 1): 보스 패배 난이도 안내

**Files:**
- Modify: `ministry_fighter/flow.py`(`Game.menu_labels`·`_key_result`·`_settle`·`_picked`·`_next_level` 둘레), `ministry_fighter/labels.py`, `ministry_fighter/screens.py`(결과 화면)
- Test: `tests/test_ministry_fighter_flow.py`, `tests/test_ministry_fighter_screens.py`

**Interfaces:**
- Produces: `labels.RESULT_EASIER = "난이도 낮추기"`, `labels.HINT_EASIER = "보스가 버거우면 난이도를 한 단계 낮춰 보세요"`, `flow.HINT_AFTER = 2`, `Game.boss_losses: int`(메모리 전용), `Game.easier_level() -> str | None`(보스 회전·보통 이상·`boss_losses >= HINT_AFTER`일 때 한 단계 아래 난이도, 아니면 None).

- [ ] **단계 1: 실패하는 시험을 쓴다.** 기존 flow 시험의 보스 회전 대회 만들기 도우미를 쓴다.
  - `test_easier_line_appears_from_the_second_boss_loss`: 보통, 6회전(중간 보스)에서 `_settle("right")` 한 번 뒤 결과 메뉴가 `[다시 겨루기, 순서 바꾸기, 그만두기]`, 두 번 뒤 `[다시 겨루기, "난이도 낮추기 · 쉬움", 순서 바꾸기, 그만두기]`이고 `menu_index == 0`. 비긴 판(`"draw"`)도 센다.
  - `test_choosing_easier_lowers_one_step_and_refights_the_same_boss`: 어려움에서 두 번 진 뒤 그 줄을 고르면 `progress.level == "normal"`, 저장 함수가 불렸고, `mode == "versus"`, 같은 회전·같은 `beaten`, `boss_losses == 0`.
  - `test_no_easier_line_on_easy_or_team_rounds`: 쉬움 보스 회전, 보통 1~5회전에서는 몇 번 져도 줄이 없다.
  - `test_boss_losses_reset_on_win_new_tournament_and_reopen`: 이기면 0, 새 대회 0, 같은 저장으로 새 `Game`을 만들면 0.
  - `tests/test_ministry_fighter_screens.py::test_result_screen_fits_the_easier_hint`: 안내 줄과 메뉴 네 줄을 그린 결과 화면에서 글자 상자가 서로 겹치지 않고 `VIEW_W × VIEW_H` 안이다(기존 화면 시험의 글자 상자 도우미).
- [ ] **단계 2:** `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py -q -k "easier or boss_losses"` → 새 시험 실패.
- [ ] **단계 3:** 구현한다. `_settle`이 보스 회전의 패배·무승부에서 `boss_losses`를 1 올리고 승리에서 0으로 만든다. `menu_labels`의 결과 줄은 `easier_level()`이 있으면 `f"{labels.RESULT_EASIER} · {labels.LEVEL_NAMES[lower]}"`를 둘째 줄에 넣는다. `_key_result`가 그 줄을 받으면 `progress.level`을 바꾸고 `save_now()` 뒤 `_versus()`. 결과 화면은 줄이 있을 때만 안내 글을 메뉴 위에 그린다.
- [ ] **단계 4:** 같은 명령 → 통과. `tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py` 전체 → 통과.
- [ ] **단계 5:** 커밋 `feat: 정부대전 보스에게 두 번 지면 난이도 낮추기 안내`.

### Task 2 (과제 2): 우리 기관 고르기

**Files:**
- Modify: `ministry_fighter/progress.py`, `ministry_fighter/flow.py`(`Pick`·`title_lines`·`_key_title`·`_key_pick`·`_pick_team`·연습 고르기), `ministry_fighter/labels.py`, `ministry_fighter/screens.py`(선택판·제목)
- Test: `tests/test_ministry_fighter_flow.py`, `tests/test_ministry_fighter_savefile.py`(또는 progress 시험이 있는 파일), `tests/test_ministry_fighter_screens.py`

**Interfaces:**
- Produces: `progress.HOME_NONE = "none"`, `from_dict`가 명단에 없는 `home`(그리고 `HOME_NONE`이 아닌 것)을 None으로 읽는다. `Pick.purpose`에 `"home"` 추가(칸: 명단 + `HOME_NONE`). `labels.TITLE_HOME = "우리 기관"`, `labels.HOME_NONE_NAME = "고르지 않음"`, `labels.HOME_PROMPT = "우리 기관을 고르세요"`, `labels.HOME_BADGE = "우리 기관"`. 제목 메뉴 줄 `f"{TITLE_HOME} · {약칭 또는 HOME_NONE_NAME}"`(home이 None이면 `· 고르기`), 난이도 줄 바로 앞.

- [ ] **단계 1: 실패하는 시험을 쓴다.**
  - `test_first_new_tournament_asks_home_once`: home None에서 `새 대회` → `mode == "pick"`, `pick.purpose == "home"`, 칸 21개(마지막 `HOME_NONE`). 고르면 `progress.home`이 그 식별자, 저장, 이어서 팀 짜기. 다음 `새 대회`는 묻지 않는다.
  - `test_choosing_none_is_saved_and_not_asked_again`: 21번째 칸 → `home == "none"`, 다음 `새 대회`는 팀 짜기로 바로.
  - `test_backing_out_of_home_pick_asks_again_later`: 묻는 화면에서 X → 제목, home None 그대로, 저장하지 않음.
  - `test_team_and_practice_pick_start_on_home`: home이 `"welfare"`면 팀 짜기·연습 고르기의 `pick.cursor`가 명단의 복지부 칸. `"none"`이면 0.
  - `test_title_home_line_changes_home_anytime`: 제목의 `우리 기관 · …` 줄 → 고르기(커서는 지금 기관) → 고르면 제목으로, X면 그대로.
  - `test_unknown_home_reads_as_not_chosen`: `{"home": "ministry_of_magic", …}` 저장이 오류 없이 읽히고 home None, 대회·난이도·엔딩은 그대로.
  - `test_title_six_lines_fit` / `test_home_pick_and_badge_fit`(screens): 이어 하기가 있는 여섯 줄 제목, 21칸 고르기 화면, 팀 짜기에서 우리 기관 칸 표시가 `VIEW_W × VIEW_H` 안이고 글자 상자가 겹치지 않는다.
- [ ] **단계 2:** 관련 시험 → 새 시험 실패.
- [ ] **단계 3:** 구현한다. 21번째 칸은 5열 격자의 맨 아래 줄 전체 폭 칸으로 그리고 `_grid_move`로 오간다. 우리 기관 칸 표시는 칸 테두리 위 작은 띠(`HOME_BADGE`)로, 이름 띠에도 같은 꼬리표를 붙인다(모양은 과제 3 관문에서 본다).
- [ ] **단계 4:** 관련 시험 → 통과. 옛 저장 시험(`home: null`)과 5단계 ① 순서 시험 포함 flow·savefile·screens 전체 → 통과.
- [ ] **단계 5:** 커밋 `feat: 정부대전 우리 기관 고르기(처음 새 대회 때 한 번, 제목에서 바꾸기)`.

### Task 3 (과제 3): 시안 관문 — 아이콘 셋과 새 화면

**Files:**
- Create(추적하지 않음): `output/design/ministry-fighter-20261117-s5b/icons/{a,b,c}.svg`, `…/pocket.png`, `…/screens.png`
- Create(관문 뒤): `ministry_fighter/icon.svg`
- Test: `tests/test_ministry_fighter_app.py`(새 파일, 과제 6이 이어 쓴다)

**Interfaces:**
- Produces: `ministry_fighter/icon.svg`(사용자가 고른 시안, 미니앱 아이콘 규칙).

- [ ] **단계 1:** 시안 SVG 셋을 만든다. 규칙(AGENTS.md '미니앱 아이콘'): 48×48 viewBox, 둥근 사각 rx 12.5 전체에 왼쪽 위 밝음→오른쪽 아래 진함 선형 그라데이션(`userSpaceOnUse`), 안쪽 1px 흰 테두리(불투명도 0.22), 도형은 24px 격자에 그려 `translate(9.6 9.6) scale(1.2)`, 흰 선 2.1·둥근 끝·둥근 이음, 보조 면 흰색 30%. 텍스트·필터·마스크·CSS·외부 참조·비트맵 금지. 색과 모양은 위 '정한 것' 표.
- [ ] **단계 2:** 그림 둘을 만든다. `pocket.png`: 실제 `MiniAppsPocket`에 지금 다섯 앱 + 시안 하나씩을 넣은 세 장(100%, 합성 데이터, `WA_DontShowOnScreen`)을 한 장에. `screens.png`: 과제 1 결과 화면(안내 줄 있음), 과제 2 우리 기관 고르기·팀 짜기 우리 기관 표시·여섯 줄 제목을 실제 `render`로 3배 그린 것.
- [ ] **단계 3: 관문.** 두 그림을 SendUserFile로 보내고 묻는다: 아이콘 어느 것(섞기 가능), 새 화면 넷이 괜찮은가. **답을 받기 전에는 과제 4로 가지 않는다.** 화면에 고칠 말이 있으면 과제 1·2 파일에서 고치고 그 시험을 다시 돌린다.
- [ ] **단계 4:** 고른 시안을 `ministry_fighter/icon.svg`로 둔다. `tests/test_ministry_fighter_app.py::test_icon_follows_mini_app_icon_rules[1|1.25|1.5]`: `tests/test_screen_text_ui.py`의 같은 시험을 본떠 금지 요소 없음, 모서리 투명, 왼쪽 위(16%,10%)·오른쪽 아래(84%,90%) 색이 고른 그라데이션 양끝과 가깝고(합 90 이하), 안쪽에 흰 선 화소가 있다.
- [ ] **단계 5:** 시험 → 통과. 커밋 `feat: 정부대전 미니앱 아이콘(사용자 선택 <시안>)`.

### Task 4 (과제 4): 미룬 사소 ① — 화면·문구

**Files:**
- Modify: `ministry_fighter/flow.py`, `ministry_fighter/labels.py`, `ministry_fighter/screens.py`
- Test: `tests/test_ministry_fighter_flow.py`, `tests/test_ministry_fighter_labels.py`, `tests/test_ministry_fighter_screens.py`

고치는 것(원문: 작업 기록 '미해결과 인계'):
1. 진화 보스 ④ 연습 고르기 이름 띠가 보스를 바탕 이름으로 쓴다 → 보스는 `재정경제부 · 진화`·`기획예산처 · 진화`(보스 자료의 표시 이름).
2. 진화 보스 ⑤ 혼자인 보스에게 '… 팀에게'·'상대 팀' 문구 → 보스 회전의 대진 소개·결과·이어 하기 문구에 '팀'이 나오지 않는다(보스 이름을 쓴다).
3. 3단계 '우승·그만두기·제목으로·안내 뒤 제목이 첫 틱부터 Z를 받는다' → `flow.TITLE_GUARD_TICKS = 12` 동안 제목의 확인 키를 버린다(방향키는 받는다).
4. 3단계 `labels.stage_name`이 4를 박아 둠 → `tournament.TEAM_STAGES`에서 센다.
5. 엔딩 ⑥ `screens.py`의 `IDLE_TICKS` 주석 자리.

- [ ] **단계 1: 실패하는 시험을 쓴다.** `test_practice_name_strip_names_evolved_bosses`(1), `test_boss_rounds_never_say_team`(2: 보스 회전 대진 소개·결과·제목 이어 하기 줄 문자열에 `팀`이 없다, 1~5회전에는 있다), `test_title_ignores_confirm_for_guard_ticks`(3: 우승 뒤 제목 첫 11틱의 Z는 무시, 12틱째 Z는 받는다), `test_stage_names_follow_team_stages`(4: `TEAM_STAGES`를 바꿔 끼운 경우에도 마지막 일반 회전 이름이 맞다).
- [ ] **단계 2:** 관련 시험 → 실패.
- [ ] **단계 3:** 구현한다.
- [ ] **단계 4:** flow·labels·screens 시험 전체 → 통과.
- [ ] **단계 5:** 커밋 `fix: 정부대전 보스 이름 띠·보스 회전 문구·제목 첫 틱 확인 키·회전 이름`.

### Task 5 (과제 5): 미룬 사소 ② — 자료·저장 견고함

**Files:**
- Modify: `ministry_fighter/savefile.py`, `ministry_fighter/progress.py`, `ministry_fighter/window.py`(`_open_save`), `ministry_fighter/labels.py`, `ministry_fighter/content.py`, `ministry_fighter/ending.py`, `ministry_fighter/ending_scenes.py`, `ministry_fighter/opening.py`, `tests/test_ministry_fighter_cpu.py`·`tools/dev_ministry_fighter_balance.py`(`JOBS`)
- Test: `tests/test_ministry_fighter_savefile.py`, `tests/test_ministry_fighter_content.py`, `tests/test_ministry_fighter_ending.py`, `tests/test_ministry_fighter_opening.py`, `tests/test_ministry_fighter_window.py`, `tests/test_ministry_fighter_tools.py`

고치는 것:
1. 3단계 '다른 프로그램이 저장 파일을 잠그면 깨진 것으로 본다' → `savefile._classify`가 `PermissionError`를 `"locked"`로, `read`가 `Loaded("locked", None)`. `write`는 지금 `save.json`이 `locked`면 아무 파일도 옮기지 않고 `PermissionError`를 올린다. 창은 `locked`면 `labels.NOTICE_LOCKED = "저장 파일을 다른 프로그램이 쓰고 있어 읽지 못했습니다. 이번에는 저장하지 않고 합니다."` 안내 뒤 저장 없이(`save=None`) 새 게임.
2. 3단계 `level`이 목록인 저장 → `TypeError`가 아니라 `ProgressError`.
3. 엔딩 ⑤ 같은 엔딩이 두 번 든 저장 → 읽을 때 처음 차례만 남긴다.
4. 진화 보스 ② 보스·바탕 일러스트가 없는 자료 → `content`의 보스 읽기가 `ContentError`. ③ 보스가 둘을 넘는 자료 → `ContentError`.
5. 엔딩 ③ 장면 ①의 무대 `cyber`·보스 식별자 박아 둠 → `edition.final_arena`·`edition.bosses`를 쓰고, `load_ending`이 그 값이 없으면 `ContentError`.
6. 오프닝 ③ `opening.json`의 형이 틀림 → `TypeError`가 아니라 `ContentError`. ④ 장면 3이 20틱보다 짧으면 → 읽을 때 `ContentError`(0으로 나누지 않는다).
7. 5단계 ① ⑦ Windows는 프로세스 61개 초과를 거부한다 → 시험·균형 도구의 `JOBS = max(1, min(61, os.cpu_count() or 1))`.

- [ ] **단계 1: 실패하는 시험을 쓴다.** 항목마다 하나: `test_locked_save_is_neither_moved_nor_overwritten`(1: `save.json`을 열어 둔 상태를 `PermissionError`를 내는 대역으로 흉내, `read`가 `locked`, `write`가 올리고 폴더의 파일 이름·내용이 그대로), `test_window_plays_without_saving_when_save_is_locked`(1, 창), `test_level_list_is_a_progress_error`(2), `test_duplicate_endings_count_once`(3), `test_missing_boss_art_is_a_content_error`·`test_more_than_two_bosses_is_a_content_error`(4), `test_ending_uses_edition_final_arena_and_bosses`(5), `test_opening_wrong_types_are_content_errors`·`test_short_scene_three_is_a_content_error`(6), `test_jobs_stay_under_windows_process_limit`(7, `os.cpu_count`를 128로 바꿔 끼움).
- [ ] **단계 2:** 관련 시험 → 실패.
- [ ] **단계 3:** 구현한다.
- [ ] **단계 4:** 바꾼 모듈의 시험 파일 전체 → 통과. `tools/dev_ministry_fighter_bake.py --check` → 0.
- [ ] **단계 5:** 커밋 `fix: 정부대전 잠긴 저장 지키기·옛 저장 모양 검사·자료 검사 빈틈·프로세스 수 상한`.

### Task 6 (과제 6): 앱에 붙이기 — 공용 연결 확장과 주머니 등록

**Files:**
- Modify: `src/ui_mini_apps.py`(`MiniAppSpec`), `src/ui_main.py`(선택형 미니앱 절·`SettingsWindow` 만들기·`reset_succeeded` 연결), `src/ui_settings.py`(`SettingsWindow.__init__`·`_on_reset`), `src/optional_mini_apps.py`, `ministry_fighter/__init__.py`, `ministry_fighter/window.py`
- Test: `tests/test_optional_mini_apps.py`, `tests/test_ministry_fighter_app.py`, 초기화 확인 문구를 보는 설정 시험(있으면 그 파일)

**Interfaces:**
- Produces:
  - `MiniAppSpec.clear_data: Callable[[], None] | None = None` — 초기화 성공 뒤 앱 자기 데이터를 지운다. 창 폐기 뒤 부른다. 실패는 앱이 처리·기록한다. `MiniAppSpec.reset_note: str = ""` — 초기화 확인 문구에 넣을 이름.
  - 창 규약(선택): `discard() -> None` — 저장하지 않고 폐기. 없으면 `shutdown()`.
  - `MainCalendarWindow._discard_optional_mini_apps(*, reset: bool = False)`, `MainCalendarWindow._reset_optional_mini_apps()` — `reset_succeeded`에 연결. 창을 `reset=True`로 폐기한 뒤 `clear_data`가 있는 등록마다 부른다.
  - `SettingsWindow(..., reset_notes: tuple = ())` — 비어 있지 않으면 확인 문구 둘째 줄에 `f"{'·'.join(reset_notes)} 기록도 함께 지워집니다."`.
  - `MinistryFighterWindow.discard()`, `ministry_fighter.APP`(위 '정한 것' 표의 타일 값, `icon_path=resource_root() / "ministry_fighter" / "icon.svg"`, `clear_data`는 `savefile.erase(Path(security.APP_DIR) / savefile.SUBFOLDER)`를 부르고 `OSError`는 종류 이름만 `app_error`에, `reset_note="정부대전 2026 진행"`). 창·`security`는 함수 안에서 import한다(타일을 누르기 전 불러오지 않는다).
  - `optional_mini_apps.OPTIONAL_MINI_APPS = (SCREEN_TEXT_APP, MINISTRY_FIGHTER_APP)`.

- [ ] **단계 1: 실패하는 시험을 쓴다.**
  - `tests/test_optional_mini_apps.py`: 가짜 창에 `discard`를 더한 경우와 없는 경우로 `test_reset_success_discards_without_saving_then_clears_data`(초기화 성공 → `discard`가 불리고 `shutdown`·`cancel_work`는 불리지 않으며, 그 뒤 가짜 `clear_data`가 한 번), `test_reset_success_clears_data_even_if_never_opened`, `test_reset_failure_keeps_data`(초기화 실패 경로에서는 `clear_data`를 부르지 않는다), `test_reset_confirm_lists_registered_notes`(`reset_note`가 문구에 들어가고 등록이 없으면 지금 문구 그대로). 기존 `test_quit_and_reset_success_shut_down_and_delete`의 reset 경우는 `discard`가 없는 가짜 창이면 `shutdown`으로 떨어지는 것으로 고친다.
  - `tests/test_ministry_fighter_app.py`(실제 등록부, 실제 게임 창, 합성 데이터): `test_pocket_has_six_tiles_in_three_rows`(타일 여섯, 높이 `pocket_body_height(6) == 390`, 게임 타일 접근 이름), `test_tile_opens_one_game_window`(두 번 눌러도 창 하나), `test_lock_hides_disables_and_saves_mid_bout`(대전 도중 `_lock` → 숨김·비활성·저장 파일 있음, `_unlock` 뒤 다시 열면 `mode == "paused"`), `test_reset_success_erases_save_and_window_never_writes_again`(대회 진행 저장이 있는 상태에서 초기화 성공 → 게임 저장 폴더가 없고, 폐기된 창에 키를 보내도 파일이 생기지 않음), `test_quit_saves_and_shuts_down`.
- [ ] **단계 2:** `tests/test_optional_mini_apps.py tests/test_ministry_fighter_app.py` → 새 시험 실패.
- [ ] **단계 3:** 구현한다. 등록 줄은 이 과제에서 넣는다(설계 10절 '마지막 단계에 넣는다'의 그 단계다).
- [ ] **단계 4:** `tests/test_optional_mini_apps.py tests/test_ministry_fighter_app.py tests/test_ui_mini_apps.py tests/test_mini_app_icons.py tests/test_screen_text_ui.py tests/test_source_layout.py tests/test_security_scan_rules.py` 와 초기화·설정 다시 읽기 시험(`tests/test_ui_settings_resync.py`, 초기화 확인 문구를 보는 설정 시험) → 통과.
- [ ] **단계 5:** 커밋 `feat: 정부대전 주머니 등록과 선택형 미니앱 초기화 지우기(clear_data·discard·reset_note)`.

### Task 7 (과제 7): 빌드·라이선스·EXE 시나리오

**Files:**
- Modify: `build.spec`, `src/ui_licenses.py`(`license_entries`), `tools/smoke_release.py`(`SCENARIOS`·새 시나리오), `tools/verify.py`(`bundle_check` 또는 새 검사), `tests/test_packaging.py`, `tests/test_release_smoke.py`, 라이선스 창 시험 파일
- Create: `ministry_fighter/licenses/components.json`

**Interfaces:**
- Produces:
  - `build.spec`: `_MINISTRY_FIGHTER = (_SPEC_DIR / "ministry_fighter").is_dir()`, 그때만 datas `('ministry_fighter/data', 'ministry_fighter/data')`, `('ministry_fighter/fonts', 'ministry_fighter/fonts')`, `('ministry_fighter/icon.svg', 'ministry_fighter')`, `('ministry_fighter/licenses', 'ministry_fighter/licenses')`.
  - `ministry_fighter/licenses/components.json`: `[{"id": "neodgm", "name": "Neo둥근모(NeoDunggeunmo)", "version": "v1.600", "license": "SIL OFL 1.1", "description": "정부대전 2026 게임 글꼴입니다. 글꼴 파일을 바꾸지 않고 그대로 넣었습니다.", "sources": ["https://neodgm.dalgona.dev/", "https://github.com/neodgm/neodgm/releases/tag/v1.600"], "files": ["ministry_fighter/fonts/LICENSE.txt", "ministry_fighter/fonts/NOTICE.txt"]}]`.
  - `ui_licenses.license_entries(root)`: 선택형 폴더 `("screen_text", "ministry_fighter")`마다 `root/<폴더>/licenses/components.json`이 있으면 더한다.
  - `smoke_release.SCENARIOS`에 `"ministry_fighter"`: 새 합성 데이터로 EXE를 켜고 처음 설정을 받고 주머니 → `정부대전 2026 실행` 타일 → 창 제목 `정부대전 2026 · 기후노트`가 뜨는지 → 아무 키로 오프닝을 건너뛰고 3초 → 앱을 정상 종료 → 종료 코드 0, `app_error` 로그에 `정부대전` 줄 없음. `ministry_fighter/`가 없으면 `skipped`.
  - EXE 묶음 검사: `ministry_fighter/`가 있으면 EXE 안에 `ministry_fighter/fonts/neodgm.ttf`, `ministry_fighter/data/2026/ending/` WebP 스물셋, `PySide6/plugins/imageformats/qwebp.dll`이 있다(엔딩 그림이 WebP라 플러그인이 빠지면 EXE에서만 엔딩이 검다).

- [ ] **단계 1: 실패하는 시험을 쓴다.** `test_build_spec_bundles_ministry_fighter_only_when_folder_exists`(screen_text 시험을 본떠 폴더 있음·없음 두 경우, 없으면 datas에 `ministry_fighter`가 없다), `test_license_entries_include_neodgm_only_with_game_folder`, `test_ministry_fighter_scenario_is_listed_and_skips_without_folder`, `test_bundle_check_requires_game_files_and_webp_plugin`(가짜 TOC 목록으로 하나씩 빠진 경우 `VerificationFailure`).
- [ ] **단계 2:** `tests/test_packaging.py tests/test_release_smoke.py` 와 라이선스 시험 → 새 시험 실패.
- [ ] **단계 3:** 구현한다. 시나리오의 창 찾기·키 보내기는 `screen_text_scenario`의 UIA 도우미를 쓴다.
- [ ] **단계 4:** 같은 시험 → 통과. `tests/test_packaging.py`의 excludes 대조(`src`·`screen_text`·`ministry_fighter` import와 excludes가 겹치지 않음)가 그대로 통과.
- [ ] **단계 5:** 커밋 `build: 정부대전 자료를 폴더가 있을 때만 묶고 Neo둥근모 고지·EXE 시나리오·묶음 검사`.

### Task 8 (과제 8): 훑어보기 관문 — 문구·그림 전체

**Files:**
- Create: `tools/dev_ministry_fighter_review.py`(개발 도구, EXE에 넣지 않음)
- Create(추적하지 않음): `output/design/ministry-fighter-review-20261117/review.html`
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Produces: `dev_ministry_fighter_review.build(edition_folder: Path, out: Path) -> Path` — 그림을 base64로 넣은 HTML 한 파일.

- [ ] **단계 1: 실패하는 시험을 쓴다.** `test_review_page_lists_every_text_and_picture`: 만든 HTML에 `labels.py`의 모든 문자열 상수, 스무 명·보스 둘의 이름과 기술 이름, 오프닝·엔딩·크레딧의 모든 줄, 대표 일러스트 스물둘·엔딩 그림 스물셋·무대 바탕·아이콘이 하나도 빠짐없이 들어 있다.
- [ ] **단계 2:** 시험 → 실패. 구현 → 통과.
- [ ] **단계 3:** 페이지를 만들어 SendUserFile로 보낸다. 페이지 맨 위에 볼 것을 적는다(설계 2절): 실제 부처 이름이 서열·정책 평가·풍자로 읽히는 곳, 실존 인물 이름·직급, 다치는 묘사, 띄어쓰기·맞춤법, 기관에서 불편해할 그림.
- [ ] **단계 4: 관문.** 사용자가 훑어본 뒤 고칠 것을 받는다. **답을 받기 전에는 과제 9로 가지 않는다.** 고친 것이 있으면 그 자료·문구를 고치고 관련 시험(`labels`·`content`·`ending`·`opening`·`screens`)과 굽기 검사를 다시 돌린다.
- [ ] **단계 5:** 커밋 `feat: 정부대전 훑어보기 도구` + (고친 것이 있으면) `fix: 정부대전 훑어보기 반영(…)`.

### Task 9 (과제 9): 문서

**Files:**
- Create: `docs/MINISTRY_FIGHTER.md`
- Modify: `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/UI_PATTERNS.md`, `docs/TESTING.md`, 설계 14절 상태 줄. 버전 이름이 들어가는 줄(AGENTS.md 현재 버전 줄·`docs/RELEASE_HISTORY.md` 항목)은 과제 10 버전 관문 뒤에 쓴다.

- [ ] **단계 1:** `docs/MINISTRY_FIGHTER.md`: 범위(혼자 20~30분, 3대3, 일곱 판), 저장(위치 `APP_DIR/ministry_fighter/`, 형식, 세대·손상·잠김·더 새로운 판, 초기화 때 지움과 지우기 실패의 남는 위험), 수명 표(설계 10절), 우리 기관·난이도 안내, 개발 도구 목록, 검증(시험 파일·균형 시험 시간·EXE 시나리오), **걷어내기 절차**(폴더 지우기 → `optional_mini_apps.py` 등록 줄 → 시험 묶음 → `release`로 확인).
- [ ] **단계 2:** AGENTS.md: '반드시 보존할 계약'에 정부대전 한 항목(DB·Export·설정 키 불변, 별도 저장 파일·PC 이동 제외·초기화 때 지움, 걷어낼 수 있음, 상세는 `docs/MINISTRY_FIGHTER.md`), 주머니 앱 목록·3줄 여섯 칸, 아이콘 색 목록에 고른 색, `build.spec` 단락(게임 폴더 조건·WebP 플러그인). ARCHITECTURE(모듈 책임·저장 파일), UI_PATTERNS(게임 창 수명·주머니 여섯 칸·초기화 확인 문구), TESTING(게임 시험 묶음·균형 시험 시간·`ministry_fighter` EXE 시나리오).
- [ ] **단계 3:** 문서 링크가 모두 열리는지 확인한다(상대 경로 존재 검사).
- [ ] **단계 4:** 커밋 `docs: 정부대전 계약 문서와 AGENTS·구조·화면·검증 문서 반영`.

### Task 10 (과제 10): full·release·교대 실행·최종 검토

- [ ] **단계 1:** `git merge main`(브랜치로 main을 가져온다. 지금 main은 `1b43bb1` 문서 커밋 하나만 앞서 있다). 충돌이 나면 멈추고 알린다.
- [ ] **단계 2:** Git Bash에서 `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe tools/verify.py full` → `passed`. pytest 단계가 1,500초를 넘었거나 1,800초 한도에 걸렸으면 `tools/verify.py`에서 `full`의 pytest 단계만 `timeout=3600`으로 올리고 그 시험(`tests/test_verify*.py`)을 더한 뒤 다시 돌린다. 실행 ID와 소요를 적는다.
- [ ] **단계 3: 관문(버전).** 최종 검토(새 문맥, 가장 좋은 모델, `cd3e9ef..HEAD`)를 먼저 돌려 치명·중요를 고치고 관련 시험을 다시 돌린다. 그다음 사용자가 게임을 몇 판 해 볼 수 있게 놀이판을 건넨다: 작업 폴더에서 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe tools\dev_ministry_fighter_preview.py`(게임 창만), 또는 PowerShell 일반 빌드 `.\.venv\Scripts\python.exe build_app.py`(작업 폴더 `dist`, 이름은 v4.9 그대로이고 배포 EXE가 아니라고 알린다)로 앱 안에서. 해 본 뒤의 고칠 말과 **버전 이름**을 받는다. **답을 받기 전에는 단계 4로 가지 않는다.** 고칠 말이 있으면 고치고 관련 시험을 돌린다.
- [ ] **단계 4:** 정한 버전으로 `src/app_info.py`의 `APP_VERSION`과 `APP_RELEASE_DATE`(최종 빌드 날), AGENTS.md 현재 버전 줄(DB v19·Export v4 그대로, 바뀐 것은 선택형 미니앱 하나와 공용 연결의 `clear_data`·`discard`·`reset_note`), `docs/RELEASE_HISTORY.md` 항목 머리를 고친다. 버전을 보는 시험(`tests/test_packaging.py`의 버전 정보 등)을 돌리고 커밋한다.
- [ ] **단계 5:** PowerShell에서 `.\.venv\Scripts\python.exe tools/verify.py release` → `passed`(`ministry_fighter` 시나리오·묶음 검사·OpenSSL 검사 포함). EXE 크기·SHA-256을 적는다. 115MB를 넘으면 멈추고 묻는다.
- [ ] **단계 6:** `tools/exe_handoff_check.py --old <main 작업 폴더 dist의 기후노트_v4.9.exe> --new <이번 dist의 새 버전 EXE>` → 서로의 일정 데이터를 그대로 읽는다. 메인 창이 뜨기까지 걸리는 시간을 두 EXE에서 세 번씩 재고, 게임 창을 연 뒤의 메모리를 잰다.
- [ ] **단계 7:** 작업 기록 '5단계 ②' 절(관문 답·실행 ID·EXE 크기와 해시·교대 실행·시작 시간·메모리·남은 사소), 설계 14절 상태 줄, RELEASE_HISTORY 검증 칸을 채우고 커밋한다. 사용자에게 알린다: 끝난 것, 수동 확인 목록(실제 키보드로 대회 한 번, Win+D·혼합 DPI에서 게임 창, 잠금 중 게임), **main 합치기·push는 요청을 기다린다.**

# 「정부대전 2026」 3단계 구현 계획: 대회(3대3·다섯 판·저장·멈춤 메뉴·연습)

> **상태(2026-11-14):** 과제 1~10 구현, 최종 검토 수정(`db4e976`), `full` 통과(`20261113-235319-bc8f430179`). 결승 보정은 사용자 결정으로 +5%p만으로 줄였다. 사용자 확인 대기. 계획과 달라진 것과 숫자는 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '3단계'.
>
> **작업자에게:** 이 계획은 superpowers:executing-plans(이 세션에서 직접 구현, 사용자가 정해 온 방식) 또는 superpowers:subagent-driven-development로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다.

**목표:** 제목 화면에서 세 명으로 팀을 짜 다섯 상대(마지막은 결승 '예산 심의')와 3대3으로 겨루는 대회를 끝까지 치르게 한다. 창을 닫았다 열어도 겨루던 상대부터 이어 한다. 연습 방과 멈춤 메뉴를 갖춘다. 맨 먼저 판 길이를 대회에 맞추고 국방부 컴퓨터의 약점을 고친다.

**구조:** 3대3 진행(`team.py`)·대회(`tournament.py`)·저장 내용(`progress.py`)·저장 파일(`savefile.py`)·화면 흐름(`flow.py`)·화면 배치(`screens.py`)를 모두 Qt 없이 만든다. 앱 창(`window.py`)은 키·타이머·수명·파일 쓰기만 맡고 흐름은 `flow.Game`에 맡긴다. 브라우저 확인판도 같은 `Game`과 같은 배치 목록을 쓴다(상태 표시 A안의 `hud.py`와 같은 방식).

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [`docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`](../specs/2026-11-12-ministry-fighter-design.md) 3절(흐름), 4절(3대3·컴퓨터 상대), 9절(저장), 10절 '수명', 11절, 12절, 14절 3단계. 앞 단계 결과와 미룬 지적은 [작업 기록](../../work/2026-11-13-ministry-fighter.md).

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 판 길이 | 체력 100 → **300**(두 캐릭터 같게), 한 판 60초는 그대로. 기력은 맞힌 피해를 **상대 최대 체력에 대한 비율**로 번다(체력 100이면 지금과 같은 양). 붉은 꼬리는 틱마다 최대 체력의 1%씩 준다 | 지금 수치로 잰 한 판(보통 컴퓨터끼리 16판): 체력 100은 15.3초, 200은 32.7초, 300은 48.8초(시간 끝 1/16). 300이면 3대3 한 겨루기가 약 3분, 다섯 번이면 15분 남짓에 진 판의 재도전이 더해진다. 피해를 줄이면 3·4 같은 작은 정수가 뭉개진다 |
| 국방부 컴퓨터 목표 | **사용자 결정**(2026-11-13): 기후부 컴퓨터 수준. 아무 단추나 누르는 사람이 이기는 판이 캐릭터마다 쉬움 85% 이상, 보통 25~55%, 어려움 10% 이하. 제자리 점프 + 내려치기에 어려움이 10판 중 1판 이하로 진다. 보통 컴퓨터끼리는 두 캐릭터가 40~60% | 체력 300에서 다시 잰 지금 값(캐릭터마다 10판): 보통 국방부 10판 모두 짐, 어려움 3판 짐. 보통끼리 20판에서 기후부 16 대 국방부 4 |
| 고치는 순서 | ① 컴퓨터 판단(캐릭터 이름을 보지 않는 일반 규칙) ② 국방부 수치(틱·피해·전진·무적·그림 안의 타격 범위) ③ 기후부 수치는 마지막에만. **국방부 그림(겉모습·자세)은 바꾸지 않는다** | 국방부 겉모습은 2026-11-13 승인(설계 13절: 승인 뒤 임의로 바꾸지 않는다). 기후부 수치는 사용자가 해 본 값이다 |
| 결승 컴퓨터 | 같은 난이도에 `cpu.boosted`를 씌운다: 늦음 3/4(최소 2틱), 막기·치기·특수기·맞받아치기 +10%p(최대 95), 쉬는 틱 3/4. 쉬움 결승도 아무 단추나 누르는 사람이 60% 이상 이긴다. (구현 뒤 2026-11-14 사용자 결정으로 +5%p만 남겼다. 작업 기록 '결승 보정 줄이기') | 설계 4절: 결승은 컴퓨터가 더 잘 싸우게 해서 세게 만들고, 능력치는 올리지 않는다 |
| 3대3 | 진 쪽은 다음 사람이 나온다. 무승부(둘 다 지침, 시간 끝에 체력이 같음)면 둘 다 나간다. 이긴 사람은 최대 체력의 1/5을 되찾는다(최대를 넘지 않음). 기력은 팀이 이어 받는다(그 팀의 다음 사람에게). 판이 끝나고 2초(120틱) 뒤 다음 판이고, 새로 나온 사람만 등장 동작을 한다. 양쪽이 같은 판에서 마지막 사람을 잃으면 그 겨루기는 무승부이고 진 것처럼 다시 겨룬다 | 설계 4절 '체력을 조금 되찾고', 18절(되찾는 양은 만드는 사람이 정한다) |
| 팀 | 3명, 첫째가 주장. 명단이 3명 이상이면 한 팀에 같은 캐릭터를 넣지 못한다. 지금(2명)은 넣을 수 있다. 팀 안의 사람은 캐릭터가 아니라 **자리 번호**로 가른다 | 설계 14절 3단계: 캐릭터가 모자란 동안은 있는 캐릭터로 팀을 채운다 |
| 상대 팀 | 1~4번째: 결승 주장 후보를 뺀 명단에서 내 팀에 없는 캐릭터를 섞어, 한 대회 안에서 겹치지 않게 뽑는다. 모자라면 명단 전체로 다시 채우고, 그래도 모자라면 한 팀 안에서도 겹친다. 5번째(결승): `edition.json`의 `final_captains`(`["budget", "finance"]`, 기획예산처·재정경제부) 가운데 내 팀에 없는 첫 캐릭터가 주장, 남은 후보가 있으면 둘째, 나머지는 같은 뽑기로. 후보가 명단에 없으면(지금) 결승도 같은 뽑기이고 이름표는 '결승'만 | 설계 3절. 기획예산처·재정경제부는 4단계에 만든다. 식별자는 이름과 무관한 고정 값이라(설계 6절) 지금 정해 둔다 |
| 대진 이름 | `1회전`~`4회전`, 결승 주장이 후보 캐릭터면 `결승 · 예산 심의`, 아니면 `결승` | 설계 4절: '예산 심의' 연출은 가볍게. 대사는 5단계 훑어보기 전이라 넣지 않는다 |
| 지면 | 같은 상대와 다시 겨룬다. 결과 화면에 `다시 겨루기`·`순서 바꾸기`·`그만두기`(제목으로 가고 진행은 남는다) | 설계 3절 |
| 난이도 | 제목 메뉴의 `난이도 보통` 줄과 대회 중 멈춤 메뉴(지금 판에 바로 적용). 저장한다 | 설계 3절 |
| 저장 | `<앱 데이터>/ministry_fighter/save.json` + 직전 세대 `save.bak.json`. 「미르내의 전설」 `river_game/savefile.py`와 같은 규칙(판 번호 1, `sha256` 확인값, 임시 파일 바꿔치기, 읽지 못한 것은 지우지 않고 이름을 바꿔 남김). 내용은 `{"edition": 2026, "level", "home": null, "endings": [], "tournament": null 또는 {team, opponents, stage}}`(`home`·`endings`는 5단계에서 채운다). 저장 시점: 대회 시작(팀 확정)·겨루기 결과·순서 바꾸기·난이도 바꾸기·우승(대회를 비운다)·숨김·잠금·종료(`cancel_work`). 대전 도중의 체력·위치는 저장하지 않는다 | 설계 9절 |
| 저장 읽기 | 창을 처음 열 때 한 번. 더 새로운 판이면 안내만 보이고 아무것도 쓰지 않는다. 읽지 못하면 안내 + `Z 새로 시작`(옛 파일은 이름만 바꿔 남긴다). 저장한 대회의 캐릭터가 명단에 없거나 판 연도가 다르면 대회만 버리고 난이도는 이어 간다 | 설계 9절 |
| 연습 | 제목 → 연습 → 캐릭터 하나 → 같은 캐릭터가 가만히 선 방. 시간이 없고(시계 `∞`) 체력은 1 밑으로 내려가지 않는다. 두 사람이 1초(60틱) 동안 아무도 맞지 않고 서 있으면 두 사람 체력과 내 기력이 가득 찬다. 멈춤 메뉴: 계속하기·기술표·`상대 가만히`(가만히→앉기→막기→점프→번갈아 치기)·제목으로 | 설계 3절 |
| 자유 대전 | 지금의 1대1(연습 상대·컴퓨터 상대)은 개발 미리보기 전용으로 남긴다(`start="match"`). 배포 창은 늘 제목에서 시작한다 | 기존 시험과 미리보기 명령을 살린다 |
| 화면 생김새 | 과제 2에서 제목·팀 짜기·대진 소개·결과·우승의 시안(실제 그림 위 2~3안)을 보이고 사용자가 고른 안으로 과제 8에서 만든다 | 사용자: 상태 표시가 "너무 꾸져"(2026-11-13). 화면을 보고 고르게 한다 |
| 구조 | 화면 흐름(`flow.Game`)과 배치(`screens.layers`)도 Qt 없이 둔다. 앱 창은 키·타이머·수명·파일 쓰기만 | 사용자는 원격에서 브라우저 확인판으로 해 본다. 흐름을 두 번 만들지 않는다 |
| 이번에 넣지 않는 것 | 우리 기관 고르기, 엔딩·엔딩 모음, 무대 그림, 캐릭터 20명, 주머니 등록·아이콘, 초기화 성공 때 저장 지우기 연결(5단계에서 공용 연결이 `savefile.erase`를 부른다), 2인 대전, 대사 | 설계 14절 |

## 전체 제약

- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. 게임이 쓰는 파일은 `<앱 데이터>/ministry_fighter/` 안의 `save.json`·`save.bak.json`·`save.tmp`·`save.corrupt-<n>.json`뿐이다(시험으로 고정).
- `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`를 고치지 않는다(등록 줄은 5단계).
- `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new` 금지(확인값은 `hashlib.sha256`). 문자열 변수 이름을 `ip`로 끝내지 않는다. `bare except` 금지, 파일은 `with open`. `ministry_fighter/`에 손으로 만든 난수 생성기를 두지 않는다.
- Qt 없는 모듈(`inputs`·`content`·`fighter`·`match`·`controllers`·`cpu`·`labels`·`hud`·`team`·`tournament`·`progress`·`savefile`·`flow`·`screens`)은 PySide6·시계·`security`·DB를 쓰지 않는다. 파일을 쓰는 것은 `savefile`뿐이다. 난수는 주입한 주사위만 쓴다. 같은 입력·같은 주사위면 같은 결과다.
- 키 세 개 이상을 동시에 눌러야 나가는 기술은 만들지 않는다. 고유 기술 수(특수기 3·필살기 1)는 그대로다.
- **기후부·국방부의 승인된 그림을 바꾸지 않는다**: 시안 대조(`test_qt_port_matches_the_approved_mockup`), 1단계 기본기 도트(`stage1_normals.png`), `tools/dev_ministry_fighter_bake.py --check`가 계속 통과해야 한다.
- 피·상처·실제 무기·정부 상징·기관 로고·계급장·실존 인물 없음. 캐릭터에 사람 이름·직급 없음. 새 화면 문구는 `labels.py`에 모은다(상태 표시 글은 지금처럼 `hud.py`. 5단계 훑어보기는 이 두 파일을 본다).
- 모든 실행·테스트는 합성 데이터 폴더(`app_dir` 고정물, 미리보기 도구)에서 한다. 인터프리터는 main 작업 폴더의 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`). ffmpeg는 `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`.
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **닫기·숨김·잠금 뒤 이어 하기**: 겨루기 도중(둘째 판)에 닫으면 그 상대의 첫 판부터, 결과가 정해진 뒤에 닫으면 다음 상대부터 이어진다. 폐기한 창은 그 뒤 저장 파일을 다시 만들지 않는다(과제 9).
2. **판 끝에 누르던 단추가 다음 화면을 건너뛴다**: 마지막 타격에 이어 누른 Z가 결과 화면의 첫 줄을 바로 고르면 안 되고(45틱), 대진 소개도 30틱 전에는 건너뛰지 않는다. 싸우며 누르고 있던 키도 화면 입력이 아니다(과제 6).
3. **같은 캐릭터가 둘 든 팀**(지금 명단은 2명): 순서 바꾸기·팀 표·얼굴 칸이 자리 번호로 갈려야 한다. 캐릭터로 가르면 같은 캐릭터 둘이 한 칸으로 합쳐진다(과제 3·6·8).
4. **저장이 안 되는 PC**: 쓰기가 실패해도 게임은 이어지고 아래 띠에 알린 뒤 다음 저장 시점에 다시 쓴다. 읽지 못한 파일은 지우지 않는다(과제 5·6·9).
5. **대회 도중 난이도 바꾸기와 결승 보정**: 지금 판, 그 겨루기의 다음 판, 저장에 모두 적용되고 결승 세 사람 모두 보정을 받는다(과제 6).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `ministry_fighter/match.py`·`fighter.py` | 기력 비율(과제 1), 시작 체력·기력·등장 고르기(과제 3), 연습 판(과제 7) |
| `ministry_fighter/cpu.py` | 판단 개선·`boosted`·`Cpu(final=)`(과제 1), 새 판이면 스스로 잊기(과제 3) |
| `ministry_fighter/hud.py` | 꼬리 속도(과제 1), `∞`(과제 7), 팀 표·`again`·`Box.alpha`·`Figure`(과제 8) |
| `ministry_fighter/content.py`, `data/2026/edition.json` | `final_captains`(과제 4) |
| `ministry_fighter/data/2026/characters/climate.json`·`defense.json` | 체력 300, 국방부 수치(과제 1) |
| `ministry_fighter/team.py`(새) | `TeamBout`(과제 3) |
| `ministry_fighter/tournament.py`·`progress.py`(새) | 대회와 저장 내용(과제 4) |
| `ministry_fighter/savefile.py`(새) | 저장 파일(과제 5) |
| `ministry_fighter/flow.py`(새) | `Game` 화면 흐름(과제 6·7) |
| `ministry_fighter/screens.py`(새), `render.py` | 화면 배치와 칠하기(과제 8) |
| `ministry_fighter/labels.py` | 대진 이름(과제 4), 메뉴·화면 문구(과제 6·7·8) |
| `ministry_fighter/window.py` | `Game`에 맡기기, 저장 폴더·읽기·쓰기(과제 9) |
| `tools/dev_ministry_fighter_balance.py` | 판 길이·결승 표(과제 1), 겨루기 시간(과제 3), 대회 시간 어림(과제 10) |
| `tools/dev_ministry_fighter_preview.py` | `--start title|match`(과제 9) |
| `tools/dev_ministry_fighter_reel.py` | `--tour` 대회 흐름 녹화(과제 10) |
| `tests/test_ministry_fighter_*.py`(`team`·`tournament`·`savefile`·`flow`·`screens` 새 파일) | 과제마다 |
| `output/design/ministry-fighter-screens-20261113/`(추적하지 않음) | 화면 시안(과제 2) |
| `output/design/ministry-fighter-20261113/web/`(추적하지 않음) | 브라우저 확인판(과제 10) |

---

### 과제 1: 판 길이·국방부 컴퓨터·결승 보정 (사용자가 정한 첫 과제)

**파일:** 고치기 `ministry_fighter/match.py`(`_reward`), `hud.py`(`_trail`), `cpu.py`, `data/2026/characters/climate.json`·`defense.json`, `tools/dev_ministry_fighter_balance.py`, `tests/test_ministry_fighter_{cpu,tools,match,fighter,hud,render,window,content}.py`.

**내놓는 것:**
- `Match._reward`: 막히지 않으면 공격자가 `damage * 150 // H`, 막히면 `damage * 50 // H`, 맞은 쪽은 `damage * 100 // H`를 번다(`H`는 맞은 쪽 `stats.health`). `H == 100`이면 지금 값과 같다.
- `hud`: 붉은 꼬리는 틱마다 `max(1, 최대 체력 // 100)`씩 준다(`TRAIL_SPEED`를 이 뜻으로 바꾼다).
- 두 캐릭터 `stats.health` 300.
- `cpu.boosted(level: Level) -> Level`: 위 '결승 컴퓨터' 줄의 값. `cpu.Cpu(level: str = "normal", dice=None, *, final: bool = False)`, 읽기 전용 `final` 속성. `level`을 바꿔도 `final`이면 보정이 이어진다.
- 균형 도구: `round_lengths(level: str, matches: int, seed: int = 0) -> tuple[float, int]`(평균 초, 시간 끝 판 수, 자리 반씩), `masher_wins_by_cpu(level, matches, seed=0, *, final: bool = False)`. `main`이 표 셋을 찍는다: ① 아무 단추 대 컴퓨터(쉬움·쉬움 결승·보통·어려움, 캐릭터별) ② 보통 컴퓨터끼리 ③ 보통 컴퓨터끼리 한 판 길이.
- 컴퓨터 판단과 국방부 수치를 위 목표까지 맞춘다(위 '고치는 순서'). 맞추며 돌리는 명령: `PY tools/dev_ministry_fighter_balance.py --matches 40`.

- [ ] 실패하는 시험 쓰기(씨앗 고정):
  - `test_rounds_last_about_fifty_seconds_at_normal`: `balance.round_lengths("normal", 12, 0)`의 평균이 40~55초, 시간 끝이 3판 이하.
  - `masher_wins` 고정물에 `"easy_final"`(쉬움 + `final=True`)을 더하고 기준을 캐릭터마다(40판): 쉬움 34판 이상, 쉬움 결승 24판 이상, 보통 10~22판, 어려움 4판 이하, 그리고 쉬움 ≥ 쉬움 결승 ≥ 보통 ≥ 어려움.
  - `test_two_characters_are_even_at_normal`: 96판에서 국방부 38~58승(40~60%).
  - `test_jumping_in_place_with_a_heavy_does_not_beat_hard`: 두 캐릭터 모두 1판 이하(`limit` 표를 없앤다).
  - `test_reward_is_a_share_of_the_defenders_health`: 체력 100인 사본에서 피해 4를 맞히면 공격자 기력 6·맞은 쪽 4, 체력 300 사본에서 피해 12를 맞혀도 같다. 막히면 2.
  - `test_boosted_is_quicker_and_steadier`(세 난이도, 맞춘 뒤의 `LEVELS` 값으로): `reaction == max(2, 원래 * 3 // 4)`, `block`·`attack`·`special`·`anti_air`는 `min(95, 원래 + 10)`, `rest`는 두 값 모두 `* 3 // 4`, `combo`·`meter`는 그대로. `Cpu("easy", final=True)`의 `level`을 `"hard"`로 바꿔도 `final`이고 보정된 값을 쓴다.
  - `test_trail_shrinks_one_percent_of_the_bar_each_tick`: 최대 체력 300에서 맞은 지 30틱 뒤부터 틱마다 3씩 준다.
  - 기존 시험의 '가득 찬 체력 100'과 그 차이 값(96, 100 - 24 등)은 `stats.health`를 기준으로 바꾼다(피해 값은 그대로). 체력 절반·일부를 넣는 HUD·그림 시험은 최대 체력에 대한 같은 비율로 넣는다. 내용 시험의 `(100, 20, 16)`은 `(300, 20, 16)`.
  - 도구 시험 `test_balance_tool_prints_three_tables`(`--matches 2`): ①·②·③ 머리말이 다 찍힌다.
- [ ] 실패 확인(보통 국방부, 판 길이, 보정 함수 없음) → 기력 비율·체력·꼬리·`boosted` 구현 → 균형 도구로 판단·수치 맞추기 → `PY -m pytest tests/test_ministry_fighter_*.py -q` 통과(파일 이름을 모두 적는다). `test_ministry_fighter_cpu.py`가 60초를 넘으면 씨앗 수를 줄이고 기준은 같은 비율로 둔다. `PY tools/dev_ministry_fighter_bake.py --check` 통과(그림 그대로).
- [ ] 커밋 `fix: 정부대전 판 길이(체력 300)·국방부 컴퓨터·결승 보정`. 최종 표 셋은 과제 10에서 작업 기록에 옮긴다.

### 과제 2: 새 화면의 시안 (사용자가 고른다)

**파일:** 만들기 `output/design/ministry-fighter-screens-20261113/`(추적하지 않음: 그리는 스크립트와 PNG). 저장소 코드는 바꾸지 않는다. 고른 뒤 설계 문서 7절·16절.

**내놓는 것:**
- 구운 시트의 실제 그림 위에 224×126 도트로 그리고 4배로 키운 PNG. 화면은 제목, 팀 짜기(20칸 자리: 지금 있는 두 사람 + 4단계에 채울 빈 자리, 고른 순서 1·2·3과 주장 표시), 대진 소개(1회전·결승 · 예산 심의), 결과(이김 / 짐과 세 줄 메뉴), 우승이다.
- 배치가 서로 다른 세 안(A·B·C)을 상태 표시 A안의 색(`hud.INK`·`FRAME_LIGHT`·`FRAME_DARK`·`PLATE`·`GOLD`)과 어울리게 그린다. 기존 게임 화면을 따라 그리지 않는다(설계 2절). 글자는 맑은 고딕.
- 안마다 한 장(화면을 세로로 쌓음)과 세 안을 나란히 놓은 한 장.

- [ ] 시안을 그리고 사용자에게 보내 화면 결과별 선택지로 묻는다. 기다리는 동안 과제 3부터 진행한다.
- [ ] 고른 안과 고친 점을 설계 7절('화면')·16절에 적는다. 커밋 `docs: 정부대전 3단계 화면 시안 결정`.

### 과제 3: 3대3 한 겨루기 (`team.py`)

**파일:** 만들기 `ministry_fighter/team.py`, `tests/test_ministry_fighter_team.py`. 고치기 `match.py`, `fighter.py`, `cpu.py`, `tools/dev_ministry_fighter_balance.py`, `tests/test_ministry_fighter_{match,cpu}.py`.

**쓰는 것:** 과제 1의 체력 300.

**내놓는 것:**
- `Fighter(character, x, facing, *, intro: bool = False, health: int | None = None, meter: int = 0)`: `health`가 없으면 최대 체력.
- `Match(left, right, *, round_ticks: int = 3600, intro: bool | tuple[bool, bool] = True, health: tuple = (None, None), meter: tuple = (0, 0))`. `intro`가 짝이면 그쪽만 등장 동작을 하고, 하나라도 있으면 `phase`는 `"intro"`로 시작한다. 등장하지 않는 사람은 그동안 서 있다.
- `Cpu.frame`이 지난번과 다른 `Match`를 받으면 `reset()`하고 그 판을 기억한다(한 겨루기에 컴퓨터 하나를 쓴다).
- `team.TEAM_SIZE = 3`, `team.ROUND_GAP = 120`, `team.RECOVER_SHARE = 5`.
- `team.TeamBout(characters: dict, teams: tuple[tuple[str, ...], tuple[str, ...]], *, round_ticks: int = 3600)`:
  - `match: Match`(지금 판), `round: int`(0부터), `slots: tuple[int, int]`(양쪽 지금 사람의 자리 번호), `finished: bool`, `result: str | None`(`"left"`·`"right"`·`"draw"`, 끝났을 때만).
  - `step(left_frame, right_frame) -> None`: 지금 판을 한 틱 돌린다. 판이 `"over"`가 된 뒤 `ROUND_GAP`틱이 지나면 다음 판을 만들거나 끝낸다(위 '3대3' 줄의 규칙). 끝난 뒤에는 아무것도 하지 않는다.
  - `marks(side: int) -> tuple[bool, ...]`: 자리마다 아직 나갈 수 있는가(지금 싸우는 사람 포함).
- 균형 도구: `bout_ticks(level: str, bouts: int, seed: int = 0) -> list[int]`(보통 컴퓨터끼리, 팀은 씨앗으로 섞은 두 캐릭터, 첫 등장부터 끝까지의 틱).

- [ ] 실패하는 시험 쓰기(판을 끝내려면 맞은 쪽 체력을 0으로 두고 한 틱 돌린 뒤 `ROUND_GAP`틱):
  - `test_the_loser_is_replaced_and_the_winner_stays`: 팀 `("climate", "defense", "climate")` 대 `("defense", "climate", "defense")`. 오른쪽이 지면 `round == 1`, `slots == (0, 1)`, 오른쪽 사람이 기후부.
  - `test_the_winner_recovers_a_fifth_of_its_health`: 이긴 사람이 체력 100으로 끝내면 다음 판 160, 280으로 끝내면 300.
  - `test_meter_carries_over_for_both_teams`: 끝날 때 기력 70·30이면 다음 판도 70·30(진 쪽의 다음 사람이 30).
  - `test_only_the_newcomer_plays_its_intro`: 다음 판 `phase == "intro"`, 오른쪽만 `state == "intro"`.
  - `test_the_next_round_waits_two_seconds`: 끝난 뒤 `ROUND_GAP - 1`틱까지는 같은 `Match`.
  - `test_a_drawn_round_sends_both_out`, `test_the_bout_ends_when_a_team_runs_out`(결과 `"left"`, `marks(1) == (False, False, False)`, 그 뒤 `step`이 아무것도 바꾸지 않음), `test_both_teams_running_out_together_is_a_drawn_bout`.
  - `test_marks_follow_the_slots_even_with_repeated_characters`: 팀 `("climate", "climate", "defense")`의 첫 사람이 지면 `marks(0) == (False, True, True)`.
  - `test_starting_health_meter_and_one_sided_intro`(`test_ministry_fighter_match.py`): `Match(..., health=(120, None), meter=(40, 0), intro=(False, True))`.
  - `test_cpu_forgets_its_plan_when_a_new_round_starts`(`test_ministry_fighter_cpu.py`): 계획 도중 새 `Match`를 넘기면 그 틱에 `busy`가 거짓에서 다시 시작한다.
  - `test_a_normal_bout_takes_two_and_a_half_to_four_minutes`: `balance.bout_ticks("normal", 8, 0)`의 평균이 9,000~14,400틱. 벗어나면 `RECOVER_SHARE`를 고친다(체력은 과제 1 값 그대로).
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_team.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_cpu.py -q` 통과.
- [ ] 커밋 `feat: 정부대전 3대3 한 겨루기(이어 싸우기·체력 되찾기·팀 기력)`.

### 과제 4: 대회와 저장 내용 (`tournament.py`·`progress.py`)

**파일:** 만들기 `ministry_fighter/tournament.py`, `ministry_fighter/progress.py`, `tests/test_ministry_fighter_tournament.py`. 고치기 `content.py`, `data/2026/edition.json`, `labels.py`, `tests/test_ministry_fighter_{content,labels}.py`.

**쓰는 것:** `team.TEAM_SIZE`, `cpu.LEVELS`(난이도 이름 검사).

**내놓는 것:**
- `content.Edition(year, title, characters, effects, final_captains: tuple[str, ...] = ())`. `edition.json`에 `"final_captains": ["budget", "finance"]`. 겹치지 않는 빈 아닌 문자열 목록이어야 하고(아니면 `"edition.json: 결승 주장 후보(final_captains)가 맞지 않습니다"`), 명단에 아직 없어도 된다(4단계에서 넣는다).
- `tournament.STAGES = 5`. `tournament.Tournament`(frozen dataclass): `team: tuple[str, ...]`, `opponents: tuple[tuple[str, ...], ...]`, `stage: int = 0`. `opponent -> tuple[str, ...]`, `is_final -> bool`(`stage == STAGES - 1`), `finished -> bool`(`stage >= STAGES`), `won() -> Tournament`(`stage + 1`), `reordered(order: tuple[int, ...]) -> Tournament`(자리 번호의 순열만 받고 아니면 `ValueError`).
- `tournament.repeats_allowed(roster: tuple[str, ...]) -> bool`: `len(roster) < TEAM_SIZE`.
- `tournament.new_tournament(roster: tuple[str, ...], final_captains: tuple[str, ...], team: tuple[str, ...], dice) -> Tournament`: 팀 크기가 3이 아니거나, 명단에 없는 캐릭터거나, 겹침을 허용하지 않는데 겹치면 `ValueError`. 뽑기는 위 '상대 팀' 줄대로. 섞기는 `dice.randbelow`로 하는 피셔-예이츠.
- `tournament.themed_final(t: Tournament, final_captains: tuple[str, ...]) -> bool`: 결승 팀 주장이 후보 캐릭터인가.
- `tournament.TournamentError(ValueError)`, `tournament.to_dict(t) -> dict`(`{"team": [...], "opponents": [[...] × 5], "stage": n}`), `tournament.from_dict(raw) -> Tournament`(모양만 본다: 팀 3명, 상대 5팀 × 3명, `0 <= stage < STAGES`, 모두 문자열).
- `progress.Progress`(frozen dataclass): `level: str = "normal"`, `home: str | None = None`, `endings: tuple[str, ...] = ()`, `tournament: Tournament | None = None`. `progress.ProgressError(ValueError)`, `progress.to_dict(p: Progress, year: int) -> dict`, `progress.from_dict(raw, roster: tuple[str, ...], year: int) -> tuple[Progress, bool]`: 모양이 틀리면 `ProgressError`, 대회의 캐릭터가 명단에 없거나 `edition`이 `year`와 다르면 대회만 버리고 둘째 값이 `True`.
- `labels.stage_name(stage: int, themed: bool) -> str`: `"1회전"`~`"4회전"`, `"결승 · 예산 심의"`(themed), `"결승"`.

- [ ] 실패하는 시험 쓰기(가짜 명단은 문자열 식별자만 쓴다):
  - `test_a_full_roster_gives_five_teams_without_repeats`: 20명(후보 둘 포함), 팀 `("a", "b", "c")` → 상대 15명이 모두 다르고 내 팀과 겹치지 않으며 결승은 `("budget", "finance", …)`.
  - `test_picking_the_budget_office_makes_finance_the_final_captain`: 내 팀에 `budget`이 있으면 결승 주장 `finance`이고 `budget`은 어디에도 다시 나오지 않는다. 둘 다 내 팀에 있으면 결승은 같은 뽑기이고 `themed_final`이 거짓.
  - `test_without_its_captains_the_final_is_drawn_like_the_others`: 지금 명단 `("climate", "defense")`.
  - `test_a_small_roster_repeats_only_when_it_must`: 명단 2명이면 상대 팀마다 두 캐릭터가 다 들어 있다(한 사람만 겹친다).
  - `test_same_dice_gives_the_same_draw`(같은 씨앗 같음, 씨앗 다섯 가운데 둘 이상 다름).
  - `test_team_rules`(매개변수화): 2명·4명, 명단에 없는 식별자는 `ValueError`, 겹침은 명단 3명 이상이면 `ValueError`이고 2명이면 받는다.
  - `test_wins_move_through_five_stages`: 네 번 이기면 `is_final`, 다섯 번이면 `finished`.
  - `test_reordering_keeps_the_members`: `reordered((2, 0, 1))`, `(0, 0, 1)`·`(0, 1)`은 `ValueError`.
  - `test_progress_round_trip`(대회 있음·없음), `test_progress_rejects_bad_shapes`(매개변수화: 난이도 `"x"`, `endings`가 문자열, `stage` 5, 상대 4팀, 팀 2명, `tournament`가 목록 → `ProgressError`), `test_unknown_characters_or_another_year_drop_only_the_tournament`.
  - 내용: `test_final_captains_are_read_and_checked`(겹침·빈 문자열·목록 아님은 문제). 대진 이름: `test_stage_names`.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_labels.py -q` 통과.
- [ ] 커밋 `feat: 정부대전 대회 진행(다섯 상대·결승 '예산 심의')과 저장 내용`.

### 과제 5: 저장 파일 (`savefile.py`)

**파일:** 만들기 `ministry_fighter/savefile.py`, `tests/test_ministry_fighter_savefile.py`.

**내놓는 것:** `river_game/savefile.py`(river-game 작업 폴더)와 같은 뜻의 함수에 이 게임의 이름: `SAVE_VERSION = 1`, `SUBFOLDER = "ministry_fighter"`, `MAIN_NAME, BACKUP_NAME, TEMP_NAME = "save.json", "save.bak.json", "save.tmp"`, `Loaded(status, data)`(`"none"`·`"ok"`·`"recovered"`·`"unreadable"`·`"newer"`), `write(folder, data) -> None`(실패하면 `OSError`), `read(folder) -> Loaded`(아무것도 쓰거나 옮기지 않는다), `quarantine(folder) -> list[Path]`, `erase(folder) -> None`(이 게임의 파일만 지우고 빈 폴더면 폴더도).

- [ ] 실패하는 시험 쓰기(`tmp_path`):
  - 왕복, 두 번째 쓰기 뒤 첫 내용이 `save.bak.json`, 본 파일이 깨지고 보관본이 온전하면 `"recovered"`, 둘 다 깨지면 `"unreadable"`이고 `read`가 파일을 바꾸지 않는다, 판 번호가 더 크면 `"newer"`, 확인값이 다르면 깨진 것, 깨진 본 파일 위에 쓰면 그것은 `save.corrupt-1.json`으로 가고 보관본은 그대로, `os.replace`가 실패하는 쓰기는 `OSError`이고 앞 저장이 남는다, `quarantine`은 이름만 바꾼다, `erase`는 게임 파일만 지우고 다른 파일이 있으면 폴더를 남긴다, 중간에서 잘린 파일·너무 깊은 중첩·UTF-8이 아닌 바이트도 예외 없이 `"unreadable"`.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_savefile.py tests/test_security_scan_rules.py tests/test_packaging.py -q` 통과.
- [ ] 커밋 `feat: 정부대전 저장 파일(두 세대·확인값·읽지 못한 파일 보관)`.

### 과제 6: 화면 흐름 — 대회 (`flow.py`)

**파일:** 만들기 `ministry_fighter/flow.py`, `tests/test_ministry_fighter_flow.py`. 고치기 `labels.py`.

**쓰는 것:** `team.TeamBout`, `tournament.*`, `progress.*`, `cpu.Cpu(final=)`, `inputs.KeyState`.

**내놓는 것:**
- 상수: `VERSUS_TICKS = 180`, `SKIP_AFTER = 30`, `RESULT_DELAY = 45`, `PICK_COLUMNS = 5`.
- `flow.Pick`(dataclass): `purpose: str`(`"team"`·`"order"`·`"practice"`), `entries: tuple[str, ...]`, `count: int`, `consume: bool`(고른 칸을 다시 못 고름), `cursor: int = 0`, `chosen: list[int]`(고른 칸 번호 순서).
- `flow.Game(edition, progress: Progress | None = None, *, dice=None, save=None, notice: str | None = None, on_fresh=None, autoplay=None)`:
  - `save`는 `Callable[[dict], bool]`이고 `progress.to_dict(progress, edition.year)`를 받는다(없으면 저장하지 않는다. 브라우저 확인판). `notice`가 있으면 안내 화면으로 시작하고, `on_fresh`(`Callable[[], bool]`)가 있으면 Z로 그것을 불러 참이면 새 `Progress()`로 제목에 간다(거짓이면 `labels.NOTICE_KEEP_FAILED`). `edition`이 None이면 `notice`가 있어야 하고 그 화면에 머문다(자료를 읽지 못한 창). `autoplay`는 개발 도구·시험용: 있으면 대전에서 내 쪽 입력을 그 조종기(`frame(match, side)`)가 낸다.
  - 속성: `mode`(`title`·`confirm_new`·`pick`·`versus`·`fight`·`paused`·`movelist`·`result`·`champion`·`notice`), `kind`(지금 하고 있는 것: `"tour"`·`"practice"`·`"free"`·None), `progress`, `bout: TeamBout | None`, `match`(지금 판 또는 None), `keys: KeyState`, `opponent`(오른쪽 조종기), `pick: Pick | None`, `menu_index`, `clock`(지금 화면이 된 뒤의 틱), `result`(마지막 겨루기 결과 `"win"`·`"loss"`·`"draw"`), `last_frame`(이번 틱 내 입력).
  - 메서드: `menu_labels() -> list[str]`, `key_down(action: str)`, `key_up(action: str)`, `lose_focus()`(눌린 키를 모두 잊고 싸우는 중이면 멈춤), `tick()`, `save_now() -> bool`(바뀐 것이 있을 때만 `save`를 부른다), `hud_marks() -> tuple | None`(겨루기 중 양쪽 `marks`), `animating -> bool`(`paused`·`movelist`·`notice`가 아니면 참), `move_list_lines() -> list[str]`(지금 내 사람의 것).
- 키(창이 넘기는 동작 이름 그대로):

  | 화면 | 방향 | Z·Enter(`main_light`·`confirm`) | X(`main_heavy`) | Esc(`menu`) |
  |---|---|---|---|---|
  | title | 줄 고르기 | 고른 줄 | — | — |
  | confirm_new | 고르기 | `아니오`·`예` | 아니오 | 아니오 |
  | pick | 칸 옮기기(5열) | 넣기, 다 차면 확정 | 마지막 칸 빼기, 없으면 앞 화면 | X와 같음 |
  | versus | — | `SKIP_AFTER`틱 뒤 건너뛰기 | — | — |
  | fight | 움직임 | 공격 | 공격 | 멈춤(누른 방향은 기억) |
  | result·champion | 고르기(진 때) | `RESULT_DELAY`틱 뒤 고른 줄 | — | — |
  | notice | — | 새로 시작(`on_fresh`가 있을 때) | — | — |

  싸우는 동안 누르고 있던 키는 다른 화면의 입력이 아니다(화면이 바뀌면 `keys`를 비우고 새로 누른 것만 받는다).
- 제목 메뉴: 대회가 있으면 `이어 하기 · <대진 이름>`, 그리고 `새 대회`, `연습`, `난이도 <이름>`. 흐름:
  - `새 대회` → (대회가 있으면 `confirm_new`: `[아니오, 예]`, 처음 고른 줄은 `아니오` → `예`) → `pick(team)`(명단 `tuple(edition.characters)`, 3명, `consume = not repeats_allowed(명단)`) → 확정하면 `new_tournament` → 저장 → `versus`. `이어 하기` → `versus`.
  - `versus` → `VERSUS_TICKS` 뒤(또는 건너뛰기) `TeamBout(edition.characters, (tournament.team, tournament.opponent))`와 `Cpu(level, dice, final=tournament.is_final)` 하나로 `fight`(`kind == "tour"`).
  - 겨루기가 끝나면 결과를 대회에 넣고 저장: 이기면 `won()`, 다섯 번째였으면 대회를 비우고 `champion`, 아니면 `result`. 지거나 비기면 그대로 `result`.
  - `result`: 이겼으면 Z로 다음 `versus`. 졌으면 `다시 겨루기`(같은 상대 `versus`)·`순서 바꾸기`(`pick(order)`: 내 팀 세 칸, `consume=True` → `reordered` → 저장 → `versus`)·`그만두기`(제목, 진행은 남는다). `champion`은 Z로 제목.
  - `난이도` 줄(제목)은 쉬움→보통→어려움 차례로 돌고 저장한다.
- 문구(`labels.py`): `TITLE_CONTINUE = "이어 하기"`, `TITLE_NEW = "새 대회"`, `TITLE_PRACTICE = "연습"`, `MENU_LEVEL = "난이도"`(창에서 옮긴다), `SUBTITLE = "범정부 친선 무술 대회"`, `CONFIRM_NEW = "지금 대회를 지우고 새로 시작할까요?"`, `ASK_NO, ASK_YES = "아니오", "예"`, `PICK_TEAM = "세 명을 고르세요 · 첫째가 주장"`, `PICK_ORDER = "나가는 순서를 고르세요"`, `PICK_PRACTICE = "연습할 캐릭터를 고르세요"`, `CAPTAIN = "주장"`, `RESULT_NEXT = "Z: 다음 상대"`(이김·짐·무승부 글은 `hud.TEXT_WIN`·`TEXT_LOSE`·`TEXT_DRAW`를 그대로 쓴다), `RESULT_RETRY, RESULT_REORDER, RESULT_QUIT = "다시 겨루기", "순서 바꾸기", "그만두기"`, `CHAMPION = "우승!"`, `TO_TITLE = "Z: 제목으로"`, `NOTICE_NEWER = "더 새로운 기후노트에서 저장한 대회라 열 수 없습니다."`, `NOTICE_UNREADABLE = "저장한 대회를 읽지 못했습니다. Z: 새로 시작(읽지 못한 저장은 이름을 바꿔 남깁니다)"`, `NOTICE_KEEP_FAILED = "읽지 못한 저장을 옮기지 못해 시작할 수 없습니다."`.

- [ ] 실패하는 시험 쓰기(`Game(edition, dice=SeededDice(...), save=모으는 함수)`, 겨루기는 상대 체력을 0으로 두고 틱을 돌려 끝낸다):
  - `test_title_lists_new_practice_and_level`, `test_title_offers_to_continue_a_saved_tournament`(`이어 하기 · 1회전`).
  - `test_new_tournament_picks_three_and_saves_before_the_first_versus`: 고른 순서가 저장 내용의 `team`이다.
  - `test_versus_starts_the_bout_after_three_seconds_or_on_z_after_half_a_second`.
  - `test_winning_a_bout_saves_the_next_stage_and_shows_the_result`, `test_winning_the_final_shows_the_champion_and_clears_the_tournament`.
  - `test_the_result_screen_ignores_buttons_for_its_first_45_ticks`, `test_keys_held_from_the_fight_are_not_screen_input`(Z를 누른 채 겨루기가 끝나도 결과 화면이 그대로).
  - `test_losing_offers_retry_reorder_and_quit`: 다시 → 같은 상대, 그만두기 → 제목에 `이어 하기`.
  - `test_reordering_a_team_with_a_repeated_character_goes_by_slot`: 팀 `("climate", "climate", "defense")`에서 칸 2·0·1을 고르면 저장된 팀이 `("defense", "climate", "climate")`.
  - `test_new_tournament_over_a_saved_one_asks_first`(`아니오`면 그대로).
  - `test_level_line_cycles_and_is_saved`.
  - `test_the_final_computer_is_boosted`(결승 겨루기의 `opponent.final`, 1~4회전은 거짓).
  - `test_a_failed_save_is_tried_again_at_the_next_save_point`(처음엔 거짓, 다음 저장 시점에 다시 부른다), `test_without_a_save_function_nothing_is_saved`.
  - `test_notice_starts_fresh_only_when_moving_the_old_save_worked`.
  - `test_an_autoplayed_tournament_reaches_the_champion_with_each_captain`(설계 12절 '자동 완주', 명단의 캐릭터마다 주장으로): `autoplay=Cpu("hard", SeededDice(s))`, 난이도 쉬움, 메뉴는 Z로 지나간다(졌으면 `다시 겨루기`). 겨루기 60번 안에 `champion`에 닿고 마지막 저장 내용의 `tournament`가 None.
  - `test_qt_free_modules_do_not_use_qt_clock_random_or_the_app`: `team`·`tournament`·`progress`·`savefile`·`flow`(과제 8에서 `screens`)가 `PySide6`·`time`·`random`·`security`·`database`를 import하지 않는다.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_labels.py -q` 통과.
- [ ] 커밋 `feat: 정부대전 대회 흐름(제목·팀 짜기·대진·겨루기·결과·우승)`.

### 과제 7: 멈춤 메뉴·연습 방·자유 대전 (`flow.py`·`match.py`)

**파일:** 고치기 `ministry_fighter/flow.py`, `match.py`, `hud.py`, `labels.py`, `tests/test_ministry_fighter_{flow,match,hud}.py`.

**내놓는 것:**
- `Match(..., practice: bool = False)`: 판이 끝나지 않고 `seconds_left()`는 `None`, 체력은 1 밑으로 내려가지 않는다. 두 사람이 `actionable()`이고 마지막으로 체력이 깎인 뒤 `PRACTICE_REFILL = 60`틱이 지나면 두 사람 체력을 최대로, 왼쪽(나)의 기력을 100으로.
- `hud`: `seconds_left()`가 `None`이면 시계에 `∞`.
- 멈춤 메뉴(`menu_labels`): 대회 겨루기 `[계속하기, 기술표, 난이도 <이름>, 그만두기]`(그만두기 = 제목, 진행은 남는다), 연습 `[계속하기, 기술표, 상대 <이름>, 제목으로]`, 자유 대전 `[계속하기, 기술표, (컴퓨터면) 난이도 <이름>, 다시 겨루기]`. `기술표`는 `movelist`, 돌아가면 `paused`. 계속하기는 Esc로 멈춘 동안 누르고 있던 방향을 이어 준다(지금 창의 동작을 그대로 옮긴다).
- 연습: 제목 `연습` → `pick(practice)`(명단, 1명) → 같은 캐릭터를 상대로 `Match(practice=True)`와 `Dummy("stand")`(`kind == "practice"`). `상대` 줄은 `controllers.KINDS` 차례로 돈다. 문구 `labels.DUMMY_NAMES = {"stand": "가만히", "crouch": "앉기", "block": "막기", "jump": "점프", "attack": "번갈아 치기"}`, `MENU_DUMMY = "상대"`, `MENU_TO_TITLE = "제목으로"`, `MENU_QUIT = "그만두기"`. 창에 있던 메뉴·안내 문구(`MENU_TITLE`·`MENU_RESUME`·`MENU_MOVES`·`MENU_RESTART`·`MENU_HINT`·`MOVES_HINT`·`NOTICE_CONTENT`)도 `labels`로 옮긴다(글은 그대로).
- 자유 대전(개발 미리보기): `Game.free_match(player: str, rival: str, opponent: str = "stand", level: str = "normal") -> None`, `Game.restart() -> None`. 지금 창의 1대1을 그대로 옮긴다: 판이 끝나고 `AGAIN_DELAY = 45`틱 뒤 Z로 다시 시작, 상대 화면 글 `Z: 다시 겨루기`. 명단에 없는 캐릭터면 안내 화면(`labels.NOTICE_CONTENT`)이고 로그 `정부대전 캐릭터가 명단에 없습니다`.

- [ ] 실패하는 시험 쓰기:
  - 연습: `test_practice_never_ends_and_keeps_one_health`(70초 동안 맞아도 `phase != "over"`, 체력 ≥ 1), `test_practice_refills_after_a_calm_second`(59틱 그대로, 60틱에 가득, 내 기력 100), `test_practice_clock_shows_infinity`(HUD 글 `∞`), `test_practice_dummy_line_cycles`, `test_practice_to_title`.
  - 멈춤: `test_pause_lines_depend_on_what_you_are_playing`(세 경우), `test_quitting_a_bout_keeps_the_tournament`, `test_move_list_follows_the_fighter_now_on_screen`(내 첫 사람이 지면 둘째의 기술표), `test_changing_the_level_mid_bout_reaches_this_and_the_next_round`(멈춤 메뉴 줄로 바꾸면 지금 `opponent.level`, 그 겨루기의 다음 판, 저장 내용 모두. 결승이면 보정도 이어진다).
  - 자유 대전: `test_free_match_restarts_on_z_after_the_round`, `test_free_match_with_an_unknown_character_shows_the_notice`.
  - 키: `test_escape_keeps_held_directions_through_the_pause`, `test_losing_focus_forgets_everything`.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_hud.py -q` 통과.
- [ ] 커밋 `feat: 정부대전 멈춤 메뉴·연습 방·자유 대전을 흐름으로`.

### 과제 8: 화면 배치와 칠하기 (`screens.py`·`render.py`, 고른 시안)

**파일:** 만들기 `ministry_fighter/screens.py`, `tests/test_ministry_fighter_screens.py`. 고치기 `hud.py`, `render.py`, `labels.py`, `tests/test_ministry_fighter_{hud,render}.py`.

**쓰는 것:** 과제 2에서 고른 시안, `flow.Game`의 속성.

**내놓는 것:**
- `hud.Box(x, y, w, h, color, alpha: int = 255)`, `hud.Figure(x, y, character_id, anim, frame, facing)`(발 기준 자리에 한 장 전체), `hud.Layout(boxes, portraits, texts, figures=())`. 한 층은 상자 → 몸 그림 → 얼굴 칸 → 글자 순서로 칠한다.
- `Hud.layout(match, *, marks: tuple | None = None, again: bool = True)`: `marks`가 있으면 팀 표 세 칸을 자리마다 켜고 끈다(없으면 지금처럼 첫 칸만). `again`이 거짓이면 `Z: 다시 겨루기`를 내지 않는다. `ScenePainter.paint(match, *, marks=None, again=True)`·`texts(match, *, marks=None, again=True)`가 그대로 넘긴다.
- `screens.layers(game) -> tuple[Layout, ...]`: 화면마다 칠할 층. `fight`는 빈 묶음(상태 표시는 장면과 함께), `paused`·`movelist`는 장면 위 어두운 상자 층 + 메뉴·기술표 층. 나머지 화면은 고른 시안의 배치.
- `render.paint_layers(painter: QPainter, layers, k: int, atlases: dict) -> None`: 상자·몸 그림·얼굴 칸은 `k`배 확대(보간 없음)로, 글자는 `k`배 화면 글꼴로 층 순서대로 칠한다.
- `render.GamePainter(edition)`: `frame(game, k: int) -> QImage`. 판이 있는 화면(`fight`·`paused`·`movelist`)이면 장면(`marks=game.hud_marks()`, `again=game.kind == "free"`)을 키운 뒤 상태 표시 글자, 그 위에 `screens.layers(game)`. 창(과제 9)·녹화 도구(과제 10)가 같이 쓴다.

- [ ] 실패하는 시험 쓰기:
  - `test_every_screen_has_layers_inside_the_view`(모든 화면 상태를 만들어 상자·그림·글자 자리가 224×126 안), `test_pick_numbers_follow_the_slots`(같은 캐릭터를 두 번 골라도 1·2·3과 `주장`이 칸마다), `test_versus_shows_both_teams_and_the_stage_name`(`결승 · 예산 심의`는 `themed_final`일 때만), `test_result_shows_the_outcome_and_the_menu`, `test_hud_team_marks_follow_the_bout`, `test_free_match_alone_says_press_z_again`.
  - 그림(Qt): `test_every_screen_paints_and_its_text_fits`(배율 3에서 `render.text_font`로 잰 글자 폭이 화면 안), `test_layers_paint_whole_dots`(키운 상자가 `k`배 경계에 맞음), `test_fight_frame_is_unchanged_by_the_new_painter`(자유 대전 화면이 지금 창의 `frame_image`와 같은 도트).
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py -q` 통과. 화면마다 PNG를 뽑아 고른 시안과 나란히 놓고 본다.
- [ ] 커밋 `feat: 정부대전 화면 배치(제목·팀 짜기·대진·결과·우승)`.

### 과제 9: 창을 흐름·저장에 잇기 (`window.py`)

**파일:** 고치기 `ministry_fighter/window.py`, `tools/dev_ministry_fighter_preview.py`, `tests/test_ministry_fighter_{window,tools}.py`.

**쓰는 것:** `flow.Game`, `savefile`, `progress`, `render.GamePainter`.

**내놓는 것:**
- `MinistryFighterWindow(parent=None, *, content_folder=None, save_folder: Path | None = None, start: str = "title", player="climate", rival="climate", opponent="stand", level="normal", show_input=False)`. `save_folder`가 없으면 `Path(security.APP_DIR) / savefile.SUBFOLDER`. `start="match"`면 `game.free_match(player, rival, opponent, level)`.
- 만들 때 저장을 한 번 읽는다: `none` → `Progress()`, `ok`·`recovered` → `progress.from_dict`(`ProgressError`면 읽지 못함과 같고, 대회를 버렸으면 `_logger.error("정부대전 저장한 대회를 이 판에서 이어 갈 수 없어 버렸습니다")`), `newer` → `Game(notice=NOTICE_NEWER, save=None)`, `unreadable` → `Game(notice=NOTICE_UNREADABLE, on_fresh=옮기기)`(옮기기는 `savefile.quarantine`, `OSError`면 로그를 남기고 거짓).
- 저장 함수: `savefile.write`. `OSError`면 `_logger.error("정부대전 저장 실패: %s", type(error).__name__)`, 아래 띠에 `labels.STATUS_SAVE_FAILED = "저장하지 못했습니다"`, 거짓. 창이 닫힌(`shutdown`) 뒤에는 쓰지 않는다.
- 창은 키(물리 키 겹침·자동 반복 거르기)·타이머·수명·그리기만 한다. 지금 이름은 `Game`에 넘기는 얇은 대리로 남긴다: `mode`, `match`, `keys`, `press(action)`(→ `key_down`), `release(action)`(→ `key_up`), `advance(ticks)`(→ `tick` × n), `restart()`, `menu_labels()`. 상대 조종기는 `game.opponent`.
- 수명: `cancel_work()` → `game.lose_focus()` + `game.save_now()`. `shutdown()` → `cancel_work()` 뒤 닫힘. 비활성화 → `game.lose_focus()`. 타이머는 보이고 활성이고 `game.animating`일 때만 돈다. 그리기는 `GamePainter.frame(game, dot_scale)`. `show_input`은 `game.last_frame`과 내 사람을 본다.
- 미리보기: `--start {title,match}`(기본 `title`, 지금 옵션들은 `match`에서 쓴다). 시작 JSON에 `start`·`save_folder`(합성 폴더 안).

- [ ] 실패하는 시험 쓰기:
  - 기존 시험의 `make` 고정물은 `start="match"`를 기본으로 넘긴다(자유 대전 동작은 그대로 통과해야 한다). `isolated_main` 시험은 제목에서 시작하는 것으로 바꾼다.
  - `test_window_starts_at_the_title`, `test_a_decided_bout_is_saved_and_a_new_window_continues_from_the_next_opponent`, `test_closing_mid_bout_resumes_that_opponent_from_its_first_round`, `test_newer_save_shows_a_notice_and_the_file_stays_byte_for_byte`, `test_unreadable_save_is_kept_and_z_starts_fresh`, `test_a_failed_save_shows_in_the_status_bar_and_the_game_goes_on`(`save_folder`가 파일), `test_a_shut_down_window_never_writes_again`, `test_the_game_writes_only_its_own_folder`(일정 DB·설정·다른 파일 그대로, 새 파일은 `ministry_fighter/` 안뿐, 지금의 '아무것도 쓰지 않는다' 시험을 바꾼다), `test_timer_runs_on_animated_screens_only_while_visible_and_active`.
  - 도구: `test_preview_tool_reports_start_and_a_synthetic_save_folder`(`--check-only --start title`).
- [ ] 실패 확인 → 구현 → `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py`(파일 이름을 모두 적는다) 통과. 미리보기를 실제로 띄워 제목 → 팀 짜기 → 대진 → 겨루기 한 판까지 키로 해 보고 오류가 없는지 본다(`PY tools/dev_ministry_fighter_preview.py`).
- [ ] 커밋 `feat: 정부대전 창을 흐름·저장에 잇기(제목에서 시작, 닫아도 이어 하기)`.

### 과제 10: 녹화·브라우저 확인판·검토·기록과 전체 검사

**파일:** 고치기 `tools/dev_ministry_fighter_reel.py`, `tools/dev_ministry_fighter_balance.py`, `tests/test_ministry_fighter_tools.py`, `docs/work/2026-11-13-ministry-fighter.md`, 설계 문서 14절(3단계 상태 한 줄). 추적하지 않는 `output/design/ministry-fighter-20261113/web/{glue.py,template.html,build_web.py}`.

**내놓는 것:**
- 녹화: `--tour --seed S [--seconds N]`: `Game(autoplay=Cpu("normal", ...))`로 제목 → 팀 짜기 → 대진 → 겨루기 → 결과를 정해 둔 키로 지나가며 `GamePainter`로 장을 쓴다.
- 균형 도구: `--tournament N`(대회 N번을 `autoplay` 보통 컴퓨터로 치른 시간 어림: 겨루기 틱 + 대진 소개 + 결과 읽는 시간 3초). 기준은 두지 않고 숫자를 작업 기록에 남긴다.
- 브라우저 확인판: `glue.py`가 `flow.Game(EDITION, dice=SecretDice())`(저장 없음)을 돌리고 장면·상태 표시·`screens.layers`를 JSON으로 넘긴다. `template.html`은 그 목록을 칠한다(`alpha`·`Figure` 포함, 지금의 HTML 고르기 단추는 없앤다). `build_web.py`의 묶음에 새 모듈을 넣고 다시 묶어 Chrome으로 열어 대회 한 겨루기를 끝까지 해 본다(콘솔 오류 없음).
- 사용자에게 보낼 것: 브라우저 확인판 HTML, 대회 흐름 MP4.

- [ ] 도구 시험: `--tour --seconds 2`가 장을 쓴다, `--tournament 1`이 분을 찍는다.
- [ ] 새 검토자 한 번(범위: 3단계 첫 커밋 앞부터 끝까지, 새 문맥). 중요 지적은 재현 시험을 먼저 넣고 고친다.
- [ ] `PY tools/verify.py full`(깨끗한 작업 폴더) 통과, 실행 ID를 작업 기록에 남긴다.
- [ ] 작업 기록 '3단계' 절: 계획과 달라진 것, 판 길이·난이도 표·겨루기 시간·대회 시간 어림, 사용자 확인 목록(아래), 미룬 지적. 설계 14절 3단계 줄에 상태.
- [ ] 커밋 `docs: 정부대전 3단계 작업 기록`.

**사용자 확인 목록(3단계):**
1. 대회 한 번을 끝까지(제목 → 팀 짜기 → 다섯 상대 → 우승) 해 보고 걸린 시간(목표 20~30분).
2. 화면(제목·팀 짜기·대진 소개·결과·우승)이 고른 시안대로인가.
3. 3대3 이어 싸우기: 되찾는 체력(1/5), 팀이 이어 받는 기력.
4. 한 판 길이(약 45~50초)와 국방부 컴퓨터가 할 만해졌는가(보통·어려움).
5. 창을 닫았다 열거나 잠갔다 풀어도 이어 하기.
6. 연습 방(체력·기력 채우기, 상대 바꾸기).
7. 결승의 이름표와 결승 컴퓨터의 세기.

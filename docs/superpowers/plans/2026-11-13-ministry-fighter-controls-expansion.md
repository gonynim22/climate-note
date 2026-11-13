# 「정부대전 2026」 조작 확장 구현 계획

> **상태(2026-11-13):** 구현·검증 완료, 사용자 확인 대기. 계획과 달라진 것(올려 차기의 높이, 멈춤 뒤 방향키를 고친 방식, 녹화 대본 시험, 검토 지적 4건)과 검증 증거는 [작업 기록](../../work/2026-11-13-ministry-fighter.md)의 '조작 확장'에 있다.
>
> **작업자에게:** 이 계획은 superpowers:executing-plans(이 세션에서 직접 구현) 또는 superpowers:subagent-driven-development로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다.

**목표:** 기후에너지환경부 한 명에 단추 넷(기본기 12개)·이어 넣기·달리기와 뒤로 빠지기·강화판을 넣어, 사용자가 브라우저 확인판과 개발 미리보기로 다시 해 볼 수 있게 한다.

**구조:** 1단계 구조를 그대로 쓴다. 입력 틀(`inputs.py`)을 단추 넷으로 넓히고, 새 동작은 자세 JSON → 시트 굽기 → 캐릭터 JSON 수치 → 상태 기계(`fighter.py`) 순서로 더한다. 단추 이름·기술표 문구는 Qt 없는 `labels.py` 한 곳에 두어 창과 브라우저 확인판이 같이 쓴다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [`docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`](../specs/2026-11-12-ministry-fighter-design.md) 4절 '조작'·'캐릭터가 가진 동작', 14절 '1단계 뒤 조작 확장'. 1단계 결과와 미룬 지적은 [작업 기록](../../work/2026-11-13-ministry-fighter.md).

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 단추 이름(코드) | `main_light`·`main_heavy`·`sub_light`·`sub_heavy`. `main` 줄은 장비(맨몸형은 손), `sub` 줄은 몸(맨몸형은 발) | 자세 두 벌이 같은 코드를 쓴다. 화면 이름은 자세 벌에 따라 바뀐다 |
| 키 | 방향키 + **Z 장비 약·X 장비 강·C 몸 약·V 몸 강**, WASD + **J 장비 약·K 장비 강·U 몸 약·I 몸 강** | 1단계의 Z·X·J·K를 그대로 둔다(손에 익은 것 유지). 메뉴의 확인(Z·J)·돌아가기(X·K)도 그대로 |
| 특수기의 약·강 | 어느 줄이든 약 단추면 약 판, 강 단추면 강 판 | 고유 기술 수를 늘리지 않는다(설계 4절) |
| 강화판 내는 법 | 같은 커맨드 + **같은 줄의 약·강을 3틱 안에 함께**. 약 판이 먼저 나갔어도 3틱 안에 짝 단추가 오면 강화판으로 바꾼다. 기력 50 | 키보드는 두 키가 1~3틱 어긋난다. 방향키를 뗀 뒤여도 되므로 세 키를 함께 누르지 않는다 |
| 강화판 표시 | 시작할 때 몸에 `ex_spark` 효과, 산들바람 강화판은 금빛 `breeze_ex` 탄. 기력 줄은 절반 눈금과 절반 이상일 때 색 | 캐릭터 그림은 같게 둔다(설계 4절) |
| 이어 넣기 | 기본기가 닿은 뒤(맞거나 막히거나) 자료의 `cancel` 틱 동안 특수기·강화판·필살기 커맨드를 받는다. 닿은 순간의 멈춤 틱은 세지 않는다. 기본기에서 기본기로는 잇지 않는다 | 설계 4절. 연타는 요구에 없다 |
| 이어지는 기본기 | 서서·앉아 약 기본기 넷(10틱, 앉아 발끝 차기만 8틱)과 서서 장비 강(8틱). 넘어뜨리는 것·전진하는 것·대공·점프 기본기는 안 이어진다 | 초안, 해 본 뒤 고친다 |
| 달리기 | 앞을 두 번(첫 누름 15틱 이하, 뗀 뒤 12틱 안에 다시). 앞을 누르고 있는 동안 2.75도트/틱. 떼면 바로 선다. 달리다 단추·점프 가능 | 걷기(1.25)의 2배 남짓 |
| 뒤로 빠지기 | 뒤를 두 번(달리기와 같은 기준). 16틱: 12틱 동안 30도트 물러나고 4틱 회복. 그동안 막지 못하고 무적도 아니다 | 오래 막다가 다시 누른 뒤는 빠지기가 아니다(첫 누름 15틱 이하) |
| 같은 틱의 잡기 대 타격 | 타격이 이긴다(잡기는 무효) | 1단계 미룬 지적(자리에 따라 결과가 달랐다). 잡기는 못 막으므로 타격에 우선권을 준다 |
| 이번에 넣지 않는 것 | 맨몸 자세 벌, 컴퓨터 상대·쉬움 난이도, 연속 타격 피해 줄이기, 공중 특수기 | 2단계 이후 |

### 기본기 12개 (초안, 해 본 뒤 고친다)

동작·그림 이름은 `<자세>_<단추>`다. 1단계의 `light`·`heavy`·`crouch_attack`·`jump_attack`은 굵은 글씨 자리로 이름만 바뀐다.

| 이름 | 모습 | 시동/유지/회복 | 피해 | 막는 법 | 맞음/막음 경직 | 밀림 | `cancel` |
|---|---|---|---|---|---|---|---|
| **`stand_main_light`** | 짧게 찌르기(그대로) | 4/3/7 | 4 | 서서·앉아 | 12/9 | 6 | 10 |
| **`stand_main_heavy`** | 길게 찌르기(그대로) | 9/4/15 | 9 | 서서·앉아 | 18/13 | 10 | 8 |
| `stand_sub_light` | 앞차기(무릎 높이) | 3/3/6 | 3 | 서서·앉아 | 11/8 | 5 | 10 |
| `stand_sub_heavy` | 어깨로 밀치기(시동 중 8도트 전진) | 8/4/14 | 8 | 서서·앉아 | 17/13 | 14 | 0 |
| `crouch_main_light` | 앉아 찌르기 | 4/3/6 | 3 | 서서·앉아 | 11/8 | 5 | 10 |
| **`crouch_main_heavy`** | 봉으로 발목 쓸기(그림 그대로, 이제 넘어뜨린다) | 7/4/16 | 7 | 앉아서만 | –/12 | 8 | 0 |
| `crouch_sub_light` | 앉아 발끝 차기 | 4/3/7 | 3 | 앉아서만 | 11/8 | 5 | 8 |
| `crouch_sub_heavy` | 올려 차기(머리 위까지 닿는 대공) | 6/5/16 | 8 | 서서·앉아 | 16/12 | 8 | 0 |
| `jump_main_light` | 점프 찌르기(앞으로 길게) | 4/8/끝나면 점프 그림 | 4 | 서서만 | 12/9 | 6 | 0 |
| **`jump_main_heavy`** | 내려 찍기(그대로) | 5/착지까지 | 7 | 서서만 | 14/10 | 6 | 0 |
| `jump_sub_light` | 점프 무릎(짧고 오래) | 3/12/끝나면 점프 그림 | 3 | 서서만 | 11/8 | 5 | 0 |
| `jump_sub_heavy` | 내려 차기(범위가 몸 아래·뒤까지, 넘어가며 맞힌다) | 6/10/끝나면 점프 그림 | 6 | 서서만 | 14/10 | 6 | 0 |

- 타격 범위는 구운 그림의 '닿는 장'에서 손·발·봉 끝을 재서 정한다(동작 모음 그림으로 확인). 그림 장 수는 약 5장·강 6장·점프 3장이고 `ticks` 합이 표의 시동+유지+회복이다.
- 잡기는 붙어서 앞 + `main_heavy`. 한 번의 점프에 기본기는 한 번이다(그대로).

### 강화판 (기력 50, 초안)

| 이름 | 달라지는 것 |
|---|---|
| `special_breeze_ex` | 시동 10틱, 탄 속도 52, **2타**(6+6, 간격 6틱), 효과 `breeze_ex` |
| `special_spin_ex` | 전진 속도 72, 6+7, 마지막 타가 넘어뜨린다 |
| `special_rise_ex` | 무적 0~9틱, **2타**(7+7), 넘어뜨린다 |

- 강화판을 내면 기력이 차지 않는다(특수기 +4 없음). 필살기에는 강화판이 없다.

## 전체 제약

- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. 게임은 **파일을 하나도 쓰지 않는다**(1단계 시험 유지).
- `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`를 고치지 않는다(등록 줄은 5단계).
- `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new` 금지, 문자열 변수 이름을 `ip`로 끝내지 않는다, `bare except` 금지, 파일은 `with open`.
- **키 세 개 이상을 동시에 눌러야 나가는 기술은 만들지 않는다**(설계 4절). 대각선·두 번 누르기·두 단추 함께의 판정은 사무용 키보드에 맞춰 넉넉히 둔다.
- 캐릭터마다의 고유 기술 수(특수기 3·필살기 1)는 늘리지 않는다. 새 캐릭터 그림(고유 동작)은 그리지 않는다.
- 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`controllers`·`labels`)은 PySide6·시계·난수를 쓰지 않는다. 같은 입력 기록이면 같은 결과다.
- 피·상처·실제 무기·정부 상징·기관 로고·실존 인물 없음.
- 모든 실행·테스트는 합성 데이터 폴더에서 한다. 인터프리터는 main 작업 폴더의 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`). ffmpeg는 `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`.
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **두 번 누르기가 느리거나 길다, 또는 뜻하지 않게 겹친다**: 걷다가 잠깐 떼고 다시 걷기, 오래 막다가 다시 막기 → 달리기·뒤로 빠지기가 나가지 않는다. 12틱·15틱 경계 양쪽을 본다(과제 5).
2. **약·강을 '함께' 눌러도 1~3틱 어긋난다**: 먼저 나간 약 판이 강화판으로 바뀌고, 기력 49면 약 판 그대로이며, 기력이 두 번 빠지거나 +4가 남지 않는다(과제 6).
3. **방향키를 뗀 뒤 두 단추만 누른다**(값싼 키보드는 세 키가 빠진다): 마지막 방향 뒤 10틱 안이면 강화판이 나간다(과제 6).
4. **이어 넣기의 가장자리**: 헛친 기본기는 끊기지 않는다, 닿은 순간 멈춘 틱에 넣은 커맨드도 받는다, 막혀도 이어진다, 내 탄이 화면에 있으면 산들바람으로는 이어지지 않는다, 창이 닫힌 뒤(`cancel` 틱 뒤)에는 안 된다(과제 4).
5. **왼쪽·오른쪽 자리에 따라 결과가 다르다**: 두 사람의 입력을 맞바꾸면 결과가 정확히 거울이어야 한다. 같은 틱의 잡기 대 타격, 겹침 풀기의 나머지, 먼저 움직인 쪽을 보고 정하는 잡기 거리(과제 7).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `ministry_fighter/inputs.py` | 단추 넷, `InputFrame`을 누름·새 누름 집합으로, 두 번 누르기(`dash`)와 함께 누르기(`together`) |
| `ministry_fighter/content.py` | 기본기 12개 이름·필수 목록, `Move.cancel`·`Move.spark`, `Stats`의 달리기·빠지기 수치, 커맨드의 `ex` |
| `ministry_fighter/fighter.py` | 단추→기본기, 공중 기본기 끝내기, 이어 넣기, `run`·`backstep` 상태, 강화판 |
| `ministry_fighter/match.py` | `landed()` 부르기, 강화판 효과, 자리 대칭(잡기 대 타격, 나머지, 잡기 거리 미리 계산) |
| `ministry_fighter/labels.py`(새 파일) | 단추의 화면 이름, 기술표 줄, 동작 이름 표시(Qt 없음) |
| `ministry_fighter/controllers.py` | 연습 상대 '번갈아 치기'를 네 단추로 |
| `ministry_fighter/render.py` | 기력 줄 절반 눈금·색 |
| `ministry_fighter/window.py` | 키 표(C·V·U·I), 같은 동작의 두 키, 멈춤 뒤 방향키, 안내 띠·기술표 |
| `ministry_fighter/data/2026/characters/climate.json`, `sprites/*` | 수치와 다시 구운 시트 |
| `tools/ministry_fighter_art/poses/equipped.json`, `effects.py` | 새 공통 동작 10개(기본기 8·`run`·`backstep`)와 이름 바꾸기 4개, 효과 2개 |
| `tools/dev_ministry_fighter_reel.py` | 대전 녹화 대본을 새 조작으로 |
| `tests/test_ministry_fighter_*.py` | 과제마다 |
| `output/design/ministry-fighter-20261113/web/`(추적하지 않음) | 브라우저 확인판의 키·도움말·`labels.py` 사용 |

---

### 과제 1: 입력 틀을 단추 넷으로 (동작은 그대로)

**파일:** 고치기 `ministry_fighter/inputs.py`, `fighter.py`, `controllers.py`, `window.py`, `tools/dev_ministry_fighter_reel.py`, `tests/test_ministry_fighter_{inputs,fighter,match,window}.py`.

**내놓는 것:**
- `inputs.BUTTONS = ("main_light", "main_heavy", "sub_light", "sub_heavy")`, `KEYS = ("up", "down", "left", "right") + BUTTONS`, `STRENGTH = {단추: "light"|"heavy"}`, `PARTNER = {단추: 같은 줄의 다른 세기}`.
- `InputFrame(direction: int = 5, held: frozenset = frozenset(), pressed: frozenset = frozenset())`. 만드는 함수 `inputs.tap(direction, *buttons) -> InputFrame`(누름+새 누름), `inputs.hold(direction, *buttons) -> InputFrame`(누름만).
- `History.pressed(button)`·`consume(button)`·`commands(button, reuse=)`의 뜻은 그대로이고 단추 넷을 받는다.
- 창: `Z·J → main_light`, `X·K → main_heavy`, `C·U → sub_light`, `V·I → sub_heavy`. 한글 입력 상태용 가상 키 `0x43 C`, `0x56 V`, `0x55 U`, `0x49 I` 추가. 메뉴의 확인은 `main_light`, 돌아가기는 `main_heavy`.
- 이 과제에서 `fighter.py`는 `main_light`를 1단계의 가볍게, `main_heavy`를 세게로 읽고 `sub_*`는 아직 쓰지 않는다(과제 3에서 쓴다).

- [ ] 시험 고치기·더하기: 기존 시험의 `InputFrame(...)`을 `tap`·`hold`로 바꾼다. 새 시험: 네 단추가 각각 `pressed`에 한 틱만 들어오고 `held`에는 누르는 동안 있다. 한 틱보다 짧게 친 단추도 한 번 센다. `key_action`이 Z·X·C·V와 J·K·U·I, 가상 키 8개를 위 표대로 읽는다. `sub_light`만 누르면 캐릭터가 아무 동작도 하지 않는다.
- [ ] 실패 확인 → 구현 → `PY tools/verify.py quick --tests` + `tests/test_ministry_fighter_*.py` 전부 통과.
- [ ] 커밋 `refactor: 정부대전 입력 틀을 단추 넷으로`.

### 과제 2: 새 공통 동작 그림과 이름 바꾸기

**파일:** 고치기 `tools/ministry_fighter_art/poses/equipped.json`, `ministry_fighter/content.py`(`REQUIRED_COMMON`·`REQUIRED_MOVES`), `ministry_fighter/data/2026/characters/climate.json`(이름만), `fighter.py`(이름만), `sprites/climate.{png,json}`(다시 굽기), `tools/dev_ministry_fighter_reel.py`(이름표), `tests/test_ministry_fighter_{art,content,fighter,match,tools}.py`.

**내놓는 것:**
- `content.POSTURES = ("stand", "crouch", "jump")`, `content.NORMALS`(12개 이름, `<자세>_<단추>`), `CROUCH_NORMALS`(앉아 4개).
- `equipped.json`: `light`→`stand_main_light`, `heavy`→`stand_main_heavy`, `crouch_attack`→`crouch_main_heavy`, `jump_attack`→`jump_main_heavy`로 이름만 바꾸고(자세 값 그대로), 위 표의 새 기본기 8개와 `run`(6장 반복, 윗몸을 앞으로 기울이고 보폭이 큰 걸음), `backstep`(4장, 뒤로 뛰었다 내려앉는다)을 더한다. 공통 동작은 19개에서 **29개**가 된다.
- `REQUIRED_COMMON`은 29개, `REQUIRED_MOVES`는 이 과제에서 바뀐 이름 4개 + `throw`·`throw_toss`·`intro`(새 기본기 8개는 과제 3에서 필수가 된다).

- [ ] 시험 고치기·더하기: `test_equipped_stance_has_every_common_move`가 29개를 본다. 기존 그림 조건(빈 장 없음, 칸 가장자리에서 잘리지 않음, 팔레트 색만, 두 눈 폭 같음, 머리는 정수 칸, 손·발이 뼈 길이 안)이 새 동작에도 성립한다. 이름만 바꾼 4개는 장마다 도트가 1단계 시트와 같다(바꾸기 전 시트에서 그 칸들을 잘라 `tests/data/ministry_fighter/stage1_normals.png`로 둔다). `--check` 통과.
- [ ] 실패 확인 → 구현(자세는 `PY tools/dev_ministry_fighter_reel.py --sheet`의 동작 모음 그림을 보며 다듬는다. 차기는 `ffx`·`ffl`로 앞발을 들고 윗몸을 조금 뒤로) → 굽기 → 통과.
- [ ] 동작 모음 MP4를 사용자에게 보낸다(의견은 받는 대로 반영하고, 답을 기다리느라 멈추지 않는다).
- [ ] 커밋 `feat: 정부대전 장비 자세 기본기 8개·달리기·뒤로 빠지기 그림`.

### 과제 3: 기본기 12개

**파일:** 고치기 `content.py`, `data/2026/characters/climate.json`, `fighter.py`, `tests/test_ministry_fighter_{content,fighter,match}.py`.

**쓰는 것:** 과제 1 `BUTTONS`, 과제 2 `NORMALS`·`CROUCH_NORMALS`와 그림.

**내놓는 것:**
- `climate.json`에 위 표의 12개 수치. `REQUIRED_MOVES = NORMALS + ("throw", "throw_toss", "intro")`.
- `Fighter`: 땅에서 단추 → `stand_<단추>`(아래를 누르고 있으면 `crouch_<단추>`), 공중에서 → `jump_<단추>`. 앞 + `main_heavy` + 잡을 거리 → `throw`. 같은 틱에 여러 단추면 `main_heavy`·`sub_heavy`·`main_light`·`sub_light` 순서로 하나만 낸다. 공중 기본기가 `total` 틱을 다 쓰면 `move`를 비우고 점프 그림으로 돌아간다(그 점프에 다시 치지는 못한다). `jump_main_heavy`는 착지까지 간다(자료의 `ticks`가 길다). 앉은 몸 상자는 `CROUCH_NORMALS` 동안 쓴다.

- [ ] 시험: 서서·앉아·공중 × 네 단추 → 12개 이름이 각각 나간다(매개변수 시험). 표의 시동·유지·회복 틱에만 타격이 살아 있다(12개). 넘어뜨리는 기본기는 `crouch_main_heavy` 하나뿐이다. `crouch_sub_heavy`의 타격 범위 위 끝이 서 있는 몸 상자 위 끝(34)보다 높다(대공). `jump_main_light`가 끝난 뒤 착지 전까지 `move is None`이고 다시 눌러도 나가지 않으며 착지 경직은 3틱이다. 앞 + `sub_heavy`는 붙어 있어도 잡기가 아니다. 두 단추를 같은 틱에 누르면 순서대로 하나만 나간다. 필수 기본기 하나를 지운 자료는 `ContentError`.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 기본기 12개`.

### 과제 4: 이어 넣기

**파일:** 고치기 `content.py`(`Move.cancel`), `climate.json`, `fighter.py`, `match.py`, `tests/test_ministry_fighter_{content,fighter,match}.py`.

**내놓는 것:**
- `Move.cancel: int = 0`(자료 `"cancel"`, 0 이상의 정수가 아니면 `ContentError`).
- `Fighter.landed(index: int) -> None`: 타격 번호를 `connected`에 넣고, 동작의 `cancel`이 0보다 크면 받는 틱을 그 값으로 건다. `match._resolve_hits`는 `connected.add` 대신 이것을 부른다.
- `attack` 상태에서 받는 틱이 남아 있으면 새로 누른 단추의 커맨드(`_special_for`)를 보고 특수기·필살기로 바꾼다. 받는 틱은 `step`이 불린 틱에만 줄어든다(멈춘 틱의 `remember`는 줄이지 않는다). 기본기로는 바뀌지 않는다.

- [ ] 시험(`Match`로): `stand_main_heavy`가 맞은 뒤 `qcb`+약 → 회복을 끊고 `special_spin_light`가 나가 이어 맞는다(상대가 `hit_high`인 채로 두 번째 피해). 막힌 뒤에도 바뀐다. 헛쳤으면 안 바뀐다. 닿은 순간 멈춘 4틱 사이에 마친 커맨드가 멈춤이 풀린 첫 틱에 나간다. `cancel` 틱이 지난 뒤(8틱 뒤)에는 안 바뀐다. `cancel`이 0인 `stand_sub_heavy`·점프 기본기는 안 바뀐다. 내 산들바람이 화면에 있으면 `qcf`로는 안 바뀌고 `qcb`로는 바뀐다. 기력 100에서 `stand_main_light` → 필살기로 이어진다. 단추만 누르면(커맨드 없음) 기본기가 다시 나가지 않는다.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 이어 넣기`.

### 과제 5: 달리기와 뒤로 빠지기

**파일:** 고치기 `inputs.py`, `content.py`(`Stats`), `climate.json`, `fighter.py`, `tests/test_ministry_fighter_{inputs,content,fighter,match}.py`.

**내놓는 것:**
- `inputs.DASH_TAP = 15`, `DASH_GAP = 12`. `History.dash() -> str | None`: 이번 틱에 앞(6)이 새로 시작됐고, 그 앞이 중립(5)만 `DASH_GAP` 틱 이하이며, 그 앞의 6이 `DASH_TAP` 틱 이하였으면 `"forward"`. 뒤(4)도 같은 식으로 `"back"`. 대각선(3·9·1·7)은 세지 않는다.
- `Stats.run_speed = 44`, `backstep_ticks = 16`, `backstep_speed = 40`(자료 필수 값, 1/16 도트/틱). `fighter.BACKSTEP_RECOVERY = 4`.
- 상태 `run`: `NEUTRAL`에 든다(돌아보기·잡히기·단추·점프가 걷기와 같다). 앞(6)을 누르는 동안 `run_speed`로 가고, 9면 앞 점프, 그 밖의 방향이면 그 틱에 걷기·서기·앉기로 돌아간다. 달리는 중 막기는 없다.
- 상태 `backstep`: `backstep_ticks` 동안 입력을 받지 않고, 앞 `backstep_ticks − 4`틱 동안 `backstep_speed`로 물러난다. 막지 못하고 맞을 수 있다. 맞으면 끝난다.
- 그릴 장: `run`은 4틱마다 다음 장(시트의 장 수로 돈다), `backstep`은 틱을 장 수로 고르게 나눈다.

- [ ] 시험: 6(3틱)·5(4틱)·6 → `dash()=="forward"`가 그 틱에만. 중립 12틱은 되고 13틱은 안 된다. 첫 누름 15틱은 되고 16틱은 안 된다(걷다가 다시 걷기). 6·3·6, 6·5·9는 아니다. 왼쪽을 볼 때 거울 키도 같다. 뒤로 40틱 막다가 떼고 다시 뒤 → 빠지지 않는다. `run` 중 틱마다 44씩 가고 떼면 다음 틱에 `idle`. 달리다 `main_light` → `stand_main_light`, 달리다 붙어서 `main_heavy` → 잡기(방향이 6이다), 달리다 9 → 앞 점프. `backstep`은 12틱에 30도트(480) 물러나고 16틱 뒤 `idle`, 그동안 `blocking() is None`이며 맞으면 `hit_high`. 무대 끝에서 달려도 벽을 넘지 않는다. 수치가 빠진 자료는 `ContentError`.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 달리기와 뒤로 빠지기`.

### 과제 6: 강화판

**파일:** 고치기 `inputs.py`, `content.py`, `climate.json`, `fighter.py`, `match.py`, `render.py`, `tools/ministry_fighter_art/effects.py`, `sprites/effects.{png,json}`, `tests/test_ministry_fighter_{inputs,content,fighter,match,render,art}.py`.

**내놓는 것:**
- `inputs.EX_GAP = 3`. `History.together(button: str) -> bool`: `button`의 짝(`PARTNER`)이 이번 틱 또는 앞 `EX_GAP` 틱 안에 새로 눌렸는가(이미 쓴 누름도 센다).
- 자료의 커맨드: `{"qcf": {"light": ..., "heavy": ..., "ex": "special_breeze_ex"}}`. `content`는 커맨드의 키로 `light`·`heavy`·`ex`만 받고, `ex`가 가리키는 동작의 기력(`cost`)이 0이면 `ContentError`. `fighter.EX_COST`는 두지 않는다(값은 자료의 `cost: 50`).
- `Move.spark: str | None`(자료 `"spark"`, 효과 시트에 없는 이름이면 `ContentError`). `Fighter.take_spark() -> str | None`(한 번만 꺼낸다). `Match`는 꺼낸 효과를 그 캐릭터 자리(높이 18도트)에 띄운다.
- 효과 `ex_spark`(금빛 고리 3장), `breeze_ex`(금빛 테 회오리 4장 반복).
- `Fighter`: 커맨드가 맞았을 때 `together(단추)`이고 `ex` 동작이 있고 기력이 `cost` 이상이면 강화판, 아니면 단추의 세기(`STRENGTH`)대로. 특수기(강화판·필살기 아님)가 나간 지 `EX_GAP` 틱 이하에 짝 단추가 새로 눌리면 강화판으로 바꾸고, 기력은 특수기를 내기 전 값에서 `cost`를 뺀 값으로 맞춘다.
- 기력 줄: 가운데(안쪽 24번째 도트)에 눈금 한 칸, 기력 50 이상이면 `GAUGE_HALF = "#5ad17a"`, 100이면 지금의 `GAUGE_FULL`.

- [ ] 시험: `qcf` + `main_light`·`main_heavy`를 같은 틱 → `special_breeze_ex`, 기력 50→0, 두 단추 모두 다시 쓰이지 않는다. 약을 먼저, 2틱 뒤 강 → 약 판이 강화판으로 바뀌고 기력이 정확히 50 준다(+4가 남지 않는다, 기력 97에서 시작해도 47). 4틱 뒤면 안 바뀐다. 기력 49면 약 판 그대로이고 기력이 빠지지 않는다. 다른 줄의 두 단추(`main_light`+`sub_heavy`)는 강화판이 아니다. 6을 뗀 뒤 5에서 두 단추(10틱 안) → 강화판. `special_breeze_ex` 탄이 2번 맞고 12 피해. `special_rise_ex`는 9틱째까지 몸 상자가 없다. 필살기 커맨드에 두 단추 → 필살기(기력 100). 강화판이 시작되면 `match.effects`에 `ex_spark`가 생긴다. 기본기에서 강화판으로 이어 넣을 수 있다. 기력 49·50·100에서 기력 줄 색이 세 가지이고 눈금 칸이 있다. `ex`가 기력 0인 동작을 가리키면 `ContentError`.
- [ ] 실패 확인 → 구현 → 굽기 → `--check` 통과 → 커밋 `feat: 정부대전 강화판`.

### 과제 7: 자리 대칭과 1단계에서 미룬 입력 지적

**파일:** 고치기 `match.py`, `window.py`, `tests/test_ministry_fighter_{match,window}.py`.

**내놓는 것:**
- `Match._fight`: 두 사람의 `throwable`·`projectile_free`를 누구도 움직이기 전에 먼저 구한다.
- `_resolve_hits`: 같은 틱에 한쪽은 잡기, 한쪽은 타격이면 잡기를 버린다.
- `_keep_apart`: 겹침의 나머지와 벌어짐의 나머지를 한쪽에만 주지 않는다(홀수면 1/16 도트 올려 양쪽에 똑같이).
- 창: 같은 동작의 키 두 개(→와 D, Z와 J 등)를 함께 누르다 하나를 떼도 눌린 것으로 본다(동작마다 눌린 물리 키를 센다). 멈춤 메뉴에서 돌아온 뒤 계속 누르고 있던 **방향키**의 자동 반복은 누름으로 받는다(단추의 자동 반복은 계속 버린다).

- [ ] 시험: `test_swapping_sides_gives_the_mirror_result` — 서로 다른 두 입력 대본(걷기·달리기·뒤로 빠지기·점프 넘기·네 기본기·잡기·산들바람·솟바람·강화판, 600틱)을 왼쪽·오른쪽에 준 판과 맞바꿔 준 판에서 틱마다 `x`가 무대 가운데 기준 거울이고 체력·기력·상태·동작이 서로 바뀐 값과 같다. 같은 틱의 잡기 대 타격은 어느 쪽 자리에서든 잡으려던 쪽이 맞는다. 서로 잡으면 둘 다 풀린다(그대로). 창: →와 D를 누르고 D를 떼도 계속 걷는다, 둘 다 떼면 선다. →를 누른 채 Esc → `계속하기` 뒤 자동 반복 이벤트가 오면 걷는다. Z의 자동 반복은 새 공격이 아니다.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `fix: 정부대전 자리 대칭과 겹친 키·멈춤 뒤 방향키`.

### 과제 8: 화면 이름, 기술표, 연습 상대, 녹화 대본

**파일:** 만들기 `ministry_fighter/labels.py`, `tests/test_ministry_fighter_labels.py`. 고치기 `window.py`, `controllers.py`, `tools/dev_ministry_fighter_reel.py`, `tests/test_ministry_fighter_{window,match,tools}.py`.

**내놓는 것(`labels.py`, Qt 없음):**
- `button_label(stance: str, button: str) -> str`: 장비형 `장비 약`·`장비 강`·`몸 약`·`몸 강`, 맨몸형 `손 약`·`손 강`·`발 약`·`발 강`. `short_label(stance, button) -> str`: `장약`·`장강`·`몸약`·`몸강`(맨몸형 `손약`…), 입력 표시용.
- `display_name(character, move_name: str) -> str`: 기본기는 `서서 장비 약`·`앉아 몸 강`·`점프 장비 강` 식, 특수기는 `산들바람(약)`·`(강)`·`(강화)`, 필살기는 이름만, `throw`·`throw_toss`는 `잡기`.
- `move_list_lines(character) -> list[str]`(11줄, 기술 이름은 자료의 `names`):

```text
장비 약 Z·J   장비 강 X·K
몸 약 C·U   몸 강 V·I
앉아서·공중에서도 단추마다 다른 기본기
달리기 → →   뒤로 빠지기 ← ←
잡기 붙어서 → + 장비 강   막기 ← 또는 ↙
산들바람 — ↓↘→ + 약·강
바람개비 돌려치기 — ↓↙← + 약·강
솟바람 — ↓ 모았다 ↑ + 약·강
강화판 — 같은 커맨드 + 같은 줄 약·강 함께 (기력 절반)
이어 넣기 — 기본기가 닿은 순간 커맨드
맑은 하늘 큰바람 — ↓↘→ ↓↘→ + 단추 (기력 가득)
```

- 창: 기술표 줄 간격 8도트(y 19부터), 안내 띠 `방향키·WASD 이동 · Z X C V / J K U I 공격 · Esc 멈춤`, 입력 표시는 `short_label`. `window.NORMAL_NAMES`·`move_list_lines`·`_display_name`은 `labels`를 부르도록 바꾼다.
- `Dummy("attack")`: 90틱마다 장비 약 → 장비 강 → 몸 약 → 몸 강 → 산들바람.
- 대전 녹화 대본: 기본기 12개, 달리기, 뒤로 빠지기, 이어 넣기(`stand_main_heavy` → 바람개비 돌려치기), 강화판 셋, 잡기, 필살기, 시간 끝.

- [ ] 시험: 두 자세 벌의 단추 이름 8개. 기본기 12개·특수기 9개(약·강·강화)·필살기의 표시 이름. 기술표가 11줄이고 자료의 기술 이름 4개가 모두 있으며, 가장 긴 줄이 배율 3에서 화면 폭(224도트×3) 안에 그려진다(`QFontMetrics`). 마지막 줄이 아래 안내(y 114) 위에 있다. `labels.py`가 PySide6를 import하지 않는다. 연습 상대가 450틱 동안 다섯 동작을 차례로 낸다. `--match`가 장을 만들고 대본이 끝까지 돈다.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 단추 이름·기술표·연습 상대·녹화 대본`.

### 과제 9: 브라우저 확인판, 마무리 검증, 사용자에게 넘기기

**파일:** 고치기 `output/design/ministry-fighter-20261113/web/{template.html,glue.py,build_web.py}`(추적하지 않음), `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(4절의 키 '제안'을 정한 값으로, 16절 결정 기록), `docs/work/2026-11-13-ministry-fighter.md`.

- [ ] 브라우저 확인판: 키 표에 `KeyC`·`KeyV`·`KeyU`·`KeyI`, 같은 동작의 두 키 처리, 도움말 문구, 기력 줄 절반 눈금·색. `glue.py`의 기술표·이름 표시는 `labels`를 부른다. `build_web.py`의 `RULES`에 `labels.py`. 다시 묶은 뒤 Chrome(chrome-devtools)으로 열어 네 단추·달리기·강화판·이어 넣기가 나가는지 키 이벤트로 확인하고 콘솔 오류가 없는지 본다.
- [ ] 개발 미리보기를 직접 띄워 확인(`--opponent attack --show-input`, 3초 이상, 화면 캡처).
- [ ] 대전 녹화 MP4를 만든다(`PY tools/dev_ministry_fighter_reel.py --match --out output/design/ministry-fighter-20261113/match2 --ffmpeg <경로>`).
- [ ] `PY tools/verify.py full`(깨끗한 작업 폴더에서, 도는 동안 파일을 고치지 않는다) → 실행 ID와 `summary.md`를 작업 기록에 적는다.
- [ ] 작업 기록 갱신(결정, 계획과 달라진 것, 검증 표, 사용자 확인 목록) → 커밋 `docs: 정부대전 조작 확장 작업 기록`.
- [ ] **사용자에게 넘긴다**: 브라우저 확인판 HTML과 대전 녹화 MP4를 보내고(SendUserFile), 확인해 달라는 것을 적는다 — 네 단추 자리가 손에 맞는가, → → 와 약·강 함께가 실제 키보드에서 잘 나가는가, 뜻하지 않은 달리기·뒤로 빠지기가 있는가, 이어 넣기 받는 시간, 새 기본기 그림.

## 끝나면 사용자가 해 보는 방법

- 원격: 보내 드린 `ministry-fighter-web.html`을 브라우저로 연다.
- PC(작업 폴더 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`, PowerShell):

```powershell
D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe tools\dev_ministry_fighter_preview.py --opponent attack --show-input
```

## 자체 점검

- 설계 4절 항목과 과제: 단추 넷·기본기 12개(1·2·3), 이어 넣기(4), 달리기·뒤로 빠지기(5), 강화판과 기력 두 곳(6), 잡기 = 앞 + 강 단추(3), 기술표(8), 키 세 개 동시 금지(6의 시험), 고유 기술 수 그대로(강화판은 같은 그림).
- 설계 14절 '맨몸 자세 한 벌을 만들기 전에 공통 동작 목록이 정해져야 한다' → 과제 2의 29개가 그 목록이다.
- 작업 기록의 '조작 확장 때 함께 볼 것' 세 가지(자리 순서 차이, 같은 동작의 두 키, 멈춤 뒤 방향키) → 과제 7.
- 설계 4절 '쉬움 난이도에서 아무 단추나 눌러도' → 컴퓨터 상대가 생기는 2단계로 넘긴다(맨 위 표).
- 이름 일치: `BUTTONS`·`STRENGTH`·`PARTNER`(1) → 3·6, `NORMALS`·`CROUCH_NORMALS`(2) → 3, `landed`(4) → 7의 판정, `dash`(5), `together`·`take_spark`(6), `labels.*`(8) → 9.

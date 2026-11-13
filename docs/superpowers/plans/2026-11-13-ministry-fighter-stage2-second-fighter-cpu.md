# 「정부대전 2026」 2단계 구현 계획: 맨몸형 두 번째 캐릭터(국방부)·컴퓨터 상대·난이도

> **상태(2026-11-13):** 사용자 승인 대기.
>
> **작업자에게:** 이 계획은 superpowers:executing-plans(이 세션에서 직접 구현, 사용자가 정한 방식) 또는 superpowers:subagent-driven-development로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다.

**목표:** 맨몸 자세 한 벌과 국방부 한 명을 더하고, 컴퓨터 상대(쉬움·보통·어려움)를 넣어 사용자가 "기후부 대 국방부"를 컴퓨터와 겨뤄 볼 수 있게 한다.

**구조:** 그림은 1단계 방식 그대로다(맨몸 자세 JSON + 국방부 겉모습 + 고유 동작 5개 → 시트 굽기). 규칙 쪽은 고유 기술 이름을 캐릭터마다 다르게 받도록 자료 검사를 넓히고, 컴퓨터 상대는 Qt 없는 `cpu.py` 한 곳에서 `Dummy`와 같은 `frame(match, side)`로 입력을 낸다. 컴퓨터는 사람처럼 상대를 몇 틱 늦게 보고 키를 누른다(규칙을 건너뛰는 특권이 없다).

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [`docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`](../specs/2026-11-12-ministry-fighter-design.md) 4절 '컴퓨터 상대'·'조작', 5절 국방부 줄, 8절 '뼈대가 같은 범위'(2단계 합격 기준), 11절, 14절 2단계. 앞 단계 결과와 미룬 지적은 [작업 기록](../../work/2026-11-13-ministry-fighter.md).

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 국방부 식별자 | `defense`. 명단 이름 `국방부`, 약칭 `국방부`(따로 줄여 쓰는 이름이 없다) | 이름과 무관한 고정 식별자(설계 6절) |
| 국방부 겉모습(초안) | 청년 여성. 턱선 단발 검은 머리, 국방색(올리브) 반팔 훈련 티와 목에 건 공무원증, 카키 바지, 검은 운동화, 흰 손목 보호대. 계급장·부대 표지·위장무늬·무기는 그리지 않는다. 얼굴은 기후부의 칸 단위 얼굴 함수를 같이 쓴다 | 설계 5절 초안(여·청년, 맨몸·특공무술). 색 계열은 기후부 청록과 겹치지 않는 올리브·카키. 움직이는 파일로 사용자 승인을 받는다(설계 13절) |
| 국방부 기술 | ↓↘→ **5분 대기**(달려 나가며 두 번 지르기), ↓↙← **철통 경계**(다리를 머리 위로 올렸다 내려찍기, 서서만 막힌다), ↓ 모았다 ↑ **기상 나팔**(무적으로 시작하는 솟구치는 무릎), 필살기 ↓↘→↓↘→ **마지막 구호는 생략**(무적으로 시작해 돌진하며 다섯 번), 등장은 제자리 두 번 뛰고 경례 | 커맨드 종류는 기후부와 같은 넷(설계 4절 '적게 유지'). 탄이 없는 대신 내려차기로 앉아 막기를 깬다. 이름은 사용자 결정(설계 5절: 업무 표어, 재치 둘·정직 둘) |
| 캐릭터 이름 | 따로 없다. 부처 이름(약칭)으로만 부른다 | 사용자 결정 2026-11-13("그냥 부처 이름으로 하자") |
| 맨몸 기본기 | 손(`main`)은 잽·정권·앉아 잽·올려치기(대공)·점프 주먹·내려치기, 발(`sub`)은 앞차기·돌려차기·앉아 낮은 차기·쓸어차기(넘어뜨림)·점프 무릎·날아 옆차기. 손은 기후부 장비 기본기보다 4~6도트 짧고 1틱 빠르다 | 장비형은 멀리 닿고 느리다(설계 8절) |
| 고유 동작 이름 | 자료 검사가 이름을 정하지 않는다. 시트에는 공통 29개 + `intro` + 동작이 가리키는 그림이 있어야 하고, 커맨드는 필살기 하나 + 특수기 셋이다 | 1단계는 기후부 기술 이름을 필수 목록에 박아 두었다 |
| 장 수가 정해진 동작 | 상태가 장을 고르는 13개(`idle` 16, `walk_f`·`walk_b`·`crouch`·`win` 8, `jump`·`fall` 5, `getup` 4, `exhausted` 8, 막기·맞기 4개 3)는 `content.STATE_FRAMES`에 두고 자료 검사가 본다 | 1단계 미룬 지적(장 수가 `fighter.py`에 박혀 있고 검사가 안 본다). 자세 두 벌이 같은 장 수를 쓴다 |
| 컴퓨터가 보는 법 | 상대(자리·상태·동작·탄)를 `reaction` 틱 늦게 본다. 자기 상태는 바로 안다. 막기는 위협이 새로 보일 때 **한 번만** 굴려 정하고 위협이 사라질 때까지 지킨다 | 틱마다 다시 굴리면 확률이 쌓여 거의 늘 막는다 |
| 컴퓨터가 치는 법 | 키를 누르는 입력(`InputFrame`)만 낸다. 커맨드는 방향을 차례로 넣는 입력 목록으로 만든다. 기술의 쓰임(탄·솟구치기·돌진·그 밖)은 동작 자료(탄·무적·전진)를 보고 정한다 | 캐릭터가 20명으로 늘어도 컴퓨터 코드를 고치지 않는다 |
| 난이도(초안) | 아래 표. 쉬움은 기력을 쓰지 않고 잇지 않는다. 결승 팀의 '조금 더 세게'는 3단계에서 정한다 | 설계 4절 |
| 난수 | 게임은 `secrets.randbelow`를 쓰는 `SecretDice`를 주입받는다. 시험·개발 도구의 재현용 `SeededDice`는 `tools/`에만 둔다 | `random` 금지(설계 11절). 배포 코드에 약한 난수 생성기를 두지 않는다 |
| 난이도 고르기 | 멈춤 메뉴의 `난이도 보통` 줄(Z로 쉬움→보통→어려움 차례로). 상대가 컴퓨터일 때만 보인다. 메모리에만 둔다 | 설계 3절(멈춤 메뉴에 난이도). 이 단계의 게임은 여전히 파일을 쓰지 않는다 |
| 기후부 기술 이름 | 바람도 출근한다·자원 순환·새싹 쑥쑥·탄소중립 2050으로 이미 바꿨다(계획 승인 전, 이름만, 커밋 따로) | 같은 사용자 결정 |
| 이번에 넣지 않는 것 | 3대3·대회·저장·제목 화면(3단계), 결승 보정, 국방부 전용 효과 그림(공용 효과만 쓴다), 공중 특수기 | 설계 14절 |

### 난이도 (초안, 과제 8에서 맞춘다)

| 값(`cpu.Level`) | 쉬움 | 보통 | 어려움 | 뜻 |
|---|---|---|---|---|
| `reaction` | 30 | 16 | 8 | 상대를 보는 늦음(틱) |
| `block` | 15 | 50 | 85 | 보이는 공격을 막을 확률(%) |
| `attack` | 30 | 60 | 85 | 닿는 거리에서 칠 확률(%) |
| `special` | 10 | 30 | 45 | 칠 때 특수기를 고를 확률(%) |
| `anti_air` | 5 | 40 | 80 | 뛰어드는 상대를 맞받아칠 확률(%) |
| `rest` | (20, 50) | (8, 24) | (2, 10) | 결정 사이에 쉬는 틱(최소, 최대) |
| `combo` | 아니오 | 아니오 | 예 | 닿은 기본기를 특수기로 잇는다 |
| `meter` | `"none"` | `"super"` | `"all"` | 기력: 안 씀 / 필살기만 / 강화판과 필살기 |

### 국방부 기술 (초안, 수치는 해 본 뒤 고친다)

| 동작 이름 | 약 | 강 | 강화판(기력 50, `ex_spark`) |
|---|---|---|---|
| `special_rush_*`(qcf) | 20도트 전진, 4+5 | 36도트 전진, 4+6 | 3타 4+4+5, 마지막 넘어뜨림 |
| `special_axe_*`(qcb) | 시동 18틱, 9, `guard: "high"` | 시동 22틱·8도트 내딛음, 11 | 시동 15틱, 12, 넘어뜨림 |
| `special_knee_*`(charge_up) | 무적 0~4틱, 10, 넘어뜨림 | 무적 0~6틱, 11 | 무적 0~9틱, 2타 7+7 |
| `super` | 기력 100, `freeze` 20, 무적 0~12틱, 돌진하며 5타(4·4·4·4·8, 마지막 넘어뜨림) | | |
| `intro` | 10장 | | |

- 맨몸 기본기 12개의 틱·피해·막는 법은 기후부 표(조작 확장 계획)를 출발점으로 위 '맨몸 기본기' 줄대로 바꾸고, 앉아 손 강(올려치기)이 대공, 앉아 발 강(쓸어차기)이 `guard: "low"`·넘어뜨림이다(기후부와 반대 자리). 이어 넣기(`cancel`)는 서서·앉아 약 넷과 서서 손 강.
- 타격 범위는 구운 그림의 '닿는 장'에서 손·발 끝을 재서 정한다(자세 좌표 × 0.36, 동작 모음 그림으로 확인). 체력은 100으로 같다.

## 전체 제약

- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. 게임은 **파일을 하나도 쓰지 않는다**(1단계 시험 유지).
- `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`를 고치지 않는다(등록 줄은 5단계).
- `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new` 금지, 문자열 변수 이름을 `ip`로 끝내지 않는다, `bare except` 금지, 파일은 `with open`. `ministry_fighter/`에 손으로 만든 난수 생성기(선형 합동법 등)를 두지 않는다.
- 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`controllers`·`cpu`·`labels`)은 PySide6·시계를 쓰지 않는다. 난수는 주입한 주사위만 쓴다. 같은 입력과 같은 주사위면 같은 결과다.
- 키 세 개 이상을 동시에 눌러야 나가는 기술은 만들지 않는다. 캐릭터마다 고유 기술은 특수기 3·필살기 1이다.
- **기후부의 승인된 그림을 바꾸지 않는다**: 시안 대조(`test_qt_port_matches_the_approved_mockup`), 1단계 기본기 도트(`stage1_normals.png`), `dev_ministry_fighter_bake.py --check`가 계속 통과해야 한다.
- 피·상처·실제 무기·정부 상징·기관 로고·계급장·실존 인물 없음. 캐릭터에 사람 이름·직급 없음.
- 모든 실행·테스트는 합성 데이터 폴더에서 한다. 인터프리터는 main 작업 폴더의 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`). ffmpeg는 `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`.
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **다시 겨루기·난이도 바꾸기 뒤에 지난 판의 계획이 남는다**: 반쯤 넣은 커맨드나 막기가 새 판 첫 틱에 이어지면 안 된다(과제 6 `reset`, 과제 9 `restart`).
2. **왼쪽 자리의 컴퓨터, 서로 다른 두 캐릭터**: 자리를 맞바꾸면 결과가 거울이어야 하고(과제 1·4), 컴퓨터는 왼쪽에서도 똑같이 싸운다(과제 6).
3. **벽에 몰린 컴퓨터**: 뒤로 가려다 벽에 막혀 아무것도 하지 않으면 안 된다(과제 6).
4. **컴퓨터가 낸 커맨드가 다른 기술로 읽힌다**: ↓↙←의 끝 ←가 막기로, 앉아 모으기가 앉아 막기로, 강화판 두 단추가 약 판으로. 만든 입력 목록을 실제 입력 판정에 넣어 확인한다(과제 7).
5. **쉬움에서 아무 단추나 눌러도 싸울 만한가, 어려움은 그것에 지지 않는가**: 사람 대신 '아무 단추나 누르는 상대'로 잰다(과제 8).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `ministry_fighter/match.py`·`fighter.py` | 자리 대칭 마무리(벽 앞 맞교환, 같은 x), `Fighter.add_shove`, 장 수 상수 사용 |
| `ministry_fighter/content.py` | `REQUIRED_UNIQUE` 없앰, `STATE_FRAMES`, 커맨드 구성 검사, PNG 머리 확인 |
| `ministry_fighter/cpu.py`(새 파일) | `Level`·`LEVELS`·`SecretDice`·`Cpu`·`motion_frames`·`roles` |
| `ministry_fighter/controllers.py` | `OPPONENTS`, `make_opponent` |
| `ministry_fighter/labels.py` | `LEVEL_NAMES` |
| `ministry_fighter/window.py` | 캐릭터 고르기(`player`·`rival`), 컴퓨터 상대·난이도 메뉴 |
| `ministry_fighter/data/2026/edition.json`, `characters/defense.json`, `sprites/defense.*` | 국방부 |
| `tools/ministry_fighter_art/rig.py`·`poses.py`·`sheet.py` | 맨몸 기본 자세, 자세 벌마다 기본값 |
| `tools/ministry_fighter_art/poses/bare.json`·`defense.json`, `looks/defense.py`(새 파일) | 맨몸 자세 29개, 국방부 고유 동작 5개, 겉모습 |
| `tools/dev_ministry_fighter_balance.py`(새 파일) | `SeededDice`, '아무 단추나 누르는 상대', 승률표 |
| `tools/dev_ministry_fighter_preview.py`·`dev_ministry_fighter_reel.py` | `--player`·`--rival`·`--opponent cpu`·`--level`, 컴퓨터끼리 대전 녹화 |
| `tests/test_ministry_fighter_*.py`(`test_ministry_fighter_cpu.py` 새 파일) | 과제마다 |
| `output/design/ministry-fighter-20261113/web/`(추적하지 않음) | 브라우저 확인판의 캐릭터·상대·난이도 고르기 |

---

### 과제 1: 자리 대칭 마무리 (조작 확장 검토에서 미룬 둘)

**파일:** 고치기 `ministry_fighter/match.py`, `fighter.py`, `tests/test_ministry_fighter_match.py`.

**내놓는 것:**
- `Fighter.add_shove(distance: int, toward: int) -> None`: 지금 남은 밀림에 방향을 붙여 더하고(`남은 거리 × 방향 + distance × toward`) `PUSH_TICKS`로 다시 나눈다. `shove`는 그대로(덮어쓰기).
- `Match._resolve_hits`: 벽 앞 되밀림(`attacker.shove(hit.push * SUB, -toward)`)을 모든 `take_hit`·`take_throw` 뒤로 미뤄 `add_shove`로 준다. 처리 순서(a 먼저, b 먼저)와 결과가 무관해진다.
- `Match._keep_apart`: 두 사람의 x가 같으면 `before`(이 틱에 움직이기 전)의 순서로 갈라 놓는다. `before`도 같거나 없을 때만 지금처럼 왼쪽 자리의 `facing`을 쓴다.

- [ ] 실패하는 시험 쓰기:
  - `test_trading_hits_at_either_wall_ends_mirrored`: 판 A는 왼쪽 사람이 왼쪽 벽(`WALL`)에, 오른쪽 사람이 16도트 옆에 서서 같은 틱에 왼쪽은 `tap(5, "main_light")`, 오른쪽은 `tap(2, "main_light")`(둘 다 4틱째에 닿고 밀림이 6·5로 다르다). 판 B는 오른쪽 벽에서 자리와 입력을 거울로. 40틱 뒤 `_seen(A.fighters[0], False) == _seen(B.fighters[1], True)`이고 반대쪽도 같다.
  - `test_fighters_on_the_same_spot_are_parted_by_where_they_were`(`facing` 네 가지 짝으로 매개변수화): `a.x = b.x = 1600`, `game._keep_apart(before=(1500, 1700))` 뒤 `a.x < b.x`, `before=(1700, 1500)`이면 `a.x > b.x`.
  - 기존 `test_swapping_sides_gives_the_mirror_result`에 시작 자리(`"middle"`·`"left_wall"`·`"right_wall"`)와 시작 체력(100·37)을 매개변수로 더한다.
- [ ] 실패 확인(벽 앞 맞교환은 4도트 차이가 나야 한다) → 구현 → `PY -m pytest tests/test_ministry_fighter_match.py -q` 통과.
- [ ] 커밋 `fix: 정부대전 벽 앞 맞교환과 같은 자리의 좌우 대칭`.

### 과제 2: 캐릭터마다 다른 고유 동작을 받는 자료 검사

**파일:** 고치기 `ministry_fighter/content.py`, `fighter.py`(`_frame`), `tests/test_ministry_fighter_content.py`, `test_ministry_fighter_fighter.py`.

**내놓는 것:**
- `content.STATE_FRAMES: dict[str, int]` = `{"idle": 16, "walk_f": 8, "walk_b": 8, "crouch": 8, "win": 8, "jump": 5, "fall": 5, "getup": 4, "exhausted": 8, "block_stand": 3, "block_crouch": 3, "hit_high": 3, "hit_low": 3}`. `fighter._frame`의 숫자 16·8·5 등은 이 표에서 읽는다(결과는 같다). `run`·`backstep`은 지금처럼 시트의 장 수를 쓴다.
- `REQUIRED_UNIQUE`를 없앤다. 시트 필수 그림은 `REQUIRED_COMMON + ("intro",)`이고, 고유 동작 그림은 지금 있는 '동작이 가리키는 그림이 시트에 있는가' 검사가 맡는다.
- `_sheet`: `STATE_FRAMES`에 있는 그림의 장 수가 다르면 `"{목록}: {이름}은 {n}장이어야 합니다"`. PNG 파일 앞 8바이트가 PNG 머리(`b"\x89PNG\r\n\x1a\n"`)가 아니면 `"{그림}: 그림 시트를 읽지 못했습니다"`(1단계 미룬 지적).
- `_character`: 커맨드는 `super` 하나와 다른 셋, 모두 넷이어야 하고(`"커맨드는 필살기 하나와 특수기 셋이어야 합니다"`), 커맨드마다 `light`·`heavy`가 있어야 한다.

- [ ] 실패하는 시험 쓰기(기존 `copy` 고정물과 `_problems`를 쓴다):
  - `test_a_character_may_name_its_own_unique_moves`: 사본에서 `special_breeze` 그림 이름을 `special_gust`로 시트 목록과 캐릭터 파일 양쪽에서 바꾸면 문제 없이 읽힌다.
  - `test_state_animation_needs_its_fixed_frame_count`: 사본 시트 목록의 `idle` 칸을 15개로 줄이면 문제에 `idle`과 `16`이 있다.
  - `test_commands_need_one_super_and_three_specials`: `qcb`를 지우면 문제가 난다. `super`의 `heavy`를 지워도 문제가 난다.
  - `test_unreadable_sheet_image_is_a_problem`: 사본 `climate.png`에 `b"not a png"`를 쓰면 `"climate.png: 그림 시트를 읽지 못했습니다"`.
  - 기존 시험의 `REQUIRED_UNIQUE` 줄(193·194행)은 `STATE_FRAMES`와 `intro`를 보는 시험으로 바꾼다.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_fighter.py -q` 통과.
- [ ] 커밋 `refactor: 정부대전 고유 동작 이름을 캐릭터 자료에 맡기기`.

### 과제 3: 맨몸 자세 한 벌과 국방부 겉모습

**파일:** 만들기 `tools/ministry_fighter_art/poses/bare.json`, `looks/defense.py`. 고치기 `rig.py`, `poses.py`, `sheet.py`, `tests/test_ministry_fighter_art.py`. 시트 `ministry_fighter/data/2026/sprites/defense.{png,json}`(굽기).

**내놓는 것:**
- `rig.BARE_STANCE: Pose`: 맨몸으로 서 있는 모습(두 주먹을 가슴 앞에, 시작값 `bh=(6, 50)`, `fh=(17, 44)`, `spin=0`. 그림을 보며 고친다). `rig.staff_of`는 두 손이 같은 자리여도 0으로 나누지 않는다(거리를 0.01 이상으로).
- `poses.load(name: str, default: rig.Pose = rig.Pose()) -> dict[str, Animation]`: 동작마다 `base`를 `default`에서 시작한다. 기후부 파일은 기본값 그대로라 결과가 같다.
- `sheet.Source(look, pose_files, stance)`(`stance`는 `"equipped"`·`"bare"`), `sheet.STANCE_POSES = {"equipped": rig.Pose(), "bare": rig.BARE_STANCE}`. `CHARACTERS["defense"] = Source(defense.LOOK, ("bare",), "bare")`(고유 동작은 과제 4에서 더한다).
- `bare.json`: `equipped.json`과 **같은 이름의 공통 동작 29개**, `STATE_FRAMES`의 장 수, `run`·`backstep`은 장비 자세와 같은 장 수. 손은 주먹이고 `free`·`freeb`는 쓰지 않는다. 기본기는 위 '맨몸 기본기' 줄의 모습, 잡기는 붙잡기 → `throw_toss` 업어치기, 이겼을 때는 주먹을 들어 올린다. 나머지(걷기·달리기·점프·막기·맞기·넘어지기·일어서기·지침)는 장비 자세의 몸놀림을 따르고 손만 주먹 가드다.
- `looks/defense.py`: `PAL`·`PARTS`·`LOOK`. 부위는 뒤에서 앞으로 뒷다리·앞다리·뒷팔(주먹)·몸통(티·공무원증)·머리(단발, 얼굴)·앞팔(손목 보호대·주먹). 얼굴은 `climate.face`를 그대로 쓰므로 팔레트에 `eye`·`white`·`hairS`·`blush`·`mouth`·`sky`·`line`이 있어야 한다.

- [ ] 실패하는 시험 쓰기:
  - `test_bare_stance_has_every_common_move_with_the_same_frame_counts`: `set(poses.load("bare", rig.BARE_STANCE)) == set(content.REQUIRED_COMMON)`, `STATE_FRAMES`의 장 수와 같고 `run`·`backstep`은 `equipped`와 같다. 어느 자세도 `free`·`freeb`를 쓰지 않는다.
  - `test_two_hands_on_the_same_spot_do_not_break_the_staff_line`: `rig.solve(rig.Pose(bh=(10, 50), fh=(10, 50)), n=36, tick=0, vel=0, angle=0)`가 예외 없이 끝난다.
  - 기존 그림 시험(손발이 뼈 길이 안, 머리가 칸 단위, 장마다 그림이 비거나 잘리지 않음, 팔레트 색만, 두 눈 폭이 같음)을 `("climate", "defense")`로 매개변수화한다. 국방부는 이 과제에서 공통 29개만 있다.
- [ ] 실패 확인 → 구현(자세·겉모습은 `--sheet` 동작 모음 그림을 보며 다듬는다: `PY tools/dev_ministry_fighter_reel.py --sheet --character defense --out output/design/ministry-fighter-20261113/defense-common`) → `PY tools/dev_ministry_fighter_bake.py` → `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_tools.py -q` 통과(기후부 시안 대조·1단계 도트·`--check` 포함).
- [ ] 커밋 `feat: 정부대전 맨몸 자세 한 벌과 국방부 겉모습`.

### 과제 4: 국방부 고유 동작·수치를 넣고 명단에 올리기

**파일:** 만들기 `tools/ministry_fighter_art/poses/defense.json`, `ministry_fighter/data/2026/characters/defense.json`. 고치기 `sheet.py`(`pose_files=("bare", "defense")`), `edition.json`, `sprites/defense.*`(다시 굽기), `tests/test_ministry_fighter_{art,content,fighter,match,labels}.py`.

**내놓는 것:**
- `defense.json`(자세): `special_rush`·`special_axe`·`special_knee`·`super`·`intro` 다섯 개만. 공통 동작 이름을 덮어쓰지 않는다.
- `characters/defense.json`: `"stance": "bare"`, 위 '국방부 기술' 표와 맨몸 기본기 12개, 잡기, 커맨드(`qcf`→`special_rush_*`, `qcb`→`special_axe_*`, `charge_up`→`special_knee_*`, `super`), 기술 이름(`5분 대기`·`철통 경계`·`기상 나팔`·`마지막 구호는 생략`). 수치(`stats`): 체력 100, 걷기 22/18, 달리기 48, 점프 `air_ticks` 36·`jump_speed` 26, 나머지는 기후부와 같다.
- `edition.json` 명단 둘째 줄 `{"id": "defense", "name": "국방부", "short_name": "국방부", "lineage": []}`.

- [ ] 실패하는 시험 쓰기:
  - `test_defense_is_built_from_the_bare_stance_and_its_own_five_moves_only`(설계 8절 2단계 합격 기준): `poses.load("defense", rig.BARE_STANCE)`의 이름이 위 다섯 개와 같고 `content.REQUIRED_COMMON`과 겹치지 않으며, `sheet.CHARACTERS["defense"].pose_files == ("bare", "defense")`.
  - 내용: 명단을 읽으면 캐릭터가 둘이고 국방부는 `stance == "bare"`, 두 사람의 `stats.health`가 같다.
  - 동작: `test_defense_axe_kick_beats_a_crouching_block_but_not_a_standing_one`(앉아 막는 연습 상대는 맞고 서서 막으면 막힌다), `test_defense_knee_is_invulnerable_at_the_start`(무적 틱에 기후부 서서 장비 약이 지나간다), `test_defense_rush_moves_forward_and_hits_twice`, `test_defense_super_hits_five_times_and_knocks_down`.
  - 대칭: `test_swapping_sides_with_two_different_characters_gives_the_mirror_result`: `Match(climate, defense)`와 `Match(defense, climate)`에 과제 1의 `_varied` 입력을 맞바꿔 넣는다.
  - 기술표: 국방부 첫 두 줄은 `"손 약 Z   손 강 X"`, `"발 약 A   발 강 S"`, 잡기 줄은 `"잡기 붙어서 → + 손 강   막기 ← 또는 ↙"`, 기술 줄은 `"5분 대기 — ↓↘→ + 약·강"`부터, 마지막 줄은 `"마지막 구호는 생략 — ↓↘→ ↓↘→ + 단추 (기력 가득)"`. 창 시험: 두 캐릭터의 기술표 줄이 모두 화면 폭 안에 들어간다(`render.text_font`로 잰 폭 + 왼쪽 여백 14도트 ≤ `VIEW_W`, 배율 3).
- [ ] 실패 확인 → 구현(타격 범위는 `--sheet` 동작 모음 그림에서 잰다) → 굽기 → `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py`(파일 이름을 모두 적는다) 통과.
- [ ] 국방부 동작 모음 영상을 만든다: `PY tools/dev_ministry_fighter_reel.py --sheet --character defense --out output/design/ministry-fighter-20261113/defense --ffmpeg <ffmpeg>`. 사용자에게 보내 겉모습 승인을 받는다(설계 13절). 기다리는 동안 과제 5부터 진행한다. 겉모습이 바뀌면 다시 굽기만 하면 된다.
- [ ] 커밋 `feat: 정부대전 국방부(맨몸형) 고유 동작과 수치`.

### 과제 5: 창·미리보기에서 캐릭터 고르기

**파일:** 고치기 `ministry_fighter/window.py`, `tools/dev_ministry_fighter_preview.py`, `tests/test_ministry_fighter_window.py`, `test_ministry_fighter_tools.py`.

**내놓는 것:**
- `MinistryFighterWindow(parent=None, *, content_folder=None, player: str = "climate", rival: str = "climate", opponent: str = "stand", show_input: bool = False)`. `PLAYER` 상수를 없애고 `self.player`·`self.rival`(식별자)을 쓴다. 기술표·입력 표시는 `player`의 것. 명단에 없는 식별자면 자료 오류와 같은 안내 화면(`mode == "notice"`)이고 `_logger.error("정부대전 캐릭터가 명단에 없습니다")`를 남긴다.
- 미리보기: `--player`·`--rival`(선택지 `CHARACTER_IDS = ("climate", "defense")`, 기본 `climate`). 시작 JSON에 `player`·`rival`을 더한다.

- [ ] 실패하는 시험 쓰기: `player="defense"`면 `match.fighters[0].character.id == "defense"`이고 기술표 첫 줄이 `"손 약 Z   손 강 X"`. `rival="defense"`면 오른쪽 사람이 국방부. `player="nobody"`면 `mode == "notice"`이고 예외가 나지 않는다. 미리보기 `--check-only --player defense --rival climate`의 JSON에 두 값이 있다.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_window.py tests/test_ministry_fighter_tools.py -q` 통과.
- [ ] 커밋 `feat: 정부대전 미리보기에서 캐릭터 고르기`.

### 과제 6: 컴퓨터 상대 — 보고 움직이고 막고 치기

**파일:** 만들기 `ministry_fighter/cpu.py`, `tools/dev_ministry_fighter_balance.py`(이 과제에서는 `SeededDice`만), `tests/test_ministry_fighter_cpu.py`. 고치기 `tests/test_source_layout.py`(새 개발 도구를 `build.spec`·`build_app.py`에 넣지 않는 목록에 `dev_ministry_fighter_balance` 추가). `tests/test_security_scan_rules.py`·`test_packaging.py`는 이미 `ministry_fighter/`를 본다(`secrets`는 앱이 이미 쓰는 모듈이라 excludes와 겹치지 않는다).

**내놓는 것:**
- `cpu.Level`(frozen dataclass): `reaction: int`, `block: int`, `attack: int`, `special: int`, `anti_air: int`, `rest: tuple[int, int]`, `combo: bool`, `meter: str`. `cpu.LEVELS: dict[str, Level]`(순서 `easy`·`normal`·`hard`, 값은 위 표).
- `cpu.SecretDice`: `randbelow(n: int) -> int`(`secrets.randbelow`).
- `cpu.Cpu(level: str = "normal", dice=None)`: `dice`가 없으면 `SecretDice()`. `frame(match, side: int) -> InputFrame`, `reset() -> None`(계획한 입력·본 기록·쉬는 틱을 비운다), `level` 속성(바꾸면 다음 결정부터 적용, 모르는 이름은 `ValueError`), `busy -> bool`(계획한 입력이 남았는가).
- 동작 규칙:
  - 판이 `"fight"`가 아니거나 자기가 입력을 받지 않는 상태(`LOCKED`)면 `InputFrame()`을 내고 계획을 비운다.
  - 상대의 모습(`x`·`y`·`state`·`move`·`move_tick`)과 상대 탄(`x`·방향)을 틱마다 적어 두고 `reaction` 틱 전 것으로 판단한다(기록이 그만큼 안 쌓였으면 가장 오래된 것).
  - 앞·뒤는 `match.facing_next(side)`와 상대가 있는 쪽으로 정한다(앞 = 상대 쪽).
  - 막기: 보이는 위협(상대 동작에 타격이 있고 그 범위 끝 + 6도트 안, 또는 나를 향한 탄이 80도트 안, 또는 뛰어든 상대가 60도트 안)이 **새로** 나타나면 `block`%로 한 번 굴린다. 막기로 했으면 위협이 사라질 때까지 뒤(`4`)를 쥔다. 상대가 공중이거나 동작의 `guard`가 `"high"`면 서서, 아니면 앉아(`1`).
  - 결정(쉬는 틱이 끝나고 계획이 비고 내가 `actionable()`일 때): 거리에 따라 기본기(동작 자료의 범위 끝 `max(hit.box[2])`가 거리 이상인 것 가운데 하나), 붙어 있으면 잡기(`tap(6, "main_heavy")`), 멀면 걷기·달리기(`hold(6)` 두 번 누르기)·앞 점프 후 내려오며 점프 기본기, 가끔 물러나기. 벽(`match.WALL` 안 4도트)에 등을 대고 있으면 물러나기를 고르지 않는다.
- `tools/dev_ministry_fighter_balance.py`: `SeededDice(seed: int)`(`randbelow` 하나, 시험·도구의 재현용 선형 합동 생성기).

- [ ] 실패하는 시험 쓰기(`tests/test_ministry_fighter_cpu.py`, 주사위는 `SeededDice`):
  - `test_same_dice_gives_the_same_match`: 같은 씨앗의 `Cpu` 대 연습 상대 '가만히' 두 판의 `snapshot()`이 1,200틱 동안 같다.
  - `test_cpu_walks_in_and_hits_a_standing_dummy`: 보통, 시작 거리에서 600틱 안에 연습 상대 체력이 준다. 왼쪽 자리(`side=0`)와 오른쪽 자리에서 모두.
  - `test_hard_blocks_most_shots_and_easy_few`: 오른쪽 기후부가 110도트 밖에서 산들바람(약)을 한 번 쏘는 장면을 씨앗 20개로 만들고 컴퓨터가 그 탄에 **맞은** 판을 센다(막거나 뛰어 피하면 안 맞은 것). 어려움 6개 이하, 쉬움 12개 이상.
  - `test_cpu_blocks_low_attacks_crouching_and_jump_ins_standing`: `block`이 100인 `Level`을 넣으면 앉아 발 약에는 `1`, 점프 장비 강에는 `4`를 쥔다.
  - `test_cpu_throws_when_close`: 붙어 서 있는 연습 상대를 어려움이 씨앗 20개 가운데 하나 이상에서 120틱 안에 잡는다(`held`).
  - `test_cpu_backed_against_the_wall_still_fights`: 왼쪽 벽에 세우고 상대가 붙어 있을 때 씨앗 10개 모두 300틱 안에 `attack`이나 `air` 상태가 된다.
  - `test_cpu_is_quiet_during_intro_and_after_the_match` 와 `test_reset_forgets_a_half_entered_plan`(계획 도중 `reset()`하면 `busy`가 거짓).
  - `test_unknown_level_is_refused`: `Cpu("nightmare")`, `cpu.level = "x"` 모두 `ValueError`.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_cpu.py tests/test_security_scan_rules.py -q` 통과.
- [ ] 커밋 `feat: 정부대전 컴퓨터 상대(보기·막기·기본기·잡기)`.

### 과제 7: 컴퓨터 상대 — 특수기·이어 넣기·기력

**파일:** 고치기 `ministry_fighter/cpu.py`, `tests/test_ministry_fighter_cpu.py`.

**내놓는 것:**
- `cpu.motion_frames(motion: str, buttons: tuple[str, ...]) -> list[InputFrame]`(바라보는 쪽 기준): `qcf` = `2, 2, 3, 3, 6+단추`, `qcb` = `2, 2, 1, 1, 4+단추`, `super` = `2, 3, 6, 2, 3, 6+단추`(각 1틱), `charge_up` = `2`를 `inputs.CHARGE_TICKS + 2`틱 뒤 `8+단추`. `buttons`가 둘이면(같은 줄의 약·강) 강화판이다.
- `cpu.roles(character) -> dict[str, str]`: 커맨드 → `"shot"`(약 판에 탄이 있다), `"rise"`(약 판이 0틱부터 무적), `"rush"`(약 판에 전진과 타격이 있다), `"strike"`(그 밖). 기후부: qcf shot·qcb rush·charge_up rise. 국방부: qcf rush·qcb strike·charge_up rise.
- 동작 규칙(결정에 더한다): 칠 때 `special`%로 특수기 — `shot`은 60도트 밖, `rush`·`strike`는 닿는 거리, `rise`는 뛰어드는 상대를 볼 때(`anti_air`%) 모아 둔 경우에만. 모으는 기술이 있으면 중간 거리에서 기다릴 때 앉아서 기다린다(모으기). 모으지 못했으면 대공은 기본기 가운데 범위 위 끝(`hit.box[3]`)이 가장 높은 것. `combo`면 이어 넣기가 되는 기본기(`cancel > 0`)를 친 뒤 바로 `rush`·`shot` 커맨드를 넣는다. `meter`가 `"super"`·`"all"`이면 기력 100에서 필살기, `"all"`이면 기력 50 이상에서 강화판도 쓴다.

- [ ] 실패하는 시험 쓰기:
  - `test_motion_frames_make_each_command`(두 캐릭터 × 커맨드 넷 × 약·강·강화판): 멀리 떨어진 서 있는 상대 앞에서 `motion_frames`를 그대로 넣으면 그 판의 동작이 나간다(강화판은 기력 50, 필살기는 기력 100). ↓↙←의 끝이 막기·뒤로 빠지기로 읽히지 않는다.
  - `test_roles_read_the_move_data`: 위 두 캐릭터의 쓰임.
  - `test_hard_cancels_a_landed_normal_into_a_special_and_easy_never_does`: 연습 상대 '가만히' 앞에서 씨앗 10개 × 1,200틱. 닿은 기본기에서 중립을 거치지 않고 특수기로 바뀐 횟수가 어려움은 3번 이상, 쉬움은 0번.
  - `test_easy_never_spends_meter_and_hard_uses_the_super`: 기력 100으로 시작해 1,800틱. 쉬움은 `cost > 0` 동작을 한 번도 내지 않고, 어려움은 씨앗 5개 가운데 3개 이상에서 필살기를 낸다.
  - `test_hard_answers_jump_ins_more_than_easy`: 50도트에서 앞으로 뛰어드는 대본 상대(80틱마다)를 씨앗 10개로. 뛰어든 상대가 공중에서 맞은 횟수가 어려움 > 쉬움이고 어려움은 10번 가운데 4번 이상.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_cpu.py -q` 통과.
- [ ] 커밋 `feat: 정부대전 컴퓨터 상대(특수기·이어 넣기·기력)`.

### 과제 8: 난이도 맞추기와 승률표

**파일:** 고치기 `tools/dev_ministry_fighter_balance.py`, `ministry_fighter/cpu.py`(`LEVELS` 값), `data/2026/characters/defense.json`(수치), `tests/test_ministry_fighter_cpu.py`, `test_ministry_fighter_tools.py`.

**내놓는 것:**
- `balance.Masher(dice)`: `frame(match, side) -> InputFrame`. '격투 게임을 처음 하는 사람'의 대역이다: 대개 앞으로 걷고, 6~20틱마다 네 단추 가운데 하나를 아무렇게나 누르고, 가끔 뛰거나 잠깐 뒤로 간다. 커맨드는 일부러 넣지 않는다.
- `balance.play(left, right, left_id: str, right_id: str, *, round_ticks: int = 3600) -> str`: 두 조종기(`frame(match, side)`)로 한 판을 끝까지 돌려 `match.result`를 돌려준다.
- `balance.main(argv)`: `--matches N`(기본 20), `--seed S`. 표 두 개를 찍는다: ① 난이도마다 Masher 대 컴퓨터의 Masher 승수, ② 보통 컴퓨터끼리 두 캐릭터의 승수(자리를 반씩 바꾼다).
- 합격 기준(씨앗 고정, 시험으로 고정):
  - Masher가 쉬움에게 10판 가운데 7판 이상 이긴다. 어려움에게는 2판 이하.
  - Masher 승수: 쉬움 ≥ 보통 ≥ 어려움.
  - 보통 컴퓨터끼리 기후부 대 국방부 12판(자리 반씩)에서 두 캐릭터 모두 4~8승.
- 맞추는 순서: `LEVELS`를 먼저 고치고, 캐릭터 승률이 기울면 국방부 수치(피해·틱·범위)를 고친다. 기후부 수치는 사용자가 해 본 값이라 마지막에만 건드린다. 최종 표를 작업 기록에 남긴다.

- [ ] 실패하는 시험 쓰기: `test_a_button_masher_beats_easy_and_loses_to_hard`, `test_masher_wins_fall_as_the_level_rises`, `test_two_characters_are_even_at_normal`, 도구 시험 `test_balance_tool_prints_both_tables`(`--matches 2`).
- [ ] 실패 확인 → 값 맞추기 → `PY -m pytest tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_tools.py -q` 통과. 이 두 파일이 합쳐 40초를 넘으면 판 수를 줄이고 기준은 같은 비율로 바꾼다.
- [ ] 커밋 `feat: 정부대전 난이도 맞추기와 승률표`.

### 과제 9: 창에서 컴퓨터 상대와 난이도

**파일:** 고치기 `ministry_fighter/controllers.py`, `labels.py`, `window.py`, `tools/dev_ministry_fighter_preview.py`, `tests/test_ministry_fighter_{window,labels,tools}.py`.

**내놓는 것:**
- `controllers.OPPONENTS = KINDS + ("cpu",)`, `controllers.make_opponent(kind: str, level: str = "normal", dice=None)`: `"cpu"`면 `cpu.Cpu(level, dice)`, 아니면 `Dummy(kind)`.
- `labels.LEVEL_NAMES = {"easy": "쉬움", "normal": "보통", "hard": "어려움"}`.
- 창: `MinistryFighterWindow(..., opponent: str = "stand", level: str = "normal", ...)`. 상대 조종기는 `self._opponent`(지금의 `self._dummy`를 이름만 바꾼다)이고 `restart()`가 새로 만든다. 멈춤 메뉴는 상대가 컴퓨터일 때 `[계속하기, 기술표, 난이도 보통, 다시 겨루기]`(`MENU_LEVEL = "난이도"`, 줄은 `f"{MENU_LEVEL} {LEVEL_NAMES[level]}"`). 그 줄을 고르면 다음 난이도로 바뀌고 메뉴에 남으며 컴퓨터에 바로 적용된다. 연습 상대일 때는 그 줄이 없다.
- 미리보기: `--opponent`에 `cpu`, `--level {easy,normal,hard}`(기본 `normal`). 시작 JSON에 `level`.

- [ ] 실패하는 시험 쓰기: 컴퓨터 상대의 메뉴 줄 넷과 순서, 난이도 줄을 세 번 고르면 쉬움→어려움→쉬움…으로 돌고 `window._opponent.level`이 따라 바뀐다, 연습 상대면 줄이 셋, `restart()` 뒤 상대가 새 조종기(`busy`가 거짓), 미리보기 `--check-only --opponent cpu --level hard`의 JSON.
- [ ] 실패 확인 → 구현 → `PY -m pytest tests/test_ministry_fighter_window.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_tools.py -q` 통과. 미리보기를 실제로 6초 띄워 오류 없이 뜨는지 본다(`--player defense --rival climate --opponent cpu --level easy`).
- [ ] 커밋 `feat: 정부대전 창에서 컴퓨터 상대와 난이도`.

### 과제 10: 영상·브라우저 확인판·기록과 전체 검사

**파일:** 고치기 `tools/dev_ministry_fighter_reel.py`, `tests/test_ministry_fighter_tools.py`, `docs/work/2026-11-13-ministry-fighter.md`, 설계 문서 14절(2단계 상태 한 줄). 추적하지 않는 `output/design/ministry-fighter-20261113/web/{glue.py,template.html}`.

**내놓는 것:**
- 녹화: `--match --cpu {easy,normal,hard} --left ID --right ID --seed S`면 컴퓨터끼리 한 판을 녹화한다(주사위는 `SeededDice`). `--cpu`가 없으면 지금 대본 그대로(기후부).
- 브라우저 확인판: `glue.py`에 `set_characters(player, rival)`, `set_opponent(kind)`(`cpu` 포함), `set_level(level)`. 화면에 내 캐릭터·상대 캐릭터·상대(가만히…/컴퓨터)·난이도 고르기. `build_web.py`로 다시 묶고 Chrome으로 열어 국방부로 컴퓨터와 겨뤄 본다(콘솔 오류 없음).
- 사용자에게 보낼 것: 브라우저 확인판 HTML, 국방부 동작 모음 MP4(과제 4), 컴퓨터끼리 대전 MP4(보통, 기후부 대 국방부).

- [ ] 도구 시험: `--match --cpu normal --left climate --right defense --seconds 2`가 장을 쓴다.
- [ ] `PY tools/verify.py full`(깨끗한 작업 폴더) 통과, 실행 ID를 작업 기록에 남긴다.
- [ ] 작업 기록에 '2단계' 절: 계획과 달라진 것, 최종 난이도 값과 승률표, 사용자 확인 목록(아래), 미룬 지적.
- [ ] 커밋 `docs: 정부대전 2단계 작업 기록`.

**사용자 확인 목록(2단계):**
1. 국방부 겉모습과 움직임(동작 모음 영상). 기후부와 나란히 놓아 수준이 같은가(설계 13절).
2. 국방부 기술 넷의 느낌이 이름(5분 대기·철통 경계·기상 나팔·마지막 구호는 생략)과 맞는가.
3. 쉬움이 처음 하는 사람에게 할 만한가, 어려움이 충분히 어려운가.
4. 컴퓨터가 사람처럼 보이는가(너무 기계처럼 막거나, 멍하니 서 있지 않은가).
5. 기후부 대 국방부가 한쪽으로 기울지 않았는가.

# 「정부대전 2026」 1단계(뼈대) 구현 계획

> **상태(2026-11-13):** 구현·검증 완료, 사용자 확인 대기. 계획과 달라진 것(공통 동작 19개, 무대 끝 18·벌어짐 188도트, 타격 순간 멈춤, 커맨드 판정 조임 등)과 검증 증거는 [작업 기록](../../work/2026-11-13-ministry-fighter.md)에 있다.
>
> **작업자에게:** 이 계획은 superpowers:executing-plans(이 세션에서 직접 구현) 또는 superpowers:subagent-driven-development로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다.

**목표:** 개발 미리보기 도구로 창을 띄워 기후에너지환경부 캐릭터끼리 1대1을 실제 키보드로 겨뤄 볼 수 있게 한다(조작감·그림 수준 확인용).

**구조:** 그림은 개발 도구가 도형·뼈대 자세에서 도트 시트(PNG)를 구워 저장소에 두고, 게임은 시트와 JSON만 읽는다. 대전 규칙은 Qt 없는 모듈이 60틱/초 고정 간격으로 계산하고, 창은 입력·시간·그리기·수명만 맡는다.

**기술:** Python 3.13, PySide6 6.11.2(지금 있는 것만), pytest. 새 의존성 없음.

**설계 문서:** [`docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`](../specs/2026-11-12-ministry-fighter-design.md) (14절 1단계). 그림 기준 구현: [`character-motion.html`](../specs/2026-11-12-ministry-fighter/character-motion.html).

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 틱 | 60틱/초 고정, 그리기도 같은 박자 | 커맨드 입력이 빠르게 읽혀야 한다 |
| 무대 | 폭 320 도트, 화면(224)이 두 사람 가운데를 따라간다 | 원거리 기술이 쓸모 있으려면 화면보다 넓어야 한다 |
| 그림 | 미리 구운 PNG 시트(설계 8절이 권한 쪽) | 실행이 가볍고 결과를 눈으로 확인할 수 있다 |
| 겉모습 자료 | `tools/` 아래 Python 그리기 코드(EXE에 안 들어감). 자세·수치·명단은 JSON | 겉모습은 자세에 따라 휘는 곡선이라 JSON으로 적기 어렵다(설계 11절 '내용은 데이터로'의 예외) |
| 1단계 상대 | 연습 상대(가만히·앉기·막기·점프·번갈아 치기) | 컴퓨터 상대는 2단계다 |
| 1단계에 넣지 않는 것 | 저장(3단계), 4배 화면 고르기(3단계), 초기화 연결·`build.spec`·주머니 등록·아이콘(5단계), 무대 그림(5단계, 지금은 임시 바닥) | 설계 14절 순서 |
| 멈춤 메뉴 | `계속하기`·`기술표`·`다시 겨루기`만 | 커맨드를 시험하려면 기술표가 지금 필요하다 |
| 기본기 이어 넣기(캔슬) | 없음 | 조작감을 본 뒤 2단계에서 정한다 |

### 대전 수치 (1단계 초안, 사용자가 해 본 뒤 고친다)

- 좌표: x는 1/16 도트 정수, 높이도 같다. 체력 100, 기력 0~100, 한 판 3,600틱(60초).
- 걷기 앞 20·뒤 16(1/16 도트/틱). 점프: 준비 4틱, 공중 38틱, 꼭대기 34 도트, 가로 24. 몸통 폭 14 도트.
- 기력: 때리면 피해×1.5, 막히면 ×0.5, 맞으면 ×1, 특수기 쓰면 +4.
- 넘어뜨리는 것: 잡기, 솟바람, 필살기 마지막 타, 공중에서 맞은 모든 타격. 일어설 때까지 맞지 않는다.

| 동작 | 입력 | 시동/유지/회복(틱) | 피해 | 막는 법 |
|---|---|---|---|---|
| 가볍게(짧게 찌르기) | Z·J | 4/3/7 | 4 | 서서·앉아서 |
| 세게(길게 찌르기, 시안의 찌르기) | X·K | 9/4/15 | 9 | 서서·앉아서 |
| 앉아 치기(발목 쓸기) | 앉아서 단추 | 6/4/12 | 6 | 앉아서만 |
| 점프 치기(내려 찍기) | 공중에서 단추 | 5/착지까지/4 | 7 | 서서만 |
| 잡기 | 붙어서(18 도트 안) 앞+세게 | 3/2/20 | 12 | 못 막음 |
| 특수기 「산들바람」(회오리 탄, 시안의 회오리) | ↓↘→ + 단추 | 12/–/18 | 8(막으면 1) | 서서·앉아서. 탄 속도 가볍게 2·세게 3.25 도트/틱, 화면에 한 발 |
| 특수기 「바람개비 돌려치기」(돌리며 전진, 2타) | ↓↙← + 단추 | 8/10/16 | 5+5 | 서서·앉아서. 전진 가볍게 24·세게 40 도트 |
| 특수기 「솟바람」(올려치기, 대공) | ↓ 40틱 모았다 ↑ + 단추 | 4/8/22 | 11 | 서서·앉아서. 시동부터 6틱 무적 |
| 필살기 「맑은 하늘 큰바람」(큰 회오리 4타) | ↓↘→↓↘→ + 단추, 기력 100 | 10/–/24 | 6×4 | 서서·앉아서(막으면 타당 1) |
| 등장 | – | 90 | – | – |

- 커맨드 종류는 셋(4분의 1 돌리기 앞·뒤, 모았다 반대로)과 필살기용 두 번 돌리기뿐이다.
- **사무용 키보드 대책**: 대각선은 건너뛰어도 인정(↓ 뒤 10틱 안에 →), 대각선에서 끝나도 인정(↓↘ + 단추), 단추는 마지막 방향 뒤 10틱 안이면 방향키를 뗀 뒤여도 인정, 단추를 먼저 눌렀어도 6틱 기억. 그래서 세 키를 동시에 누를 일이 없다. 점프 준비 4틱 동안은 특수기가 점프를 대신한다(모았다 ↑ 기술용). 좌우를 함께 누르면 나중에 누른 쪽.
- 기술 이름은 임시다(5단계 사용자 훑어보기 대상).

## 전체 제약

- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. 1단계는 **파일을 하나도 쓰지 않는다**.
- `src/optional_mini_apps.py`·`ui_main.py`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`를 고치지 않는다(등록 줄은 5단계).
- `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new` 금지, 문자열 변수 이름을 `ip`로 끝내지 않는다, `bare except` 금지, 파일은 `with open`.
- 리소스는 `app_paths.resource_root()`로 찾는다. QSS 글꼴은 정수 px. 글자는 맑은 고딕을 화면 해상도로 그린다.
- 논리 화면 224×126 도트, 캐릭터 키 36칸, 도트는 기기 픽셀 정수배(100% 3배·125% 4배·150% 5배, 화면이 좁으면 줄인다).
- 피·상처·실제 무기·정부 상징·기관 로고·실존 인물 없음. 진 쪽은 지쳐 주저앉는다.
- 모든 실행·테스트는 합성 데이터 폴더에서 한다. 인터프리터는 main 작업 폴더의 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`).
- `river-game` 브랜치와 `main`은 건드리지 않는다. 병합·push는 사용자가 말할 때만.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **한글 입력 상태**에서 Z·X·J·K·WASD가 다른 키 값으로 온다 → 가상 키 코드로 한 번 더 본다(과제 10 시험).
2. **키를 누른 채 창이 비활성·숨김**되면 떼기 이벤트가 오지 않는다 → 누른 키를 모두 잊는다(과제 10 시험).
3. **값싼 키보드**: 대각선 누락, ↓와 →의 떼는 순서 뒤바뀜, 자동 반복 이벤트 → 커맨드가 그래도 나가고, 자동 반복은 새 입력으로 세지 않는다(과제 5·10 시험).
4. **창이 오래 멈췄다 돌아옴**(타이머 지연) → 밀린 틱을 한꺼번에 돌리지 않는다(한 번에 최대 5틱, 과제 10 시험).
5. **같은 틱에 서로 때림·동시에 체력 0·시간 끝에 체력 같음** → 둘 다 맞고, 무승부로 끝난다(과제 8 시험).
6. **배율이 다른 화면으로 옮김·작은 화면**(1280×720의 150%) → 도트 정수배를 다시 맞추고 창이 화면 안에 든다(과제 10 시험).

## 파일 구조

| 파일 | 맡는 일 |
|---|---|
| `ministry_fighter/__init__.py` | 설명만(주머니 등록 정보는 5단계) |
| `ministry_fighter/view_math.py` | 화면 크기·도트 배율·카메라(Qt 없음) |
| `ministry_fighter/inputs.py` | 키 상태→방향, 입력 기록, 커맨드 판정(Qt 없음) |
| `ministry_fighter/content.py` | 연도판 자료 읽기·검사(Qt 없음) |
| `ministry_fighter/fighter.py` | 캐릭터 한 명의 상태 기계(Qt 없음) |
| `ministry_fighter/match.py` | 1대1 한 판: 두 사람·탄·판정·시간·결과(Qt 없음) |
| `ministry_fighter/controllers.py` | 연습 상대(Qt 없음) |
| `ministry_fighter/render.py` | 시트 읽기, 224×126 장면·체력 줄 그리기, 글자 목록 |
| `ministry_fighter/window.py` | 창·키·타이머·멈춤 메뉴·수명 |
| `ministry_fighter/data/2026/edition.json` | 판 연도·제목·명단(1단계는 기후부 한 명) |
| `ministry_fighter/data/2026/characters/climate.json` | 수치·동작·타격 범위·커맨드 |
| `ministry_fighter/data/2026/sprites/{climate,effects}.{png,json}` | 구운 시트와 목록 |
| `tools/ministry_fighter_art/{rig,raster,effects,reference_reel}.py` | 뼈대·도트 찍기·효과·시안 48장 재현 |
| `tools/ministry_fighter_art/looks/climate.py` | 기후부 겉모습(팔레트·부위·얼굴) |
| `tools/ministry_fighter_art/poses/{equipped,climate}.json` | 장비 자세 공통 동작, 기후부 고유 동작 |
| `tools/dev_ministry_fighter_bake.py` | 시트 굽기, `--check`로 저장소 시트가 최신인지 확인 |
| `tools/dev_ministry_fighter_reel.py` | 동작 모음·대전 녹화를 PNG 장과 MP4로 |
| `tools/dev_ministry_fighter_preview.py` | 합성 데이터 폴더에서 게임 창 띄우기 |
| `tests/test_ministry_fighter_*.py`, `tests/data/ministry_fighter/reference_36.png` | 시험과 시안 기준 그림 |
| `docs/work/2026-11-13-ministry-fighter.md` | 작업 기록(AGENTS.md 절차) |

---

### 과제 1: 폴더·화면 계산·점검 대상 등록·작업 기록

**파일:** 만들기 `ministry_fighter/__init__.py`, `ministry_fighter/view_math.py`, `tests/test_ministry_fighter_view_math.py`, `docs/work/2026-11-13-ministry-fighter.md`(양식 `docs/templates/WORK_NOTE.md`). 고치기 `tests/test_packaging.py`(OpenSSL 전용 hashlib 검사와 excludes 검사의 폴더 목록에 `ministry_fighter`), `tests/test_security_scan_rules.py`(`_SUBMITTED_FOLDERS`에 `ministry_fighter/`).

**내놓는 것:** `VIEW_W=224, VIEW_H=126, GROUND_Y=104, STAGE_W=320, SUB=16`, `dot_scale(dpr: float, max_w_px: int, max_h_px: int) -> int`, `camera_x(a_x: int, b_x: int) -> int`(두 사람 x(1/16 도트)→화면 왼쪽 도트).

- [ ] 시험 작성: `dot_scale(1.0, 4000, 4000)==3`, `1.25→4`, `1.5→5`, `dot_scale(1.5, 1000, 1000)==4`(1120이 안 들어가면 줄인다), 최소 1. `camera_x`는 가운데를 따라가고 0~96으로 묶인다.
- [ ] 실패 확인 → 구현 → `PY tools/verify.py quick --tests tests/test_ministry_fighter_view_math.py tests/test_packaging.py tests/test_security_scan_rules.py` 통과.
- [ ] 커밋 `feat: 정부대전 뼈대 폴더와 화면 계산`.

### 과제 2: 그림 방식을 Qt로 옮기고 시안과 대조

**파일:** 만들기 `tools/ministry_fighter_art/{__init__,rig,raster,reference_reel}.py`, `tools/ministry_fighter_art/looks/{__init__,climate}.py`, `tests/test_ministry_fighter_art.py`, `tests/data/ministry_fighter/reference_36.png`.

**내놓는 것:**
- `rig.Pose`(시안의 `K0` 값: `ux, uy, bh, fh, ffx, ffl, bfx, bfl, spin, amp, bob`), `rig.solve(pose, n: int, tick: int, prev: Pose) -> Skeleton`(시안 `pose()`: 어깨·엉덩이·무릎·팔꿈치·봉 끝, 윗몸은 도트 한 칸 단위), `rig.ik(...)`, `rig.interpolate(keys, t) -> Pose`(smoothstep).
- `raster.render(look, skeleton, n: int = 36) -> Frame`(`Frame.image: QImage`(ARGB32, 안티앨리어싱 없는 도트), `origin_x`, `feet_y`): 부위마다 6배로 그려 칸 한가운데 색을 뽑고(알파 128 이상), 팔레트 가장 가까운 색, 부위 테두리 1칸, 바깥 윤곽만 `line` 색, 얼굴은 칸 단위(시안 `render()`·`face()` 그대로).
- `looks.climate.LOOK`(팔레트 `PAL`과 시안 `PARTS` 15개), `reference_reel.frames(n=36) -> list[Frame]`(시안 `KEYS` 48장, 회오리·별 포함).

- [ ] 기준 그림 만들기: 헤드리스 Chrome으로 `character-motion.html`을 열어 `__scene(36, t)` 48장을 가로로 이어 `reference_36.png`로 저장한다(방법을 작업 기록에 남긴다).
- [ ] 시험 작성: `reference_reel.frames(36)`을 시안과 같은 배경 위에 얹어 `reference_36.png`와 칸 단위로 비교, **장마다 다른 칸 2% 이하**. 모든 칸의 색이 팔레트 안이고 알파는 0 또는 255. 두 눈 폭이 48장 모두 같다. 윗몸 이동이 정수 칸이다.
- [ ] 실패 확인 → 구현 → 통과(Chrome과 Qt의 가장자리 판정 차이로 2%를 넘으면 원인을 찾아 맞춘다. 기준을 풀어야 하면 사용자에게 묻는다).
- [ ] 비교 영상(왼쪽 시안, 오른쪽 Qt, 8배 확대)을 MP4로 만들어 사용자에게 보낸다. ffmpeg는 `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`.
- [ ] 커밋 `feat: 정부대전 그림 방식 Qt 이식(시안 48장 대조)`.

### 과제 3: 뼈대 확장, 장비 자세 공통 동작, 굽기 도구

**파일:** 고치기 `tools/ministry_fighter_art/{rig,raster}.py`, `looks/climate.py`. 만들기 `tools/ministry_fighter_art/poses/equipped.json`, `tools/dev_ministry_fighter_bake.py`, `ministry_fighter/data/2026/sprites/climate.{png,json}`. 시험 `tests/test_ministry_fighter_art.py`, `tests/test_ministry_fighter_tools.py`. 고치기 `tests/test_source_layout.py`(`test_preview_tools_stay_out_of_the_build`에 도구 3개 이름).

**내놓는 것:**
- `Pose`에 `tilt`(엉덩이 중심 온몸 기울기, 넘어지기용)와 `face`(`open`·`shut`·`happy`·`tired`) 추가. 기존 값의 뜻과 시안 대조 시험은 그대로다.
- `equipped.json`: `{"<동작>": {"loop": bool, "keys": [[장 번호, {자세 값}], ...]}}`. 공통 동작 18개: `idle`(16장 반복), `walk_f`, `walk_b`, `jump`, `crouch`, `block_stand`, `block_crouch`, `light`, `heavy`, `crouch_attack`, `jump_attack`, `throw`, `hit_high`, `hit_low`, `fall`, `getup`, `exhausted`, `win`. 장 하나는 5틱(초당 12장)이 기본이다.
- 시트 목록 `climate.json`: `{"cell": [w, h], "origin": [x, feet_y], "animations": {"<동작>": [칸 번호, ...]}}`. PNG는 칸을 16열로 늘어놓는다.
- `PY tools/dev_ministry_fighter_bake.py`(굽기), `--check`(다시 구운 결과가 저장소 파일과 바이트까지 같은지, 다르면 종료 코드 1).

- [ ] 시험 작성: 공통 동작 18개가 목록에 있고 장마다 빈 그림이 아니다. 모든 장의 발 기준점이 같고 칸 밖으로 잘린 부위가 없다(가장자리 1칸이 비어 있다). 팔레트·알파·두 눈 폭 조건이 모든 장에서 성립한다. `--check`가 통과한다. 도구 이름이 `build.spec`·`build_app.py`에 없다.
- [ ] 실패 확인 → 구현(자세는 영상을 보며 다듬는다) → 통과.
- [ ] 커밋 `feat: 정부대전 기후부 공통 동작과 시트 굽기 도구`.

### 과제 4: 기후부 고유 동작과 효과, 동작 모음 영상

**파일:** 만들기 `tools/ministry_fighter_art/poses/climate.json`, `tools/ministry_fighter_art/effects.py`, `tools/dev_ministry_fighter_reel.py`, `ministry_fighter/data/2026/sprites/effects.{png,json}`. 고치기 굽기 도구·시트·시험.

**내놓는 것:**
- 고유 동작 5개: `special_breeze`, `special_spin`, `special_rise`, `super`, `intro`.
- 효과(캐릭터 시트와 따로): `breeze`(작은 회오리 4장 반복), `gale`(큰 회오리), `hit_star`, `block_puff`, `dust`. 회오리는 시안 `wind` 부위의 모양·색이다.
- `PY tools/dev_ministry_fighter_reel.py --sheet --out <폴더> [--ffmpeg <경로>]`: 동작 이름표를 붙인 모음 PNG와 MP4(8배 확대, 동작마다 두 번 반복).

- [ ] 시험 작성: 고유 5개·효과 5개가 목록에 있고 과제 3의 그림 조건을 만족한다. `--sheet`가 PNG를 만들고 ffmpeg가 없으면 PNG 장만 남기고 0으로 끝난다.
- [ ] 실패 확인 → 구현 → 통과 → `--check` 통과.
- [ ] **동작 모음 MP4를 사용자에게 보낸다**(그림 수준 의견은 받는 대로 반영하고, 답을 기다리느라 멈추지 않는다).
- [ ] 커밋 `feat: 정부대전 기후부 고유 동작·효과와 동작 모음 도구`.

### 과제 5: 입력과 커맨드

**파일:** 만들기 `ministry_fighter/inputs.py`, `tests/test_ministry_fighter_inputs.py`.

**내놓는 것:**
- `KeyState`: `press(key: str, tick: int)`, `release(key: str)`, `clear()`, `frame(facing: int) -> InputFrame`. `key`는 `up·down·left·right·light·heavy`.
- `InputFrame(direction: int, light: bool, heavy: bool, light_pressed: bool, heavy_pressed: bool)`: `direction`은 바라보는 쪽 기준 숫자판 표기(5 중립, 6 앞, 4 뒤, 2 아래, 8 위, 대각선 1·3·7·9).
- `History(limit=60)`: `push(frame)`, `command(button: str) -> str | None`. 결과는 `super`·`charge_up`·`qcf`·`qcb`·`None` 순서로 먼저 맞는 것.
- 상수: `STEP_GAP=10`, `MOTION_SPAN=24`, `BUTTON_GAP=10`, `BUTTON_BUFFER=6`, `CHARGE_TICKS=40`, `CHARGE_RELEASE=10`, `SUPER_SPAN=40`.

- [ ] 시험 작성(틱 단위 입력 기록으로):
  - 2,3,6+단추 → `qcf`. 대각선 없이 2 뒤 10틱 안의 6 → `qcf`, 11틱이면 `None`. 왼쪽을 볼 때 거울 입력도 `qcf`.
  - 마지막 방향을 뗀 뒤(5) 10틱 안의 단추 → 인정, 11틱 → `None`.
  - 단추를 먼저 누르고 6틱 안에 커맨드 완성 → 인정.
  - 아래 40틱 뒤 위+단추 → `charge_up`, 39틱이면 `None`. 아래 대각선(1·3)으로 모아도 인정.
  - 2,3,6,2,3,6이 40틱 안 → `super`, 넘으면 `qcf`.
  - 좌우 동시 → 나중에 누른 쪽. 뒤에 누른 키를 떼면 먼저 누른 쪽으로 돌아간다.
  - ↓와 →를 같이 눌렀다가 →를 먼저 뗀 경우(2,3,2)도 3 뒤 10틱 안의 단추면 `qcf`(대각선에서 끝나도 인정). 아래만 누르고 단추(2), 순서가 거꾸로인 6,2는 `None`.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 입력 기록과 커맨드 판정`.

### 과제 6: 자료 읽기와 기후부 수치

**파일:** 만들기 `ministry_fighter/content.py`, `ministry_fighter/data/2026/edition.json`, `ministry_fighter/data/2026/characters/climate.json`, `tests/test_ministry_fighter_content.py`.

**내놓는 것:**
- `data_folder() -> Path`(`resource_root() / "ministry_fighter" / "data"`), `load_edition(folder: Path, year: int = 2026) -> Edition`, `ContentError(problems: list[str])`.
- `Edition(year, title, characters: dict[str, Character])`, `Character(id, name, short_name, lineage, stance, stats, moves: dict[str, Move], commands, sheet: Sheet)`, `Move(name, anim, ticks: tuple[int, ...], active, hitbox, damage, chip, guard, hitstun, blockstun, push, knockdown, advance, invulnerable, cost, projectile)`, `Sheet(path, cell, origin, animations)`.
- `edition.json`: `{"year": 2026, "title": "정부대전 2026", "characters": [{"id": "climate", "name": "기후에너지환경부", "short_name": "기후부", "lineage": []}]}`. 약칭은 구현 때 그 부처가 실제로 쓰는 것을 확인한다(설계 5절).
- `climate.json`은 위 '대전 수치' 표의 값이다. 타격 범위는 발 기준 도트 `[x1, y1, x2, y2]`(오른쪽을 볼 때, y는 위로).
- `REQUIRED_COMMON`(공통 동작 18개 이름), `REQUIRED_UNIQUE`(고유 5개).

- [ ] 시험 작성: 실제 자료가 문제 없이 읽힌다. 고친 사본(`tmp_path`)에서 다음이 각각 `ContentError`로 잡힌다: 필수 동작 누락, 동작의 `ticks` 수와 시트 장 수 불일치, `active`가 총 틱 밖, 피해 음수, 모르는 `guard` 값, 시트 PNG 없음, 명단의 id와 캐릭터 파일 불일치, 커맨드가 없는 동작을 가리킴. `content.py`가 PySide6를 import하지 않는다.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 자료 읽기와 기후부 수치`.

### 과제 7: 캐릭터 상태 기계

**파일:** 만들기 `ministry_fighter/fighter.py`, `tests/test_ministry_fighter_fighter.py`.

**쓰는 것:** 과제 5 `InputFrame`·`History`, 과제 6 `Character`·`Move`.

**내놓는 것:** `Fighter(character, x: int, facing: int)`. 속성 `x, y, facing, health, meter, state, move, state_tick, anim, anim_frame, history`. `state`는 `intro·idle·walk_f·walk_b·crouch·prejump·air·attack·block_stand·block_crouch·hit_high·hit_low·fall·down·getup·exhausted·win`. 메서드 `step(frame: InputFrame) -> None`(자기 혼자의 이동·상태 전이), `actionable() -> bool`, `blocking() -> str | None`(`stand`·`crouch`), `hurtbox() -> tuple | None`, `hitbox() -> tuple | None`(지금 틱에 살아 있는 타격 범위, 화면 좌표), `take_hit(move, blocked: bool) -> None`, `exhaust()`, `celebrate()`.

- [ ] 시험 작성: 앞 20·뒤 16씩 움직인다. 위 → 준비 4틱 뒤 뜨고 38틱 뒤 착지하며 꼭대기가 34 도트다. 아래 → `crouch`. 단추 → 표의 시동·유지·회복 틱대로 `attack`이 흐르고 유지 틱에만 `hitbox()`가 있다. 공격 중에는 걷기·점프가 먹지 않는다. 앉아서 단추 → `crouch_attack`, 공중 단추 → `jump_attack`이고 착지하면 끝난다. `qcf`+가볍게 → `special_breeze`, 준비 4틱 안의 `charge_up` → 점프 대신 `special_rise`. 기력 99에서 `super` 입력은 `special_breeze`가 되고 100이면 `super`가 나가며 기력이 0이 된다. `take_hit`(넘어뜨림) → `fall`→`down`→`getup`→`idle`이고 그동안 `hurtbox()`가 없다. `exhaust()` 뒤에는 입력을 받지 않는다.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 캐릭터 상태 기계`.

### 과제 8: 1대1 한 판과 연습 상대

**파일:** 만들기 `ministry_fighter/match.py`, `ministry_fighter/controllers.py`, `tests/test_ministry_fighter_match.py`.

**내놓는 것:**
- `Match(left: Character, right: Character, *, round_ticks: int = 3600)`. 속성 `fighters: tuple[Fighter, Fighter]`, `projectiles: list[Projectile]`, `effects: list[Effect]`, `tick`, `phase`(`intro·fight·over`), `result`(`None·left·right·draw`), `reason`(`ko·time`), `freeze`(필살기 멈춤 틱). 메서드 `step(left_frame: InputFrame, right_frame: InputFrame) -> None`, `seconds_left() -> int`, `snapshot() -> tuple`(비교·재현용).
- `controllers.Dummy(kind: str)`: `frame(match: Match, side: int) -> InputFrame`. `kind`는 `stand·crouch·block·jump·attack`(`attack`은 90틱마다 가볍게→세게→산들바람 차례).

- [ ] 시험 작성:
  - 서로 겹치지 않게 밀리고 무대 끝(0~320)과 화면 폭(두 사람 거리 200 도트)을 넘지 못한다. 땅에서 쉬는 동안 서로 마주 본다.
  - 가볍게가 닿으면 체력 4가 줄고 `hit_high`, 기력이 표대로 오른다. 뒤를 누르고 있으면 막고 피해 0. 앉아 치기는 서서 막으면 맞고, 점프 치기는 앉아 막으면 맞는다. 잡기는 막아도 들어가고 18 도트 밖이면 헛친다. 같은 공격이 한 번만 맞는다.
  - 산들바람 탄이 날아가 맞고 사라지며, 한 발이 화면에 있는 동안 다음 탄이 나가지 않는다. 탄끼리 만나면 둘 다 사라진다. 막으면 피해 1.
  - 공중에서 맞으면 넘어진다. 넘어진 동안은 맞지 않는다.
  - **같은 틱에 서로 때리면 둘 다 맞는다. 동시에 체력 0 → `draw`. 시간 끝에 체력이 같으면 `draw`, 다르면 많은 쪽.**
  - 체력 0 → 진 쪽 `exhausted`, 이긴 쪽 `win`, `phase=="over"` 뒤에는 입력이 먹지 않는다.
  - 같은 입력 기록으로 두 번 돌리면 `snapshot()`이 틱마다 같다(600틱).
  - `match.py`·`fighter.py`·`controllers.py`가 PySide6·`random`을 import하지 않는다.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 1대1 규칙과 연습 상대`.

### 과제 9: 장면 그리기

**파일:** 만들기 `ministry_fighter/render.py`, `tests/test_ministry_fighter_render.py`.

**내놓는 것:** `Atlas(sheet: Sheet)`: `frame(anim: str, index: int, facing: int) -> QImage`(왼쪽 보기는 뒤집어 캐시). `paint_scene(match: Match, atlases, effects_atlas) -> QImage`(224×126, 배경→그림자→뒤 사람→앞 사람→탄·효과→체력 줄). `scene_texts(match) -> list[Text]`(`Text(x, y, text, px, align, color)`: 남은 시간, 약칭, 결과 문구. 도트 좌표, 키운 뒤 그린다). `upscale(image, k: int) -> QImage`(정수배, 보간 없음).

- 체력 줄 배치는 시안 `battle-screen-size.html`의 '가'다: 얼굴 칸 22×22(x 2, 오른쪽은 W−24), 체력 줄 폭 72·높이 7(y 5), 가운데 시간, 약칭 y 13, 팀 3칸(1단계는 첫 칸만 채움), 기력 줄 50×5(y H−8, 가득 차면 색이 바뀐다). 땅은 y 104.
- 배경은 임시다(하늘·바닥·카메라 이동이 보이는 바닥 줄무늬). 청사 건물은 그리지 않는다.

- [ ] 시험 작성: 그림이 224×126이고 알파가 없다. 체력 50이면 채운 폭이 35칸이고 오른쪽 줄은 오른쪽부터 찬다. 왼쪽을 보는 장이 오른쪽 장의 거울이다. 카메라가 움직이면 캐릭터의 화면 x가 그만큼 준다. `upscale(image, 4)`의 한 도트가 4×4 같은 색이다. 글자 목록에 `기후부`와 남은 초가 있다.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 장면과 체력 줄 그리기`.

### 과제 10: 창, 키, 멈춤 메뉴, 수명

**파일:** 만들기 `ministry_fighter/window.py`, `tests/test_ministry_fighter_window.py`.

**내놓는 것:** `MinistryFighterWindow(parent=None, *, content_folder: Path | None = None, opponent: str = "stand", show_input: bool = False)`.
- 틀: `Qt.Tool | FramelessWindowHint`, `MiniAppTitleBar("정부대전 2026", mini_app_icon_path("upcoming"), self.close)`(아이콘은 5단계), 제목줄 끌기, 아래 띠에 조작 안내. 게임 화면은 입력기를 끈다.
- 키: 방향키·Z·X와 WASD·J·K를 함께 받는다. Esc는 멈춤 메뉴. 한글 입력 상태는 `nativeVirtualKey`로 본다. 자동 반복은 버린다.
- 시간: `QTimer`(`Qt.PreciseTimer`, 16ms). `time.perf_counter` 차이를 1/60초 틱으로 바꾸고 한 번에 최대 5틱. `advance(ticks: int)`는 시험용 직접 진행.
- 모드: `fight`·`paused`(메뉴 `계속하기`·`기술표`·`다시 겨루기`)·`movelist`·`over`(Z·J로 다시 겨루기)·`notice`(자료 오류).
- 수명 규약: `show_near(anchor, available)`, `hide_owned_popups(*, restore=False)`, `cancel_work()`(누른 키 잊기·멈춤·타이머 정지), `fit_to_screen(available=None)`, `shutdown()`. 창 비활성·숨김 → `paused`. 타이머는 보이고 활성이고 `fight`·`over`일 때만 돈다.
- `show_input=True`면 아래 띠에 최근 방향·단추와 인식된 커맨드 이름을 보인다(개발 미리보기 전용 인자, 배포 경로에서는 켜지 않는다).

- [ ] 시험 작성(`app_dir`, `qtbot`):
  - 오른쪽 방향키와 D가 같은 동작이다. 한글 입력 상태를 흉내 낸 키(키 값 없음, 가상 키 0x5A)가 가볍게로 읽힌다. 자동 반복 이벤트는 `press`를 부르지 않는다.
  - 오른쪽을 누른 채 `WindowDeactivate` → 캐릭터가 서고 모드가 `paused`이며 타이머가 멈춘다. 다시 활성화돼도 `계속하기`를 고르기 전에는 틱이 흐르지 않는다.
  - `hide()`·`cancel_work()`·`shutdown()` 뒤 타이머가 돌지 않고, `shutdown()` 뒤 `advance`가 아무것도 바꾸지 않는다.
  - 경과 시간 2초를 한 번에 주어도 5틱만 흐른다.
  - 배율 1.0·1.25·1.5에서 그리는 그림의 기기 픽셀 크기가 672×378·896×504·1120×630이고, 가용 화면 853×480(1280×720의 150%)에서는 배율이 4로 줄어 창이 화면 안에 든다. 배율이 바뀐 화면으로 옮기면 다시 맞춘다.
  - 자료 폴더가 깨지면 `notice` 모드로 뜨고 예외가 새지 않는다.
  - 창을 열고 겨루고 닫아도 `app_dir` 안의 파일 목록이 그대로다(DB·salt·설정·백업, 새 파일 0개).
  - `MiniAppSpec`을 시험 안에서 만들어 `optional_mini_apps.OPTIONAL_MINI_APPS`를 바꿔 끼운 메인 창에서 `_hide_optional_mini_apps`(멈춤·숨김), `_disable_optional_mini_apps`(잠금), `_fit_optional_mini_apps`, `_discard_optional_mini_apps`가 예외 없이 돌고 폐기 뒤 타이머가 멈춰 있다. `src/`는 고치지 않는다.
- [ ] 실패 확인 → 구현 → 통과 → 커밋 `feat: 정부대전 창·키 입력·멈춤 메뉴·수명`.

### 과제 11: 개발 미리보기, 대전 녹화, 마무리 검증

**파일:** 만들기 `tools/dev_ministry_fighter_preview.py`. 고치기 `tools/dev_ministry_fighter_reel.py`, `tests/test_ministry_fighter_tools.py`, `docs/work/2026-11-13-ministry-fighter.md`.

**내놓는 것:**
- `PY tools/dev_ministry_fighter_preview.py [--opponent stand|crouch|block|jump|attack] [--show-input] [--check-only]`: `dev_holiday_theme_preview.prepare_run()`으로 `output/harness/<run-id>/appdata` 합성 폴더를 건 뒤 창을 띄운다. 시작할 때 `{"run_dir", "app_dir"}`를 한 줄 JSON으로 찍는다. 앱 데이터 폴더가 합성 폴더가 아니면 멈춘다.
- `PY tools/dev_ministry_fighter_reel.py --match --out <폴더> --ffmpeg <경로>`: 정해 둔 입력 기록(걷기·점프·기본기·막기·잡기·특수기 셋·필살기·시간 끝)으로 한 판을 돌려 게임 화면을 MP4로 낸다.

- [ ] 시험 작성: `--check-only`가 바깥 `LOCALAPPDATA`가 실제 폴더여도 합성 폴더만 찍고 0으로 끝난다. 도구 3개가 빌드에 들어가지 않는다(과제 3에서 넣은 목록). `--match`가 장을 만든다.
- [ ] 실패 확인 → 구현 → 통과.
- [ ] 직접 띄워 확인: 창이 뜨고 키가 먹는지, 한글 입력 상태에서도 되는지(화면 캡처는 기본 Qt 플랫폼에서 해야 한글이 나온다).
- [ ] `PY tools/verify.py full`(깨끗한 작업 폴더에서, 도는 동안 파일을 고치지 않는다) → 실행 ID와 `summary.md`를 작업 기록에 적는다.
- [ ] 작업 기록 갱신(완료 조건, 검증 표, 남은 수동 확인, 사용자에게 물을 것) → 커밋 `docs: 정부대전 1단계 작업 기록`.
- [ ] **사용자에게 넘긴다**: 대전 녹화 MP4, 실행 명령, 조작법, 확인해 달라는 것(커맨드가 실제 키보드에서 잘 나가는지, 속도·거리감, 그림 수준, 기술 이름).

## 1단계가 끝나면 사용자가 해 보는 방법

PowerShell에서(작업 폴더 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`):

```powershell
D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe tools\dev_ministry_fighter_preview.py --opponent attack --show-input
```

## 자체 점검

- 설계 14절 1단계의 항목(창, 그림 방식 Qt 이식, 기후부 공통·고유 동작 전부, 같은 캐릭터 1대1, 수명, 개발 미리보기 도구)마다 과제가 있다: 창·수명 10, 그림 2~4, 1대1 5~9, 도구 3·4·11.
- 설계 4절의 공통 동작 가운데 `걷기 앞·뒤`·`서서/앉아 막기`·`맞기 위·아래`·`넘어지기`·`일어서기`·`지쳐 주저앉기`·`이겼을 때`가 과제 3 목록에 모두 있다.
- 1단계에서 일부러 미룬 것은 맨 위 표에 적었다(저장, 4배 화면, 초기화 연결, `build.spec`, 등록, 아이콘, 무대, 20명 명단 대조).

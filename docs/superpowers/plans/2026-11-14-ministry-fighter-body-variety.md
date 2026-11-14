# 「정부대전 2026」 몸 다양화와 2묶음 마무리 구현 계획

> **상태(2026-11-14):** 사용자 승인("Native로 진행") 뒤 과제 1~8 완료(`a5baace`~`78baa06`, 과제 5 끝에 '아홉 다 승인'), 과제 9(영상·확인판·기록·최종 검토와 고침 `eb2b8e9`)까지 끝냈다(사용자 '일단 지금은 좋아', `full` 실행 ID는 작업 기록 '검증 증거'). 과제 8 도중 사용자 결정으로 **승률 맞추기는 20명이 다 들어온 뒤 한 번만** 한다(묶음마다 하지 않는다. 열 명은 맞춰 두었다). 결과·판단은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '몸 다양화·2묶음'.
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 5 끝에서 아홉 명의 겉모습·대기 동작 승인을 받은 뒤에만 과제 6 이후를 시작한다.** 이 계획은 [2묶음 계획](2026-11-14-ministry-fighter-stage4-batch2.md)의 과제 5~8을 대신한다(그 계획의 과제 1~4는 끝났다).

**목표:** 캐릭터마다 키·덩치·얼굴·대기 동작이 다르게 하고(기후부는 그대로), 그 몸으로 2묶음 네 명의 고유 동작과 열 명 균형을 마친다.

**구조:**
- 그림 도구가 캐릭터마다 칸 수(`dots`, 33~40)로 그리고, 얼굴은 매개변수로 만드는 공용 함수 하나가 찍는다. 대기 동작은 캐릭터 고유 자세 파일의 `idle`이 공통 것을 덮어쓴다.
- 게임은 시트 목록의 칸 크기·기준점·얼굴 기준점을 읽어 그린다. 판정은 개발 도구로 키 비율만큼 다시 적은 캐릭터 자료를 쓴다.
- 새 판정 규칙·새 동작 이름·새 커맨드는 없다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [몸 다양화 설계](../specs/2026-11-14-ministry-fighter-body-variety-design.md)(이 계획이 따르는 정본)와 [게임 설계](../specs/2026-11-12-ministry-fighter-design.md) 4·5·8·13·14절. 앞 결과는 [작업 기록](../../work/2026-11-13-ministry-fighter.md)과 [2묶음 계획](2026-11-14-ministry-fighter-stage4-batch2.md)의 '제가 정한 것'(식별자·기술 초안·드론 탄·균형 목표)에 있다. 그 표의 값은 이 계획에서도 그대로다.

## 전체 제약

- **기후에너지환경부는 한 칸도 바꾸지 않는다**: 시트(`bake --check`), 시안 대조(`test_qt_port_matches_the_approved_mockup`), 캐릭터 자료, 칸 수 36, 공통 `idle`.
- 키는 33~40칸, 기후부가 36칸 기준이다. 몸 비율(뼈 길이·관절 높이)은 바꾸지 않는다.
- 안경·선글라스·안대는 명단 전체에서 각각 한 명 이하다(이번 계획에서는 교육부 안경 하나).
- 대기 몸짓 상한(설계 5.5): 16장 모두 손·장비 두 끝 10 이하, 6을 넘는 장은 4장 이하, 발 4 이하, 윗몸·머리 6 이하, 첫·끝 장의 손·발 4 이하(키 100 단위, 자세 벌의 서 있는 자리와의 거리).
- 대기 말고 다른 공통 동작은 자세 벌 하나를 함께 쓴다. 캐릭터 고유 자세 파일은 `idle`과 고유 동작만 갖는다.
- 체력은 모두 300이다. 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`를 고치지 않는다.
- 다음은 금지한다: `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`, 문자열 변수 이름을 `ip`로 끝내기, `bare except`, `ministry_fighter/`에 손으로 만든 난수 생성기. 파일은 `with open`.
- 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`team`·`tournament`·`controllers`·`cpu`·`labels`·`hud`·`screens`·`flow`)은 PySide6·시계를 쓰지 않는다.
- 피·상처·실제 무기·정부 상징·기관 로고·계급장·군복·실존 인물을 그리지 않는다. 캐릭터에 사람 이름·직급을 붙이지 않는다.
- 겉모습 승인 전에는 그 캐릭터의 고유 동작을 만들지 않는다(설계 13절).
- 명단이 늘어 결과가 바뀌는 시험은 시험용 고정 명단을 넘기거나 새 기대값으로 고친다. 단언을 지우거나 느슨하게 하지 않는다.
- 모든 실행·시험은 합성 데이터 폴더에서 한다. 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌린다.
- 인터프리터는 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`), ffmpeg는 `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`다.
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만 한다.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **얼굴 칸에서 눈이 잘린다**: 40칸 노동부와 33칸 보훈부가 상태 표시(21×21)·팀 짜기(18×18) 얼굴 칸에 눈이 다 든다(과제 2·5).
2. **몸짓 한가운데서 끊긴다**: 대기 어느 장에서든 기본기로 넘어간다. 상한 시험과 승인 영상의 끊기는 장면(과제 4·5).
3. **큰 캐릭터가 화면·판 밖으로 나간다**: 40칸이 벽에 붙어도 몸이 화면 안이고, 팀 짜기 소개 판·대진 소개·우승 화면에서도 판·화면 안이다(과제 5·8).
4. **판정이 그림과 어긋난다**: 몸 상자 높이가 그린 키에 맞는다(과제 8).
5. **기후부가 몰래 바뀐다**: 얼굴 공용 함수의 기본값이 지금 얼굴과 다르면 기후부 시트가 바뀐다. 찍기 목록을 글자로 고정한 시험과 `bake --check`(과제 1).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `tools/ministry_fighter_art/face.py`(새 파일) | 얼굴 공용 함수 `make`, 안경류 |
| `tools/ministry_fighter_art/looks/climate.py` | `face`가 `face.make()`의 기본값(찍는 것은 같음) |
| `tools/ministry_fighter_art/raster.py` | `Frame.face_y`(그 장의 눈 윗줄) |
| `tools/ministry_fighter_art/sheet.py` | `Source.dots`, 캐릭터 칸 수로 굽기, 시트 목록 `face` |
| `tools/ministry_fighter_art/idle.py`(새 파일) | 대기 장마다 서 있는 자리에서 벗어난 거리와 상한 |
| `tools/ministry_fighter_art/looks/*.py`(아홉), `poses/<id>.json`(아홉) | 덩치·얼굴·칸 수, `idle` |
| `tools/dev_ministry_fighter_scale.py`(새 파일) | 판정 환산 |
| `tools/dev_ministry_fighter_reel.py` | 칸 크기가 다른 캐릭터를 발 기준으로 줄 세우기, 대기 한 바퀴와 끊기는 장면 |
| `ministry_fighter/content.py` | `Sheet.face` 읽기·검사 |
| `ministry_fighter/render.py` | `_portrait_at`이 얼굴 기준점을 쓴다 |
| `output/design/ministry-fighter-20261113/web/template.html`(추적 안 함) | 얼굴 칸 계산 두 곳 |
| `ministry_fighter/data/2026/edition.json`, `characters/*.json`, `sprites/*` | 네 명 더하기, 다섯 명 판정 환산, 균형 |
| `tests/test_ministry_fighter_*.py` | 과제마다 |

---

### 과제 1: 얼굴 공용 함수와 안경류

**파일:** 만들기 `tools/ministry_fighter_art/face.py`. 고치기 `looks/climate.py`. 시험 `tests/test_ministry_fighter_art.py`.

**내놓는 것:**
- `face.EYE_Y = 26.6`(머리 기준점에서 눈 윗줄까지, 키 100 단위. 지금 `climate.face`의 값).
- `face.make(*, eye="tall", brow=None, brow_color="hairS", mouth="flat", nose=False, blush=True, wrinkle=False, eyewear=None)` → `face(put, s, ox, oy, mood="open")` 함수. 돌려준 함수는 속성 `eye`·`brow`·`mouth`·`eyewear`(받은 값)를 가진다(과제 5의 겹침 시험이 읽는다).
  - `eye`: `tall`(지금 눈)·`big`·`round`·`narrow`·`sharp`·`sleepy`. `brow`: `None`·`thin`·`thick`·`angry`·`arched`. `mouth`: `flat`(지금 입)·`small`·`wide`·`smile`. `eyewear`: `None`·`glasses`·`sunglasses`·`eyepatch`. 그 밖의 값은 `ValueError`.
  - 출발점은 버리는 시험작 `output/design/ministry-fighter-20261114/body-compare/body_spike.py`의 `make_face`다(추적 안 함, 옮겨 다듬는다).
  - 안경: 두 눈 둘레 한 칸 테(팔레트 `frame`)와 다리, 눈은 보인다. 선글라스: 두 눈 자리를 `line` 알로 덮고 알마다 `white` 윤기 한 칸. 안대: 앞쪽 눈(`e2`)을 `line`으로 덮고 그 위 줄에서 머리 뒤로 끈 한 줄. 안경류는 모든 표정에서 같다.
- `climate.face = face.make()`. 다른 겉모습이 `from tools.ministry_fighter_art.looks.climate import face`로 쓰던 것은 그대로 된다.

- [ ] 고치기 전에 지금 `climate.face`가 `s` 0.33·0.34·0.35·0.36·0.37·0.38·0.39·0.40과 표정 넷(`open`·`shut`·`happy`·`tired`)에서 부르는 `put` 목록을 뽑아 시험 파일에 글자 그대로 적는다(`REFERENCE_FACE`).
- [ ] 실패하는 시험을 쓴다.
  - `test_default_face_draws_exactly_what_the_reference_face_drew`: `face.make()`의 `put` 목록이 `REFERENCE_FACE`와 같다.
  - `test_every_face_variant_keeps_both_eyes_the_same_width`: 눈 여섯 × 표정 넷 × `s` 여덟에서 두 눈 덩어리의 폭이 같다.
  - `test_eyewear_draws_what_it_promises`: 작은 칸판에 찍어 안경은 `eye` 칸이 남고 `frame` 칸이 눈을 둘러싸며, 선글라스는 `eye` 칸이 없고, 안대는 눈 하나만 `eye` 칸이 남는다.
  - `test_eyewear_is_worn_by_at_most_one_character_each`: `sheet.CHARACTERS`의 `look.face.eyewear`가 종류마다 한 명 이하다.
  - `test_unknown_face_values_are_refused`
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py -q`, `PY tools/dev_ministry_fighter_bake.py --check`(기후부·모두 그대로).
- [ ] 커밋한다: `feat: 정부대전 얼굴 공용 함수(눈·눈썹·입·코·안경류)`.

### 과제 2: 캐릭터마다 칸 수와 얼굴 기준점

**파일:** 고치기 `tools/ministry_fighter_art/raster.py`·`sheet.py`, `tools/dev_ministry_fighter_reel.py`, `ministry_fighter/content.py`·`render.py`, `template.html`. 시험 `tests/test_ministry_fighter_{art,content,render,screens,tools}.py`.

**내놓는 것:**
- `raster.Frame.face_y: int`: 그 장에서 눈 윗줄의 칸(`oy + skeleton.hy_px + dy + js_round(face.EYE_Y * s)`, 얼굴을 찍는 것과 같은 자리).
- `sheet.Source(look, pose_files, stance, label, dots: int = 36)`. `build`·`animations` 둘레가 그 캐릭터의 `dots`로 `poses.skeletons`·`raster.render`를 부른다. 효과 시트는 36 그대로.
- 시트 목록에 `"face": [x, y]`: 대기 첫 장의 `(origin_x + 2, face_y)`(오른쪽을 볼 때, 칸 안 좌표).
- `content.Sheet.face: tuple | None = None`. 캐릭터 시트에는 있어야 하고 칸 안의 정수 둘이어야 한다(아니면 `"{목록}: 얼굴 기준점(face)이 맞지 않습니다"`). 효과 시트는 없어도 된다.
- `render._portrait_at(face, atlas) -> tuple`: 그림의 왼쪽 위 = `(face.x + face.w // 2 − fx, face.y + 2 + EYE_ROW − fy)`. `(fx, fy)`는 `atlas.sheet.face`이고 왼쪽을 보면 `fx = cell_w − 1 − fx`. `EYE_ROW`는 기후부에서 지금 식(`face.y + 2 − (origin_y − 37)`, x는 `− 2 × facing`)과 같은 자리가 나오게 정한 상수다.
- 줄 세운 영상(`write_lineup`)과 동작 모음(`write_sheet`)이 캐릭터마다 자기 칸 크기·발 줄로 그리고 모두 같은 땅 줄에 선다.
- `template.html`의 얼굴 칸 계산 두 곳(`+ 37`)을 같은 식으로 바꾼다(확인판 묶기가 시트 목록의 `face`를 넘기게).

- [ ] 실패하는 시험을 쓴다.
  - `test_a_character_is_baked_at_its_own_height`: 기후부 겉모습을 `dots=40`으로 넣은 시험용 `Source`의 시트가 칸이 더 크고, 장마다 비거나 칸 끝에 잘리지 않으며, 서 있기의 그림 키(발 줄 − 맨 위 불투명 줄)가 기후부보다 크다.
  - `test_the_sheet_listing_names_the_face_point`: 굽은 목록의 `face`가 `(origin_x + 2, 대기 첫 장 face_y)`다.
  - `test_content_reads_and_checks_the_face_point`: 칸 밖·정수 아님·빠짐은 문제로 낸다.
  - `test_climate_portrait_lands_where_it_did`: 기후부의 `_portrait_at`이 21×21·18×18 칸, 두 방향에서 지금 식과 같은 값이다(값을 글자로 적는다).
  - `test_the_lineup_stands_different_heights_on_one_ground_line`
- [ ] 실패를 확인한 뒤 구현하고 굽는다(`bake`). 통과시킨다: `PY tools/verify.py quick --tests tests/test_ministry_fighter_art.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_hud.py`.
- [ ] 확인판을 다시 묶어 헤드리스 Chrome(임시 프로필, 끝나면 그 이름이 든 chrome.exe만 멈춘다)으로 상태 표시 얼굴 칸이 전과 같은지 본다.
- [ ] 커밋한다: `feat: 정부대전 캐릭터마다 그리는 칸 수와 얼굴 기준점`.

### 과제 3: 판정 환산 도구

**파일:** 만들기 `tools/dev_ministry_fighter_scale.py`. 시험 `tests/test_ministry_fighter_tools.py`, `tests/test_source_layout.py`(개발 도구 목록에 들어 있으면).

**내놓는 것:**
- `scale_character(data: dict, old_dots: int, new_dots: int) -> dict`(입력을 바꾸지 않는 새 사전). `js_round(v × new / old)`로 바꾸는 값: `stats.hurt_stand`·`hurt_crouch`·`hurt_air`·`width`·`throw_range`, 모든 동작의 `hits[].box`, `projectile.x`·`y`·`box`, `advance[][2]`. 그 밖(빠르기·점프·체공·틱·피해·받는 창·`hold`·`cost`)은 그대로다.
- CLI `--character ID --from OLD --to NEW [--write]`: 바뀌는 값 수와 몇 가지를 찍고, `--write`면 `characters/<id>.json`을 고정 형식(최상위 키 순서 그대로, `stats` 한 블록, 동작 하나를 한 줄)으로 다시 쓴다. 같은 입력이면 같은 파일이다.

- [ ] 실패하는 시험을 쓴다.
  - `test_scaling_changes_only_body_sizes`: 모든 종류의 값을 가진 작은 합성 자료를 36→40으로 바꾼 결과가 손으로 셈한 값과 같다(예: 몸 상자 `[-7, 0, 7, 34]` → `[-8, 0, 8, 38]`).
  - `test_scaling_to_the_same_height_changes_nothing`: 실제 `climate.json` 36→36이 그대로다.
  - `test_written_file_reads_back_as_the_scaled_data`: 임시 폴더에 쓴 파일을 다시 읽으면 `scale_character` 결과와 같고, 두 번 써도 바이트가 같다.
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_tools.py tests/test_source_layout.py -q`.
- [ ] 커밋한다: `feat: 정부대전 판정 환산 도구(키 비율)`.

### 과제 4: 캐릭터마다 대기 동작의 틀

**파일:** 만들기 `tools/ministry_fighter_art/idle.py`. 고치기 `tools/dev_ministry_fighter_reel.py`, `tests/test_ministry_fighter_art.py`(고유 자세 파일 시험들). 시험 `tests/test_ministry_fighter_{art,tools}.py`.

**내놓는 것:**
- `idle.LIMITS = {"hand": 10, "big": 6, "big_frames": 4, "foot": 4, "upper": 6, "ends": 4}`.
- `idle.reaches(character_id: str) -> list[dict]`: 대기 16장마다 서 있는 자리(`sheet.STANCE_POSES[stance]`)에서 벗어난 거리 `{"hand", "ends"(장비 두 끝), "foot", "upper"(윗몸·머리)}`(키 100 단위). 손은 뗀 손(`free`·`freeb`)이 있으면 그 자리로 잰다. 장비 끝은 `rig.staff_of`.
- `idle.problems(character_id) -> list[str]`: 상한을 넘는 것마다 한 줄.
- 고유 자세 파일 시험(국방부·첫 묶음·2묶음의 '고유 동작만'): 공통 동작 가운데 `idle`만 겹쳐도 된다.
- 줄 세운 영상: 대기 두 바퀴, 그 뒤 '몸짓 도중 기본기' 장면(캐릭터마다 `hand`가 가장 큰 대기 장까지 대기를 돌리고 바로 서서 X로 넘어간다. 먼저 끝난 캐릭터는 마지막 장에서 선다).

- [ ] 실패하는 시험을 쓴다.
  - `test_idle_reaches_measure_from_the_stance`: 합성 대기(한 장에서만 앞손을 x로 8 옮긴 것)의 그 장 `hand`가 8이고 다른 장은 0이다.
  - `test_idle_problems_name_each_broken_limit`: 손 11, 6 넘는 장 5개, 첫 장 손 5를 가진 합성 대기에서 세 줄이 나온다.
  - `test_every_character_keeps_its_idle_within_the_limits`: `sheet.CHARACTERS` 모두 `idle.problems`가 비어 있다.
  - `test_character_pose_files_may_override_idle_only`
  - `test_the_lineup_shows_idle_and_a_cut_from_the_biggest_gesture`: `lineup_pages`에 대기 두 바퀴와, 캐릭터마다 가장 큰 장 다음 장이 서서 X 첫 장인 구간이 있다.
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_tools.py -q`.
- [ ] 커밋한다: `feat: 정부대전 캐릭터마다 대기 동작의 틀(상한·영상)`.

### 과제 5: 아홉 명의 몸·얼굴·대기 동작과 다시 승인

**파일:** 고치기 `looks/{defense,budget,finance,foreign,culture,veterans,science,labor,education}.py`, `sheet.py`(`dots`, 2묶음 넷의 `pose_files`에 고유 파일), 만들기·고치기 `poses/<id>.json`(아홉, 2묶음 넷은 `idle`만 든 새 파일), 시트(굽기), 시험 `tests/test_ministry_fighter_{art,screens}.py`.

**내놓는 것:** 설계 6절 초안대로 시작해 영상을 보며 다듬는다.
- 칸 수: 국방부 34, 기획처 36, 재경부 34, 외교부 37, 문체부 38, 보훈부 33, 과기정통부 35, 노동부 40, 교육부 35.
- 덩치는 겉모습의 몸통 폭·팔다리 굵기·어깨로, 얼굴은 `face.make(...)`로(6절 표). 교육부만 `eyewear="glasses"`이고 팔레트에 `frame`을 더한다.
- 대기 `idle`(16장, 되풀이)은 6절의 몸짓이다(상한 안). 기후부는 공통 `idle` 그대로.
- 2묶음 넷의 `pose_files`는 `(자세 벌, id)`가 되고 `poses/<id>.json`에는 아직 `idle`만 있다.

- [ ] 실패하는 시험을 쓴다.
  - `test_every_character_has_its_own_height`: `sheet.CHARACTERS`의 `dots`가 위 값이고 모두 33~40이다.
  - `test_faces_differ_within_a_batch_and_across_the_roster`: 첫 묶음 넷·2묶음 넷 각각 안에서 눈 모양(`face.eye`)이 겹치지 않고(기준 둘은 묶음이 아니다), `(eye, brow, mouth)` 조합은 열 명 모두 다르다.
  - `test_every_face_shows_both_eyes_in_its_face_cells`(검토 초점 1): 캐릭터마다 대기 첫 장을 `_portrait_at`으로 21×21·18×18 칸에 놓으면 그 팔레트 `eye` 색 칸이 4칸 이상 칸 안에 있다.
  - `test_tall_and_short_fighters_stay_inside_menu_panels`(검토 초점 3): 노동부·보훈부가 팀 짜기 소개 판(113~221 × 19~83)·대진 소개·우승 화면에서 몸 그림의 불투명 칸이 판·화면 안이다.
  - 기존 그림 시험(뼈 길이·머리 칸·잘림·팔레트·두 눈 폭)이 열 명의 새 칸 수로 돈다.
- [ ] 실패를 확인한 뒤 구현한다. 줄 세운 영상과 `--sheet` 모음 그림을 보며 다듬는다.
- [ ] 굽고 통과시킨다: `PY tools/verify.py quick --tests tests/test_ministry_fighter_art.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py`.
- [ ] 영상을 만들어 SendUserFile로 보낸다: `PY tools/dev_ministry_fighter_reel.py --lineup defense,budget,finance,foreign,culture,veterans,science,labor,education --out output/design/ministry-fighter-20261114/lineup3 --ffmpeg <ffmpeg>`(기후부가 맨 앞, 폭 1,600 이하).
  - 사람마다 "좋다" 또는 고칠 점을 받는다. 고칠 점이 오면 겉모습·대기만 고쳐 다시 보낸다.
- [ ] 커밋한다: `feat: 정부대전 아홉 명의 키·덩치·얼굴·대기 동작`.

### 과제 6: 과학기술정보통신부·교육부 고유 동작

과제 5에서 두 사람이 승인된 뒤 시작한다. 2묶음 계획 과제 5의 내용을 그대로 하되, 그림과 타격 범위는 그 캐릭터의 칸 수(35)로 잰다.

**파일:** 고치기 `poses/{science,education}.json`(고유 동작 더하기), 만들기 `characters/{science,education}.json`. 고치기 `effects.py`(`drone`·`drone_ex`), `edition.json`, 시트. 시험 `tests/test_ministry_fighter_{art,content,match,labels,screens,flow,tournament}.py`.

**내놓는 것:** 2묶음 계획 과제 5의 '내놓는 것' 그대로(자세 이름 `special_drone`·`special_wave`·`special_innovation`·`super`·`intro`와 `special_point`·`special_homework`·`special_promotion`·`super`·`intro`, 캐릭터 자료, 기술 이름, `edition.json` 두 줄).

- [ ] 명단이 늘기 전에 `tests/test_ministry_fighter_cpu.py`의 `TUNED`를 `("climate", "defense", "budget", "finance", "foreign", "culture")`로 고정한다(과제 8에서 열 명으로 넓힌다).
- [ ] 2묶음 계획 과제 5의 실패하는 시험을 쓴다(드론 느리고 오래 삶·판 넘어가면 사라짐, 전파 관리가 뛴 상대에 닿음, 솟구치기 0틱 무적, 초고속 인터넷 8타 탄 아님, 요점 정리 3타 마지막 아래, 숙제 검사 서서만, `test_no_one_but_climate_has_all_four_of_its_pattern`, 폭 시험 여덟 명).
- [ ] 실패를 확인한 뒤 구현하고, 굽고, quick을 통과시킨다. 동작 모음 영상 둘을 만들어 둔다.
- [ ] 커밋한다: `feat: 정부대전 과학기술정보통신부(원거리형)·교육부(기본형)`.

### 과제 7: 국가보훈부·고용노동부 고유 동작

과제 5에서 두 사람이 승인된 뒤 시작한다. 2묶음 계획 과제 6의 내용을 그대로 하되, 칸 수(보훈부 33·노동부 40)로 잰다.

**파일:** 고치기 `poses/{veterans,labor}.json`, 만들기 `characters/{veterans,labor}.json`. 고치기 `edition.json`, 시트. 시험은 과제 6과 같은 파일들과 `tests/test_ministry_fighter_cpu.py`.

**내놓는 것:** 2묶음 계획 과제 6의 '내놓는 것' 그대로(`special_jab`·`special_courtesy`·`special_courtesy_toss`·`special_active`·`super`·`intro`와 `special_clockout`·`special_elbows`·`special_stamp`·`super`·`intro`, 받아넘기기는 약·강·강화판 모두 `counter`).

- [ ] 2묶음 계획 과제 6의 실패하는 시험을 쓴다(받들어 모십니다가 받고 메침, 아직 현역 앉아서만·넘어뜨림, 국가유공자 예우 강이 더 멀리, 정시 퇴근 강이 더 멀리, 안전 제일 막혀도 먼저 움직임, 출근 도장 서서만, 보통 보훈부 컴퓨터가 실제 대전에서 받아넘기기, `test_ten_characters_fill_five_rival_teams`, 폭 시험 열 명).
- [ ] 실패를 확인한 뒤 구현하고, 굽고, quick을 통과시킨다. 동작 모음 영상 둘을 만들어 둔다.
- [ ] 커밋한다: `feat: 정부대전 국가보훈부(받아넘기기형)·고용노동부(돌진형)`.

### 과제 8: 판정 환산과 열 명 균형

**파일:** 고치기 `characters/{defense,budget,finance,foreign,culture}.json`(환산), 열 명의 수치, (필요하면) `cpu.py` 상수, `tests/test_ministry_fighter_{cpu,content,render}.py`, 작업 기록.

**내놓는 것:**
- 다섯 명(국방부·첫 묶음 넷)을 과제 3 도구로 36 → 과제 5에서 승인된 칸 수로 환산해 쓴다. 덩치가 큰 캐릭터(6절 표의 '크게'·'운동선수'·'단단'·'배가 나온')는 몸 상자 폭을 1~2도트 더 넓힌다(설계 5.2).
- 판정 시험(검토 초점 3·4)
  - `test_body_boxes_fit_the_drawn_height`: 명단 모두 `hurt_stand` 위 끝이 서 있기 첫 장 그림 키의 85~100%다.
  - `test_a_tall_fighter_at_the_wall_stays_on_screen`: 노동부가 양쪽 벽에 붙어 서기·서서 X를 할 때 몸 그림의 불투명 칸이 화면(224칸) 안이다.
- 균형: 2묶음 계획 과제 7 그대로(`TUNED` 열 명, `test_every_character_is_even_at_normal`로 이름 바꿈, 216판 중 87~129승, 짝 24판 중 6~18승, `test_two_counter_fighters_do_not_stall`, 시험 씨앗 0~3에 맞춘 뒤 `--seeds 4-7` 확인, 대회 어림·결승 세기·한 판 길이 다시 재기, 대회 어림 30분 넘으면 멈추고 알림). 몸 크기를 가정한 상수(`cpu.HALF_BODY`·`BODY_TOP`, `match.SPARK_HEIGHT`)를 캐릭터 판정에서 읽게 할지는 이 과제에서 정하고 장부에 적는다.
- 바꾼 값과 재기 전·후 숫자는 작업 기록에 표로 남긴다.

- [ ] 환산을 쓰고 판정 시험을 먼저 실패시킨 뒤 맞춘다.
- [ ] 균형 도구로 재고 수치를 맞춘다. 시험이 통과할 때까지 되풀이한다: `PY -m pytest tests/test_ministry_fighter_cpu.py -q`.
- [ ] 커밋한다: `feat: 정부대전 판정을 몸 크기에 맞추고 열 명 균형`.

### 과제 9: 영상, 확인판, 기록, 검토

**파일:** 작업 기록, 설계 14절, `output/design/ministry-fighter-20261114/`(추적 안 함), 확인판(다시 묶기).

- [ ] 영상: 동작 모음 넷(2묶음), 보통 컴퓨터끼리 대전 둘(`--left veterans --right science`, `--left labor --right education`, 받아넘기기가 나오는 씨앗).
- [ ] 확인판을 다시 묶고 헤드리스 Chrome으로 제목·팀 짜기(열 명)·대전 한 판에 오류가 없는지 본다.
- [ ] 작업 기록에 '몸 다양화·2묶음' 절: 한 일, 판단(Ruling), 숫자(그림 캐시 29.6→7.6MB 포함), 사용자 확인 목록, 미룬 지적.
- [ ] 최종 검토: 가장 좋은 모델의 새 검토자가 이 계획 커밋 다음부터 `HEAD`까지를 본다. 중요 이상은 재현 시험을 먼저 넣고 고친다.
- [ ] `PY tools/verify.py full`을 깨끗한 작업 폴더에서 통과시키고 실행 ID를 적는다.
- [ ] 사용자에게 영상과 확인판을 보낸다. 확인할 것: 네 명의 조작감과 기술, 열 명이 된 대회(길이·결승), 큰 캐릭터·작은 캐릭터의 느낌.
- [ ] 커밋한다: `docs: 정부대전 몸 다양화·2묶음 작업 기록`.

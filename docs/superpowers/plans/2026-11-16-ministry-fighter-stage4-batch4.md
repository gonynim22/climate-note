# 「정부대전 2026」 4단계 4묶음 구현 계획: 성평등가족부·중소벤처기업부·해양수산부

> **상태(2026-11-16):** 사용자 승인("응, Native로") 뒤 과제 1~5 구현·최종 검토 수정 끝. 결과는 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '4단계 4묶음'.
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 2 끝에서 세 명의 겉모습·대기 동작 승인을 받은 뒤에만 과제 3·4를 시작한다.**

**목표:** 4묶음 세 명을 넣어 열일곱 명으로 대회를 치를 수 있게 한다. 새 규칙과 승률 맞추기는 하지 않는다.

**구조:**
- 3묶음과 같은 길이다: 겉모습(`looks/<id>.py`) + 대기(`poses/<id>.json`의 `idle`) → 줄 세운 영상 승인 → 고유 동작 → 36칸 기준 자료를 환산 도구로 제 칸 수에 → 시트 굽기.
- 셋의 대표 일러스트(`tools/ministry_fighter_art/reference/{family,sme,ocean}.png`), 선택 화면 그림(`data/2026/art/<id>.png`), 엔딩 주장 그림·대사(`ending.json`의 `captains`)는 이미 있다. 겉모습은 일러스트를 따르고, 다른 화면 자료는 그대로 쓴다.
- 엔진은 그대로다. 성평등부 정령의 불꽃 꼬리는 겉모습 파일이 다리 자리에 그리는 그림이고 판정·뼈대는 사람과 같다. 해수부 필살기는 지금 붙잡기 자료 형식(`throw`·`toss`)을 필살기 커맨드에 단다.
- 시험은 가볍게 한다(사용자 결정 2026-11-14): 과제마다 바꾼 파일의 시험만, 묶음 끝에 quick 한 번. 승률 시험은 5단계까지 꺼져 있다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [게임 설계](../specs/2026-11-12-ministry-fighter-design.md) 4절('붙잡기 특수기'·'컴퓨터 상대'), 5절(명단·약칭 표·20명 유형 표의 4묶음 세 줄·기후부 짜임을 되풀이하지 않기·기술 이름 재치 둘·정직 둘), 13·14·16절(성평등부 정령 결정 2026-11-15), [몸 다양화 설계](../specs/2026-11-14-ministry-fighter-body-variety-design.md) 5절(칸 수 33~40·덩치·얼굴·안경류·대기 상한)·5.5.1·6절 표, [대표 일러스트 규칙](../../../tools/ministry_fighter_art/reference/README.md). 앞 묶음의 결과·미룬 지적은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '4단계 3묶음'과 '미해결과 인계'.

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 식별자 | `family`(성평등가족부)·`sme`(중소벤처기업부)·`ocean`(해양수산부) | 2026-11-15 가안을 확정한다. 일러스트·오프닝·엔딩 자료가 이미 이 이름을 쓴다 |
| 약칭 | 성평등부·중기부·해수부(`OFFICIAL_2026`, 오프닝 `extra`와 같다) | |
| 명단 순서 | 만든 순서대로 뒤에 붙인다(과제 3: `family`·`sme`, 과제 4: `ocean`) | 앞 묶음과 같다 |
| 칸 수·덩치 | 성평등부 36 보통·중기부 35 날렵(몸통·팔다리 가늘게)·해수부 37 크게(몸통 넓게, `BIG_BUILDS`) | `select_art.json`의 가안 칸 수 그대로. 큰 덩치는 몸 상자를 몸 뒤쪽으로 1~2도트 넓힌다 |
| 정령의 다리 | 다리·신발 대신 엉덩이에서 내려오는 불꽃 꼬리를 그린다. 꼬리 끝은 들린 발(발 들기 값이 큰 쪽)의 발목을 따르고, 두 발이 다 땅에 있으면 두 발목 가운데에서 위로 4(키 100 단위)만큼 떠 있다. 판정·몸 상자·그림자·뼈대는 사람과 같다 | 맨몸 공통 동작의 발차기 판정이 발 자리에 있으므로, 꼬리가 그 자리를 따라가야 맞는 그림이 된다. 엔진을 바꾸지 않는다 |
| 정령의 색 | 불꽃은 파랑·빨강이 번갈아 섞이고 가운데는 금빛, 앞손 빨강·뒷손 파랑 | 사용자 결정 2026-11-15("파란색만 있으면 너무 남성 같아, 빨간색도 섞어줘") |
| 로켓 불꽃 | `rig.Pose`에 기본값 있는 필드 `boost: float = 0`(0~1, 중기부 뒤꿈치 불꽃 크기)을 더한다. 0이면 그리지 않는다 | 다른 캐릭터의 자세·시트는 그대로다(`--check`) |
| 안경류 | 해수부 안대(설계 결정). 안대는 앞쪽 눈을 덮으므로 얼굴 칸 시험의 눈 기준을 안대일 때 2칸으로 본다 | 지금 시험은 눈 4칸을 요구한다. 안대를 쓴 캐릭터가 처음이다 |
| 대표색 | 오프닝 가안 그대로: 성평등부 `#d94a6a`·중기부 `#d63c4e`·해수부 `#2e86ab` | 3묶음과 같다. 영상에서 기획처 `#e0453a`·통일부 `#e0609a`와 가까워 보이면 바꾼다(바꾸면 `opening.json`도) |
| 새 효과 | 성평등부 `heart`·`heart_ex`(하트 불씨), 해수부 `wave`·`wave_ex`(낮은 파도) | |
| 해수부 필살기 | 붙잡기 필살기(`throw: true`, `toss: "super_toss"`, 0틱부터 무적). 컴퓨터는 붙잡기 특수기와 같은 조건(땅에 선 상대·닿는 거리·경직 아님)에서만 쓴다 | 잡기형 셋(외교부 멀리 닿는 악수·통일부 다가가 잡기)과 갈리는 해수부만의 것. 자료 형식은 이미 받는다. 사용자가 원하면 타격 필살기로 바꾼다 |
| 새 규칙 | 없다. 붙잡기 특수기끼리 같은 틱이면 서로 풀린다(3묶음에서 확인한 규칙 그대로) | 설계 4절 '새 규칙은 둘만' |
| 승률 | 맞추지 않는다. 균형 시험은 `TUNED` 열 명으로 묶여 있고 `test_balance_tests_wait_only_until_twenty`가 스무 명에서 실패한다 | 사용자 결정 2026-11-14 |
| 이번에 넣지 않는 것 | 5묶음(법무부·농식품부·복지부), 선택판 순서, 등록 줄, 균형, 미룬 사소 4(`_calm`)·3묶음 사소 2·3·4, 진화 보스·엔딩 사소 | 설계 14절, 작업 기록 '20명 뒤 균형'. 3묶음 사소 4(`advance` 첫 틱)는 판 결과를 바꿀 수 있어 균형 때 함께 본다 |

### 겉모습 초안 (과제 2, 사용자 승인 전)

| 부처 | 인물 | 겉모습 | 색 | 얼굴(눈 · 눈썹 · 입 · 그 밖) | 대기 몸짓 |
|---|---|---|---|---|---|
| 성평등가족부 | 정령(성별·나이 없음) | 파랑·빨강이 번갈아 섞인 불꽃 몸, 가운데 금빛 불씨, 위로 뻗은 불꽃 끝 머리, 다리 대신 불꽃 꼬리로 떠 있음, 파랑·빨강 줄무늬 뜨개 목도리, 목에 건 출입증(글자 없음). 맨몸 | 파랑·빨강·금, 흰 얼굴 | 큰(`big`) · 없음 · 웃는(`smile`) · 볼 홍조 | 두 팔을 옆으로 벌려 손바닥을 위로(맞이하는 손), 둥실 위아래로 떠오르며 꼬리 끝이 흔들린다 |
| 중소벤처기업부 | 여·청년 | 연필 꽂은 높은 올림머리(흑갈색), 소매 걷은 데님 재킷, 흰 티, 검은 조거, 빨간 하이탑, 출입증. 앞손에 펼친 은색 노트북(한 손), 뒷손 주먹 | 데님 남색·흰·빨강, 소품 은회색 | 매서운(`sharp`) · 진한(`thick`) · 넓은(`wide`, 이를 드러낸 웃음) | 몸을 앞으로 기울인 출발 자세로 노트북을 내밀고, 뒤꿈치 로켓 불꽃이 작게 깜빡인다(`boost` 0.3 안팎, 4장 안) |
| 해양수산부 | 남·노년 | 흰 수염·흰 눈썹, 남색 털모자, 천 안대(흉터 없음), 크림색 꽈배기 스웨터, 초록 방수 바지, 검은 장화, 출입증. 나무 노, 노 뒤끝에 부표 달린 그물 꾸러미 | 크림·초록·남색, 소품 나무 갈색·밧줄 베이지·부표 주황 | 졸린(`sleepy`, 웃어 감긴 눈) · 진한(`thick`, 흰색) · 넓은(`wide`) · 코 · 주름 · 안대 | 노를 두 어깨에 가로로 걸치고 두 팔목을 노에 걸친 채 다리를 벌리고 버티며, 크게 웃어 어깨를 들썩인다 |

- 셋 모두 대표 일러스트가 이긴다(초안과 다르면 일러스트를 따른다).
- 대기 자세는 3묶음 때처럼 캐릭터마다 통째로다(서 있는 자세 + 몸짓, `idle.LIMITS` 안). 통일부(팔 활짝)·국토부(표지판 어깨에 멤)와 손·장비 값이 6 이상 다르게 한다(`test_every_character_stands_in_its_own_way`). 손이 몸에 붙으면 2등신에서 읽히지 않으므로 손·장비를 몸 밖으로 뻗는다(3묶음 교훈).
- 묶음 안에서 눈 모양이 겹치지 않고(큰·매서운·졸린), `(눈, 눈썹, 입)`은 열일곱 명 모두 다르다.
- 실존 인물, 기관 로고, 정부 상징, 제복·선장 제복 계급장, 출입증·노트북·부표의 글자는 그리지 않는다.

### 기술 초안 (과제 3·4, 수치는 해 본 뒤 고친다)

| 캐릭터 | ↓↘→ (qcf) | ↓↙← (qcb) | ↓ 모았다 ↑ (charge_up) | 필살기 ↓↘→↓↘→ | 등장 |
|---|---|---|---|---|---|
| 성평등가족부(기본형) | **따뜻한 안부**(재치): 손바닥에서 하트 불씨를 띄워 보낸다. 느린 곧은 탄(속도는 기후부 바람 약의 절반, `life`는 그와 같거나 짧게, 강은 조금 빠르게, 강화판 `heart_ex` 2타) | **든든한 울타리**(정직): 불꽃 몸을 둥글게 부풀려 감싸는 1타. 판정이 몸 앞에서 몸 뒤 끝까지 넓고 전진하지 않는다(강은 넘어뜨림) | **일·가정 양립**(재치): 빨강·파랑 두 팔을 차례로 쳐올리며 떠오른다(대공 2타, 0틱부터 무적, 강은 넘어뜨림) | **가족 친화**(정직): 두 팔 벌려 다가가 불꽃 연타 뒤 하트 불꽃이 터진다(7타, 0틱부터 무적, 전진, 타격) | 하트 불씨 셋이 떠올랐다 몸으로 들어가고 두 팔을 벌린다 |
| 중소벤처기업부(돌진형) | **스타트업**(재치): 로켓 운동화로 낮게 쏘아 나가는 돌진 1타(앉아서만 막힘, 강은 더 멀리·넘어뜨림, 강화판 2타) | **판로 개척**(정직): 뛰어올라 노트북을 비스듬히 내리꽂는다(판정은 땅, 서서만 막힘 `guard: "high"`, 전진, 강은 더 멀리) | **투자 유치**(재치): 로켓으로 솟구치며 노트북을 쳐올린다(대공 2타, 0틱부터 무적) | **강소기업**(정직): 로켓 최대 출력으로 낮게 날아가 들이받고 노트북 연타(6타, 0틱부터 무적, 전진이 명단에서 가장 길다) | 노트북을 탁 접어 옆구리에 끼고 운동화 불꽃을 한 번 뿜는다 |
| 해양수산부(잡기형) | **그물 한가득**(재치): 붙잡기 특수기. 노 뒤끝의 그물을 씌워 끌어당긴 뒤 노로 내려친다(약은 기본 잡기보다 조금 멀리, 강은 외교부 악수 강만큼 닿되 시작이 더 느리고 피해가 크다, 강화판은 빠르다) | **깨끗한 바다**(정직): 노로 바닥을 쳐 낮은 파도를 보낸다(짧게 사는 낮은 탄 `wave`, 앉아서만 막힘, 강은 조금 멀리, 강화판 `wave_ex` 2타) | **뱃길 안전**(정직): 노를 머리 위에서 한 바퀴 크게 돌려 앞·위·뒤를 차례로 친다(3타, 무적 없음, 마지막 타 넘어뜨림) | **만선 귀항**(재치): 붙잡기 필살기. 그물을 크게 던져 감싸 잡고 노로 크게 돌려 던진다(0틱부터 무적, 닿는 거리는 그물 한가득 강과 같다, `toss` `super_toss`) | 노를 땅에 짚고 크게 웃는다(그물 꾸러미가 흔들린다) |

- 셋 모두 기후부 짜임의 넷(곧은 탄 + 0틱부터 무적인 특수기 + 전진하며 2타 이상 치는 ↓↙← + 탄 필살기)을 한데 갖지 않는다. 성평등부는 곧은 탄·무적 대공만, 해수부는 곧은 탄만, 중기부는 무적 대공만 갖는다.
- 같은 유형의 앞 캐릭터와 갈린다: 성평등부는 국방부(맨몸 연타)·교육부(지시봉)와 달리 느린 탄과 몸 뒤까지 닿는 감싸기, 중기부는 노동부(1타 어깨 돌진)·국토부(2타 돌진·밀어내기)와 달리 앉아서 막아야 하는 낮은 돌진과 서서 막아야 하는 내리꽂기, 해수부는 외교부(멀리 닿는 악수)·통일부(다가가 잡기)와 달리 노 끝 그물과 붙잡기 필살기·낮은 파도.
- 기술 이름은 업무에서 온 가볍고 긍정적인 말이다. 특정 정부의 구호, 정치적으로 다툼이 되는 말, 다른 부처를 깎아내리는 말은 쓰지 않는다. 앞 열네 명·보스 둘의 이름과 겹치지 않는다. 글자는 모두 Neo둥근모에 있어야 한다(`·` 포함, 없으면 글꼴 시험이 잡는다 → '일 가정 양립'으로).
- 수치는 기준 캐릭터(맨몸은 국방부, 장비는 기후부)의 기본기 12개·잡기·`stats`에서 출발해 유형에 맞게 조금씩 바꾼다. 돌진형은 달리기를 빠르게, 잡기형은 걷기를 조금 느리게 한다. 체력은 300이다. 승률은 재지 않는다.

## 전체 제약

- **승인된 그림을 바꾸지 않는다.** 기후부 시안 대조(`test_qt_port_matches_the_approved_mockup`), `REFERENCE_FACE`, 앞 열네 명·보스 둘의 시트와 효과 시트의 기존 장, `PY tools/dev_ministry_fighter_bake.py --check`가 계속 통과해야 한다. `Pose.boost`를 더해도 앞 캐릭터 시트는 칸까지 같다.
- **겉모습 승인 전에는 그 캐릭터의 고유 동작을 만들지 않는다**(설계 13절).
- 키는 33~40칸, 몸 비율(뼈 길이·관절 높이)은 그대로다. 대기 상한은 `idle.LIMITS` 그대로다. 캐릭터 고유 자세 파일은 `idle`과 고유 동작만 갖는다.
- 안경·선글라스·안대는 명단 전체에서 각각 한 명 이하다(이번에 해수부 안대).
- 새 캐릭터 자료는 36칸 기준으로 짜서 `PY tools/dev_ministry_fighter_scale.py --character <id> --from 36 --to <칸 수> --write`로 환산한다. 환산 뒤 손대는 것은 덩치 몫(몸 뒤쪽 1~2도트)뿐이다. 3묶음의 만드는 도구(`output/design/ministry-fighter-20261115/`의 `move_preview.py`·`t4_build.py`·`t5_build.py`·`effect_preview.py`·`idle_specs.py`·`idle_preview.py`)를 본뜬다(추적하지 않는 폴더).
- 이미지 작업은 [대표 일러스트 규칙](../../../tools/ministry_fighter_art/reference/README.md)대로 한다.
- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`·`tests/conftest.py`·`tools/verify.py`를 고치지 않는다(고치면 묶음 끝 검증이 `full`이 된다).
- 금지: `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`, 문자열 변수 이름을 `ip`로 끝내기, `bare except`, `ministry_fighter/`에 손으로 만든 난수 생성기. 파일은 `with open`.
- 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`team`·`tournament`·`controllers`·`cpu`·`labels`·`hud`·`screens`·`flow`)은 PySide6·시계를 쓰지 않는다. 같은 입력과 같은 주사위면 같은 결과다.
- 키 세 개 이상을 함께 눌러야 나가는 기술은 만들지 않는다. 고유 기술은 특수기 3·필살기 1, 커맨드 모양은 지금 넷뿐이다.
- 피·상처·실제 무기·정부 상징·기관 로고·계급장·제복·실존 인물을 그리지 않는다. 캐릭터에 사람 이름·직급을 붙이지 않는다.
- 명단이 늘어 결과가 바뀌는 시험은 시험용 고정 명단을 넘기거나 새 기대값으로 고친다. 단언을 지우거나 느슨하게 하지 않는다(안대의 눈 기준은 새 경우를 더하는 것이다).
- 모든 실행·시험은 합성 데이터 폴더에서 한다. 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌린다.
- 인터프리터 `PY` = `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`, ffmpeg = `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`. 작업 폴더는 `.claude/worktrees/ministry-fighter`이고 `cd`를 쓰지 않는다(절대 경로, `git -C`). 여러 파일 고치기는 scratchpad의 JSON + 작은 Python 스크립트가 잘 통했다.
- 검증: 과제마다 그 과제가 바꾼 시험 파일만 돌린다. 묶음 끝 완료 조건은 아래 한 줄이다(Git Bash에서 `*`가 펼쳐진다).
  `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만 한다. 움직임은 휴대폰에서 보이게 MP4로 보낸다.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **정령의 발차기가 허공을 친다**: 성평등부의 몸 단추 기본기(맨몸 공통의 발차기)가 닿는 장에서, 타격 상자 앞끝 근처에 꼬리 그림이 있다. 꼬리가 두 발 가운데만 따르면 판정만 멀리 나간다(과제 3).
2. **잡을 수 없는 상대에게 붙잡기 필살기**: 뛰는 상대·경직 중인 상대·넘어진 상대에게 만선 귀항을 쓰면 잡지 않고 헛잡는다(기력은 쓴다, 지금 붙잡기 규칙). 보통 컴퓨터는 그런 상대나 닿지 않는 거리에서 쓰지 않는다(과제 4).
3. **붙잡기 셋 가운데 둘이 같은 틱**: 해수부 그물 한가득과 통일부 교류 협력이 같은 틱에 닿으면 둘 다 풀리고(피해 0) 좌우를 바꾸어도 거울이다(과제 4).
4. **구석의 상대에게 낮은 돌진**: 벽에 몰린 상대에게 스타트업 강을 쓰면 상대를 지나치거나 겹치지 않고 멈추며, 좌우를 바꾸면 거울이다(과제 3).
5. **느린 탄이 남아 있는 동안 다시 ↓↘→**: 하트 불씨가 화면에 있으면 지금 규칙(`_usable`의 `projectile_free`)대로 특수기 대신 기본기가 나간다. 느린 탄이라 이 시간이 길어지므로 `life`가 기후부 바람 약보다 길지 않다(과제 3).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `tests/test_ministry_fighter_render.py` | 벽 시험을 모든 동작으로(과제 1), `BIG_BUILDS`에 `ocean`(과제 4) |
| `tests/test_ministry_fighter_cpu.py` | 짧게 사는 탄 시험에 질서 있는 대피(과제 1), 붙잡기 필살기 컴퓨터(과제 4) |
| `tools/ministry_fighter_art/looks/{land,industry,unification,interior}.py` | 머리말의 '초안, 사용자 승인 전' 지우기(과제 1) |
| `tools/ministry_fighter_art/rig.py` | `Pose.boost`(과제 2) |
| `tools/ministry_fighter_art/looks/{family,sme,ocean}.py`(새 파일), `poses/{…}.json`(새 파일), `sheet.py` | 겉모습·대기(과제 2), 고유 동작(과제 3·4) |
| `tests/test_ministry_fighter_art.py` | `HEIGHTS`·`BATCHES`·`FOURTH_LOOKS`, 정령·안대 시험(과제 2) |
| `tools/ministry_fighter_art/effects.py` | `heart`·`heart_ex`(과제 3), `wave`·`wave_ex`(과제 4) |
| `ministry_fighter/data/2026/edition.json`, `characters/{family,sme,ocean}.json`, `sprites/*`, `opening/opening.json`(`extra`에서 셋 빼기) | 세 명 |
| `ministry_fighter/cpu.py` | 붙잡기 필살기를 고르는 조건(과제 4) |
| `tools/ministry_fighter_art/reference/README.md`, 몸 다양화 설계 5.5.1·6절 | 식별자 확정·세 줄(과제 2) |
| 작업 기록, 설계 14·16절 | 과제 5 |
| `output/design/ministry-fighter-<날짜>/`, `output/design/ministry-fighter-20261113/web/`(추적하지 않음) | 영상, 확인판 |

---

### Task 1 (과제 1): 벽 시험을 모든 동작으로, 3묶음 사소 둘

3묶음 최종 검토가 미룬 사소 6(벽 시험)·5(머리말)·1(짧게 사는 탄 시험)이다. 노·그물처럼 긴 소품이 들어오기 전에 벽 시험을 넓혀 두면 과제 2부터 걸린다.

**파일:** 고치기 `tests/test_ministry_fighter_render.py`, `tests/test_ministry_fighter_cpu.py`, `tools/ministry_fighter_art/looks/{land,industry,unification,interior}.py`(머리말만).

**내놓는 것:**
- `test_every_fighter_at_the_wall_stays_on_screen`이 `anim` 매개변수 대신 캐릭터마다 시트의 모든 동작을 돈다. 빼는 동작은 `WALL_EXEMPT = ("hit_high", "hit_low", "fall", "getup")`(맞기·넘어지기는 벽에 밀린 뒤의 자리라 따로 정한다)이다. `EDGE_ALLOWANCE`는 그대로(`{"climate": 2}`)다.
- `test_cpu_fires_a_short_lived_shot_only_where_it_reaches`가 질서 있는 대피(`special_evacuate_*`, 물러서는 몫을 빼는 가지)도 본다.
- 네 겉모습 머리말에서 '초안, 사용자 승인 전'을 '2026-11-15 승인'으로 바꾼다.

- [ ] 시험을 고친다. 넓힌 벽 시험이 지금 열네 명·보스 둘로 통과하는지 먼저 돌려 본다. 실패하는 동작이 있으면 그림·판정을 고치지 않고 멈춰 그 동작과 칸 수를 작업 기록에 적고 사용자에게 알린다(승인된 그림이다).
- [ ] 돌려 본다: `PY -m pytest tests/test_ministry_fighter_render.py tests/test_ministry_fighter_cpu.py -q`.
- [ ] 커밋한다: `test: 정부대전 벽 시험을 모든 동작으로, 대피 탄 컴퓨터 시험`.

### Task 2 (과제 2): 4묶음 겉모습 셋과 줄 세운 영상 (사용자 승인)

**파일:** 고치기 `tools/ministry_fighter_art/rig.py`(`Pose.boost`), 만들기 `tools/ministry_fighter_art/looks/{family,sme,ocean}.py`, `poses/{family,sme,ocean}.json`(`idle`만). 고치기 `sheet.py`(`CHARACTERS`), `tests/test_ministry_fighter_art.py`, `reference/README.md`, 몸 다양화 설계 5.5.1·6절 표. 시트(굽기).

**내놓는 것:**
- `rig.Pose.boost: float = 0`. 섞기(`_blend`)는 다른 수 필드처럼 보간한다.
- 겉모습 셋: 위 '겉모습 초안'과 대표 일러스트대로 `PAL`·`PARTS`·`FACE`·`LOOK`, 덩치 `GIRTH, LIMB`(성평등부 1.0·1.0, 중기부 0.94·0.92, 해수부 1.16·1.08 안팎).
  - 성평등부: 다리·신발 부위 대신 `_tail` 부위(위 '정한 것'의 꼬리 끝 규칙). 팔레트에 불꽃 파랑 계열(`flameB`·`flameBS`)과 빨강 계열(`flameR`·`flameRS`), 금빛(`ember`)을 둔다. 맨몸 자세(`bare`).
  - 중기부: 앞손 하나로 드는 노트북(봉 자리 `k.tail`→`k.tip`에 맞춘 고정 크기, 행안부 확성기처럼), 뒷손 주먹, `k.boost > 0`이면 두 뒤꿈치 뒤에 크기 `boost`에 비례하는 불꽃. 장비 자세(`equipped`).
  - 해수부: 두 손으로 드는 나무 노(날이 앞 `k.tip`), 노 뒤끝(`k.tail`)에 매달린 그물 꾸러미와 부표. 장비 자세(`equipped`).
- `sheet.CHARACTERS`
  - `family`: `Source(LOOK, ("bare", "family"), "bare", "성평등부", dots=36)`
  - `sme`: `Source(LOOK, ("equipped", "sme"), "equipped", "중기부", dots=35)`
  - `ocean`: `Source(LOOK, ("equipped", "ocean"), "equipped", "해수부", dots=37)`
- 시험 표: `HEIGHTS`에 셋, `BATCHES`에 넷째 묶음 `("family", "sme", "ocean")`, `FOURTH_LOOKS = {"family": ("bare", "성평등부"), "sme": ("equipped", "중기부"), "ocean": ("equipped", "해수부")}`를 `ALL_LOOKS`·`CHARACTER_MOVES`에 잇는다.
- 얼굴 칸 시험 도우미 `_face_cell_misses`: 안대(`eyepatch`)면 눈 기준이 2칸이다(나머지는 4칸 그대로).

- [ ] 실패하는 시험을 쓴다.
  - `test_every_character_has_its_own_height`·`test_faces_differ_within_a_batch_and_across_the_roster`가 새 `HEIGHTS`·`BATCHES`로 실패한다.
  - `test_fourth_batch_looks_use_only_their_stance_poses_and_idle`: 셋의 고유 자세 파일은 `idle`만 갖고, `sheet.animations(id)`의 이름은 `content.REQUIRED_COMMON`과 같다.
  - `test_fourth_batch_labels_follow_the_official_short_names`: `{"family": "성평등부", "sme": "중기부", "ocean": "해수부"}`.
  - `test_ocean_wears_the_eyepatch`: `ocean`의 `face.eyewear == "eyepatch"`(안경류 한 명씩 시험은 그대로 통과).
  - `test_family_floats_on_a_flame_tail`: 시트 목록의 땅 줄에서 몸 상자 폭 안의 가장 아래 불투명 칸까지의 칸 수를 '뜬 높이'라 할 때, `family`의 대기 16장과 걷기 8장의 뜬 높이가 모두 다른 열여섯 명의 대기 첫 장 뜬 높이 가운데 가장 큰 값보다 1칸 이상 크다(사람은 서 있고 정령은 떠 있다).
  - `test_family_flame_mixes_blue_and_red`: `family` 대기 첫 장에 `flameB`와 `flameR` 칸이 각각 12칸 이상이다(사용자 결정 2026-11-15).
  - `test_boost_draws_flames_only_for_sme`: `Pose.boost` 기본값은 0이고, `sme`의 같은 자세를 `boost` 0과 1로 그리면 1일 때 뒤꿈치 뒤 불투명 칸이 늘어난다. `PY tools/dev_ministry_fighter_bake.py --check`가 앞 캐릭터 모두 그대로라고 한다.
  - 얼굴 칸·두 눈 폭·머리 칸·판·벽(과제 1)·대기 상한·`test_every_character_stands_in_its_own_way`가 열일곱 명으로 돈다. 두 눈 폭 시험은 안대를 쓴 캐릭터에서 보이는 눈 하나의 폭이 장마다 같은지 본다.
- [ ] 실패를 확인한 뒤 구현한다. `--lineup` 영상과 `--sheet --character <id>` 모음 그림을 보며 다듬는다.
- [ ] 굽고 통과시킨다: `PY tools/dev_ministry_fighter_bake.py`, `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_face.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py -q`.
- [ ] 영상을 만들어 SendUserFile로 보낸다: `PY tools/dev_ministry_fighter_reel.py --lineup family,sme,ocean --out output/design/ministry-fighter-<날짜>/lineup5 --ffmpeg <ffmpeg>`(기후부가 맨 앞, 대기 두 바퀴와 몸짓 도중 기본기). 대기 자세 한 장 모음(`standing.png`, 3묶음 `idle_preview.py`처럼 열일곱 명)도 함께 보낸다.
  - 사람마다 "좋다" 또는 고칠 점을 받는다. 고칠 점이 오면 겉모습·대기만 고쳐 다시 굽고 다시 보낸다.
- [ ] 승인되면 몸 다양화 설계 5.5.1(대기 자세)·6절 표에 세 줄을 더하고, `reference/README.md`의 '4·5묶음 식별자는 가안' 문장에서 4묶음 셋을 확정으로 고친다. 칸 수가 `select_art.json`의 가안(`dots` 36·35·37)과 달라졌으면 그 `dots`를 고치고 정리 도구로 선택 화면 그림을 다시 만든다(같으면 그대로, `test_every_character_has_its_select_art`는 과제 3·4에서 명단에 들 때 돈다).
- [ ] 커밋한다: `feat: 정부대전 4묶음 겉모습 셋과 줄 세운 영상`.

### Task 3 (과제 3): 성평등가족부·중소벤처기업부 (기본형·돌진형)

과제 2에서 두 캐릭터의 겉모습이 승인된 뒤 시작한다.

**파일:** 고치기 `poses/{family,sme}.json`(고유 동작 더하기), `effects.py`(`heart`·`heart_ex`), 만들기 `characters/{family,sme}.json`. 고치기 `edition.json`, `opening/opening.json`(`extra`에서 둘 빼기), 시트. 시험 `tests/test_ministry_fighter_{art,content,match,render}.py`.

**내놓는 것:**
- 자세: 성평등부 `special_regards`·`special_fence`·`special_balance`·`super`·`intro`, 중기부 `special_startup`·`special_market`·`special_invest`·`super`·`intro`.
- 캐릭터 자료('기술 초안'대로, `names`도 표대로, `accent`는 오프닝 가안)
  - 성평등부: `qcf`→`special_regards_*`(곧은 탄 `effect` `heart`, 약의 `speed`는 기후부 `special_breeze_light`의 절반, `life`는 그 이하, 강화판 `heart_ex` 2타), `qcb`→`special_fence_*`(1타, `advance` 없음, 타격 상자 왼끝이 몸 상자 왼끝 이하, 강 `knockdown`), `charge_up`→`special_balance_*`(2타, 0틱부터 무적, 강 `knockdown`), `super`(7타, 0틱부터 무적, 전진, 탄 없음)
  - 중기부: `qcf`→`special_startup_*`(전진 1타 `guard: "low"`, 강의 전진이 약보다 길고 `knockdown`, 강화판 2타), `qcb`→`special_market_*`(전진 1타 `guard: "high"`), `charge_up`→`special_invest_*`(2타, 0틱부터 무적), `super`(6타, 0틱부터 무적, 전진 거리가 명단의 모든 필살기보다 길다)
  - `stats`: 성평등부는 국방부 값에서, 중기부는 기후부 값에서 출발하고 중기부 `run_speed`는 노동부와 같거나 빠르다.
- `edition.json` 두 줄: `{"id": "family", "name": "성평등가족부", "short_name": "성평등부", "gear": "불꽃 몸", "lineage": []}`, `{"id": "sme", "name": "중소벤처기업부", "short_name": "중기부", "gear": "노트북·로켓 운동화", "lineage": []}`.
- 자료는 36칸으로 짜서 환산 도구로 36·35칸에(성평등부는 그대로).

- [ ] 실패하는 시험을 쓴다.
  - `test_family_and_sme_join_the_roster_with_their_moves`: 이름·약칭·자세 벌·`gear`·`command_names`·`accent`가 위와 같고, 필살기 타수 (7, 6)와 0틱 무적, `list(edition.characters)[14:16] == ["family", "sme"]`, 체력 모두 300. `opening.json`의 `extra`에 둘이 없다.
  - `test_family_regards_is_a_slow_heart`(검토 초점 5): 약 탄 속도가 기후부 바람 약의 절반, `life`가 그 이하. 탄이 화면에 있는 동안 ↓↘→+단추를 넣으면 특수기가 아니라 기본기가 나간다.
  - `test_family_fence_reaches_behind_without_moving`: 몸 바로 뒤에 붙은 상대가 맞고, 동작 앞뒤로 x가 같다.
  - `test_family_balance_rises_from_tick_zero_invulnerable`
  - `test_family_tail_reaches_its_kicks`(검토 초점 1): 몸 단추 기본기 여섯(`stand_sub_*`·`crouch_sub_*`·`jump_sub_*`)마다 첫 타격 장에서, 타격 상자 세로 범위 안의 가장 앞 불투명 칸이 타격 상자 앞끝에서 3칸 안이다.
  - `test_sme_startup_must_be_blocked_crouching`: 서서 막으면 맞고 앉아 막으면 막힌다. 강은 넘어뜨리고 약보다 멀리 간다.
  - `test_sme_startup_stops_at_a_cornered_opponent`(검토 초점 4): 벽에 몰린 상대에게 강을 쓰면 끝난 뒤 두 사람의 순서가 그대로이고 몸 상자가 겹치지 않는다. 좌우를 바꾸면 거울이다.
  - `test_sme_market_must_be_blocked_standing`: 앉아 막으면 맞고 서서 막으면 막힌다.
  - `test_sme_invest_rises_from_tick_zero_invulnerable`
  - `test_sme_super_travels_farthest`: 중기부 필살기의 전진 합이 명단의 다른 모든 필살기보다 크다.
  - `test_heart_effects_join_the_effect_sheet_without_changing_the_others`: 효과 시트에 `heart`·`heart_ex`가 있고 기존 효과의 장은 칸 대조로 그대로다.
  - 기존 `test_body_boxes_fit_the_drawn_height`·`test_big_builds_have_wider_bodies_than_their_height_alone_gives`·`test_no_one_but_climate_has_all_four_of_its_pattern`·폭 시험(`test_every_profile_fits_the_pick_panel`·`test_every_short_name_fits_the_health_plate`·`test_every_move_list_line_fits_the_screen`)·글꼴 글자 시험·엔딩 주장 시험이 열여섯 명으로 통과한다.
- [ ] 실패를 확인한 뒤 구현한다. 타격 범위는 `--sheet` 동작 모음 그림에서 잰다.
- [ ] 굽고 바꾼 시험 파일을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_opening.py tests/test_ministry_fighter_ending.py -q`.
- [ ] 동작 모음 영상 둘을 만들어 둔다(`--sheet --character family`·`sme`, 과제 5에서 보낸다).
- [ ] 커밋한다: `feat: 정부대전 성평등가족부(기본형)·중소벤처기업부(돌진형)`.

### Task 4 (과제 4): 해양수산부 (잡기형, 붙잡기 필살기)

과제 2에서 겉모습이 승인된 뒤 시작한다.

**파일:** 고치기 `poses/ocean.json`, `effects.py`(`wave`·`wave_ex`), `ministry_fighter/cpu.py`, 만들기 `characters/ocean.json`. 고치기 `edition.json`, `opening/opening.json`, 시트, `BIG_BUILDS`(`ocean`), `tests/test_ministry_fighter_tournament.py`, (필요하면) `ministry_fighter/match.py`. 시험 `tests/test_ministry_fighter_{art,content,match,render,cpu,tournament}.py`.

**내놓는 것:**
- 자세: `special_net`·`special_net_toss`·`special_wave`·`special_spin`·`super`·`super_toss`·`intro`.
- 캐릭터 자료('기술 초안'대로)
  - `qcf`→`special_net_*`(`throw: true`, `toss: "special_net_toss"`, 전진 없음, 강의 잡는 상자 앞끝이 외교부 `special_handshake_heavy`와 같고 첫 활성 틱은 그보다 늦다, 강의 피해가 명단의 붙잡기 특수기 가운데 가장 크다), `qcb`→`special_wave_*`(곧은 탄 `effect` `wave`, `guard: "low"`, 짧게 사는 탄, 강화판 `wave_ex` 2타), `charge_up`→`special_spin_*`(3타, 무적 없음, 마지막 타 `knockdown`, 타격 상자가 앞·머리 위·뒤에 차례로), `super`(`throw: true`, `toss: "super_toss"`, 0틱부터 무적, 잡는 상자 앞끝은 `special_net_heavy`와 같다)
  - `stats`: 기후부 값에서 출발하고 `walk_f` 속도는 명단에서 가장 느리다.
- `edition.json` 한 줄: `{"id": "ocean", "name": "해양수산부", "short_name": "해수부", "gear": "노·그물", "lineage": []}`.
- `cpu._Kit`에 `grab_super: bool`(필살기가 `throw`). 붙잡기 필살기는 `_grab_input`과 같은 조건(땅에 선 상대, 경직·넘어짐 아님, 잡는 상자 앞끝 + `HALF_BODY` 안)에서만 고르고, 그 밖의 필살기 규칙(`shot_super`·`RUSH_GAP`)은 그대로다.
- 필살기 붙잡기가 지금 엔진에서 붙잡기 특수기와 같이 동작하면 `match.py`는 바꾸지 않는다. 다르면(기력·무적·잡는 판정 가운데 하나) 재현 시험을 먼저 쓰고 가장 작게 고친다.

- [ ] 실패하는 시험을 쓴다.
  - `test_ocean_joins_the_roster_with_its_moves`: 이름·약칭·`gear`·`command_names`·`accent`, `special_net_*`·`super`가 모두 `throw`이고 `toss`가 위와 같다, `list(edition.characters)[16:17] == ["ocean"]`, `opening.json`의 `extra`에 없다.
  - `test_ocean_net_reaches_as_far_as_a_handshake_but_starts_later`
  - `test_ocean_net_throws_a_blocking_opponent`: 막는 중에도 잡히고, 잡힌 쪽은 `held` 뒤 `fall`, 체력이 그 타의 `damage`만큼 준다.
  - `test_ocean_super_grabs_and_throws`: 기력 100에서 닿는 거리의 서 있는 상대를 잡아 던지고 기력이 0이 된다. 0틱부터 무적이라 같은 틱의 상대 타격을 맞지 않는다.
  - `test_ocean_super_misses_an_airborne_or_downed_opponent`(검토 초점 2): 뛰는 상대·넘어진 상대·막고 난 경직 중인 상대는 잡지 않고, 기력은 쓴다.
  - `test_ocean_and_unification_grabs_on_the_same_tick_break_each_other`(검토 초점 3): 둘 다 피해 0, 둘 다 잡힌 상태가 아니고, 좌우를 바꾸면 위치가 거울이다.
  - `test_ocean_wave_must_be_blocked_crouching_and_dies_short`: 서서 막으면 맞고 앉아 막으면 막히며, `life`가 행안부 `special_announce_light` 이하다.
  - `test_ocean_spin_hits_front_above_and_behind`
  - `test_ocean_walks_slowest`
  - `test_a_normal_ocean_computer_grabs_in_real_matches`: 보통 해수부 컴퓨터가 `TUNED` 상대들과 실제 대전 20판에서 그물 한가득으로 한 번 이상 잡는다(통일부 시험과 같은 방식).
  - `test_cpu_saves_a_grab_super_for_a_grabbable_opponent`(검토 초점 2): 기력 100의 보통 해수부 컴퓨터는 닿지 않는 거리·공중·넘어진 상대에게 필살기 커맨드를 넣지 않고, 닿는 거리에 선 상대에게는 넣는다. 다른 캐릭터의 필살기 선택은 그대로다(기후부 탄 필살기는 거리와 무관하게).
  - `test_wave_effects_join_the_effect_sheet_without_changing_the_others`
  - `test_fourteen_characters_fill_five_rival_teams` → `test_seventeen_characters_fill_five_rival_teams`: `len(roster) == 17`, 나머지 단언은 그대로.
  - `BIG_BUILDS`에 `ocean`. 장비형 시험(`test_third_batch_equipped_use_the_equipped_stance_and_their_own_moves`와 같은 방식)에 `sme`·`ocean`, 맨몸 시험에 `family`. 패턴 시험·몸 상자·폭 시험이 열일곱 명으로 통과한다.
- [ ] 실패를 확인한 뒤 구현하고, 굽고, 바꾼 시험 파일을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_opening.py tests/test_ministry_fighter_ending.py -q`.
- [ ] 동작 모음 영상을 만들어 둔다.
- [ ] 커밋한다: `feat: 정부대전 해양수산부(잡기형)와 붙잡기 필살기`.

### Task 5 (과제 5): 영상, 확인판, 기록, 검토, 묶음 끝 검증

**파일:** 작업 기록, 설계 14절(진행 상황)·16절(사용자 결정), `output/design/ministry-fighter-<날짜>/`, 확인판(다시 묶기).

- [ ] 영상: 동작 모음 셋, 보통 컴퓨터끼리 대전 둘(`--match --cpu normal --left family --right sme`, `--left ocean --right unification`). 하트 탄·낮은 돌진·그물 잡기·붙잡기 필살기가 나오는 씨앗을 고른다.
- [ ] 확인판을 다시 묶는다(`build_web.py`). 로컬 서버(`127.0.0.1`, 작업 폴더 `.claude/launch.json`의 `ministry-fighter-web`)와 내장 브라우저로 제목 → 팀 짜기(열일곱 명) → 대진 소개 → 대전 한 판(해수부 그물 잡기 또는 성평등부 하트 탄)까지, 그리고 주소 끝 `#ending=family`로 엔딩까지 콘솔 오류가 없는지 본다.
- [ ] 대회 어림 `PY tools/dev_ministry_fighter_balance.py --tournament 6`을 한 번 재어 적는다(맞추지 않고 기록만, 30분을 넘으면 사용자에게 알린다. 진화 보스 뒤 36.8분이었다).
- [ ] 작업 기록에 '4단계 4묶음' 절을 쓴다: 한 일, 계획과 달라진 판단(장부의 `Ruling:` 줄), 숫자, 사용자 확인 목록, 미룬 지적. '미해결과 인계'에서 3묶음 사소 1·5·6을 지우고(고침), 정부조직법 대조 줄은 3묶음에서 끝난 것으로 고친다.
- [ ] 최종 검토: 가장 좋은 모델의 새 검토자가 이 계획 커밋 다음부터 `HEAD`까지를 본다. 중요 이상은 재현 시험을 먼저 넣고 고친다.
- [ ] 완료 조건을 통과시키고 실행 ID를 적는다: `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`(돌리는 동안 추적 파일을 고치지 않는다).
- [ ] 사용자에게 영상과 확인판을 보낸다. 확인할 것은 둘이다.
  - 세 명의 조작감과 기술(이름 포함, 해수부 붙잡기 필살기)
  - 열일곱 명이 된 대회(길이)
- [ ] 커밋한다: `docs: 정부대전 4단계 4묶음 작업 기록`.

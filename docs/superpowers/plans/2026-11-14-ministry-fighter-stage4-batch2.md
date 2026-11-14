# 「정부대전 2026」 4단계 2묶음 구현 계획: 국가보훈부·과학기술정보통신부·고용노동부·교육부

> **상태(2026-11-14):** 사용자 승인("응", Native). 과제 1~4 완료(`6401672`·`b25cc0d`·`828b246`·`e36607b`). 2묶음 겉모습을 본 사용자가 키·덩치·얼굴·대기 동작을 캐릭터마다 다르게 하기로 해서([몸 다양화 설계](../specs/2026-11-14-ministry-fighter-body-variety-design.md)) **과제 5부터는 그 설계의 계획으로 다시 짠다**.
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 2 끝에서 겉모습 승인을 기다리는 동안 과제 3·4를 하고, 과제 5·6은 그 캐릭터의 겉모습이 승인된 뒤에만 시작한다.**

**목표:** 2묶음 네 명을 넣어 열 명으로 대회를 치를 수 있게 한다. 새 규칙은 더하지 않는다.

**구조:**
- 첫 묶음과 같은 길이다: 겉모습(`looks/<id>.py`) + 자세 벌 + 고유 동작(`poses/<id>.json`) → 시트 굽기 → 캐릭터 자료(`characters/<id>.json`) → 균형. 겉모습은 고유 동작을 만들기 전에 줄 세운 영상으로 승인받는다.
- 받아넘기기·붙잡기·포물선 탄과 컴퓨터의 쓰임 알아보기(`cpu.roles`)는 첫 묶음 것을 그대로 쓴다. 엔진에서 바뀌는 것은 받아넘기기의 등 뒤 방향(M2), 균형 시험·도구, 그림 캐시 상한뿐이다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [`docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`](../specs/2026-11-12-ministry-fighter-design.md)에서 다음 절을 따른다.
- 3절(진 겨루기 이어 하기), 4절 '캐릭터가 가진 동작'·'컴퓨터 상대'
- 5절: 명단과 약칭 표, 원칙, '20명의 유형과 묶음'의 2묶음 네 줄, 기후부 짜임을 되풀이하지 않기, 기술 이름 규칙(재치 둘·정직 둘)
- 8절, 13절(묶음마다 두 번 보이기), 14절 4단계

앞 묶음의 결과와 미룬 지적은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '4단계 첫 묶음'·'진 겨루기 이어 하기·자료 검사 빈틈'에 있다.

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 식별자 | `veterans`(국가보훈부)·`science`(과학기술정보통신부)·`labor`(고용노동부)·`education`(교육부) | 이름과 무관한 고정 식별자(설계 6절) |
| 약칭 | 보훈부·과기정통부·노동부·교육부(설계 5절 표 = 시험의 `OFFICIAL_2026`) | 가장 긴 '과기정통부'도 상태 표시 이름판(34도트)에 32도트로 든다(2026-11-14 Qt로 잼) |
| 명단 순서 | 만든 순서대로 뒤에 붙인다. 선택판 순서는 5단계 | 첫 묶음과 같다 |
| 장비형 소품 | 과기정통부는 두 손으로 드는 긴 안테나 봉(은색, 끝에 작은 원판), 드론은 탄 효과 그림이다. 교육부는 긴 지시봉(밝은 나무색, 끝에 흰 분필)과 뒷팔에 낀 큰 책(기획처 계산기 방패 자리) | 장비 자세(`equipped.json`)의 봉 자리에 긴 소품이 있어야 한다. 교육부 씨앗 '큰 책·분필'은 지시봉 끝의 분필과 큰 책으로 남긴다(분필을 던지는 기술은 넣지 않는다) |
| 새 규칙 | 없다 | 설계 4절 '새 규칙은 둘만' |
| 드론 탄 | 지금 탄 자료로만 낸다: 느리고 오래 사는 곧은 탄(약은 기후부 바람 탄 약의 절반 이하 속도, 수명은 1.5배 이상). 새 탄 성질은 만들지 않는다 | 새 규칙 없음. 화면에 오래 떠 길을 막는 것이 원거리형의 다른 맛이다 |
| 받아넘기기 등 뒤 방향(M2) | 받는 창에서 등 뒤의 타격을 받으면 받는 쪽이 공격자 쪽으로 돌아서고, 공격자는 받는 쪽 몸을 뚫지 않고 제 쪽으로 넘어진다 | 2묶음 국가보훈부가 둘째 받아넘기기형이다. 뛰어넘어 치는 상대를 받으면 보인다 |
| 그림 캐시 상한 | `Atlas.scaled`는 마지막으로 쓴 배율 하나만 기억하고, 판이 바뀌면 그 판에 없는 캐릭터의 키운 장을 버린다 | 3단계 검토가 미룬 지적('20명·높은 배율에서 4단계에 볼 것'). 지금은 대회를 치를수록 모든 캐릭터의 장이 배율마다 쌓인다 |
| 균형 목표 | 첫 묶음과 같다: 아무 단추 대역에게 쉬움 85% 이상, 쉬움 결승 60% 이상, 보통 25~55%, 어려움 10% 이하. 보통 컴퓨터끼리 캐릭터마다 다른 모두에 대한 승률 40~60%, 한 짝도 25~75% 밖으로 나가지 않는다 | 설계 12절·18절, 첫 묶음 계획 |
| 균형을 재는 기준 | 한 판 체력 300·60초·이긴 쪽 1/8 회복, 진 겨루기 이어 하기 | 2026-11-14 사용자 결정(판 체력·시간은 그대로) |
| 균형 측정 | 시험 씨앗(0~3)에 맞춘 뒤 확인 씨앗(4~7)으로 따로 본다. 아무 단추 대역은 컴퓨터 캐릭터마다 다른 모두를 돌아가며 맡는다(`masher_wins_by_cpu`). 균형 도구에 씨앗 묶음·병렬 실행을 더해 이 측정을 도구 한 줄로 한다 | 첫 묶음 최종 검토 I4에서 배운 것. 그때는 세션 임시 스크립트(12프로세스)로 쟀다 |
| 균형 시험 시간 | 시험 구조는 그대로 둔다(짝마다 씨앗 4×6판). 열 명이면 아무 단추 대역 고정물 약 2.3분·짝 시험 약 2분이다 | 여섯 명에서 83초·39초(2026-11-14 잼). 짝 수가 제곱으로 늘어 14명부터 짝 시험이 4분을 넘으므로 3묶음 계획에서 표본을 줄인다 |
| 이번에 넣지 않는 것 | 3~5묶음, 선택판 순서, 엔딩, 무대, 등록 줄, 미룬 사소한 지적 M3(받아넘기기 판단이 화면 멈춤 틱도 셈)·M6~M9 | 설계 14절. M3은 드문 어긋남이고 M6~M9는 이름·문구 정리다 |

### 겉모습 초안 (과제 2, 사용자 승인 전)

| 부처 | 인물 | 겉모습 | 색 |
|---|---|---|---|
| 국가보훈부 | 남·노년 | 짧게 깎은 흰 머리와 흰 눈썹, 짧은 흰 턱수염. 흰 생활한복 윗도리와 먹색 허리띠, 짙은 회색 바지, 흰 운동화. 맨몸(정권·손바닥) | 흰색·먹색 |
| 과학기술정보통신부 | 여·청년 | 짧은 단발(검정)과 이마에 올린 고글, 주황 후드 집업, 회색 바지, 흰 운동화, 목에 건 공무원증. 두 손으로 드는 은색 안테나 봉 | 주황·회색, 소품 은색 |
| 고용노동부 | 남·청년 | 노란 안전모, 형광 연두 안전 조끼와 회색 티셔츠, 남색 작업 바지, 검은 안전화, 손목시계. 맨몸(어깨·팔꿈치·주먹) | 연두·노랑·남색 |
| 교육부 | 여·중년 | 어깨에 닿는 밤색 생머리, 칠판색(짙은 녹색) 카디건과 흰 블라우스, 베이지 바지, 갈색 단화, 공무원증. 두 손으로 드는 지시봉과 뒷팔의 큰 책(갈색 표지) | 짙은 녹색·흰색 |

- 실존 인물, 기관 로고, 정부 상징, 태극·무궁화 무늬, 계급장, 군복은 그리지 않는다. 고용노동부 안전모·조끼에도 글자나 표시를 넣지 않는다.
- 얼굴은 `climate.face`를 함께 쓴다. 나이는 머리색·수염·몸통 폭으로 낸다(안경은 키 36칸에서 읽히지 않아 쓰지 않는다, 첫 묶음 과제 5).
- 기존 여섯의 배색(청록·노랑, 올리브·카키, 숯회색·흰·빨강, 갈색·베이지·금, 남색·하늘색, 보라·흰)과 겹치지 않게 골랐다. 교육부 칠판색이 국방부 올리브와 가까워 보이면 영상을 보고 바꾼다.

### 기술 초안 (과제 5·6, 수치는 해 본 뒤 고친다)

| 캐릭터 | ↓↘→ (qcf) | ↓↙← (qcb) | ↓ 모았다 ↑ (charge_up) | 필살기 ↓↘→↓↘→ | 등장 |
|---|---|---|---|---|---|
| 국가보훈부 | **국가유공자 예우**(정직): 한 걸음 내딛으며 곧게 지르는 정권 1타(강은 더 멀리 내딛고 넘어뜨림) | **받들어 모십니다**(재치, '받다'와 '받들다'): 손바닥을 펴 받는 자세, 받으면 손목을 잡아 업어 메친다(받아넘기기, 되받아치는 동작 `special_courtesy_toss`) | **아직 현역**(재치): 웅크렸다가 앞으로 미끄러지며 낮게 쓸기(앉아서만 막힘, 넘어뜨림, 무적 없음) | **호국 보훈**(정직): 정권 연타 뒤 크게 지르기(5타, 무적으로 시작) | 두 손을 모아 고개 숙여 인사하고 허리를 편다 |
| 과학기술정보통신부 | **신호 양호**(재치): 작은 드론을 띄워 보낸다(느린 곧은 탄. 약은 느리고 짧게, 강은 조금 빠르고 멀리, 강화판은 2타) | **전파 관리**(정직): 안테나 봉을 머리 위로 크게 휘둘러 앞과 위를 친다(1타, 뛰어드는 상대도 맞는다, 무적 없음) | **기술 혁신**(정직): 안테나를 짚고 솟구치며 올려친다(무적으로 시작, 대공) | **초고속 인터넷**(재치): 안테나로 빠르게 찌르며 나아가는 연타(8타, 무적으로 시작, 탄이 아니다) | 고글을 내려 쓰고 안테나를 쭉 편다 |
| 고용노동부 | **정시 퇴근**(재치): 어깨로 들이받으며 길게 달려 나간다(돌진 1타, 강은 더 멀리·빠르게, 막히면 빈틈이 크다) | **안전 제일**(정직): 짧게 내딛는 팔꿈치 2타(막혀도 먼저 움직인다) | **출근 도장**(재치): 앞으로 뛰어올라 주먹으로 내려찍는다(서서만 막힘, 무적 없음) | **노사 상생**(정직): 달려가 주먹 연타 뒤 어깨로 들이받기(6타, 무적으로 시작) | 안전모를 고쳐 쓰고 손목시계를 본다 |
| 교육부 | **요점 정리**(정직): 지시봉으로 세 번 짚으며 나아간다(돌진 3타, 마지막 타는 앉아서만 막힘) | **숙제 검사**(재치): 큰 책을 머리 위에서 내려친다(서서만 막힘, 강은 넘어뜨림) | **학년 진급**(재치): 지시봉을 쳐올리며 뛰어오른다(무적으로 시작, 대공) | **백년지대계**(정직): 지시봉 연타 뒤 큰 책으로 마무리(6타, 무적으로 시작) | 큰 책을 펼쳐 보이고 지시봉을 짚는다 |

- 넷 모두 기후부의 짜임(곧은 탄 + 0틱부터 무적인 솟구치기 + 돌며 나가는 ↓↙← 2타 + 탄 필살기)을 한데 갖지 않는다(설계 5절). 과기정통부는 곧은 탄과 솟구치기를 갖지만 ↓↙←가 1타 휘두르기이고 필살기가 탄이 아니다. 과제 5에서 이 규칙을 명단 전체 시험으로 고정한다.
- 받아넘기기형 국가보훈부는 기획예산처처럼 솟구치기 대신 받아넘기기로 뛰어드는 상대를 받는다. 돌진형 고용노동부는 대공 특수기가 없고 달리기로 거리를 좁힌다.
- 같은 기본형인 국방부와 갈리게 교육부는 위·아래를 섞는다(요점 정리 마지막 타는 아래, 숙제 검사는 위).
- 기술 이름은 업무에서 온 가볍고 긍정적인 말이다. 특정 정부의 구호, 다른 부처를 깎아내리는 말, 추모 문구는 쓰지 않는다(설계 4절·5절).
- 수치는 기준 캐릭터(장비형은 기후부, 맨몸형은 국방부)의 기본기 12개·잡기·`stats`에서 출발해 유형에 맞게 조금씩 바꾼다.
  - 받아넘기기형은 걷기를 조금 느리게 하고, 받는 창은 기획예산처(약 `[2, 15]`, 강 `[3, 22]`, 강화판 `[1, 20]`)에서 출발한다.
  - 돌진형은 달리기를 빠르게 한다.
  - 체력은 300으로 모두 같다.
  - 최종 값은 과제 7에서 승률로 맞춘다.

## 전체 제약

- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. 게임 저장 파일은 지금 형식 그대로다(새 캐릭터 식별자가 그대로 들어간다).
- `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`를 고치지 않는다(등록 줄은 5단계).
- 다음은 금지한다.
  - `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`
  - 문자열 변수 이름을 `ip`로 끝내기
  - `bare except`
  - `ministry_fighter/`에 손으로 만든 난수 생성기
- 파일은 `with open`으로 연다.
- 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`team`·`tournament`·`controllers`·`cpu`·`labels`·`hud`·`screens`·`flow`)은 PySide6·시계를 쓰지 않는다. 같은 입력과 같은 주사위면 같은 결과다.
- 키 세 개 이상을 동시에 눌러야 나가는 기술은 만들지 않는다. 캐릭터마다 고유 기술은 특수기 3·필살기 1이고, 커맨드 모양은 지금 넷(↓↘→·↓↙←·↓ 모았다 ↑·↓↘→↓↘→)뿐이다.
- **승인된 그림을 바꾸지 않는다.** 기후부 시안 대조(`test_qt_port_matches_the_approved_mockup`), 1단계 기본기 도트, 국방부·첫 묶음 시트, `dev_ministry_fighter_bake.py --check`가 계속 통과해야 한다.
- **겉모습 승인 전에는 그 캐릭터의 고유 동작을 만들지 않는다**(설계 13절).
- 피·상처·실제 무기·정부 상징·기관 로고·계급장·실존 인물을 그리지 않는다. 캐릭터에 사람 이름·직급을 붙이지 않는다.
- 명단이 늘어 결과가 바뀌는 시험(대회 짜기·흐름·화면의 씨앗 결과 등)은 시험용 고정 명단을 넘기거나 새 기대값으로 고친다. 단언을 지우거나 느슨하게 하지 않는다.
- 모든 실행·시험은 합성 데이터 폴더에서 한다. 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌린다.
- 인터프리터는 main 작업 폴더의 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`)다.
- ffmpeg는 `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`다.
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만 한다.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **뛰어넘어 등 뒤에서 친 타격을 받는다**: 받는 쪽이 돌아서고 공격자가 몸을 뚫고 날아가지 않는다(과제 1).
2. **느린 드론이 화면에 오래 떠 있다**: 드론이 떠 있는 동안 같은 사람이 탄을 또 내지 못하고(지금 규칙), 판이 끝나거나 다음 판으로 넘어가면 남지 않는다(과제 5).
3. **열 명으로 대회를 치른다**: 상대 다섯 팀을 뽑고(결승 주장 후보 제외 여덟 명), 대진 소개·팀 짜기 소개 판·기술표·이름판에 새 이름이 다 든다(과제 5·6).
4. **대회를 오래 치러도 그림 메모리가 쌓이지 않는다**: 열 명이 차례로 나오고 창 크기를 바꿔도 키운 장이 지금 두 사람 몫·한 배율만 남는다(과제 4).
5. **받아넘기기형 둘이 맞붙는다**: 서로 받는 자세만 내며 시간을 끌지 않는다(컴퓨터는 받는 자세의 상대를 치지 않고 기다리므로 둘 다 기다릴 수 있다. 과제 7의 짝 승수와 시간 끝 비율로 본다).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `ministry_fighter/match.py` | `_catch`: 등 뒤 받기 방향(과제 1) |
| `ministry_fighter/render.py` | `Atlas.scaled` 배율 하나, `ScenePainter`가 판이 바뀌면 다른 캐릭터의 키운 장을 버림(과제 4) |
| `ministry_fighter/data/2026/edition.json`, `characters/{veterans,science,labor,education}.json`, `sprites/*` | 네 명 |
| `tools/ministry_fighter_art/looks/{veterans,science,labor,education}.py`(새 파일), `poses/{…}.json`(새 파일), `sheet.py`, `effects.py`(`drone`·`drone_ex`) | 그림 |
| `tools/dev_ministry_fighter_balance.py` | 씨앗 묶음·병렬 실행(과제 3) |
| `tests/test_ministry_fighter_*.py` | 과제마다 |
| `output/design/ministry-fighter-20261114/`·`…-20261113/web/`(추적하지 않음) | 영상, 브라우저 확인판 다시 묶기 |

---

### 과제 1: 받아넘기기 등 뒤 방향(M2)

**파일:** 고치기 `ministry_fighter/match.py`(`_catch`). 시험 `tests/test_ministry_fighter_match.py`(합성 캐릭터는 `tests/ministry_fighter_variants.py`의 `counterer`).

**내놓는 것:** `Match._catch`가 받기 전에 공격자가 받는 쪽의 등 뒤(`(attacker.x - defender.x) * defender.facing < 0`)이면 `defender.facing`을 뒤집는다. 그다음은 지금과 같다(`take_throw(..., toward=defender.facing)`, `begin_toss`). x가 같으면 뒤집지 않는다.

- [ ] 실패하는 시험을 쓴다.
  - `test_a_counter_caught_from_behind_turns_and_throws_away_from_the_body`
    - 받는 쪽(`variants.counterer(climate)`)이 오른쪽(+1)을 보며 받는 창 안에 있고(받는 자세 중에는 돌아서지 않는다), 공격자(국방부)가 그 등 뒤(왼쪽)에서 오른쪽을 보고 서서 손 강이 닿는 거리에서 친다(뛰어넘어 내린 자리와 같다).
    - 받은 틱에 받는 쪽 `facing == -1`이고 동작은 되받아치는 동작이다.
    - 공격자가 `fall`을 마칠 때까지 모든 틱에 `attacker.x < defender.x`이고, 마칠 때 공격자 x는 처음보다 작다.
  - `test_swapping_sides_on_a_counter_from_behind_gives_the_mirror_result`: 위를 좌우로 바꾸면 위치가 거울이다.
  - 기존 `test_counter_catches_a_standing_strike_in_its_window`(앞에서 받기)는 그대로 통과해야 한다.
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_match.py -q`.
- [ ] 커밋한다: `fix: 정부대전 등 뒤에서 받은 타격은 돌아서서 되받아친다`.

### 과제 2: 2묶음 겉모습과 줄 세운 영상 (사용자 승인)

**파일:** 만들기 `tools/ministry_fighter_art/looks/{veterans,science,labor,education}.py`. 고치기 `tools/ministry_fighter_art/sheet.py`(`CHARACTERS`), `tests/test_ministry_fighter_art.py`. 시트 `sprites/{veterans,science,labor,education}.*`(굽기).

**내놓는 것:**
- 겉모습 넷: 위 '겉모습 초안' 표대로 `PAL`·`PARTS`·`LOOK`을 만든다. 얼굴은 `climate.face`를 쓴다.
  - 장비형 둘은 봉 자리(`k.tail`→`k.tip`)에 소품을 그린다(안테나 봉·지시봉). 교육부 큰 책은 뒷팔에 붙인다.
  - 맨몸 둘은 국방부처럼 주먹이다.
- `sheet.CHARACTERS`
  - `science`·`education`: `Source(LOOK, ("equipped",), "equipped", label)`
  - `veterans`·`labor`: `Source(LOOK, ("bare",), "bare", label)`
  - `label`은 설계 5절 약칭 표에서 가져온다. 고유 동작 파일은 과제 5·6에서 더한다.

- [ ] 국가법령정보센터(law.go.kr)가 열려 있으면 정부조직법 현행 본문의 행정각부 조문(제29조)·기획예산처 조문(제23조)을 설계 5절 명단과 대조한다(첫 묶음 과제 1에서 점검으로 미룬 것).
  - 이름만 다르면 법령을 따르고 설계 5절·`OFFICIAL_2026`·`edition.json`을 고친다.
  - 부처 수가 다르면 멈추고 사용자에게 묻는다.
  - 아직 점검 중이면 작업 기록에 그렇게 적고 넘어간다.
- [ ] 실패하는 시험을 쓴다.
  - 그림 시험(손발이 뼈 길이 안, 머리가 칸 단위, 장마다 비거나 잘리지 않음, 팔레트 색만, 두 눈 폭이 같음)이 열 명으로 돈다(`ALL_LOOKS`·`CHARACTER_MOVES`가 `sheet.CHARACTERS`에서 오는지 확인하고, 아니면 넓힌다).
  - `test_second_batch_looks_use_only_their_stance_poses`: 넷의 `pose_files`는 자세 벌 하나뿐이고, `sheet.animations(id)`의 이름은 `content.REQUIRED_COMMON`과 같다.
  - `test_second_batch_labels_follow_the_official_short_names`: 넷의 `Source.label`이 `{"veterans": "보훈부", "science": "과기정통부", "labor": "노동부", "education": "교육부"}`다.
- [ ] 실패를 확인한 뒤 구현한다. 겉모습은 `--lineup` 영상과 `--sheet --character <id>` 모음 그림을 보며 다듬는다.
- [ ] `PY tools/dev_ministry_fighter_bake.py`로 굽고 art 시험을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_tools.py -q`(기후부 시안 대조, 1단계 도트, 앞 묶음 시트, `--check` 포함).
- [ ] 영상을 만들어 SendUserFile로 보낸다: `PY tools/dev_ministry_fighter_reel.py --lineup veterans,science,labor,education --out output/design/ministry-fighter-20261114/lineup2 --ffmpeg <ffmpeg>`.
  - 사람마다 "좋다" 또는 고칠 점을 받는다(설계 13절).
  - 기다리는 동안 과제 3·4를 한다. 고칠 점이 오면 겉모습만 고쳐 다시 굽고 다시 보낸다.
- [ ] 커밋한다: `feat: 정부대전 2묶음 겉모습 넷과 줄 세운 영상`.

### 과제 3: 균형 도구의 씨앗 묶음과 병렬 실행

**파일:** 고치기 `tools/dev_ministry_fighter_balance.py`. 시험 `tests/test_ministry_fighter_tools.py`.

**내놓는 것:**
- `parse_seeds(spec: str) -> tuple[int, ...]`: `"0-3"` → `(0, 1, 2, 3)`, `"4,6"` → `(4, 6)`, `"0-1,5"` → `(0, 1, 5)`. 빈 글·거꾸로 된 범위·음수·숫자 아닌 글은 `ValueError`.
- `masher_table(level: str, matches: int, seeds: tuple, *, final: bool = False, ids=None, jobs: int = 1) -> dict`: 씨앗마다 `masher_wins_by_cpu`를 더한 `{캐릭터: 이긴 판}`.
- `win_tables(level: str, matches: int, seeds: tuple, *, ids=None, jobs: int = 1) -> dict`: 씨앗마다 `win_table`을 더한 `{(가, 나): 승}`.
- 둘 다 `jobs > 1`이면 씨앗 하나를 일 하나로 `concurrent.futures.ProcessPoolExecutor(jobs)`에 나눈다. 일은 모듈 맨 위 함수라 피클된다. 결과는 `jobs=1`과 같다.
- CLI: `--seeds SPEC`(표 ①·②를 그 씨앗들의 합으로, 없으면 지금처럼 `--seed` 하나), `--jobs N`(기본 1). `parse_seeds`가 거절한 글은 그대로 찍고 2로 끝낸다.
- 과제 7은 `--seeds 0-3`(시험 씨앗)과 `--seeds 4-7`(확인 씨앗)을 `--jobs 8` 안팎으로 돌려 잰다.

- [ ] 실패하는 시험을 쓴다.
  - `test_parse_seeds`: 위 세 예와 `""`·`"3-1"`·`"-1"`·`"a"`의 `ValueError`.
  - `test_seed_sets_add_up`: `win_tables("normal", 2, (0, 1), ids=("climate", "defense"))`가 `win_table(..., seed=0)`과 `seed=1`의 합과 같다. `masher_table`도 같은 방식.
  - `test_jobs_give_the_same_numbers`: 같은 입력에서 `jobs=1`과 `jobs=2`의 `win_tables`가 같다(두 캐릭터, 짝마다 2판, 씨앗 둘).
  - `test_bad_seed_spec_ends_with_2`: `main(["--seeds", "3-1"]) == 2`이고 찍힌 글에 `3-1`이 있다.
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_tools.py -q`.
- [ ] 커밋한다: `feat: 정부대전 균형 도구 씨앗 묶음·병렬 실행`.

### 과제 4: 그림 캐시 상한

**파일:** 고치기 `ministry_fighter/render.py`(`Atlas.scaled`, `ScenePainter`). 시험 `tests/test_ministry_fighter_render.py`.

**내놓는 것:**
- `Atlas.scaled(anim, index, facing, k, shade=None)`: `k`가 마지막으로 키운 배율과 다르면 키운 장(`_scaled`)을 모두 비운 뒤 만든다. 뒤집은 장(`_frames`)은 그대로 둔다(작다).
- `ScenePainter.paint(match, …)`: 지난번과 다른 판이면 그 판의 두 캐릭터가 아닌 모든 아틀라스의 `_scaled`를 비운다. 메뉴 화면이 그리는 몸 그림(대진 소개 여섯, 우승 셋)은 그때 다시 만든다.
- 보이는 결과(그린 도트)는 바뀌지 않는다.

- [ ] 실패하는 시험을 쓴다.
  - `test_scaled_frames_keep_only_the_last_zoom`: 같은 장을 3배·4배로 차례로 꺼내면 `_scaled`에는 4배 장만 남는다. 다시 3배로 꺼낸 장은 처음 3배 장과 도트가 같다.
  - `test_a_new_match_drops_the_zoomed_frames_of_absent_characters`: 기후부·국방부 판을 그린 뒤 기획처·외교부 판을 그리면 기후부·국방부 아틀라스의 `_scaled`가 비어 있다.
  - 기존 `test_fight_frame_is_unchanged_by_the_new_painter`·`test_every_screen_paints_and_its_text_fits`가 그대로 통과한다.
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py -q`.
- [ ] 개발 스크립트(scratchpad, `LOCALAPPDATA` 합성 폴더)로 보통 컴퓨터끼리 대회 한 번을 4배로 그리며 모든 아틀라스 `_scaled` 그림 바이트 합의 최댓값을 고치기 전·후로 재어 작업 기록에 적는다.
- [ ] 커밋한다: `fix: 정부대전 키운 그림을 지금 판·한 배율만 기억한다`.

### 과제 5: 과학기술정보통신부·교육부 (장비형 둘)

과제 2에서 두 사람의 겉모습이 승인된 뒤 시작한다.

**파일:** 만들기 `tools/ministry_fighter_art/poses/{science,education}.json`, `ministry_fighter/data/2026/characters/{science,education}.json`. 고치기 `sheet.py`(`pose_files`에 고유 파일), `effects.py`(`drone`·`drone_ex`), `edition.json`, 시트(다시 굽기). 시험 `tests/test_ministry_fighter_{art,content,match,labels,screens,flow,tournament}.py`.

**내놓는 것:**
- 자세(공통 동작 이름을 덮어쓰지 않는다)
  - 과기정통부: `special_drone`·`special_wave`·`special_innovation`·`super`·`intro`
  - 교육부: `special_point`·`special_homework`·`special_promotion`·`super`·`intro`
- 캐릭터 자료('기술 초안'대로, 기술 이름도 표대로)
  - 과기정통부: `qcf`→`special_drone_*`(곧은 탄, `effect` `drone`·강화판 `drone_ex` 2타), `qcb`→`special_wave_*`(1타, 타격 상자가 머리 위까지), `charge_up`→`special_innovation_*`(0틱부터 무적), `super`(8타, 탄 없음)
  - 교육부: `qcf`→`special_point_*`(전진 3타, 셋째 `guard: "low"`), `qcb`→`special_homework_*`(`guard: "high"`, 강은 `knockdown`), `charge_up`→`special_promotion_*`(0틱부터 무적), `super`(6타)
- `edition.json`에 두 줄을 더한다: `{"id": "science", "name": "과학기술정보통신부", "short_name": "과기정통부", "gear": "안테나 봉·드론", "lineage": []}`, `{"id": "education", "name": "교육부", "short_name": "교육부", "gear": "지시봉·큰 책", "lineage": []}`.

- [ ] 명단이 늘기 전에 `tests/test_ministry_fighter_cpu.py`의 `TUNED`를 앞 여섯 `("climate", "defense", "budget", "finance", "foreign", "culture")`로 고정한다(과제 7에서 명단 전체로 넓힌다). 판·겨루기 길이와 대회 어림 시험은 지금처럼 기준 짝(기후부·국방부)이다.
- [ ] 실패하는 시험을 쓴다.
  - `test_science_drone_is_slow_and_lives_long`: 약 드론 `speed`가 기후부 바람 탄 약의 절반 이하, `life`는 1.5배 이상이고 강화판은 `hits == 2`다.
  - `test_science_drone_does_not_outlive_the_round`(검토 초점 2, 지금 규칙으로도 통과해야 하는 지킴 시험): 드론이 떠 있는 채로 판이 끝나 다음 판이 시작되면(`TeamBout`) 새 판의 `projectiles`가 비어 있고, 떠 있는 동안 같은 사람의 탄 특수기는 나가지 않는다.
  - `test_science_wave_hits_a_jumping_opponent`: 상대가 점프 정점 근처에 있을 때 전파 관리 강이 닿는다.
  - `test_science_and_education_rise_from_tick_zero_invulnerable`
  - `test_science_super_is_not_a_projectile_and_hits_eight_times`
  - `test_education_point_hits_three_times_and_the_last_is_low`
  - `test_education_homework_must_be_blocked_standing`
  - `test_no_one_but_climate_has_all_four_of_its_pattern`: 명단 전체에서 기후부 말고는 (곧은 탄 특수기 + 0틱부터 무적인 특수기 + 전진하며 2타 이상 치는 ↓↙← + 탄 필살기) 넷을 모두 가진 캐릭터가 없다(설계 5절, 사용자 결정 2026-11-14).
  - 두 캐릭터가 공통 동작 + `intro` + 고유 그림만 쓰는지 첫 묶음 장비형 시험과 같은 방식으로 본다.
  - 기존 폭 시험(`test_every_profile_fits_the_pick_panel`·`test_every_short_name_fits_the_health_plate`·기술표 폭)이 여덟 명으로 통과한다(검토 초점 3).
- [ ] 실패를 확인한 뒤 구현한다. 타격 범위는 `--sheet` 동작 모음 그림에서 잰다.
- [ ] 굽고, `PY tools/verify.py quick --tests <바뀐 시험 파일 모두>`를 통과시킨다.
- [ ] 동작 모음 영상 둘을 만들어 둔다(`--sheet --character science`·`education`, 과제 8에서 보낸다).
- [ ] 커밋한다: `feat: 정부대전 과학기술정보통신부(원거리형)·교육부(기본형)`.

### 과제 6: 국가보훈부·고용노동부 (맨몸형 둘)

과제 2에서 두 사람의 겉모습이 승인된 뒤 시작한다.

**파일:** 만들기 `poses/{veterans,labor}.json`, `characters/{veterans,labor}.json`. 고치기 `sheet.py`, `edition.json`, 시트. 시험은 과제 5와 같은 파일들과 `tests/test_ministry_fighter_cpu.py`.

**내놓는 것:**
- 자세
  - 국가보훈부: `special_jab`·`special_courtesy`·`special_courtesy_toss`·`special_active`·`super`·`intro`
  - 고용노동부: `special_clockout`·`special_elbows`·`special_stamp`·`super`·`intro`
- 캐릭터 자료('기술 초안'대로)
  - 국가보훈부: `qcf`→`special_jab_*`(전진 1타, 강은 `knockdown`), `qcb`→`special_courtesy_*`(약·강·강화판 모두 `counter`, `toss` `special_courtesy_toss`), `charge_up`→`special_active_*`(낮게 쓸기, `guard: "low"`, `knockdown`, 무적 없음), `super`(5타, 0틱부터 무적)
  - 고용노동부: `qcf`→`special_clockout_*`(전진 1타, 강의 전진 거리가 약보다 길다), `qcb`→`special_elbows_*`(2타), `charge_up`→`special_stamp_*`(`guard: "high"`, 전진), `super`(6타, 0틱부터 무적)
- `edition.json`에 두 줄을 더한다. `gear`는 국가보훈부 `"정권·손바닥"`, 고용노동부 `"어깨 들이받기"`다.

- [ ] 실패하는 시험을 쓴다.
  - `test_veterans_courtesy_catches_a_strike_and_throws`: 실제 자료로 기후부 서서 장비 강을 받는다. 받는 쪽 체력은 그대로, 공격자는 `held` 뒤 `fall`이고 체력이 받는 창의 `damage`만큼 준다.
  - `test_veterans_still_active_must_be_blocked_crouching_and_knocks_down`
  - `test_veterans_heavy_jab_steps_farther_and_knocks_down`
  - `test_labor_heavy_clockout_rushes_farther_than_light`
  - `test_labor_elbows_leave_the_attacker_free_first_when_blocked`: 막혔을 때 공격자가 다시 움직일 수 있는 틱이 막은 쪽보다 늦지 않다.
  - `test_labor_stamp_must_be_blocked_standing`
  - `test_a_normal_veterans_computer_counters_in_real_matches`: 보통 국가보훈부 컴퓨터가 다른 캐릭터와 실제 대전 20판에서 받아넘기기를 한 번 이상 성공한다(첫 묶음 `test_a_normal_budget_computer_counters_and_leaps_in_real_matches`와 같은 방식).
  - 과제 5의 폭 시험과 `test_no_one_but_climate_has_all_four_of_its_pattern`이 열 명으로 통과한다.
  - `test_ten_characters_fill_five_rival_teams`(검토 초점 3): 실제 열 명 명단으로 새 대회를 짜면(씨앗 몇 개) 상대 팀마다 세 명이 서로 다르고, 결승 팀 주장이 `budget`(내 팀에 있으면 `finance`)이다.
- [ ] 실패를 확인한 뒤 구현하고, 굽고, quick을 통과시킨다. 동작 모음 영상 둘을 만들어 둔다.
- [ ] 커밋한다: `feat: 정부대전 국가보훈부(받아넘기기형)·고용노동부(돌진형)`.

### 과제 7: 균형 맞추기

**파일:** 고치기 네 캐릭터 자료 수치, (필요하면) `cpu.py` 상수, `tests/test_ministry_fighter_cpu.py`, 작업 기록.

**내놓는 것:**
- 시험 파일의 `TUNED`를 명단 전체(열 명)로 넓힌다(과제 5에서 앞 여섯으로 고정해 둔 것). 그러면 `test_a_button_masher_beats_easy_and_loses_to_hard`와 `test_masher_wins_fall_as_the_level_rises`가 열 명 모두에게 걸린다(40판 기준 34·24·10~22·4).
- `test_six_characters_are_even_at_normal`을 `test_every_character_is_even_at_normal`로 이름만 바꾼다(구조는 그대로: 짝마다 씨앗 4개 × 6판, 자리 반씩).
  - 캐릭터마다 다른 아홉 명에 대한 합계가 216판 중 87~129승(40~60%)이다.
  - 어느 짝도 24판 중 6~18승(25~75%) 밖이 아니다.
- `test_two_counter_fighters_do_not_stall`(검토 초점 5): 보통 컴퓨터끼리 기획처 대 보훈부 12판(자리 반씩)에서 KO로 끝난 판이 3판 이상이다.
- 맞추는 순서: 먼저 고유 기술의 수치(피해·틱·범위)를 바꾸고, 다음 `stats`를 바꾼다. 컴퓨터 상수는 모두에게 걸리므로 마지막에 바꾼다. 앞 여섯 명의 수치는 새 네 명 때문에 목표를 벗어날 때만 바꾸고, 바꾸면 이유를 적는다.
- 시험 씨앗(0~3)으로 맞춘 뒤 확인 씨앗(4~7)을 균형 도구(`--seeds 4-7`)로 따로 재고, 두 묶음 숫자를 작업 기록에 표로 남긴다. 확인 씨앗에서 목표를 벗어난 캐릭터는 여덟 씨앗 합으로 다시 본다(첫 묶음과 같다).
- 대회 시간 어림(`--tournament 6`), 결승 세기(`--finals 40`), 열 명 전체의 한 판 길이·시간 끝 비율(표 ③)을 다시 재서 적는다. 대회 어림이 30분을 넘으면 멈추고 사용자에게 알린다(목표 20~30분, 이어 하기 뒤 여섯 명 24.3분).
- 시험 시간: 이 구조로 열 명이면 아무 단추 대역 고정물 약 2.3분·짝 시험 약 2분이다(여섯 명 83초·39초, 2026-11-14 잼). 짝 수가 제곱으로 늘어 14명이면 짝 시험만 4분을 넘으므로 3묶음 계획에서 표본을 줄인다. 이번에는 그대로 둔다.

- [ ] 균형 도구로 재고 수치를 맞춘다.
- [ ] 시험이 통과할 때까지 같은 과정을 되풀이한다: `PY -m pytest tests/test_ministry_fighter_cpu.py -q`.
- [ ] 커밋한다: `feat: 정부대전 2묶음 균형`.

### 과제 8: 영상, 브라우저 확인판, 기록, 검토

**파일:** 작업 기록, 설계 14절(진행 상황), `output/design/ministry-fighter-20261114/`(추적하지 않음), `output/design/ministry-fighter-20261113/web/`(다시 묶기).

- [ ] 영상을 만든다.
  - 동작 모음 넷(`--sheet --character <id>`)
  - 보통 컴퓨터끼리 대전 둘(`--match --cpu normal --left veterans --right science`, `--left labor --right education`). 받아넘기기가 나오는 씨앗을 고른다.
- [ ] 브라우저 확인판을 다시 묶는다(`build_web.py`). 헤드리스 Chrome(임시 프로필, 끝나면 그 이름이 든 chrome.exe만 멈춘다)으로 열어 제목·팀 짜기(열 명)·대전 한 판에서 오류가 없는지 본다.
- [ ] 작업 기록에 '4단계 2묶음' 절을 쓴다: 무엇을 했는지, 판단(Ruling), 숫자, 사용자 확인 목록, 미룬 지적.
- [ ] 최종 검토를 받는다. 가장 좋은 모델의 새 검토자가 이 계획 커밋 다음부터 `HEAD`까지를 본다. 중요 이상은 재현 시험을 먼저 넣고 고친다.
- [ ] `PY tools/verify.py full`을 깨끗한 작업 폴더에서 통과시키고 실행 ID를 기록한다.
- [ ] 사용자에게 영상과 확인판을 보낸다. 확인할 것은 둘이다.
  - 네 명의 조작감과 기술
  - 열 명이 된 대회(길이·결승)
- [ ] 커밋한다: `docs: 정부대전 4단계 2묶음 작업 기록`.

# 「정부대전 2026」 4단계 3묶음 구현 계획: 통일부·국토교통부·산업통상부·행정안전부

> **상태(2026-11-14):** 사용자 승인("3묶음 계획은 승인하고 개발하지는 마. 그 전에 배경부터 해결해야 할 것 같아"). **실행은 배경(무대) 작업이 끝난 뒤** 시작한다. (2026-11-15: 무대·선택 화면·대표 일러스트 스무 장 끝. 과제 3은 대표 일러스트를 기준으로 한다, 과제 3 머리말.)
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 3 끝에서 네 명의 겉모습·대기 동작 승인을 받은 뒤에만 과제 4·5를 시작한다.**

**목표:** 3묶음 네 명을 넣어 열네 명으로 대회를 치를 수 있게 한다. 새 규칙과 승률 맞추기는 하지 않는다.

**구조:**
- 2묶음과 같은 길이다: 겉모습(`looks/<id>.py`, 칸 수·덩치·얼굴·안경류) + 대기(`poses/<id>.json`의 `idle`) → 줄 세운 영상 승인 → 고유 동작 → 36칸 기준 자료를 환산 도구로 제 칸 수에 → 시트 굽기.
- 엔진은 그대로다. 뒤로 물러나는 동작(`advance`의 음수 속도)·낮은 탄(`guard: "low"`)·짧게 사는 탄은 지금 자료 형식으로 낸다.
- 시험은 가볍게 한다(사용자 결정 2026-11-14): 승률 시험은 5단계까지 끄고, 과제마다 바꾼 파일의 시험만, 묶음 끝에 quick 한 번.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [게임 설계](../specs/2026-11-12-ministry-fighter-design.md) 4절('캐릭터가 가진 동작'·'컴퓨터 상대'), 5절(명단·약칭 표·원칙·3묶음 네 줄·기후부 짜임을 되풀이하지 않기·기술 이름 재치 둘·정직 둘), 8·12·13·14절과 [몸 다양화 설계](../specs/2026-11-14-ministry-fighter-body-variety-design.md) 5절(칸 수 33~40·덩치·얼굴·안경류·대기 상한)·6절 표. 앞 묶음의 결과·미룬 지적은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '몸 다양화·2묶음'과 '미해결과 인계'.

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 식별자 | `unification`(통일부)·`land`(국토교통부)·`industry`(산업통상부)·`interior`(행정안전부) | 이름과 무관한 고정 식별자(설계 6절) |
| 약칭 | 통일부·국토부·산업부·행안부(설계 5절 표 = `OFFICIAL_2026`) | |
| 명단 순서 | 만든 순서대로 뒤에 붙인다(과제 4: `land`·`industry`, 과제 5: `unification`·`interior`) | 앞 묶음과 같다. 선택판 순서는 5단계 |
| 칸 수·덩치 | 통일부 35 단단(몸통 넓게)·국토부 39 크게(어깨 넓게)·산업부 36 날렵(팔다리 가늘게)·행안부 37 보통 | 33~40 안. 39칸은 아직 없다. 덩치가 큰 둘(통일부·국토부)은 몸 상자를 몸 뒤쪽으로 1~2도트 넓힌다(2묶음 과제 8 판단) |
| 안경류 | 국토부 선글라스(설계 결정). 선글라스 알은 새 팔레트 키 `lens`로 찍는다(지금은 `line`) | 얼굴 칸 시험이 알 칸을 셀 수 있어야 한다. 아직 선글라스를 쓴 캐릭터가 없어 승인된 그림은 바뀌지 않는다 |
| 소품 | 국토부: 두 손으로 창처럼 드는 은회색 기둥 끝의 파란 둥근 표지판(흰 화살표, 글자 없음). 산업부: 두 손으로 드는 큰 은색 렌치(컨테이너는 그리지 않고 기술 이름 '선적 완료'로만 남긴다). 행안부: 앞손의 흰 확성기(나팔 끝이 봉 끝 자리, 뒷손은 손잡이) | 장비 자세의 봉 자리(`k.tail`→`k.tip`)에 들어가는 모양. 교육부 분필처럼 씨앗의 물건 하나는 이름으로만 남긴다 |
| 소리 탄 | 행안부 탄 효과 `sound`·`sound_ex`(겹친 호 두세 개). 낮은 탄·필살기도 같은 효과를 쓴다 | 새 효과 그림 둘이면 된다 |
| 새 규칙 | 없다. 붙잡기 특수기끼리 같은 틱이면 기본 잡기 둘처럼 서로 풀린다(지금 규칙의 확인, 다르면 그렇게 맞춘다) | 설계 4절 '새 규칙은 둘만'. 잡기형이 둘(외교부·통일부)이 된다 |
| 승률 | 맞추지 않는다. 승률 시험 다섯 개(매개변수 포함)를 5단계까지 끄고, 스무 명이 되면 실패하는 지킴 시험을 둔다 | 사용자 결정 2026-11-14(승률은 20명 뒤 한 번, 검증 가볍게) |
| 명단 전체를 도는 컴퓨터 시험 | 상대를 `TUNED`(균형을 맞춘 열 명)로 묶는다(`_budget_usage`, 보훈부 실제 대전 시험) | 새 캐릭터가 들어올 때마다 숫자와 시간이 흔들리지 않게 |
| 이번에 넣지 않는 것 | 4·5묶음, 선택판 순서, 엔딩, 무대, 등록 줄, 균형, 미룬 사소 4(`_calm`)·M3·M6~M9 | 설계 14절, 작업 기록 '20명 뒤 균형' |

### 겉모습 초안 (과제 3, 사용자 승인 전)

| 부처 | 인물 | 겉모습 | 색 | 얼굴(눈 · 눈썹 · 입 · 그 밖) | 대기 몸짓 |
|---|---|---|---|---|---|
| 통일부 | 여·중년 | 짧은 뽀글 파마(흑갈색), 진달래색 누빔 조끼와 흰 티, 허리에 감은 흰 샅바, 짙은 회색 바지, 흰 운동화. 맨몸 | 진달래 분홍·흰 | 가는(`narrow`) · 진한(`thick`) · 웃는(`smile`) · 볼 홍조 | 주먹을 쥔 채 어깨를 들썩이며 무릎을 살짝 굽혔다 편다(씨름 준비) |
| 국토교통부 | 남·중년 | 짧은 스포츠 머리(검정에 흰 머리 몇 칸), 청회색 점퍼와 흰 반사띠 두 줄, 검은 바지·구두, **선글라스**. 표지판 | 청회색·흰, 소품 은회색·파랑 | 동그란(`round`) · 화난(`angry`) · 기본(`flat`) · 코 · 선글라스 | 몸무게를 앞뒤로 옮기며 표지판 기둥을 살짝 까딱인다(교통정리 손짓) |
| 산업통상부 | 남·청년 | 짧은 갈색 머리, 소매를 걷은 와인색 작업 점퍼와 흰 티, 베이지 작업 바지, 갈색 안전화. 큰 렌치 | 와인·베이지, 소품 은색 | 기본(`tall`) · 진한(`thick`) · 넓은(`wide`) | 렌치를 손안에서 까딱 돌려 고쳐 잡는다(큰 몸짓은 4장 안) |
| 행정안전부 | 남·중년 | 가르마 탄 검은 머리, 겨자색 바람막이와 흰 셔츠 깃, 갈색 바지, 검은 구두. 확성기 | 겨자 노랑·갈색, 소품 흰색 | 큰(`big`) · 바깥이 올라간(`arched`) · 기본(`flat`) | 확성기를 살짝 들었다 내리며 고개를 끄덕인다(헛기침) |

- 대기 몸짓은 모두 `idle.LIMITS` 안이다. 맨몸 자세의 주먹은 가슴 앞, 장비 자세의 두 손은 봉에 묶여 있어 손을 허리·입으로 가져가는 몸짓은 상한(10)을 넘는다. 그런 몸짓은 등장 동작으로 돌린다.

- 기존 열 명의 배색(청록·노랑, 올리브·카키, 숯회색·흰·빨강, 갈색·베이지·금, 남색·하늘색, 보라·흰, 흰·먹색, 주황·회색, 연두·노랑·남색, 짙은 녹색·흰)과 겹치지 않게 골랐다. 행안부 겨자는 노동부 안전모 노랑과 같은 계열이라 영상에서 가까워 보이면 바꾼다.
- 묶음 안에서 눈 모양이 겹치지 않고(가는·동그란·기본·큰), `(눈, 눈썹, 입)`은 열네 명 모두 다르다.
- 실존 인물, 기관 로고, 정부 상징, 태극·무궁화·한반도 무늬, 제복(민방위복·기관사 제복 포함), 표지판·소품의 글자는 그리지 않는다.

### 기술 초안 (과제 4·5, 수치는 해 본 뒤 고친다)

| 캐릭터 | ↓↘→ (qcf) | ↓↙← (qcb) | ↓ 모았다 ↑ (charge_up) | 필살기 ↓↘→↓↘→ | 등장 |
|---|---|---|---|---|---|
| 국토교통부 | **반나절 생활권**(재치): 표지판을 앞세워 고속열차처럼 길게 달려 나가는 돌진 2타(들이받기 + 휘둘러 치기, 강은 더 멀리·둘째 타 넘어뜨림, 강화판 3타) | **일단 멈춤**(재치): 표지판을 앞에 쾅 세우며 밀어내는 1타(멀리 밀어내고, 막혀도 먼저 움직인다) | **교통 안전**(정직): 표지판을 머리 위로 크게 휘둘러 올려 앞과 위를 친다(대공, 무적 없음, 강은 넘어뜨림) | **국토 균형 발전**(정직): 길게 달려가며 표지판 연타(6타, 0틱부터 무적) | 표지판을 머리 위로 들어 보였다가 땅에 짚는다 |
| 산업통상부 | **규제 풀기**(재치, 렌치로 푼다): 렌치를 빙글 돌리며 제자리에서 빠르게 5타(강은 6타·조금 전진, 강화판 7타, 마지막 타만 밀어낸다) | **공급망 안정**(정직): 렌치를 낮게 두 번 휘두르며 나아간다(둘째 타 앉아서만 막힘, 강은 넘어뜨림) | **선적 완료**(재치, 들어 싣는다): 렌치로 쳐올리며 솟구친다(대공 2타, 0틱부터 무적) | **수출 강국**(정직): 렌치 연타 8타 뒤 크게 휘둘러 마무리(9타, 0틱부터 무적, 전진) | 렌치를 돌려 잡고 어깨에 걸친다 |
| 통일부 | **교류 협력**(정직): 붙잡기 특수기. 한 걸음 다가가 샅바를 잡고 들배지기(던지는 동작 `special_hold_toss`, 강은 더 멀리 다가가고 피해가 크다, 강화판은 빠르고 멀리) | **다리 놓기**(재치, 다리를 건다): 낮게 파고들며 다리 걸기(앉아서만 막힘, 넘어뜨림, 전진) | **어깨동무**(재치): 어깨로 받쳐 올리며 솟구친다(대공, 0틱부터 무적) | **남북 화합**(정직): 다가가 손바닥 밀치기 연타 뒤 크게 들어 메치는 모양의 마지막 타(6타, 0틱부터 무적, 붙잡기가 아닌 타격) | 허리 샅바를 두 손으로 당겨 고쳐 매고 무릎을 굽혀 자세를 잡는다 |
| 행정안전부 | **안내 방송**(정직): 확성기 소리 탄. 짧게 사는 굵은 곧은 탄(약은 가깝게, 강은 조금 빠르고 멀리, 강화판 2타) | **질서 있는 대피**(재치, 물러선다): 뒤로 한 걸음 물러나며 바닥을 타고 가는 낮은 소리 탄(앉아서만 막힘) | **안전 점검**(정직): 확성기를 위로 들어 짧게 외쳐 머리 위를 친다(대공 타격, 무적 없음, 강은 넘어뜨림) | **골든 타임**(재치, 최대 음량): 큰 소리 탄(탄 필살기, 5타) | 확성기를 입에 대고 고개를 끄덕인다(글자 없음) |

- 넷 모두 기후부 짜임의 넷(곧은 탄 + 0틱부터 무적인 특수기 + 전진하며 2타 이상 치는 ↓↙← + 탄 필살기)을 한데 갖지 않는다. 행안부는 곧은 탄과 탄 필살기만, 산업부는 무적 솟구치기와 전진 2타 ↓↙←만 갖는다.
- 같은 유형의 앞 캐릭터와 갈린다: 국토부는 노동부(1타 돌진)와 달리 2타 돌진과 밀어내기, 산업부는 문체부(발차기 3타 전진)와 달리 제자리 5타, 통일부는 외교부(멀리 닿는 악수)와 달리 다가가서 잡고 낮은 다리 걸기, 행안부는 기후부·재경부·과기정통부와 달리 짧게 사는 굵은 탄과 물러서며 쏘는 낮은 탄.
- 기술 이름은 업무에서 온 가볍고 긍정적인 말이다. 특정 정부의 구호, 다른 부처를 깎아내리는 말, 추모 문구는 쓰지 않는다. 이름 넷이 앞 열 명과 겹치지 않는다(`안전 제일`과 `안전 점검`은 다른 말).
- 수치는 기준 캐릭터(장비형은 기후부, 맨몸형은 국방부)의 기본기 12개·잡기·`stats`에서 출발해 유형에 맞게 조금씩 바꾼다. 돌진형은 달리기를 빠르게, 잡기형은 걷기를 조금 느리게 한다. 체력은 300이다. 승률은 재지 않는다.

## 전체 제약

- **승인된 그림을 바꾸지 않는다.** 기후부 시안 대조(`test_qt_port_matches_the_approved_mockup`), 기후부 얼굴 찍기 목록(`REFERENCE_FACE`), 앞 열 명 시트와 효과 시트의 기존 장, `dev_ministry_fighter_bake.py --check`가 계속 통과해야 한다. 효과 시트에 장을 더할 때 기존 효과의 장은 칸 대조로 그대로다.
- **겉모습 승인 전에는 그 캐릭터의 고유 동작을 만들지 않는다**(설계 13절).
- 키는 33~40칸, 몸 비율(뼈 길이·관절 높이)은 그대로다. 대기 상한은 `idle.LIMITS` 그대로다. 캐릭터 고유 자세 파일은 `idle`과 고유 동작만 갖는다.
- 안경·선글라스·안대는 명단 전체에서 각각 한 명 이하다(이번에 국토부 선글라스).
- 새 캐릭터 자료는 36칸 기준으로 짜서 `tools/dev_ministry_fighter_scale.py --character <id> --from 36 --to <칸 수> --write`로 환산한다. 환산 뒤 손대는 것은 덩치 몫(몸 뒤쪽 1~2도트)뿐이다.
- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`·`tests/conftest.py`·`tools/verify.py`를 고치지 않는다(고치면 묶음 끝 검증이 `full`이 된다).
- 금지: `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`, 문자열 변수 이름을 `ip`로 끝내기, `bare except`, `ministry_fighter/`에 손으로 만든 난수 생성기. 파일은 `with open`.
- 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`team`·`tournament`·`controllers`·`cpu`·`labels`·`hud`·`screens`·`flow`)은 PySide6·시계를 쓰지 않는다. 같은 입력과 같은 주사위면 같은 결과다.
- 키 세 개 이상을 함께 눌러야 나가는 기술은 만들지 않는다. 고유 기술은 특수기 3·필살기 1, 커맨드 모양은 지금 넷뿐이다.
- 피·상처·실제 무기·정부 상징·기관 로고·계급장·제복·실존 인물을 그리지 않는다. 캐릭터에 사람 이름·직급을 붙이지 않는다.
- 명단이 늘어 결과가 바뀌는 시험은 시험용 고정 명단을 넘기거나 새 기대값으로 고친다(예: `list(edition.characters)[8:]` → `[8:10]`). 단언을 지우거나 느슨하게 하지 않는다.
- 모든 실행·시험은 합성 데이터 폴더에서 한다. 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌린다.
- 인터프리터 `PY` = `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`, ffmpeg = `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`. 작업 폴더는 `.claude/worktrees/ministry-fighter`이고 `cd`를 쓰지 않는다(절대 경로, `git -C`).
- 검증: 과제마다 그 과제가 바꾼 시험 파일만 돌린다. 묶음 끝 완료 조건은 아래 한 줄이다(Git Bash에서 `*`가 펼쳐진다).
  `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만 한다.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **선글라스를 쓴 얼굴이 얼굴 칸에서 빈다**: 눈 색 칸이 없어도 상태 표시(21×21)·팀 짜기(18×18) 칸에 알과 입이 다 든다(과제 2·3).
2. **벽을 등지고 물러서며 쏜다**: 행안부가 벽에 붙어 질서 있는 대피를 쓰면 벽 밖으로 나가지 않고 탄은 그대로 나온다. 좌우를 바꾸면 거울 결과다(과제 5).
3. **낮은 탄을 서서 막는다**: 서서 막으면 맞고, 앉아 막으면 막히고, 뛰면 넘는다(과제 5).
4. **붙잡기 특수기 둘이 같은 틱에 잡는다**: 외교부·통일부가 같은 틱에 서로 잡으면 둘 다 풀리고(피해 0) 좌우를 바꾸어도 같다(과제 5).
5. **큰 소품이 판·화면 밖으로 나간다**: 39칸 국토부의 긴 표지판이 벽에서·팀 짜기 소개 판·대진 소개·우승 화면에서 판·화면 안이다. 가장 큰 캐릭터 이름을 박아 둔 시험은 새 캐릭터를 보지 않으므로 모든 캐릭터를 본다(과제 2, 미룬 사소 3).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `tests/test_ministry_fighter_cpu.py` | 승률 시험 끄기, 지킴 시험, `TUNED`로 묶기(과제 1) |
| `tools/ministry_fighter_art/face.py` | 선글라스 알 `lens`(과제 2) |
| `tests/test_ministry_fighter_{art,face,render}.py` | 얼굴 칸·두 눈 폭·머리 칸·판·벽 시험(과제 2), 새 캐릭터(과제 3~5) |
| `tools/ministry_fighter_art/looks/{unification,land,industry,interior}.py`(새 파일), `poses/{…}.json`(새 파일), `sheet.py` | 겉모습·대기(과제 3), 고유 동작(과제 4·5) |
| `tools/ministry_fighter_art/effects.py` | `sound`·`sound_ex`(과제 5) |
| `ministry_fighter/data/2026/edition.json`, `characters/{…}.json`, `sprites/*` | 네 명 |
| `ministry_fighter/match.py` | 붙잡기 특수기 둘이 같은 틱일 때(지금 규칙과 다를 때만, 과제 5) |
| `docs/superpowers/specs/2026-11-14-ministry-fighter-body-variety-design.md` 6절 | 네 명 줄 더하기(과제 3) |
| 작업 기록, 설계 14절 | 과제 6 |
| `output/design/ministry-fighter-<날짜>/`, `output/design/ministry-fighter-20261113/web/`(추적하지 않음) | 영상, 확인판 |

---

### 과제 1: 승률 시험을 5단계까지 끄기

**파일:** 고치기 `tests/test_ministry_fighter_cpu.py`.

**내놓는 것:**
- `BALANCE_LATER = pytest.mark.skip(reason=...)`. 사유 글은 '승률 맞추기는 20명이 다 들어온 뒤 한 번만(사용자 결정 2026-11-14). 5단계 균형 때 이 표시를 지우고 TUNED를 스무 명으로 넓힌다.'
- 이 표시를 붙이는 시험: `test_a_button_masher_beats_easy_and_loses_to_hard`, `test_masher_wins_fall_as_the_level_rises`, `test_every_character_is_even_at_normal`, `test_a_normal_computer_is_not_swept_by_a_masher_with_the_same_reach`(매개변수 둘). `masher_wins` 고정물은 건너뛴 시험만 쓰므로 계산되지 않는다.
- `_budget_usage`와 `test_a_normal_veterans_computer_counters_in_real_matches`의 상대 목록을 `TUNED`(자기 빼고)로 묶는다. 지금 명단이 `TUNED`와 같으므로 숫자는 그대로다.
- 판 길이·대회 어림 시험(`test_a_normal_bout_takes_two_and_a_half_to_four_minutes` 등)과 컴퓨터 행동 시험은 그대로 둔다.

- [ ] 지킴 시험을 쓴다: `test_balance_tests_wait_only_until_twenty(edition)`: `len(edition.characters) < 20`이고, 실패 글은 '스무 명이 다 들어왔다: BALANCE_LATER를 지우고 균형 시험을 다시 켠다'.
- [ ] 표시를 붙이고 상대 목록을 묶는다.
- [ ] 돌려 본다: `PY -m pytest tests/test_ministry_fighter_cpu.py -q -rs`. 건너뜀 5개, 나머지 통과, 걸린 시간을 작업 기록에 적는다(전에는 대역 고정물 43초·짝 시험 37초가 들었다).
- [ ] 커밋한다: `test: 정부대전 승률 시험을 20명 뒤 균형까지 끈다`.

### 과제 2: 그림 시험 셋 고치기와 선글라스 알

몸 다양화 최종 검토가 3묶음으로 미룬 사소 1~3이다. 새 캐릭터가 들어오기 전에 고쳐 두면 과제 3부터 그대로 걸린다.

**파일:** 고치기 `tools/ministry_fighter_art/face.py`, `tests/test_ministry_fighter_{art,face,render}.py`.

**내놓는 것:**
- `face.make(..., eyewear="sunglasses")`의 알을 팔레트 키 `lens`로 찍는다(윤기는 `white` 그대로). 선글라스를 쓰는 겉모습은 팔레트에 `lens`를 둔다(`line`과 다른 색).
- 얼굴 칸 시험 `test_every_face_shows_both_eyes_in_its_face_cells` → `test_every_face_fits_its_face_cells`: 캐릭터마다 대기 첫 장에서 시트 목록 얼굴 기준점의 가로·세로 10칸 안에 있는 얼굴 색(`eye`·`mouth`와 팔레트에 있으면 `frame`·`lens`) 칸을 색마다 세고, `_portrait_at`으로 21×21·18×18 칸에 놓았을 때 칸 안에 든 같은 색 칸 수와 같아야 한다(두 방향). 그리고 눈 칸(`eye`, 선글라스면 `lens`)이 4칸 이상, `mouth`가 1칸 이상이다.
- 두 눈 폭 시험 `test_both_eyes_keep_the_same_width_in_every_frame_of_every_move`와 머리 칸 시험 `test_head_moves_in_whole_dots_in_every_move`가 캐릭터의 칸 수로 돈다: `poses.skeletons(animation, source.dots)`, `raster.render(..., source.dots, sheet.bounds(source.dots))`, `source.dots / 100`. 선글라스를 쓴 캐릭터는 두 눈 폭 대신 두 알(`lens`) 폭을 본다.
- 판·벽 시험이 명단 전체를 본다: `test_tall_and_short_fighters_stay_inside_menu_panels` → `test_every_fighter_stays_inside_menu_panels`, `test_a_tall_fighter_at_the_wall_stays_on_screen` → `test_every_fighter_at_the_wall_stays_on_screen`. 굽기를 다시 하지 않고 구운 시트(`_baked_atlas`·`render.Atlas(character.sheet)`)로 잰다.

- [ ] 실패하는 시험을 쓴다.
  - `test_eyewear_draws_what_it_promises`(고침): 선글라스는 `eye` 칸이 없고 두 눈 자리에 `lens` 칸이 있다.
  - 위 네 시험을 새 모양으로 고친다. 고친 얼굴 칸 시험은 지금 열 명으로 통과해야 하고, 입이 칸 밖으로 나가는 합성 경우(얼굴 기준점을 6줄 올려 그림이 칸 아래로 밀린 시트)에서 실패해야 한다(`test_face_cell_check_catches_a_cut_mouth`).
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_face.py tests/test_ministry_fighter_render.py -q`, `PY tools/dev_ministry_fighter_bake.py --check`(모두 그대로).
- [ ] 커밋한다: `test: 정부대전 얼굴 칸·두 눈 폭·판 시험을 모든 캐릭터·제 칸 수로`.

### 과제 3: 3묶음 겉모습과 줄 세운 영상 (사용자 승인)

> **2026-11-15 바뀜:** 넷의 대표 일러스트가 먼저 그려져 승인됐다(`tools/ministry_fighter_art/reference/{unification,land,industry,interior}.png`, README 표). 겉모습(`PAL`·`PARTS`·`FACE`·안경류·소품)은 아래 '겉모습 초안'이 아니라 **그 일러스트의 옷·색·머리·장비·실루엣**을 따른다(초안과 다르면 일러스트가 이긴다). 맨 아래 '선택 화면 일러스트' 단계에서는 새로 그리지 않고 그 원본(`output/design/ministry-fighter-canon/<id>.png`)을 잰 값과 정리 도구로 넣는다. 대표색 `accent`는 일러스트의 옷 주색이다.

**파일:** 만들기 `tools/ministry_fighter_art/looks/{unification,land,industry,interior}.py`, `poses/{unification,land,industry,interior}.json`(`idle`만). 고치기 `sheet.py`(`CHARACTERS`), `tests/test_ministry_fighter_art.py`(`HEIGHTS`·`BATCHES`), 몸 다양화 설계 6절 표. 시트(굽기).

**내놓는 것:**
- 겉모습 넷: 위 '겉모습 초안'대로 `PAL`·`PARTS`·`FACE`·`LOOK`. 장비형 셋은 봉 자리에 소품을 그린다(국토부 표지판, 산업부 렌치, 행안부 확성기). 통일부는 국방부처럼 주먹이다.
- `sheet.CHARACTERS`
  - `unification`: `Source(LOOK, ("bare", "unification"), "bare", "통일부", dots=35)`
  - `land`: `Source(LOOK, ("equipped", "land"), "equipped", "국토부", dots=39)`
  - `industry`: `Source(LOOK, ("equipped", "industry"), "equipped", "산업부", dots=36)`
  - `interior`: `Source(LOOK, ("equipped", "interior"), "equipped", "행안부", dots=37)`
- `HEIGHTS`에 넷, `BATCHES`에 셋째 묶음 `("unification", "land", "industry", "interior")`.

- [ ] 국가법령정보센터(law.go.kr)가 열리면 정부조직법 현행 본문의 행정각부 조문(제29조)·기획예산처 조문(제23조)을 설계 5절 명단과 대조한다. 이름만 다르면 법령을 따르고 설계 5절·`OFFICIAL_2026`·`edition.json`을 고친다. 부처 수가 다르면 멈추고 사용자에게 묻는다. 아직 열리지 않으면 작업 기록에 적고 넘어간다.
- [ ] 실패하는 시험을 쓴다.
  - `test_every_character_has_its_own_height`·`test_faces_differ_within_a_batch_and_across_the_roster`가 새 `HEIGHTS`·`BATCHES`로 실패한다.
  - `test_third_batch_looks_use_only_their_stance_poses_and_idle`: 넷의 고유 자세 파일은 `idle`만 갖고, `sheet.animations(id)`의 이름은 `content.REQUIRED_COMMON`과 같다.
  - `test_third_batch_labels_follow_the_official_short_names`: `{"unification": "통일부", "land": "국토부", "industry": "산업부", "interior": "행안부"}`.
  - `test_land_wears_the_sunglasses`: `land`의 `face.eyewear == "sunglasses"`이고 팔레트에 `lens`가 있다(안경류 한 명씩 시험은 그대로 통과).
  - 과제 2의 얼굴 칸·두 알 폭·판·벽 시험과 대기 상한 시험이 열네 명으로 돈다.
- [ ] 실패를 확인한 뒤 구현한다. `--lineup` 영상과 `--sheet --character <id>` 모음 그림을 보며 다듬는다.
- [ ] 굽고 통과시킨다: `PY tools/dev_ministry_fighter_bake.py`, `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_face.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py -q`.
- [ ] 영상을 만들어 SendUserFile로 보낸다: `PY tools/dev_ministry_fighter_reel.py --lineup unification,land,industry,interior --out output/design/ministry-fighter-<날짜>/lineup4 --ffmpeg <ffmpeg>`(기후부가 맨 앞, 대기 두 바퀴와 몸짓 도중 기본기).
  - 사람마다 "좋다" 또는 고칠 점을 받는다. 고칠 점이 오면 겉모습·대기만 고쳐 다시 굽고 다시 보낸다.
- [ ] 승인되면 몸 다양화 설계 6절 표에 네 줄(칸 수·덩치·얼굴·안경류·대기)을 더한다.
- [ ] **선택 화면 일러스트·대표색(2026-11-15 선택 화면 다시 짜기에서 더함)**: **(2026-11-15 오프닝 뒤 바뀜)** 넷의 일러스트는 오프닝 때 이미 `data/2026/art/<id>.png`에 들어갔고(잰 값·가안 키 `dots`는 `select_art.json`), 대표색 가안은 `data/2026/opening/opening.json`의 `extra`에 있다. 겉모습이 승인된 넷마다 그 가안을 확인하고(바꾸면 `opening.json`도 함께), `characters/<id>.json`에 같은 `"accent"`를 넣은 뒤 `extra`에서 그 캐릭터를 뺀다(명단 캐릭터는 캐릭터 자료에서 읽는다). 칸 수가 가안과 다르면 `select_art.json`의 `dots`를 지우고 정리 도구로 다시 만든다. 아래 Codex 단계는 하지 않는다. (옛 단계:) `characters/<id>.json`에 `"accent"`(옷 주색, `#rrggbb`, 없으면 내용 검사가 막는다)를 넣고, `tools/ministry_fighter_art/select_art_prompt.md` 틀로 Codex 한 명 1장(먼저 장수 넷을 알린다) → 머리 꼭대기·발바닥 줄을 재서 `PY tools/dev_ministry_fighter_art_card.py <원본> --id <id> --top … --bottom …` → `PY tools/dev_ministry_fighter_reel.py --select --out <폴더> --ffmpeg <ffmpeg>` 모아 보기를 사용자에게 보내 승인받는다. `test_every_character_has_its_select_art`·`test_select_art_table_covers_the_roster`가 열네 명으로 돈다. 원본은 `output/design/ministry-fighter-chars/<id>/`(추적 안 함).
- [ ] 커밋한다: `feat: 정부대전 3묶음 겉모습 넷과 줄 세운 영상`.

### 과제 4: 국토교통부·산업통상부 (장비 근접 둘)

과제 3에서 두 사람의 겉모습이 승인된 뒤 시작한다.

**파일:** 고치기 `poses/{land,industry}.json`(고유 동작 더하기), 만들기 `characters/{land,industry}.json`. 고치기 `edition.json`, 시트, `tests/test_ministry_fighter_render.py`(`BIG_BUILDS`에 `land`). 시험 `tests/test_ministry_fighter_{art,content,match,render}.py`.

**내놓는 것:**
- 자세: 국토부 `special_express`·`special_stop`·`special_signal`·`super`·`intro`, 산업부 `special_loosen`·`special_supply`·`special_lift`·`super`·`intro`.
- 캐릭터 자료('기술 초안'대로, `names`도 표대로)
  - 국토부: `qcf`→`special_express_*`(전진 2타, 강의 전진 거리가 약보다 길고 둘째 타 `knockdown`, 강화판 3타), `qcb`→`special_stop_*`(1타, `push`가 서서 장비 강의 2배 이상), `charge_up`→`special_signal_*`(무적 없음, 타격 상자가 머리 위까지, 강 `knockdown`), `super`(6타, 0틱부터 무적, 전진)
  - 산업부: `qcf`→`special_loosen_*`(약 5타 전진 없음, 강 6타 전진, 강화판 7타), `qcb`→`special_supply_*`(전진 2타, 둘째 `guard: "low"`, 강 `knockdown`), `charge_up`→`special_lift_*`(2타, 0틱부터 무적), `super`(9타, 0틱부터 무적, 전진)
- `edition.json` 두 줄: `{"id": "land", "name": "국토교통부", "short_name": "국토부", "gear": "도로 표지판", "lineage": []}`, `{"id": "industry", "name": "산업통상부", "short_name": "산업부", "gear": "렌치", "lineage": []}`.
- 자료는 36칸으로 짜서 환산 도구로 39·36칸에(산업부는 그대로). 국토부 몸 상자는 환산 뒤 몸 뒤쪽으로 1~2도트 넓힌다.

- [ ] 실패하는 시험을 쓴다.
  - `test_land_and_industry_join_the_roster_with_their_moves`: 이름·약칭·자세 벌·`gear`·`command_names`가 위와 같고, 필살기 타수 (6, 9)와 0틱 무적, `list(edition.characters)[10:12] == ["land", "industry"]`, 체력 모두 300.
  - `test_land_heavy_express_rushes_farther_and_knocks_down`
  - `test_land_stop_pushes_far_and_frees_the_attacker_first_when_blocked`: 막혔을 때 공격자가 다시 움직일 수 있는 틱이 막은 쪽보다 늦지 않다.
  - `test_land_signal_hits_a_jumping_opponent`: 상대가 점프 정점 근처일 때 교통 안전 강이 닿는다.
  - `test_industry_loosen_hits_five_times_in_place`: 약은 5타·`advance` 없음, 강은 6타·전진, 강화판 7타.
  - `test_industry_supply_ends_low`: 둘째 타가 앉아서만 막힌다(서서 막으면 맞는다).
  - `test_industry_lift_rises_from_tick_zero_invulnerable`
  - `test_third_batch_equipped_use_the_equipped_stance_and_their_own_moves`(`land`·`industry`, 앞 묶음 장비형 시험과 같은 방식, 과제 5에서 `interior`를 더한다)
  - 기존 `test_body_boxes_fit_the_drawn_height`·`test_big_builds_have_wider_bodies_than_their_height_alone_gives`(`BIG_BUILDS`에 `land`)·`test_no_one_but_climate_has_all_four_of_its_pattern`·폭 시험(`test_every_profile_fits_the_pick_panel`·`test_every_short_name_fits_the_health_plate`·`test_every_move_list_line_fits_the_screen`)이 열두 명으로 통과한다.
- [ ] 실패를 확인한 뒤 구현한다. 타격 범위는 `--sheet` 동작 모음 그림에서 잰다.
- [ ] 굽고 바꾼 시험 파일을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py -q`.
- [ ] 동작 모음 영상 둘을 만들어 둔다(`--sheet --character land`·`industry`, 과제 6에서 보낸다).
- [ ] 커밋한다: `feat: 정부대전 국토교통부(돌진형)·산업통상부(빠른 연타형)`.

### 과제 5: 통일부·행정안전부 (잡기형·원거리형)

과제 3에서 두 사람의 겉모습이 승인된 뒤 시작한다.

**파일:** 고치기 `poses/{unification,interior}.json`, `effects.py`(`sound`·`sound_ex`), 만들기 `characters/{unification,interior}.json`. 고치기 `edition.json`, 시트, `BIG_BUILDS`(`unification`), `tests/test_ministry_fighter_tournament.py`, (필요하면) `ministry_fighter/match.py`. 시험 `tests/test_ministry_fighter_{art,content,match,render,cpu,tournament}.py`.

**내놓는 것:**
- 자세: 통일부 `special_hold`·`special_hold_toss`·`special_trip`·`special_shoulder`·`super`·`intro`, 행안부 `special_announce`·`special_evacuate`·`special_alert`·`super`·`intro`.
- 캐릭터 자료('기술 초안'대로)
  - 통일부: `qcf`→`special_hold_*`(`throw: true`, `toss` `special_hold_toss`, 전진하며 잡는다, 강의 전진이 약보다 길고 피해가 크다), `qcb`→`special_trip_*`(전진, `guard: "low"`, `knockdown`), `charge_up`→`special_shoulder_*`(0틱부터 무적), `super`(6타, 0틱부터 무적, `throw` 아님)
  - 행안부: `qcf`→`special_announce_*`(곧은 탄 `effect` `sound`, 약의 `life`는 기후부 바람 탄 약의 절반 이하, 탄 상자 높이는 그 두 배 이상, 강화판 `sound_ex` 2타), `qcb`→`special_evacuate_*`(`advance` 속도 음수, 낮은 탄 `guard: "low"`), `charge_up`→`special_alert_*`(타격, 무적 없음, 강 `knockdown`), `super`(탄 5타, `effect` `sound_ex`)
- `edition.json` 두 줄: `{"id": "unification", "name": "통일부", "short_name": "통일부", "gear": "씨름 메치기", "lineage": []}`, `{"id": "interior", "name": "행정안전부", "short_name": "행안부", "gear": "확성기", "lineage": []}`.
- 붙잡기 특수기 둘이 같은 틱에 서로 닿으면 기본 잡기 둘처럼 서로 풀린다. 지금 규칙이 이미 그러면 `match.py`는 바꾸지 않는다.

- [ ] 실패하는 시험을 쓴다.
  - `test_unification_and_interior_join_the_roster_with_their_moves`: 이름·약칭·`gear`·`command_names`, 통일부 `special_hold_*`가 모두 `throw`이고 `toss == "special_hold_toss"`, 필살기 6타·0틱 무적(통일부)과 탄 5타(행안부), `list(edition.characters)[12:14] == ["unification", "interior"]`.
  - `test_unification_hold_steps_in_and_throws`: 실제 자료로 약이 닿지 않는 거리에서 강이 다가가 잡는다. 잡힌 쪽은 `held` 뒤 `fall`, 체력이 그 타의 `damage`만큼 준다. 막는 중에도 잡힌다.
  - `test_unification_trip_must_be_blocked_crouching_and_knocks_down`
  - `test_unification_shoulder_rises_from_tick_zero_invulnerable`
  - `test_two_command_grabs_on_the_same_tick_break_each_other`(검토 초점 4): 외교부 반갑게 악수와 통일부 교류 협력이 같은 틱에 닿으면 둘 다 피해 0, 둘 다 잡힌 상태가 아니다. 좌우를 바꾸면 위치가 거울이다.
  - `test_a_normal_unification_computer_grabs_in_real_matches`: 보통 통일부 컴퓨터가 `TUNED` 상대들과 실제 대전 20판에서 교류 협력으로 한 번 이상 잡는다(보훈부 시험과 같은 방식).
  - `test_interior_announce_is_a_short_lived_thick_shot`
  - `test_interior_evacuate_steps_back_and_sends_a_low_shot`(검토 초점 3): 동작이 끝나면 처음보다 뒤에 있고, 탄은 서서 막으면 맞고 앉아 막으면 막히며, 제자리 점프한 상대는 넘는다.
  - `test_interior_evacuate_at_the_wall_stays_inside`(검토 초점 2): 벽을 등진 행안부의 x가 벽 안에 머물고 탄이 나온다. 좌우를 바꾸면 거울이다.
  - `test_interior_alert_hits_a_jumping_opponent`
  - `test_interior_super_is_a_shot_that_hits_five_times`
  - `test_sound_effects_join_the_effect_sheet_without_changing_the_others`: `effects` 시트에 `sound`·`sound_ex`가 있고 기존 효과의 장은 칸 대조로 그대로다.
  - `test_ten_characters_fill_five_rival_teams` → `test_fourteen_characters_fill_five_rival_teams`: `len(roster) == 14`, 나머지 단언은 그대로.
  - `test_third_batch_equipped_use_the_equipped_stance_and_their_own_moves`에 `interior`, 맨몸 시험에 `unification`. 패턴 시험·몸 상자·덩치(`BIG_BUILDS`에 `unification`)·폭 시험이 열네 명으로 통과한다.
- [ ] 실패를 확인한 뒤 구현하고, 굽고, 바꾼 시험 파일을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py -q`.
- [ ] 동작 모음 영상 둘을 만들어 둔다.
- [ ] 커밋한다: `feat: 정부대전 통일부(잡기형)·행정안전부(원거리형)`.

### 과제 6: 영상, 확인판, 기록, 검토, 묶음 끝 검증

**파일:** 작업 기록, 설계 14절(진행 상황)·16절(사용자 결정), `output/design/ministry-fighter-<날짜>/`, 확인판(다시 묶기).

- [ ] 영상: 동작 모음 넷, 보통 컴퓨터끼리 대전 둘(`--match --cpu normal --left unification --right interior`, `--left land --right industry`). 붙잡기·낮은 탄이 나오는 씨앗을 고른다.
- [ ] 확인판을 다시 묶는다(`build_web.py`). 로컬 서버(`127.0.0.1`)와 내장 브라우저로 제목 → 팀 짜기(열네 명) → 대진 소개 → 대전 한 판(행안부 소리 탄 또는 통일부 잡기)까지 콘솔 오류가 없는지 본다.
- [ ] 대회 어림 `PY tools/dev_ministry_fighter_balance.py --tournament 6`을 한 번 재어 적는다(맞추지 않고 기록만, 30분을 넘으면 사용자에게 알린다).
- [ ] 작업 기록에 '4단계 3묶음' 절을 쓴다: 한 일, 계획과 달라진 판단(장부의 `Ruling:` 줄), 숫자, 사용자 확인 목록, 미룬 지적. '미해결과 인계'의 미룬 사소 1~3은 지운다(고침).
- [ ] 최종 검토: 가장 좋은 모델의 새 검토자가 이 계획 커밋 다음부터 `HEAD`까지를 본다. 중요 이상은 재현 시험을 먼저 넣고 고친다.
- [ ] 완료 조건을 통과시키고 실행 ID를 적는다: `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`(돌리는 동안 추적 파일을 고치지 않는다).
- [ ] 사용자에게 영상과 확인판을 보낸다. 확인할 것은 둘이다.
  - 네 명의 조작감과 기술(이름 포함)
  - 열네 명이 된 대회(길이)
- [ ] 커밋한다: `docs: 정부대전 4단계 3묶음 작업 기록`.

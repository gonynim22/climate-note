# 「정부대전 2026」 4단계 5묶음 구현 계획: 법무부·농림축산식품부·보건복지부

> **상태(2026-11-16):** 사용자 승인("추천" = Native) 뒤 과제 1~4 구현·최종 검토 수정 끝. 결과는 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '4단계 5묶음'.
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 1 끝에서 세 명의 겉모습·대기 동작(과 대표색) 승인을 받은 뒤에만 과제 2·3을 시작한다.**

**목표:** 마지막 묶음 세 명을 넣어 **스무 명**으로 대회를 치를 수 있게 하고, 5단계(20명 균형·등록·release)로 넘길 상태를 만든다. 새 규칙과 승률 맞추기는 하지 않는다.

**구조:**
- 4묶음과 같은 길이다: 겉모습(`looks/<id>.py`) + 대기(`poses/<id>.json`의 `idle`) → 줄 세운 영상 승인 → 고유 동작 → 36칸 기준 자료를 환산 도구로 제 칸 수에 → 시트 굽기.
- 셋의 대표 일러스트(`tools/ministry_fighter_art/reference/{justice,agriculture,welfare}.png`), 선택 화면 그림(`data/2026/art/<id>.png`, `select_art.json`의 `dots` 38·34·33), 엔딩 주장 그림·대사(`ending.json`의 `captains`), 오프닝 가안(`opening.json`의 `extra`)은 이미 있다. 겉모습은 일러스트를 따르고, 다른 화면 자료는 그대로 쓴다.
- 엔진 규칙은 그대로다. 새로 쓰는 것은 모두 지금 자료 형식 안에 있다: 법무부 필살기는 받는 자세(`counter`)를 필살기에 단 것(4묶음 해수부가 붙잡기를 필살기에 단 것과 같은 길), 농식품부 ↓↘→는 타마다 다른 막기 높이(`hits[].guard`, 이미 받는다).
- 컴퓨터는 두 군데만 고친다: 타마다 높이가 다른 동작을 막을 때 다음에 올 타의 높이를 보고(과제 2), 받아넘기기 필살기를 상대 타격을 읽었을 때만 쓴다(과제 3).
- 시험은 가볍게 한다(사용자 결정 2026-11-14): 과제마다 바꾼 파일의 시험만, 묶음 끝에 quick 한 번. 승률 시험은 5단계까지 꺼져 있다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [게임 설계](../specs/2026-11-12-ministry-fighter-design.md) 4절('받아넘기기': 잡기·붙잡기·날아오는 기술은 받지 못한다, '컴퓨터 상대'), 5절(명단·약칭 표·20명 유형 표의 5묶음 세 줄·'초안에서 바꾼 씨앗'의 복지부 '체력 회복 없이'·기후부 짜임을 되풀이하지 않기·기술 이름 재치 둘·정직 둘), 13·14·16절, [몸 다양화 설계](../specs/2026-11-14-ministry-fighter-body-variety-design.md) 5절(칸 수 33~40·덩치·얼굴·안경류·대기 상한)·5.5.1·6절 표, [대표 일러스트 규칙](../../../tools/ministry_fighter_art/reference/README.md). 앞 묶음의 결과·미룬 지적은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '4단계 4묶음'과 '미해결과 인계'.

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 식별자 | `justice`(법무부)·`agriculture`(농림축산식품부)·`welfare`(보건복지부) | 2026-11-15 가안을 확정한다. 일러스트·오프닝·엔딩 자료가 이미 이 이름을 쓴다 |
| 약칭 | 법무부·농식품부·복지부(`OFFICIAL_2026`, 오프닝 `extra`와 같다) | |
| 명단 순서 | 만든 순서대로 뒤에 붙인다(과제 2: `agriculture`·`welfare`, 과제 3: `justice`). 선택판 순서는 5단계 | 앞 묶음과 같다. 엔진 쪽 일이 가장 많은 법무부를 마지막에 두어 '스무 명이 찬 경우'를 한 과제에서 본다 |
| 칸 수·덩치 | 법무부 38 보통·농식품부 34 보통·복지부 33 작고 가늘게(몸통·팔다리 0.96·0.92 안팎). 셋 모두 `BIG_BUILDS`에 넣지 않는다 | `select_art.json`의 가안 칸 수 그대로 |
| 대표색 | 법무부 `#d4af37`(저울 금빛, 가안 그대로)·**농식품부 `#6cbf5a`(볏잎 초록, 가안 `#e0a840`에서 바꿈)**·복지부 `#a98be0`(가안 그대로) | 가안의 농식품부 밀짚 금빛은 같은 묶음의 법무부와 색 거리 10(Lab)으로, 지금 명단에서 가장 가까운 쌍(성평등부·중기부 13)보다 가깝다. 볏잎 초록은 가장 가까운 노동부와 26이다. 과제 1에서 견본을 보여 승인받는다 |
| 안경류 | 셋 모두 없다(법무부는 일러스트 표에 '안경 없음') | 안경·선글라스·안대는 이미 한 명씩이다 |
| 새 효과 | 없다(탄이 없는 셋이다). 꼭 필요하면 앞 효과 팔레트만 쓰는 작은 효과 하나까지 | 앞 효과 장 지문을 지킨다 |
| 법무부 필살기 | **받아넘기기 필살기**: 필살기 동작에 `counter`를 단다(타격·무적 없음, 화면 멈춤 바로 뒤 틱부터 받는 창). 받으면 `super_toss`로 되받아친다. 헛치면 기력만 쓰고 빈틈이 크다. 잡기·붙잡기·탄은 받지 못한다(설계 4절 그대로). 컴퓨터는 받는 창 안에 닿을 상대 타격을 읽었을 때만 쓴다 | 받아넘기기형 셋(기획처 짧은 창·보훈부 긴 창·법무부 필살기까지 받는다)이 갈린다. 자료 형식은 이미 받는다. 사용자가 원하면 타격 필살기로 바꾼다 |
| 농식품부 ↓↘→ | **섞어 막기 2타**: 첫 타 `guard: "low"`(앉아서만 막힘), 둘째 타 `guard: "high"`(서서만 막힘). 모든 판에서 둘째 타의 첫 활성 틱이 첫 타의 첫 활성 틱보다 **16틱 이상** 뒤다 | 엔진은 막기 경직 중에도 쥔 방향대로 막는 높이를 바꾼다(`Fighter.blocking`). 16틱은 첫 타를 보고 일어설 시간이다. 사람이 보고 막을 수 있어야 한다 |
| 컴퓨터 막기 높이 | `Cpu._threat_of`가 '타 중 하나라도 높으면 서서'에서 '아직 끝나지 않은 첫 타가 높으면(또는 상대가 공중이면) 서서'로 바뀐다 | 지금 명단에 높이가 섞인 동작은 교육부 요점 정리·산업부 공급망 안정의 `low`+`any`뿐이라 둘 다 결과가 같다(시험이 먼저 확인한다) |
| 기술표 꼬리표 | 필살기 줄에도 쓰임 꼬리표를 붙인다: `… + 단추 (기력 가득·받아넘기기)`, `(기력 가득·붙잡기)` | 4묶음 사소 ②(만선 귀항 꼬리표 없음)를 법무부 필살기와 함께 고친다. 배율 3에서 458/672로 들어간다(재어 봄) |
| 스무 명 | 법무부가 들어오면 `test_balance_tests_wait_only_until_twenty`가 설계대로 실패한다. 이 시험에 `pytest.mark.xfail(strict=True, reason=…)`을 달아 '5단계 첫 과제에서 BALANCE_LATER와 이 시험을 함께 지운다'를 남긴다. 단언은 그대로다 | 묶음 끝 quick이 실패로 끝나지 않으면서 알림은 결과에 `1 xfailed`로 남는다. 명단이 다시 스물 아래로 줄면 strict라 실패한다 |
| 새 규칙 | 없다 | 설계 4절 '새 규칙은 둘만' |
| 승률 | 맞추지 않는다 | 사용자 결정 2026-11-14 |
| 이번에 넣지 않는 것 | 5단계 일(균형·`BALANCE_LATER` 지우기·`TUNED` 스무 명·대회 길이 줄이기·선택판 순서·주머니 등록·라이선스 창·release), 미룬 사소(4묶음 ①③④, 3묶음 2·3·4, 몸 다양화 4, 진화 보스·엔딩·오프닝 사소) | 설계 14절, 작업 기록 '20명 뒤 균형' |

### 겉모습 초안 (과제 1, 사용자 승인 전)

| 부처 | 인물 | 겉모습 | 색 | 얼굴(눈 · 눈썹 · 입 · 그 밖) | 대기 몸짓 |
|---|---|---|---|---|---|
| 법무부 | 남·중년 | 흰 줄 한 가닥이 있는 넘긴 검은 머리, 검은 정장, 흰 셔츠, 금색 넥타이, 검은 구두. 앞손에 금빛 저울(위 고리를 쥐고 가로대 양끝에 접시 둘이 매달림), 뒷손에 붉은 법전(덮은 책) | 검정·흰·금, 소품 금·붉은색 | 매서운(`sharp`) · 진한(`thick`) · 다문(`flat`) · 코 | 저울을 앞으로 들고 법전을 옆구리에 낀 채 꼿꼿이 서 있고, 저울 접시만 천천히 번갈아 오르내린다 |
| 농림축산식품부 | 여·청년 | 땋은 갈색 머리, 분홍 리본 밀짚모자, 크림 블라우스와 팔토시, 보라 꽃무늬 일바지, 초록 장화. 앞손에 삽(날이 앞), 뒷손으로 어깨에 멘 쌀 포대 | 크림·보라·초록, 소품 삽 은회·나무 갈색, 포대 흰 베이지 | 둥근(`round`) · 아치(`arched`) · 넓은(`wide`) · 볼 홍조 | 삽을 땅에 짚고 기대 선 채 크게 웃으며 어깨의 쌀 포대를 한 번 추켜올린다 |
| 보건복지부 | 여·노년 | 은백색 곱슬 파마, 라벤더 누빔 조끼, 흰 터틀넥, 회색 바지, 편한 신발. 맨몸 | 라벤더·흰·회색 | 가는(`narrow`) · 아치(`arched`) · 웃는(`smile`) · 주름 · 볼 홍조 | 두 손 검지를 세워 앞으로 까딱이며 몸을 가볍게 들썩인다(장난스러운 지압 준비) |

- 셋 모두 대표 일러스트가 이긴다(초안과 다르면 일러스트를 따른다). 그리기 전에 기준 그림 셋을 Read로 본다.
- 대기 자세는 캐릭터마다 통째로다(서 있는 자세 + 몸짓, `idle.LIMITS` 안). 앞 열일곱 명과 손·장비 값이 6 이상 다르게 한다(`test_every_character_stands_in_its_own_way`). 손·장비를 몸 밖으로 뻗는다(2등신에서 몸에 붙은 손은 읽히지 않는다, 3묶음 교훈).
- 묶음 안에서 눈 모양이 겹치지 않고(매서운·둥근·가는), `(눈, 눈썹, 입)`은 스무 명과 보스 둘 모두 다르다(셋 다 지금 없는 짝이다).
- 쌀 포대는 뒷손에 붙은 고정 크기 그림이다(손이 어깨보다 높으면 어깨에 멘 모양). 삽은 봉 자리(`k.tail`→`k.tip`, 날이 `k.tip`), 저울·법전은 행안부 확성기·교육부 책처럼 손에 붙은 고정 크기다. 새 자세 값이 꼭 필요하면 `Pose.boost`·`Pose.cast`처럼 기본값 0인 필드로 더하고 `--check`로 앞 캐릭터를 지킨다.
- 실존 인물, 기관 로고, 정부 상징, 법복·제복, 저울·법전·포대의 글자는 그리지 않는다.

### 기술 초안 (과제 2·3, 수치는 해 본 뒤 고친다)

| 캐릭터 | ↓↘→ (qcf) | ↓↙← (qcb) | ↓ 모았다 ↑ (charge_up) | 필살기 ↓↘→↓↘→ | 등장 |
|---|---|---|---|---|---|
| 농림축산식품부(기본형) | **제철 수확**(정직): 삽으로 발목을 쓸고 퍼 올리는 2타. 첫 타는 앉아서, 둘째 타는 서서 막아야 한다(조금 전진, 강의 둘째 타 넘어뜨림, 강화판도 2타이고 시작이 빠르다) | **산지 직송**(재치): 쌀 포대를 크게 휘둘러 내리치는 1타(전진, 막혀도 크게 밀어낸다, 강 넘어뜨림, 강화판 2타) | **농촌 활력**(정직): 삽을 짚고 뛰어올라 두 발로 차올리는 대공 2타(0틱부터 무적, 강 넘어뜨림) | **밥심**(재치): 삽과 쌀 포대를 번갈아 휘두르는 연타 뒤 포대로 내려찍는다(6타, 0틱부터 무적, 전진, 마지막 타 넘어뜨림) | 밀짚모자를 고쳐 쓰고 포대를 어깨에 척 멘다 |
| 보건복지부(빠른 연타형) | **건강 검진**(재치): 번개 손가락으로 온몸을 콕콕 짚는 연타(약 4타·강 6타, 조금 전진, 시작이 빠르다, 강의 마지막 타 밀어냄) | **찾아가는 복지**(정직): 종종걸음으로 다가가 등을 두드리는 2타(전진, 막혀도 복지부가 먼저 움직인다) | **백세 시대**(재치): 노년이 놀랄 만큼 높이 솟구치며 손가락으로 쳐올리는 대공 3타(0틱부터 무적) | **국민 건강**(정직): 번개 지압 난타. 명단·보스의 필살기 가운데 타수가 가장 많다(12타, 0틱부터 무적, 전진, 마지막 타 넘어뜨림) | 두 손을 털고 검지를 세워 윙크한다 |
| 법무부(받아넘기기형) | **증거 제출**(재치): 붉은 법전을 쑥 내밀어 멀리 닿는 1타(전진 없음, 시작이 느리다, 강은 더 멀리·넘어뜨림, 강화판 2타) | **공정한 저울질**(정직): 받아넘기기. 저울을 들어 받고 접시로 쳐 넘어뜨린다(받는 창이 기획처보다 길고 보훈부보다 짧다) | **바로 세우기**(재치): 법전을 곧게 세워 머리 위로 쳐올리는 대공 1타(무적 없음, 판정이 머리 위로 높다) | **법 앞에 평등**(정직): 받아넘기기 필살기. 저울을 높이 들어 받고, 받으면 법전·저울로 되받아친다(받은 피해가 명단의 모든 받아넘기기 가운데 가장 크다) | 법전을 탁 덮고 저울을 들어 수평을 맞춘다 |

- 셋 모두 기후부 짜임의 넷(곧은 탄 + 0틱부터 무적인 특수기 + 전진하며 2타 이상 치는 ↓↙← + 탄 필살기)을 한데 갖지 않는다. 셋 다 탄이 없다.
- 같은 유형의 앞 캐릭터와 갈린다: 농식품부는 국방부·교육부·성평등부와 달리 섞어 막기 2타와 막혀도 크게 미는 1타, 복지부는 문체부(발차기 3타 전진)·산업부(제자리 5~7타)와 달리 빠른 시작·막혀도 유리한 2타·가장 많은 필살기 타수, 법무부는 기획처·보훈부와 달리 멀리 닿는 견제와 받아넘기기 필살기.
- 복지부는 체력을 회복하지 않는다(설계 5절 '초안에서 바꾼 씨앗').
- 기술 이름은 업무에서 온 가볍고 긍정적인 말이다. 특정 정부의 구호, 정치적으로 다툼이 되는 말(판결·수사·특정 정책의 찬반), 다른 부처를 깎아내리는 말은 쓰지 않는다. 앞 열일곱 명·보스 둘의 이름과 겹치지 않는다(겹치는 것 없음, 확인함). 글자는 모두 Neo둥근모에 있다.
- 수치는 기준 캐릭터(장비 기본형은 교육부, 맨몸 연타형은 문체부, 받아넘기기형은 기획처)의 기본기 12개·잡기·`stats`에서 출발해 유형에 맞게 조금씩 바꾼다. 체력은 300이다. 승률은 재지 않는다.

## 전체 제약

- **승인된 그림을 바꾸지 않는다.** 기후부 시안 대조(`test_qt_port_matches_the_approved_mockup`), `REFERENCE_FACE`, 앞 열일곱 명·보스 둘의 시트와 효과 시트의 기존 장, `PY tools/dev_ministry_fighter_bake.py --check`가 계속 통과해야 한다.
- **겉모습 승인 전에는 그 캐릭터의 고유 동작을 만들지 않는다**(설계 13절).
- 키는 33~40칸, 몸 비율(뼈 길이·관절 높이)은 그대로다. 대기 상한은 `idle.LIMITS` 그대로다. 캐릭터 고유 자세 파일은 `idle`과 고유 동작만 갖는다.
- 새 캐릭터 자료는 36칸 기준으로 짜서 `PY tools/dev_ministry_fighter_scale.py --character <id> --from 36 --to <칸 수> --write`로 환산한다. 4묶음의 만드는 도구(`output/design/ministry-fighter-20261116/`의 `t3_build.py`·`idle_check.py`·`one.py`·`edges.py`·`standing.py`·`digests.py`)를 본뜬다(추적하지 않는 폴더).
- 이미지 작업은 [대표 일러스트 규칙](../../../tools/ministry_fighter_art/reference/README.md)대로 한다.
- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`·`tests/conftest.py`·`tools/verify.py`를 고치지 않는다(고치면 묶음 끝 검증이 `full`이 된다).
- 금지: `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`, 문자열 변수 이름을 `ip`로 끝내기, `bare except`, `ministry_fighter/`에 손으로 만든 난수 생성기. 파일은 `with open`.
- 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`team`·`tournament`·`controllers`·`cpu`·`labels`·`hud`·`screens`·`flow`)은 PySide6·시계를 쓰지 않는다. 같은 입력과 같은 주사위면 같은 결과다.
- 키 세 개 이상을 함께 눌러야 나가는 기술은 만들지 않는다. 고유 기술은 특수기 3·필살기 1, 커맨드 모양은 지금 넷뿐이다.
- 피·상처·실제 무기·정부 상징·기관 로고·계급장·제복·법복·실존 인물을 그리지 않는다. 캐릭터에 사람 이름·직급을 붙이지 않는다.
- 명단이 늘어 결과가 바뀌는 시험은 시험용 고정 명단을 넘기거나 새 기대값으로 고친다. 단언을 지우거나 느슨하게 하지 않는다(균형 대기 시험의 xfail은 위 '정한 것'대로 단언을 그대로 두는 표시다).
- 모든 실행·시험은 합성 데이터 폴더에서 한다. 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌리고 `PYTHONPATH=src`를 준다.
- 인터프리터 `PY` = `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`, ffmpeg = `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`. 작업 폴더는 `.claude/worktrees/ministry-fighter`이고 `cd`를 쓰지 않는다(절대 경로, `git -C`). 여러 파일 고치기는 scratchpad의 JSON + 작은 Python 스크립트가 잘 통했다.
- 검증: 과제마다 그 과제가 바꾼 시험 파일만 돌린다. 묶음 끝 완료 조건은 아래 한 줄이다(Git Bash에서 `*`가 펼쳐진다).
  `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만 한다. 움직임은 휴대폰에서 보이게 MP4로 보낸다.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **받아넘기기 필살기를 받을 수 없는 것에 쓴다**: 잡기·붙잡기(해수부 만선 귀항 포함)·탄(기후부 바람·행안부 소리)이 오는데 법 앞에 평등을 쓰면 받지 않고 맞거나 잡히며 기력은 쓴다. 보통 컴퓨터는 그런 때와 아무도 치지 않는 때에 쓰지 않는다(과제 3).
2. **화면 멈춤 뒤의 받기**: 상대가 이미 휘두르는 중에 필살기를 넣으면 화면 멈춤이 끝난 뒤 그 타격을 받는다. 상대 필살기의 첫 타를 받으면 나머지 타는 나오지 않는다(지금 규칙 `test_catching_the_first_hit_of_a_super_stops_the_rest`와 같다). 좌우를 바꾸면 거울이다(과제 3).
3. **섞어 막기를 보고 막을 수 있다**: 제철 수확 첫 타를 앉아 막고 둘째 타 전에 서면 둘 다 막히고, 끝까지 앉아 있으면 둘째 타를 맞는다. 보통 컴퓨터는 두 타를 모두 막는다(지금 규칙이면 '높은 타가 있으니 서서'로 첫 타를 맞는다)(과제 2).
4. **12타 필살기가 끊긴다**: 국민 건강을 첫 타가 닿는 가장 먼 거리에서 맞혀도, 벽에 몰린 상대에게 맞혀도 열두 타가 모두 맞는다(타마다 밀려 뒤 타가 헛치지 않는다)(과제 2).
5. **스무 명이 꽉 찬 화면**: 팀 짜기 5×4가 빈 칸 없이 차고 커서가 모든 칸을 돌며, 보스가 열린 연습판은 다섯째 줄에 보스 둘이 있고, 엔딩 모음은 스무 칸이며, 오프닝은 `extra`가 비어도 시작한다(과제 3).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `tools/ministry_fighter_art/looks/{justice,agriculture,welfare}.py`(새 파일), `poses/{…}.json`(새 파일), `sheet.py` | 겉모습·대기(과제 1), 고유 동작(과제 2·3) |
| `tests/test_ministry_fighter_art.py` | `HEIGHTS`·`BATCHES`·`FIFTH_LOOKS`(과제 1), 동작 시험(과제 2·3) |
| `ministry_fighter/data/2026/edition.json`, `characters/{agriculture,welfare,justice}.json`, `sprites/*`, `opening/opening.json`(`extra`에서 셋 빼기) | 세 명 |
| `ministry_fighter/cpu.py` | 다음 타의 막기 높이(과제 2), 받아넘기기 필살기(과제 3) |
| `ministry_fighter/labels.py` | 필살기 줄 꼬리표(과제 3) |
| `tests/test_ministry_fighter_{content,match,cpu,labels,render,opening,tournament,flow,screens,window,ending}.py` | 과제 2·3 |
| `tests/test_ministry_fighter_cpu.py` | 균형 대기 시험 xfail(과제 3) |
| `tools/ministry_fighter_art/reference/README.md`, 몸 다양화 설계 5.5.1·6절 | 식별자 확정·세 줄(과제 1) |
| 작업 기록, 설계 14·16절 | 과제 4 |
| `output/design/ministry-fighter-<날짜>/`, `output/design/ministry-fighter-20261113/web/`(추적하지 않음) | 영상, 확인판 |

---

### Task 1 (과제 1): 5묶음 겉모습 셋과 줄 세운 영상 (사용자 승인)

**파일:** 만들기 `tools/ministry_fighter_art/looks/{justice,agriculture,welfare}.py`, `poses/{justice,agriculture,welfare}.json`(`idle`만). 고치기 `sheet.py`(`CHARACTERS`), `tests/test_ministry_fighter_art.py`, `reference/README.md`, 몸 다양화 설계 5.5.1·6절 표. 시트(굽기).

**내놓는 것:**
- 겉모습 셋: 위 '겉모습 초안'과 대표 일러스트대로 `PAL`·`PARTS`·`FACE`·`LOOK`, 덩치 `GIRTH, LIMB`(법무부 1.0·1.02, 농식품부 1.02·1.0, 복지부 0.96·0.92 안팎).
- `sheet.CHARACTERS`
  - `justice`: `Source(LOOK, ("equipped", "justice"), "equipped", "법무부", dots=38)`
  - `agriculture`: `Source(LOOK, ("equipped", "agriculture"), "equipped", "농식품부", dots=34)`
  - `welfare`: `Source(LOOK, ("bare", "welfare"), "bare", "복지부", dots=33)`
- 시험 표: `HEIGHTS`에 셋(38·34·33), `BATCHES`에 다섯째 묶음 `("justice", "agriculture", "welfare")`, `FIFTH_LOOKS = {"justice": ("equipped", "법무부"), "agriculture": ("equipped", "농식품부"), "welfare": ("bare", "복지부")}`를 `ALL_LOOKS`·`CHARACTER_MOVES`에 잇는다.

- [ ] 실패하는 시험을 쓴다.
  - `test_every_character_has_its_own_height`·`test_faces_differ_within_a_batch_and_across_the_roster`가 새 `HEIGHTS`·`BATCHES`로 실패한다.
  - `test_fifth_batch_looks_use_only_their_stance_poses_and_idle`: 셋의 고유 자세 파일은 `idle`만 갖고, `sheet.animations(id)`의 이름은 `content.REQUIRED_COMMON`과 같다.
  - `test_fifth_batch_labels_follow_the_official_short_names`: `{"justice": "법무부", "agriculture": "농식품부", "welfare": "복지부"}`.
  - `test_fifth_batch_wears_no_eyewear`: 셋의 `face.eyewear is None`(안경류 한 명씩 시험은 그대로 통과).
  - `test_welfare_is_the_slimmest`: 복지부 대기 첫 장의 몸통 폭(어깨 줄 불투명 칸 수)이 같은 칸 수의 보훈부(33칸)보다 1칸 이상 좁다.
  - 얼굴 칸·두 눈 폭·머리 칸·판·벽·대기 상한·`test_every_character_stands_in_its_own_way`가 스무 명으로 돈다.
- [ ] 실패를 확인한 뒤 기준 그림 셋을 Read로 보고 구현한다. `--lineup` 영상과 `--sheet --character <id>` 모음 그림을 보며 다듬는다.
- [ ] 굽고 통과시킨다: `PY tools/dev_ministry_fighter_bake.py`, `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_face.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py -q`.
- [ ] 보낸다(SendUserFile).
  - 영상: `PY tools/dev_ministry_fighter_reel.py --lineup justice,agriculture,welfare --out output/design/ministry-fighter-<날짜>/lineup6 --ffmpeg <ffmpeg>`(기후부가 맨 앞, 대기 두 바퀴와 몸짓 도중 기본기).
  - 서 있는 자세 한 장 모음 `standing.png`(스무 명, 4묶음 `standing.py`처럼).
  - 대표색 견본 `accents.png`: 스무 명의 약칭을 대표색 글자로 어두운 띠 위에 줄 세우고, 셋은 가장 가까운 색과 거리를 적는다. 농식품부는 가안(`#e0a840`)과 바꾼 색(`#6cbf5a`)을 나란히 둔다.
  - 사람마다 "좋다" 또는 고칠 점을 받는다. 고칠 점이 오면 겉모습·대기만 고쳐 다시 굽고 다시 보낸다.
- [ ] 승인되면 몸 다양화 설계 5.5.1(대기 자세)·6절 표에 세 줄을 더하고, `reference/README.md`의 '5묶음 식별자는 가안' 문장을 확정으로 고친다. 칸 수가 `select_art.json`의 가안(`dots` 38·34·33)과 달라졌으면 그 `dots`를 고치고 정리 도구로 선택 화면 그림을 다시 만든다.
- [ ] 커밋한다: `feat: 정부대전 5묶음 겉모습 셋과 줄 세운 영상`.

### Task 2 (과제 2): 농림축산식품부·보건복지부 (기본형·빠른 연타형)

과제 1에서 두 캐릭터의 겉모습이 승인된 뒤 시작한다.

**파일:** 고치기 `poses/{agriculture,welfare}.json`(고유 동작 더하기), `ministry_fighter/cpu.py`(`_threat_of`), 만들기 `characters/{agriculture,welfare}.json`. 고치기 `edition.json`, `opening/opening.json`(`extra`에서 둘 빼기), 시트. 시험 `tests/test_ministry_fighter_{art,content,match,cpu,render,opening}.py`.

**내놓는 것:**
- 자세: 농식품부 `special_harvest`·`special_delivery`·`special_vigor`·`super`·`intro`, 복지부 `special_checkup`·`special_visit`·`special_hundred`·`super`·`intro`.
- 캐릭터 자료('기술 초안'대로, `names`도 표대로, `accent`는 위 '정한 것')
  - 농식품부: `qcf`→`special_harvest_*`(2타, 첫 타 `guard: "low"`·둘째 타 `guard: "high"`, 둘째 타 첫 활성 틱 − 첫 타 첫 활성 틱 ≥ 16, 강 둘째 타 `knockdown`, 강화판 2타), `qcb`→`special_delivery_*`(전진 1타, 강·강화판의 `push`가 보스를 뺀 명단의 모든 특수기 타격보다 크다(지금 가장 큰 것은 국토부 `special_stop_ex` 28), 강 `knockdown`, 강화판 2타), `charge_up`→`special_vigor_*`(2타, 0틱부터 무적, 강 `knockdown`), `super`(6타, 0틱부터 무적, 전진, 마지막 타 `knockdown`)
  - 복지부: `qcf`→`special_checkup_*`(약 4타·강 6타, 약의 첫 활성 틱이 문체부 `special_kicks_light`·산업부 `special_loosen_light`보다 이르고 3 이상), `qcb`→`special_visit_*`(전진 2타, 막혔을 때 복지부가 상대보다 먼저 움직일 수 있다), `charge_up`→`special_hundred_*`(3타, 0틱부터 무적), `super`(12타, 0틱부터 무적, 전진, 마지막 타 `knockdown`)
  - `stats`: 농식품부는 교육부 값에서, 복지부는 문체부 값에서 출발한다. 복지부 `walk_forward`는 명단에서 가장 빠르다(지금 국방부 26). 체력 300, 회복 없음.
- `edition.json` 두 줄: `{"id": "agriculture", "name": "농림축산식품부", "short_name": "농식품부", "gear": "삽·쌀 포대", "lineage": []}`, `{"id": "welfare", "name": "보건복지부", "short_name": "복지부", "gear": "지압 연타", "lineage": []}`.
- `Cpu._threat_of`: 공격 중인 상대의 막을 높이는 `seen.move_tick` 이후에 아직 끝나지 않은(`hit.active[1] >= seen.move_tick`) 타 가운데 첫 타의 `guard`로 정한다(`"high"`이거나 상대가 공중이면 4, 아니면 1). 나머지(닿는 거리·끝 틱)는 그대로다.
- 자료는 36칸으로 짜서 환산 도구로 34·33칸에.

- [ ] 실패하는 시험을 쓴다.
  - `test_agriculture_and_welfare_join_the_roster_with_their_moves`(content): 이름·약칭·자세 벌·`gear`·`command_names`·`accent`(`#6cbf5a`·`#a98be0`)가 위와 같고, 필살기 타수 (6, 12)와 0틱 무적, `list(edition.characters)[17:19] == ["agriculture", "welfare"]`, 체력 모두 300. `opening.json`의 `extra`에 둘이 없다.
  - `test_agriculture_harvest_mixes_low_then_high`(content): 모든 판에서 첫 타 `low`·둘째 타 `high`, 둘째 타가 16틱 이상 뒤.
  - `test_a_mixed_special_can_be_blocked_by_standing_up_in_time`(match, 검토 초점 3): 첫 타를 앉아 막고 둘째 타 8틱 전에 서서 막으면 둘 다 막히고 피해는 깎임(`chip`)뿐이다. 끝까지 앉아 막으면 둘째 타를 맞는다. 좌우를 바꾸면 거울이다.
  - `test_cpu_guards_each_hit_at_its_own_height`(cpu, 검토 초점 3): 보통·어려움 컴퓨터가 농식품부 제철 수확(약·강) 열 번을 모두 막는다(맞은 타 0). 옛 규칙(`any(... "high")`)으로 되돌리면 실패하는 것을 한 번 확인한다.
  - `test_no_earlier_move_mixes_a_high_hit`(cpu): 농식품부 밖의 모든 동작에서 `high` 타와 다른 높이의 타가 섞인 동작이 없다(그래서 다른 캐릭터의 막기 선택은 그대로다).
  - `test_agriculture_delivery_pushes_farthest_on_block`(content).
  - `test_agriculture_vigor_and_super_rise_from_tick_zero_invulnerable`(match).
  - `test_welfare_checkup_starts_before_the_other_rapid_fighters`(content).
  - `test_welfare_visit_leaves_welfare_free_first_on_block`(match): 서서 막는 상대에게 약·강을 넣으면 복지부가 상대보다 먼저 `actionable()`이 된다.
  - `test_welfare_super_lands_all_twelve_hits`(match, 검토 초점 4): 첫 타가 닿는 가장 먼 거리의 서 있는 상대와 벽에 몰린 상대 모두 열두 타가 맞는다(맞은 횟수 12, 막지 않음).
  - `test_welfare_super_has_the_most_hits`(content): 명단·보스의 다른 모든 필살기보다 타수가 많다.
  - `test_welfare_walks_fastest`(content).
  - `test_welfare_never_heals`(match): 복지부 기술을 모두 써도 복지부 체력이 오르지 않는다.
  - 기존 `test_body_boxes_fit_the_drawn_height`·`test_no_one_but_climate_has_all_four_of_its_pattern`·폭 시험(`test_every_official_name_fits_the_name_band`·`test_every_short_name_fits_the_health_plate`·`test_every_screen_text_fits_its_panel_at_scales_3_to_6`·`test_every_move_list_line_fits_the_screen`)·글꼴 글자 시험·엔딩 주장 시험·장비형(`agriculture`)·맨몸(`welfare`) 자세 벌 시험이 열아홉 명으로 통과한다.
- [ ] 실패를 확인한 뒤 구현한다. 타격 범위는 `--sheet` 동작 모음 그림에서 잰다.
- [ ] 굽고 바꾼 시험 파일을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_opening.py tests/test_ministry_fighter_ending.py -q`.
- [ ] 동작 모음 영상 둘을 만들어 둔다(`--sheet --character agriculture`·`welfare`, 과제 4에서 보낸다).
- [ ] 커밋한다: `feat: 정부대전 농림축산식품부(기본형)·보건복지부(빠른 연타형)`.

### Task 3 (과제 3): 법무부 (받아넘기기형, 받아넘기기 필살기)와 스무 명

과제 1에서 겉모습이 승인된 뒤 시작한다.

**파일:** 고치기 `poses/justice.json`, `ministry_fighter/cpu.py`, `ministry_fighter/labels.py`, 만들기 `characters/justice.json`. 고치기 `edition.json`, `opening/opening.json`(`extra`가 빈다), 시트, `tests/test_ministry_fighter_cpu.py`(균형 대기 시험), (필요하면) `ministry_fighter/content.py`·`match.py`. 시험 `tests/test_ministry_fighter_{art,content,match,cpu,labels,render,opening,tournament,flow,screens,window,ending}.py`.

**내놓는 것:**
- 자세: `special_evidence`·`special_scales`·`special_scales_toss`·`special_upright`·`super`·`super_toss`·`intro`.
- 캐릭터 자료('기술 초안'대로)
  - `qcf`→`special_evidence_*`(1타, `advance` 없음, 약의 타격 상자 앞끝이 `advance` 없는 모든 타격 특수기(보스 포함) 가운데 가장 멀다, 첫 활성 틱이 기획처 `special_pen_light`보다 늦다, 강 `knockdown`, 강화판 2타)
  - `qcb`→`special_scales_*`(`counter`, 약의 받는 창 길이(`window[1] − window[0]`)가 기획처 `special_review_light`보다 길고 보훈부 `special_courtesy_light`보다 짧다, `toss: "special_scales_toss"`)
  - `charge_up`→`special_upright_*`(1타, `invulnerable` 없음, 타격 상자 위끝이 서 있는 몸 상자(`hurt_stand`) 위끝보다 높다)
  - `super`(`counter`, 받는 창의 첫 틱 ≤ 1, `toss: "super_toss"`, `hits` 없음, `invulnerable` 없음, `counter.damage`가 명단·보스의 모든 받아넘기기(특수기 약·강·강화판) 가운데 가장 크다)
  - `stats`: 기획처 값에서 출발한다.
- `edition.json` 한 줄: `{"id": "justice", "name": "법무부", "short_name": "법무부", "gear": "저울·법전", "lineage": []}`.
- `cpu._Kit`에 `counter_super: bool = False`(필살기에 `counter`가 있다). `_super_now`는 `counter_super`면 늘 False다. `_counter_input`은 기력이 100 이상이고 `level.meter != "none"`이면 필살기의 받는 창(입력 장 수는 `motion_frames("super", (button,))`)을 먼저 보고, 맞으면 그 입력을, 아니면 지금처럼 ↓↙← 판을 돌려준다. `_air_counter_input`은 바꾸지 않는다(↓↙← 받기만).
- `labels.move_list_lines`의 필살기 줄: `f"{name} — {MOTION_GLYPHS['super']} + 단추 (기력 가득{tag})"`, `tag`는 필살기 동작이 `counter`면 `·받아넘기기`, `throw`면 `·붙잡기`, 아니면 빈 문자열(`_use`와 같은 판단을 괄호 없이 쓴다. `_use(character, "super")`는 이미 필살기 동작을 본다).
- 받는 자세 필살기가 지금 엔진에서 ↓↙← 받아넘기기와 같이 동작하면(화면 멈춤 뒤 받는 창, 받은 뒤 `toss`, 기력 0) `content.py`·`match.py`는 바꾸지 않는다. 다르면 재현 시험을 먼저 쓰고 가장 작게 고친다.
- 스무 명: `test_balance_tests_wait_only_until_twenty`에 `@pytest.mark.xfail(strict=True, reason="스무 명이 다 들어왔다(5묶음). 5단계 첫 과제에서 BALANCE_LATER와 이 시험을 함께 지운다")`. `opening.json`의 `extra`는 `{}`이다.

- [ ] 실패하는 시험을 쓴다.
  - `test_justice_joins_the_roster_with_its_moves`(content): 이름·약칭·`gear`·`command_names`·`accent`(`#d4af37`), `special_scales_*`와 `super`에 `counter`가 있고 `toss`가 위와 같다, `list(edition.characters)[19:20] == ["justice"]`, `len(edition.characters) == 20`, `opening.json`의 `extra`가 비었다.
  - `test_justice_evidence_reaches_farthest_without_moving`(content).
  - `test_justice_scales_window_sits_between_budget_and_veterans`(content).
  - `test_justice_upright_reaches_above_the_head_without_invulnerability`(content).
  - `test_justice_super_counter_is_the_biggest_counter`(content).
  - `test_justice_super_catches_a_strike_after_the_freeze`(match, 검토 초점 2): 상대가 서서 강을 휘두르기 시작한 틱(타격 전)에 기력 100의 법무부가 필살기를 넣으면 화면 멈춤 뒤 그 타격을 받고, 상대 체력이 `counter.damage`만큼 줄고, 법무부 체력은 그대로, 기력은 0이다. 좌우를 바꾸면 거울이다.
  - `test_justice_super_stops_the_rest_of_a_caught_super`(match, 검토 초점 2): 국방부 필살기의 첫 타를 받으면 국방부의 나머지 타는 나오지 않는다.
  - `test_justice_super_does_not_catch_grabs_or_shots`(match, 검토 초점 1): 기본 잡기·해수부 만선 귀항·기후부 바람 약에는 받지 못하고(잡히거나 맞는다) 기력은 0이 된다.
  - `test_justice_super_whiffs_with_a_long_recovery`(match): 아무도 치지 않으면 받는 창이 끝난 뒤 법무부가 움직일 수 있을 때까지의 틱이 기획처 `special_review_heavy` 헛친 빈틈보다 길다.
  - `test_cpu_saves_a_counter_super_for_an_incoming_strike`(cpu, 검토 초점 1): 기력 100의 보통 법무부 컴퓨터는 가만히 선 상대·뛰는 상대·탄만 쏘는 상대·잡으러 오는 상대에게 필살기 커맨드를 넣지 않고, 받는 창 안에 닿는 강을 휘두르는 상대에게는 넣는다. 쉬움은 넣지 않는다. 다른 캐릭터의 필살기 선택은 그대로다(`test_easy_never_spends_meter_and_hard_uses_the_super`·`test_cpu_saves_a_grab_super_for_a_grabbable_opponent` 통과).
  - `test_a_normal_justice_computer_counters_in_real_matches`(cpu): 보통 법무부 컴퓨터가 `TUNED` 상대들과 실제 대전 20판에서 공정한 저울질로 한 번 이상 받는다(통일부·해수부 시험과 같은 방식).
  - `test_super_lines_show_their_use`(labels): 법무부 필살기 줄 끝이 `(기력 가득·받아넘기기)`, 해수부가 `(기력 가득·붙잡기)`, 기후부가 `(기력 가득)`이다.
  - `test_a_full_twenty_board_wraps_and_puts_bosses_on_the_fifth_row`(flow, 검토 초점 5): 팀 짜기 칸이 스물이고 커서가 오른쪽으로 스무 번 돌면 제자리, 마지막 줄에서 ↓는 그대로다. 보스가 열린 연습판은 칸이 스물둘이고 보스 둘이 21·22번째(다섯째 줄)다.
  - `test_the_gallery_has_twenty_seats_all_from_the_roster`(screens 또는 ending, 검토 초점 5): 엔딩 모음 칸 스물이 모두 명단 캐릭터다.
  - `test_the_opening_runs_with_no_extra`(opening, 검토 초점 5): `extra`가 빈 자료로 오프닝이 시작하고 이름 부르기 스무 명이 모두 명단에서 온다. 지금 '명단 밖 캐릭터' 오류 예(`raw["extra"]["justice"]…`)는 시험 복사본에 가짜 식별자를 `roll_call`과 `extra`에 함께 넣어 같은 오류를 계속 본다(지우지 않는다).
  - `test_seventeen_characters_fill_five_rival_teams` → `test_twenty_characters_fill_five_rival_teams`: `len(roster) == 20`, 나머지 단언은 그대로.
  - 장비형 자세 벌 시험에 `justice`, 패턴 시험·몸 상자·폭 시험·글꼴 시험이 스무 명으로 통과한다. `test_balance_tests_wait_only_until_twenty`는 xfail로 보고된다.
- [ ] 실패를 확인한 뒤 구현하고, 굽고, 바꾼 시험 파일을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_opening.py tests/test_ministry_fighter_ending.py -q`.
- [ ] 동작 모음 영상을 만들어 둔다.
- [ ] 커밋한다: `feat: 정부대전 법무부(받아넘기기형)와 받아넘기기 필살기, 스무 명`.

### Task 4 (과제 4): 영상, 확인판, 기록, 검토, 묶음 끝 검증

**파일:** 작업 기록, 설계 14절(진행 상황)·16절(사용자 결정), `output/design/ministry-fighter-<날짜>/`, 확인판(다시 묶기).

- [ ] 영상: 동작 모음 셋, 보통 컴퓨터끼리 대전 둘(`--match --cpu normal --left agriculture --right welfare`, `--left justice --right defense`). 섞어 막기·12타 필살기·공정한 저울질·법 앞에 평등이 나오는 씨앗을 고른다.
- [ ] 확인판을 다시 묶는다(`build_web.py`). 로컬 서버(`127.0.0.1`, 작업 폴더 `.claude/launch.json`의 `ministry-fighter-web`)와 내장 브라우저로 제목 → 팀 짜기(스무 명, 빈 칸 없음) → 대진 소개 → 대전 한 판(법무부 받아넘기기 또는 농식품부 섞어 막기)까지, 그리고 주소 끝 `#ending=justice`로 엔딩까지 콘솔 오류가 없는지 본다.
- [ ] 대회 어림 `PY tools/dev_ministry_fighter_balance.py --tournament 6`을 한 번 재어 적는다(맞추지 않고 기록만, 4묶음 36.9분).
- [ ] 작업 기록에 '4단계 5묶음' 절을 쓴다: 한 일, 계획과 달라진 판단(장부의 `Ruling:` 줄), 숫자, 사용자 확인 목록, 미룬 지적. '미해결과 인계'에서 4묶음 사소 ②를 지우고(고침), '20명 뒤 균형'의 첫 줄에 '스무 명이 찼다(5묶음), 5단계 첫 과제는 BALANCE_LATER와 균형 대기 시험 지우기'를 적는다.
- [ ] 최종 검토: 가장 좋은 모델의 새 검토자가 이 계획 커밋 다음부터 `HEAD`까지를 본다. 중요 이상은 재현 시험을 먼저 넣고 고친다.
- [ ] 완료 조건을 통과시키고 실행 ID를 적는다: `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`(돌리는 동안 추적 파일을 고치지 않는다. 결과에 `1 xfailed`가 있는 것이 맞다).
- [ ] 사용자에게 영상과 확인판을 보낸다. 확인할 것은 셋이다.
  - 세 명의 조작감과 기술(이름 포함, 법무부 받아넘기기 필살기·농식품부 섞어 막기)
  - 스무 명이 된 대회(길이)
  - 다음은 5단계(20명 균형·주머니 등록·release)로 가도 되는지
- [ ] 커밋한다: `docs: 정부대전 4단계 5묶음 작업 기록`.

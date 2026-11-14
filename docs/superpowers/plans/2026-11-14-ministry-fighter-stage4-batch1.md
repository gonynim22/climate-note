# 「정부대전 2026」 4단계 첫 묶음 구현 계획: 기획예산처·재정경제부·외교부·문화체육관광부와 새 규칙 둘

> **상태(2026-11-14):** 사용자 승인 대기.
>
> **작업자에게:** 이 계획은 superpowers:executing-plans(이 세션에서 직접 구현) 또는 superpowers:subagent-driven-development로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 5 끝에서 사용자 승인을 기다리는 동안 과제 6·7을 하고, 과제 8·9는 그 캐릭터의 겉모습이 승인된 뒤에만 시작한다.**

**목표:** 첫 묶음 네 명과 새 규칙 둘(받아넘기기·붙잡기 특수기)을 넣는다. 결승 '예산 심의'가 기획예산처 주장 팀으로 열리고, 사용자가 여섯 명으로 대회를 치러 볼 수 있게 한다.

**구조:**
- 새 규칙은 지금 있는 잡기 처리(`Fighter.take_throw`·`begin_toss`)를 넓혀 만든다.
  - 붙잡기 특수기는 커맨드로 내는 잡기 동작(`"throw": true`)이다.
  - 받아넘기기는 받는 창 안에 상대 타격이 닿으면 그 공격자를 잡기처럼 붙들고 되받아치는 동작이다.
- 재정경제부의 동전을 위해 탄에 포물선(올라가는 속도·떨어지는 가속)을 더한다.
- 컴퓨터는 동작 자료로 새 쓰임(grab·counter)을 알아본다.
- 그림은 지금 방식 그대로다(겉모습 + 자세 벌 + 고유 동작 → 시트 굽기). 겉모습은 고유 동작을 만들기 전에 줄 세운 영상으로 승인받는다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [`docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`](../specs/2026-11-12-ministry-fighter-design.md)에서 다음 절을 따른다.
- 4절: '캐릭터가 가진 동작'(유형 여섯·새 규칙 둘·넣지 않는 것), '컴퓨터 상대'
- 5절: 명단, 원칙, '20명의 유형과 묶음', 기후부 짜임을 되풀이하지 않기, 기술 이름 규칙
- 8절, 13절(묶음마다 두 번 보이기), 14절 4단계

앞 단계의 결과와 미룬 지적은 [작업 기록](../../work/2026-11-13-ministry-fighter.md)에 있다.

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 식별자 | `budget`(기획예산처)·`finance`(재정경제부)·`foreign`(외교부)·`culture`(문화체육관광부). `budget`·`finance`는 이미 `edition.json`의 결승 주장 후보다 | 이름과 무관한 고정 식별자(설계 6절) |
| 명단 순서 | 만든 순서대로 뒤에 붙인다. 선택판을 정부조직법 순서로 할지는 20명이 모이는 5단계에서 정한다. 제목 화면 양옆은 명단의 첫·끝이 아니라 기후부·국방부로 고정한다(`screens.TITLE_PAIR`) | 명단이 늘 때마다 제목 그림이 바뀌지 않게 |
| 장비형 소품 | 두 손으로 드는 긴 소품을 봉 자리에 그린다. 기획예산처는 큰 빨간 펜과 뒷팔의 계산기 방패, 재정경제부는 큰 주판이다. 장비 자세(`equipped.json`)를 그대로 쓴다 | 설계 8절(자세 두 벌). 한 손 소품용 새 자세 벌을 만들지 않는다 |
| 붙잡기 특수기 자료 | 지금의 `"throw": true` 동작을 커맨드에 붙인다. 더하는 값은 `"toss"`(넘기는 동작, 기본 `throw_toss`)와 `"hold"`(상대를 붙드는 틱, 기본 8) 둘이다 | 판정(땅에 서 있고 경직·넘어짐이 아닐 때만, 같은 틱 타격이 이김, 서로 잡으면 풀림)이 이미 설계 4절과 같다 |
| 받아넘기기 자료 | `"counter": {"window": [첫 틱, 끝 틱], "damage": n, "toss": "<되받아치는 동작>", "hold": 틱}`. 받는 동작에는 타격·탄·잡기가 없다. 받으면 공격자는 잡힌 것처럼 `hold`틱 붙들렸다가 넘어진다(공중이면 그 높이에서 떨어진다). 받은 쪽은 `toss` 동작을 하고, 피해는 받은 순간 한 번 들어간다 | 기존 잡기 처리를 그대로 써서 땅·공중 공격자 모두 같은 결과가 나온다. 되받아치는 타격이 헛나가는 일이 없다 |
| 받아넘기기 판정 | 받는 창 안에서 상대의 **타격**(기본기·특수기·필살기의 `hits`)이 몸에 닿으면 받는다. 탄·잡기·붙잡기는 받지 못하고, 받는 자세는 잡기에 잡힌다. 받으면 `block_puff` 효과와 `HIT_PAUSE` 멈춤이 나고, 기력은 받은 쪽이 맞힌 것처럼 번다 | 설계 4절 |
| 포물선 탄 | `Projectile`에 `rise`(처음 올라가는 속도)·`drop`(틱마다 줄어드는 속도)을 더한다. 둘 다 1/16 도트 단위이고 없으면 0이라 곧게 난다. 땅(y<0)에 닿으면 `dust`를 남기고 사라진다 | 설계 5절(재정경제부 동전은 포물선) |
| 컴퓨터 | `roles`에 `grab`·`counter`를 더한다. 붙잡기는 땅의 상대가 손 닿는 거리 안이면 쓰고, 받아넘기기는 보이는 땅 타격이 받는 창 안에 닿을 때 막기 대신 쓴다. 둘 다 `level.special` 확률을 따른다. 상대가 받는 자세면 치지 않고 잡거나 기다린다. 포물선 탄은 동전이 몸 높이로 떨어지는 거리에서만 쓴다 | 설계 4절('컴퓨터 상대도 둘을 쓴다') |
| 균형 목표 | 아무 단추 대역에게 지는 비율은 캐릭터마다 지금 시험과 같다: 쉬움 85% 이상, 쉬움 결승 60% 이상, 보통 25~55%, 어려움 10% 이하. 보통 컴퓨터끼리는 캐릭터마다 다른 다섯 명 전체에 대한 승률 40~60%, 한 짝도 25~75% 밖으로 나가지 않는다 | 3단계 기후부·국방부 수준(설계 12절, 18절) |
| 균형을 재는 기준 | 지금 규칙(한 판 체력 300, 60초, 이긴 쪽 1/8 회복)으로 잰다. 대회 길이는 사용자가 첫 묶음 확인판으로 해 본 뒤 정한다. 판 체력이 바뀌면 그때 다시 잰다 | 설계 16절 2026-11-14 |
| 이번에 넣지 않는 것 | 2~5묶음, 선택판 순서, 엔딩, 무대, 등록 줄, 받아넘기기 전용 효과 그림(`block_puff`를 쓴다) | 설계 14절 |

### 겉모습 초안 (과제 5, 사용자 승인 전)

| 부처 | 인물 | 겉모습 | 색 |
|---|---|---|---|
| 기획예산처 | 여·중년 | 짧은 파마 단발(짙은 갈색), 가는 테 안경, 숯회색 정장 조끼와 흰 블라우스, 회색 바지, 검은 단화, 목에 건 공무원증. 두 손으로 창처럼 드는 큰 빨간 펜(흰 뚜껑 끝)과 뒷팔에 끼운 회색 계산기 방패 | 숯회색·흰색, 소품 빨강 |
| 재정경제부 | 남·노년 | 옆머리만 남은 흰머리와 흰 콧수염, 갈색 니트 조끼와 하늘색 셔츠, 남색 넥타이, 베이지 바지, 갈색 구두. 두 손으로 드는 큰 나무 주판(갈색 틀·주황 알) | 갈색·베이지, 동전은 금색 |
| 외교부 | 여·중년 | 낮게 틀어 올린 검은 머리, 남색 재킷과 하늘색 스카프, 작은 흰 귀걸이, 남색 바지, 검은 구두. 맨몸 | 남색·하늘색 |
| 문화체육관광부 | 남·청년 | 짧은 갈색 머리와 흰 머리띠, 보라색 운동복 윗도리(흰 줄 둘)와 검은 운동복 바지, 흰 운동화. 맨몸(발차기) | 보라·흰색 |

- 실존 인물, 기관 로고, 정부 상징, 태극 무늬, 계급장은 그리지 않는다.
- 얼굴은 `climate.face`를 함께 쓴다. 나이는 머리색·안경·수염·몸통 폭으로 낸다.

### 기술 초안 (과제 8·9, 수치는 해 본 뒤 고친다)

| 캐릭터 | ↓↘→ (qcf) | ↓↙← (qcb) | ↓ 모았다 ↑ (charge_up) | 필살기 ↓↘→↓↘→ | 등장 |
|---|---|---|---|---|---|
| 기획예산처 | **빨간 펜 첨삭**(재치): 펜으로 두 번 그으며 나아간다(돌진 2타) | **한 번 더 검토**(재치): 계산기 방패를 들어 받아넘기고, 받으면 빨간 펜으로 크게 체크한다(받아넘기기) | **재정 운용**(정직): 뛰어올라 펜으로 내려찍는다(서서만 막힘, 무적 없음) | **예산 편성**(정직): 계산기를 두드리는 연타 뒤 펜으로 크게 긋기(5타, 무적으로 시작) | 안경을 고쳐 쓰고 펜 뚜껑을 딸깍 |
| 재정경제부 | **티끌 모아 태산**(재치): 동전을 튕겨 포물선으로 던진다(약은 가깝게, 강은 멀리, 강화판은 동전 셋) | **물가 안정**(정직): 주판을 낮게 크게 휘두른다(앉아서만 막힘, 넘어뜨림) | **경기 반등**(재치): 주판을 들고 솟구친다(무적으로 시작, 대공) | **민생 경제**(정직): 다가가 주판 연타(6타, 무적으로 시작) | 주판알을 튕기며 셈하기 |
| 외교부 | **반갑게 악수**(재치): 악수하듯 손을 잡아 빙글 돌려 메친다(붙잡기, 약은 가깝고 빠르고 강은 멀고 느리다) | **상호 존중**(정직): 두 손바닥으로 민다(2타, 막혀도 멀리 밀어낸다) | **의전은 완벽하게**(재치): 우아하게 돌며 솟구치는 발차기(무적으로 시작, 대공) | **평화 외교**(정직): 다가가 손바닥 연타 뒤 밀어 넘어뜨리기(6타, 무적으로 시작) | 옷매무새를 고치고 고개 숙여 인사 |
| 문화체육관광부 | **흥 돋우기**(재치): 나아가며 빠른 발차기 3연타(돌진) | **국민 체육 진흥**(정직): 뒤돌려차기 1타(넘어뜨림, 강은 멀리) | **한류 상승세**(재치): 회오리처럼 솟구치는 발차기(무적으로 시작, 대공) | **문화가 있는 날**(정직): 날아 차기 연타(7타, 무적으로 시작) | 머리띠를 고쳐 매고 품새 인사 |

- 넷 모두 기후부의 짜임(곧게 나는 탄 + 무적 솟구치기 + 돌며 나가는 2타 + 탄 필살기)을 한데 갖지 않는다(설계 5절).
  - 원거리형 재정경제부는 탄이 포물선이고 필살기가 탄이 아니다.
  - 받아넘기기형 기획예산처는 솟구치기 대신 받아넘기기로 뛰어드는 상대를 받는다.
- 기술 이름은 업무에서 온 가볍고 긍정적인 말이다. 특정 정부의 구호나 다른 부처를 깎아내리는 말, '예산 삭감' 농담은 쓰지 않는다(설계 4절·5절).
- 수치는 기준 캐릭터(장비형은 기후부, 맨몸형은 국방부)의 기본기 12개·잡기·`stats`에서 출발해 유형에 맞게 조금씩 바꾼다.
  - 받아넘기기형은 걷기를 조금 느리게 한다.
  - 잡기형은 잡기 거리를 늘리고 걷기를 조금 느리게 한다.
  - 빠른 연타형은 걷기·달리기를 조금 빠르게 한다.
  - 체력은 300으로 모두 같다.
  - 최종 값은 과제 10에서 승률로 맞춘다.

## 전체 제약

- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. 게임 저장 파일은 3단계 `savefile` 형식 그대로다(새 캐릭터 식별자가 그대로 들어간다).
- `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`를 고치지 않는다(등록 줄은 5단계).
- 다음은 금지한다.
  - `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`
  - 문자열 변수 이름을 `ip`로 끝내기
  - `bare except`
  - `ministry_fighter/`에 손으로 만든 난수 생성기
- 파일은 `with open`으로 연다.
- 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`team`·`tournament`·`controllers`·`cpu`·`labels`·`hud`·`screens`·`flow`)은 PySide6·시계를 쓰지 않는다. 같은 입력과 같은 주사위면 같은 결과다.
- 키 세 개 이상을 동시에 눌러야 나가는 기술은 만들지 않는다. 캐릭터마다 고유 기술은 특수기 3·필살기 1이고, 커맨드 모양은 지금 넷(↓↘→·↓↙←·↓ 모았다 ↑·↓↘→↓↘→)뿐이다.
- **승인된 그림을 바꾸지 않는다.** 기후부 시안 대조(`test_qt_port_matches_the_approved_mockup`), 1단계 기본기 도트, 국방부 시트, `dev_ministry_fighter_bake.py --check`가 계속 통과해야 한다.
- **겉모습 승인 전에는 그 캐릭터의 고유 동작을 만들지 않는다**(설계 13절).
- 피·상처·실제 무기·정부 상징·기관 로고·계급장·실존 인물을 그리지 않는다. 캐릭터에 사람 이름·직급을 붙이지 않는다.
- 모든 실행·시험은 합성 데이터 폴더에서 한다. 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌린다.
- 인터프리터는 main 작업 폴더의 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`)다.
- ffmpeg는 `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`다.
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만 한다.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **받는 자세의 상대를 붙잡기로 잡는다**: 받아넘기기는 잡기를 받지 못하므로 잡혀야 한다(과제 3).
2. **여러 번 치는 기술의 첫 타를 받는다**: 나머지 타격이 받은 쪽을 때리지 않고, 공격자만 붙들린다(과제 3).
3. **받아넘기기·붙잡기로 판이 끝난다**: 진 쪽은 붙들렸다 넘어진 뒤 지쳐 주저앉고, 결과는 `ko`다(과제 2·3).
4. **받는 자세의 상대를 컴퓨터가 거듭 친다**: 연달아 받히면 안 된다(과제 6).
5. **긴 약칭·기술 이름**: 상태 표시 이름판, 기술표, 팀 짜기 소개 판 안에 들어가야 한다(과제 8·9).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `ministry_fighter/content.py` | `Move.toss`·`hold`, `Counter`·`Move.counter`, `Projectile.rise`·`drop`, 검사 |
| `ministry_fighter/fighter.py` | `take_throw(damage, …, hold)`, `begin_toss(name)`, `catching()` |
| `ministry_fighter/match.py` | 받음 판정, 붙잡기 `hold`, 포물선 탄 |
| `ministry_fighter/cpu.py` | `roles`의 `grab`·`counter`, 붙잡기·받아넘기기·받는 자세 알아보기, 포물선 탄 거리 |
| `ministry_fighter/labels.py` | 기술표의 `(받아넘기기)`·`(붙잡기)` |
| `ministry_fighter/screens.py` | `TITLE_PAIR` |
| `ministry_fighter/data/2026/edition.json`, `characters/{budget,finance,foreign,culture}.json`, `sprites/*` | 네 명 |
| `tools/ministry_fighter_art/looks/{budget,finance,foreign,culture}.py`(새 파일), `poses/{…}.json`(새 파일), `sheet.py`(`Source.label`), `effects.py`(`coin`·`coin_ex`) | 그림 |
| `tools/dev_ministry_fighter_reel.py` | `--lineup` |
| `tools/dev_ministry_fighter_balance.py`·`dev_ministry_fighter_preview.py` | 명단 전체, N×N 승수표 |
| `tests/ministry_fighter_variants.py`(새 파일) | 시험용 합성 캐릭터(붙잡기·받기·포물선) |
| `tests/test_ministry_fighter_*.py` | 과제마다 |
| `output/design/ministry-fighter-20261113/web/`(추적하지 않음) | 브라우저 확인판 다시 묶기 |

---

### 과제 1: 정식 이름과 약칭 확인

**파일:** 고치기 설계 5절 명단, `docs/work/2026-11-13-ministry-fighter.md`, `tests/test_ministry_fighter_content.py`(필요하면 `edition.json`의 기후부·국방부 약칭).

**내놓는 것:** 20개 정식 이름과 약칭의 표, 그리고 출처 주소. 과제 5의 `Source.label`과 과제 8·9의 `edition.json` 이름·약칭은 이 표에서 가져온다.

- [ ] 국가법령정보센터(law.go.kr)에서 정부조직법 현행 본문을 읽는다. 행정각부 조문과 기획예산처 조문을 5절 명단과 대조한다.
  - 이름만 다르면 법령을 따르고 설계 5절을 고친다.
  - 부처 수가 다르면 멈추고 사용자에게 묻는다(명단은 사용자 결정이다).
- [ ] 약칭은 부처마다 그 부처 누리집 보도자료나 대한민국 정책브리핑(korea.kr) 보도자료에서 부처가 스스로 쓴 것을 찾는다.
  - 출처 주소와 함께 작업 기록에 적는다.
  - 찾지 못하면 정식 이름을 약칭으로 두고 그렇게 적는다. 지어내지 않는다.
- [ ] 시험 `test_roster_names_are_official`을 쓴다.
  - 명단 캐릭터마다 `(name, short_name)`이 시험 파일의 `OFFICIAL_2026`(20쌍, 위 표 그대로) 안에 있어야 한다.
  - 지금 두 명으로 통과해야 한다. 표와 다르면 `edition.json`을 표에 맞춘다.
- [ ] 커밋한다: `docs: 정부대전 20개 부처 정식 이름·약칭 확인`.

### 과제 2: 붙잡기 특수기

**파일:** 고치기 `content.py`, `fighter.py`, `match.py`. 만들기 `tests/ministry_fighter_variants.py`. 시험 `tests/test_ministry_fighter_{content,fighter,match}.py`.

**내놓는 것:**
- `content.Move.toss: str = "throw_toss"`와 `content.Move.hold: int = 0`(0이면 `fighter.HELD_TICKS`).
  - JSON의 `"toss"`·`"hold"`는 `"throw": true`인 동작에만 쓴다. 어기면 `"동작 {name}: toss·hold는 잡기 동작에만 씁니다"`.
  - `toss`는 그 캐릭터의 동작이어야 한다. 아니면 `"동작 {name}: 넘기는 동작 {toss}가 없습니다"`. 모든 동작을 읽은 뒤 `_character`에서 본다.
- `Fighter.take_throw(self, damage: int, *, toward: int, hold: int = HELD_TICKS) -> None`. 받는 값이 Hit에서 피해 숫자로 바뀌므로 부르는 곳을 함께 고친다.
- `Fighter.begin_toss(self, name: str | None = None) -> None`. `name`이 없으면 지금 동작의 `toss`로 넘어간다.
- `Match._resolve_hits`는 잡기가 들어가면 `defender.take_throw(hit.damage, toward=attacker.facing, hold=attacker.move.hold or HELD_TICKS)`를 부른다.
- `variants.grabber(base) -> Character`는 국방부의 `special_rush_light`를 붙잡기 동작으로 바꾼 사본이다(`replace`).
  - 값: `ticks=(3, 3, 14)`, 타격 `active (3, 5)`·`box (0, 6, 22, 30)`·`damage 22`·`guard "none"`·`knockdown`, `throw=True`, `toss="throw_toss"`, `hold=16`.

- [ ] 실패하는 시험을 쓴다.
  - `test_command_grab_takes_an_opponent_holding_block`
    - 상대가 ←를 쥐고 서 있고 20도트 앞이다. ↓↘→ + 손 약을 낸다.
    - 6틱 안에 상대 `state == "held"`, 체력 −22, 내 동작은 `throw_toss`다.
    - 16틱 뒤 상대는 `fall`이다.
  - `test_command_grab_misses_an_opponent_it_may_not_take`: 상대가 점프 중·막기 경직 중·일어서는 중인 경우로 매개변수화한다. 상대 체력은 그대로이고, 내 동작은 끝까지 간다(헛잡기 회복).
  - `test_command_grab_loses_to_a_strike_on_the_same_tick`: 기존 규칙이 붙잡기에도 맞는지 본다.
  - `test_command_grab_that_finishes_the_round_leaves_the_loser_exhausted`(검토 초점 3)
    - 체력 10인 상대를 잡으면 판이 `ko`로 끝난다.
    - 상대는 넘어진 뒤 `exhausted`다.
  - `test_toss_and_hold_only_on_throw_moves`
  - `test_toss_must_name_a_move_of_the_character`
  - `test_swapping_sides_with_a_command_grab_gives_the_mirror_result`
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_match.py -q`(기존 잡기 시험 포함).
- [ ] 커밋한다: `feat: 정부대전 붙잡기 특수기(커맨드로 내는 잡기)`.

### 과제 3: 받아넘기기

**파일:** 고치기 `content.py`, `fighter.py`, `match.py`, `tests/ministry_fighter_variants.py`. 시험은 과제 2와 같은 세 파일.

**내놓는 것:**
- `content.Counter(window: tuple, damage: int, toss: str, hold: int)`와 `Move.counter: Counter | None = None`.
  - JSON: `"counter": {"window": [a, b], "damage": n, "toss": "<동작>", "hold": n}`. `hold`가 없으면 0이고, 0이면 `HELD_TICKS`다.
  - 검사: `window`가 동작 길이 안이고, `damage`가 0 이상 정수이고, `toss`가 그 캐릭터의 동작이어야 한다.
  - 받는 동작에 `hits`·`projectile`·`throw`가 있으면 `"동작 {name}: 받는 동작은 치지 않습니다"`.
- `Fighter.catching(self) -> bool`: `state == "attack"`이고 `move.counter`가 있고 `window[0] <= move_tick <= window[1]`일 때 참이다.
- `Match._resolve_hits`에서 잡기가 아닌 타격이 `catching()`인 몸에 닿으면 그 짝은 '받음'이다.
  - 처리: `attacker.connected.add(index)`, `attacker.take_throw(counter.damage, toward=defender.facing, hold=counter.hold or HELD_TICKS)`, `defender.begin_toss(counter.toss)`, `_reward(defender, attacker, counter.damage, False)`.
  - 닿은 자리에 `block_puff`를 남기고 `freeze = max(freeze, HIT_PAUSE)`로 멈춘다.
  - 받음은 그 틱의 다른 판정보다 먼저 처리한다. 받힌 공격자의 그 틱 다른 타격은 버린다.
- `variants.counterer(base) -> Character`는 기후부의 `special_spin_light`를 받는 동작으로 바꾼 사본이다.
  - 값: `ticks=(2, 14, 12)`, 타격 없음, `counter=Counter((2, 15), 16, "throw_toss", 14)`.

- [ ] 실패하는 시험을 쓴다.
  - `test_counter_catches_a_standing_strike_in_its_window`
    - 오른쪽이 ↓↙← + 약으로 받는 자세를 취하고, 왼쪽 서서 장비 강이 창 안에 닿는다.
    - 왼쪽은 `held`, 체력 −16이고, 오른쪽 동작은 `throw_toss`다.
    - 14틱 뒤 왼쪽은 `fall`이다.
  - `test_counter_outside_its_window_is_hit`: 창이 끝난 뒤 닿으면 받는 쪽이 맞는다(`hit_high`).
  - `test_counter_does_not_catch_projectiles_or_throws`(검토 초점 1): 기후부 바람 탄, 기본 잡기, 과제 2의 붙잡기로 매개변수화한다. 받는 쪽이 맞거나 잡혀야 한다.
  - `test_counter_catches_a_jump_attack_and_drops_it_from_the_air`: 떠 있던 높이에서 `held`가 됐다가 `fall`로 땅에 닿는다.
  - `test_catching_the_first_hit_of_a_super_stops_the_rest`(검토 초점 2): 국방부 필살기 5타의 첫 타를 받으면 받는 쪽 체력은 그대로다.
  - `test_counter_that_finishes_the_round_leaves_the_attacker_exhausted`(검토 초점 3)
  - `test_swapping_sides_with_a_counter_gives_the_mirror_result`
  - `test_counter_needs_a_window_damage_and_toss`
  - `test_counter_stance_has_no_hits`
- [ ] 실패를 확인한 뒤 구현하고, 과제 2의 세 파일 시험을 통과시킨다.
- [ ] 커밋한다: `feat: 정부대전 받아넘기기(받는 창 안의 타격을 붙들고 되받아치기)`.

### 과제 4: 포물선 탄

**파일:** 고치기 `content.py`(`Projectile`), `match.py`(`Shot`·`_move_shots`), `tests/ministry_fighter_variants.py`. 시험 `tests/test_ministry_fighter_{content,match}.py`.

**내놓는 것:**
- `Projectile.rise: int = 0`과 `Projectile.drop: int = 0`. 1/16 도트/틱 단위다.
  - 둘 다 0 이상 정수여야 한다.
  - `rise > 0`이면 `drop > 0`이어야 한다(`"…: 포물선 탄은 drop이 있어야 합니다"`).
- `Shot.vy: int`는 처음에 `spec.rise`이다.
  - 탄이 움직이는 틱마다 `y += vy`, `vy -= drop`.
  - `y < 0`이 되면 그 자리에 `dust`를 남기고 사라진다.
  - `rise == drop == 0`이면 지금과 같다(기존 시험 그대로).
- `variants.lobber(base) -> Character`는 기후부 `special_breeze_light`의 탄에 `rise=40, drop=3`을 준 사본이다.

- [ ] 실패하는 시험을 쓴다.
  - `test_lobbed_shot_rises_then_falls_and_vanishes_on_the_ground`: `y`가 올라갔다가 내려오고, 땅에 닿은 틱에 `projectiles`에서 빠지고 `dust`가 생긴다.
  - `test_lobbed_shot_hits_an_opponent_where_it_comes_down`: 떨어지는 자리에 선 상대는 맞는다.
  - `test_lobbed_shot_flies_over_a_close_opponent`: 바로 앞 상대 위로는 넘어간다.
  - `test_straight_shots_are_unchanged`: 기후부 바람 탄의 자리가 바뀌기 전 계산과 틱마다 같다.
  - `test_lob_needs_drop`
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py -q`.
- [ ] 커밋한다: `feat: 정부대전 포물선 탄`.

### 과제 5: 첫 묶음 겉모습과 줄 세운 영상 (사용자 승인)

**파일:** 만들기 `tools/ministry_fighter_art/looks/{budget,finance,foreign,culture}.py`. 고치기 `sheet.py`, `tools/dev_ministry_fighter_reel.py`, `tests/test_ministry_fighter_art.py`, `tests/test_ministry_fighter_tools.py`. 시트 `sprites/{budget,finance,foreign,culture}.*`(굽기).

**내놓는 것:**
- 겉모습 넷: 위 '겉모습 초안' 표대로 `PAL`·`PARTS`·`LOOK`을 만든다. 얼굴은 `climate.face`를 쓴다.
  - 장비형 둘은 봉 자리(`k.tail`→`k.tip`)에 소품을 그린다(펜·주판). 계산기 방패는 뒷팔에 붙인다.
  - 맨몸 둘은 국방부처럼 주먹이다.
- `sheet.Source.label: str`(도구에서 쓰는 약칭)을 더하고 과제 1 표에서 채운다.
- `sheet.CHARACTERS`
  - `budget`·`finance`: `Source(LOOK, ("equipped",), "equipped", label)`
  - `foreign`·`culture`: `Source(LOOK, ("bare",), "bare", label)`
  - 고유 동작 파일은 과제 8·9에서 더한다.
- `reel --lineup IDS`(쉼표 구분)와 `write_lineup(ids: tuple, out: Path) -> Path`
  - 기준 둘(기후부·국방부)을 앞에 두고 한 줄에 3칸씩 늘어놓는다. 4배로 키우고 폭은 1,600 이하다.
  - 모두 같은 순서의 공통 동작을 함께 한다: 서기(두 번), 앞으로 걷기, 서서 Z·X·A·S, 앉기, 점프, 서서 막기, 맞기(위), 지쳐 주저앉기, 이겼을 때.
  - 위에 동작 이름, 발밑에 각자 `label`을 쓴다.
  - 결과는 `<out>/lineup_frames/`와 `lineup.mp4`(초당 12장)다.

- [ ] 실패하는 시험을 쓴다.
  - 그림 시험(손발이 뼈 길이 안, 머리가 칸 단위, 장마다 비거나 잘리지 않음, 팔레트 색만, 두 눈 폭이 같음)을 여섯 명으로 매개변수화한다.
  - `test_new_looks_use_only_their_stance_poses`: 넷의 `pose_files`는 자세 벌 하나뿐이고, `sheet.animations(id)`의 이름은 `content.REQUIRED_COMMON`과 같다.
  - `test_labels_match_the_roster`: 명단에 있는 캐릭터는 `Source.label == short_name`이다.
  - `test_lineup_writes_pages_six_figures_wide_within_1600`(tools)
- [ ] 실패를 확인한 뒤 구현한다. 겉모습은 `--lineup` 영상과 `--sheet --character <id>` 모음 그림을 보며 다듬는다.
- [ ] `PY tools/dev_ministry_fighter_bake.py`로 굽는다.
- [ ] art·tools 시험을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_tools.py -q`(기후부 시안 대조, 1단계 도트, 국방부 시트, `--check` 포함).
- [ ] 영상을 만들어 SendUserFile로 보낸다: `PY tools/dev_ministry_fighter_reel.py --lineup budget,finance,foreign,culture --out output/design/ministry-fighter-20261114/lineup --ffmpeg <ffmpeg>`.
  - 사람마다 "좋다" 또는 고칠 점을 받는다(설계 13절).
  - 기다리는 동안 과제 6·7을 한다.
  - 고칠 점이 오면 겉모습만 고쳐 다시 굽고 다시 보낸다.
- [ ] 커밋한다: `feat: 정부대전 첫 묶음 겉모습 넷과 줄 세운 영상`.

### 과제 6: 컴퓨터가 새 규칙을 쓰고 알아보기

**파일:** 고치기 `cpu.py`. 시험 `tests/test_ministry_fighter_cpu.py`(합성 캐릭터는 `tests/ministry_fighter_variants.py`).

**내놓는 것:**
- `roles`에서 약 판이 `throw`이면 `"grab"`, `counter`가 있으면 `"counter"`다. 이 둘을 지금 판정보다 먼저 본다. `_special`의 기본 `roles_wanted`에는 넣지 않는다.
- **붙잡기**: `_decide`에서 기본 잡기 줄 앞에 둔다.
  - 조건: kit에 grab이 있고, 본 상대가 땅에 있고(`seen.y == 0`, `air`·`prejump`가 아님), `gap <= _grab_reach(me, motion)`.
  - `_grab_reach`는 약 판 타격 범위 앞 끝 + `HALF_BODY`다.
  - 조건이 맞으면 `level.special` 확률로 그 커맨드를 낸다. 앉아 있었으면 기본 잡기처럼 일어선 뒤에 낸다.
- **받아넘기기**: `_next`에서 새 위협을 정할 때 맞받아치기 다음, 막기 앞에 둔다.
  - 위협이 본 상대의 땅 타격이고(`seen.state == "attack"`, 타격 있음, 잡기 아님) 내게 counter가 있으면 `_counter_version(me, motion, seen) -> str | None`이 판(약·강)을 고른다.
  - 그 판의 받는 창이 상대 타격이 닿을 틱을 덮어야 한다. 계산은 이렇다.
    - 지금 상대의 동작 틱 ≈ `seen.move_tick + level.reaction`
    - 창이 열리기까지 = 커맨드 입력 장 수 − 1 + `window[0]`
    - 창이 닫히기까지 = 열리기까지 + `window[1] − window[0]`
    - 상대 타격의 `active` 틱 가운데 하나라도 그 사이에 들면 된다.
  - 맞는 판이 있으면 `level.special` 확률로 막기 대신 그 커맨드를 계획한다.
  - 뛰어드는 상대에게도 같은 계산을 쓴다(솟구치기 기술이 없는 캐릭터의 맞받아치기, `level.anti_air` 확률).
- **받는 자세 알아보기**: `_decide`에서 본 상대 동작에 `counter`가 있고 창이 남았으면(`seen.move_tick <= window[1]`) 치지 않는다. 잡을 거리면 기본 잡기, 아니면 `[self._waiting(me)] * self._between(4, 10)`.
- **포물선 탄**: `_shot_range(move) -> tuple[int, int]`은 탄 자료로 비행을 틱마다 계산한 값이다.
  - 동전이 몸 높이(땅에서 34도트 아래)에 있는 가로 거리의 (가까운 끝, 먼 끝)이다.
  - 곧은 탄은 `(SHOT_GAP, 10_000)`이다.
  - `_special`은 이 범위 안일 때만 탄을 고른다.

- [ ] 실패하는 시험을 쓴다.
  - `test_roles_read_grab_and_counter`
  - `test_cpu_grabs_an_opponent_holding_block`: 보통·어려움, 씨앗 10개. 상대는 ←를 쥔 연습 상대이고 20도트 앞이다. 붙잡기 성공 ≥ 3.
  - `test_cpu_counters_slow_strikes`: 어려움, 씨앗 10개, 상대는 90틱마다 서서 장비 강을 내는 연습 상대다. 받아넘기기 성공 ≥ 3이고, 쉬움 성공 수는 어려움보다 적다.
  - `test_cpu_does_not_keep_striking_into_a_counter_stance`(검토 초점 4): 상대가 받는 자세를 거듭하는 연습 상대일 때, 어려움 컴퓨터가 600틱 동안 받힌 횟수 ≤ 2.
  - `test_cpu_lobs_only_from_where_the_coin_comes_down`: `variants.lobber` 컴퓨터가 탄을 낸 거리가 모두 `_shot_range` 안에 든다.
  - `test_cpu_inputs_for_grab_and_counter_read_back_as_those_moves`: 만든 입력 목록을 실제 입력 판정에 넣으면 붙잡기·받는 동작이 나온다.
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_cpu.py -q`(기존 승률 시험 포함).
- [ ] 커밋한다: `feat: 정부대전 컴퓨터가 붙잡기·받아넘기기·포물선 탄을 쓰고 받는 자세를 피한다`.

### 과제 7: 도구와 제목 화면이 늘어난 명단을 쓰게

**파일:** 고치기 `tools/dev_ministry_fighter_balance.py`, `dev_ministry_fighter_preview.py`, `ministry_fighter/screens.py`. 시험 `tests/test_ministry_fighter_{tools,screens,cpu}.py`.

**내놓는 것:**
- 균형 도구
  - `CHARACTER_IDS` 대신 `roster() -> tuple`(판 명단 순서)을 쓴다.
  - 표 ①은 캐릭터마다 한 줄이다.
  - 표 ②는 N×N 승수표다(가로가 상대, 자리를 반씩 바꾼다). 줄마다 다른 모두에 대한 합계 승률(%)을 붙인다.
  - `--only ID,ID`로 일부만 잰다.
- 미리보기 도구: `--player`·`--rival`은 명단의 아무 식별자를 받는다. 명단에 없으면 오류를 알리고 2로 끝낸다.
- `screens.TITLE_PAIR = ("climate", "defense")`: 둘 다 명단에 있으면 그 둘을 쓰고, 아니면 지금처럼 첫·끝을 쓴다.
- 기존 승률 시험(`masher_wins` 고정물·`test_two_characters_are_even_at_normal`)은 시험 파일의 `TUNED = ("climate", "defense")`로 고정한다. 과제 10에서 명단 전체로 넓힌다.

- [ ] 실패하는 시험을 쓴다. 세 명 명단은 content 시험의 `copy` 고정물처럼 임시 자료 폴더에 국방부를 다른 식별자로 복사해 만든다.
  - 세 명 명단에서 표 ②가 3×3이고 합계 승률 줄이 있다.
  - 미리보기가 명단의 셋째 식별자를 받는다.
  - `test_title_shows_climate_and_defense_whatever_the_roster_order`
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다.
- [ ] 커밋한다: `feat: 정부대전 도구·제목 화면이 늘어난 명단을 쓴다`.

### 과제 8: 기획예산처·재정경제부 (장비형 둘)

과제 5에서 두 사람의 겉모습이 승인된 뒤 시작한다.

**파일:** 만들기 `tools/ministry_fighter_art/poses/{budget,finance}.json`, `ministry_fighter/data/2026/characters/{budget,finance}.json`. 고치기 `sheet.py`(`pose_files`에 고유 파일), `effects.py`(`coin`·`coin_ex`), `edition.json`, `labels.py`, 시트(다시 굽기). 시험 `tests/test_ministry_fighter_{art,content,fighter,match,labels,screens,hud,flow,tournament,team}.py`.

**내놓는 것:**
- 자세: 위 '기술 초안'의 고유 동작 그림이다. 공통 동작 이름을 덮어쓰지 않는다.
  - 기획예산처: `special_pen`·`special_review`·`special_review_hit`·`special_leap`·`super`·`intro`
  - 재정경제부: `special_coin`·`special_sweep`·`special_rebound`·`super`·`intro`
- 캐릭터 자료: '기술 초안'대로다.
  - 기획예산처: `qcf`→`special_pen_*`(돌진), `qcb`→`special_review_*`(`counter`, 받은 뒤 `special_review_hit`), `charge_up`→`special_leap_*`(`guard: "high"`, 전진), `super`
  - 재정경제부: `qcf`→`special_coin_*`(포물선 탄, 강화판은 동전 셋), `qcb`→`special_sweep_*`(`guard: "low"`, 넘어뜨림), `charge_up`→`special_rebound_*`(0틱부터 무적), `super`(6타)
  - 기술 이름도 표대로 넣는다.
- `edition.json`에 두 줄을 더한다: `{"id": "budget", "name": "기획예산처", "short_name": <과제 1>, "gear": "빨간 펜·계산기 방패", "lineage": []}`, `{"id": "finance", "name": "재정경제부", "short_name": <과제 1>, "gear": "주판·동전", "lineage": []}`.
- `labels.move_list_lines`: 약 판에 `counter`가 있는 기술 줄 끝에 ` (받아넘기기)`, 약 판이 `throw`인 기술 줄 끝에 ` (붙잡기)`를 붙인다.
- 명단이 늘어 결과가 바뀌는 시험(대회 짜기·흐름·화면의 씨앗 결과 등)은 시험용 고정 명단을 넘기거나 새 기대값으로 고친다. 단언을 지우거나 느슨하게 하지 않는다.

- [ ] 실패하는 시험을 쓴다.
  - `test_budget_review_catches_a_strike_and_marks_it`: 실제 자료로 기후부 서서 장비 강을 받는다.
  - `test_budget_pen_moves_forward_and_hits_twice`
  - `test_budget_leap_must_be_blocked_standing`
  - `test_finance_coin_comes_down_in_an_arc_and_ex_throws_three`
  - `test_finance_sweep_must_be_blocked_crouching_and_knocks_down`
  - `test_finance_rebound_is_invulnerable_at_the_start`
  - 두 캐릭터가 공통 29개 + `intro` + 고유 그림만 쓰는지를 국방부 합격 시험과 같은 방식으로 본다.
  - 기술표: 기획예산처 `qcb` 줄이 `"한 번 더 검토 — ↓↙← + 약·강 (받아넘기기)"`이다. 모든 캐릭터의 기술표 줄이 화면 폭 안에 들어간다(검토 초점 5, 기존 폭 시험을 명단 전체로).
  - 이름판·소개 판: 모든 캐릭터의 약칭이 상태 표시 이름판과 팀 짜기 소개 판에 들어간다(검토 초점 5).
  - `test_final_is_led_by_budget_now_that_it_exists`: 새 대회의 결승 팀 첫째가 `budget`이다. 내 팀에 `budget`이 있으면 `finance`다.
- [ ] 실패를 확인한 뒤 구현한다. 타격 범위는 `--sheet` 동작 모음 그림에서 잰다.
- [ ] 굽고, `PY tools/verify.py quick --tests <바뀐 시험 파일 모두>`를 통과시킨다.
- [ ] 동작 모음 영상 둘을 만들어 둔다(`--sheet --character budget`·`finance`, 과제 11에서 보낸다).
- [ ] 커밋한다: `feat: 정부대전 기획예산처(받아넘기기형)·재정경제부(원거리형)`.

### 과제 9: 외교부·문화체육관광부 (맨몸형 둘)

과제 5에서 두 사람의 겉모습이 승인된 뒤 시작한다.

**파일:** 만들기 `poses/{foreign,culture}.json`, `characters/{foreign,culture}.json`. 고치기 `sheet.py`, `edition.json`, 시트. 시험은 과제 8과 같은 파일들.

**내놓는 것:**
- 자세
  - 외교부: `special_handshake`·`special_handshake_toss`·`special_palm`·`special_twirl`·`super`·`intro`
  - 문화체육관광부: `special_kicks`·`special_back_kick`·`special_whirl`·`super`·`intro`
- 캐릭터 자료: '기술 초안'대로다.
  - 외교부: `qcf`→`special_handshake_*`(`throw`, `toss` `special_handshake_toss`, 약 `box` 앞 끝 22·강 30, `hold` 16·18), `qcb`→`special_palm_*`(2타, 큰 `push`), `charge_up`→`special_twirl_*`(0틱부터 무적), `super`(6타)
  - 문화체육관광부: `qcf`→`special_kicks_*`(전진 3타), `qcb`→`special_back_kick_*`(넘어뜨림), `charge_up`→`special_whirl_*`(0틱부터 무적), `super`(7타)
- `edition.json`에 두 줄을 더한다. `gear`는 외교부 `"악수 메치기"`, 문화체육관광부 `"태권도"`다.

- [ ] 실패하는 시험을 쓴다.
  - `test_foreign_handshake_grabs_a_blocking_opponent`
  - `test_foreign_heavy_handshake_reaches_farther_and_is_slower`
  - `test_foreign_palm_pushes_far_even_when_blocked`
  - `test_culture_kicks_move_forward_and_hit_three_times`
  - `test_culture_back_kick_knocks_down`
  - 두 사람의 솟구치기가 0틱부터 무적이다.
  - 외교부 `qcf` 기술표 줄 끝이 `(붙잡기)`다.
  - 과제 8의 폭·이름판 시험이 여섯 명으로 통과한다.
- [ ] 실패를 확인한 뒤 구현하고, 굽고, quick을 통과시킨다. 동작 모음 영상 둘을 만들어 둔다.
- [ ] 커밋한다: `feat: 정부대전 외교부(잡기형)·문화체육관광부(빠른 연타형)`.

### 과제 10: 균형 맞추기

**파일:** 고치기 네 캐릭터 자료 수치, (필요하면) `cpu.py` 상수, `tests/test_ministry_fighter_cpu.py`, 작업 기록.

**내놓는 것:**
- 시험 파일의 `TUNED`를 명단 전체로 넓힌다. 그러면 `test_a_button_masher_beats_easy_and_loses_to_hard`와 `test_masher_wins_fall_as_the_level_rises`가 여섯 명 모두에게 걸린다(40판 기준 34·24·10~22·4).
- `test_six_characters_are_even_at_normal`: 보통 컴퓨터끼리 짝마다 씨앗 4개 × 6판(자리 반씩)을 둔다.
  - 캐릭터마다 다른 다섯 명에 대한 합계가 120판 중 48~72승(40~60%)이다.
  - 어느 짝도 24판 중 6~18승(25~75%) 밖이 아니다.
  - 기존 `test_two_characters_are_even_at_normal`은 이 시험으로 바꾼다.
- 맞추는 순서: 먼저 고유 기술의 수치(피해·틱·범위)를 바꾸고, 다음 `stats`를 바꾼다. 컴퓨터 상수는 모두에게 걸리므로 마지막에 바꾼다. 바꾼 값과 재기 전·후 숫자는 작업 기록에 표로 남긴다.
- 대회 시간 어림(`--tournament 6`)과 결승 세기(`--finals 40`)를 다시 재서 작업 기록에 적는다.

- [ ] 균형 도구로 재고 수치를 맞춘다.
- [ ] 시험이 통과할 때까지 같은 과정을 되풀이한다: `PY -m pytest tests/test_ministry_fighter_cpu.py -q`.
- [ ] 커밋한다: `feat: 정부대전 첫 묶음 균형`.

### 과제 11: 영상, 브라우저 확인판, 기록, 검토

**파일:** 작업 기록, 설계 14절(진행 상황), `output/design/ministry-fighter-20261114/`(추적하지 않음), `output/design/ministry-fighter-20261113/web/`(다시 묶기).

- [ ] 영상을 만든다.
  - 동작 모음 넷(`--sheet --character <id>`)
  - 컴퓨터끼리 대전 둘(`--match --cpu normal --left budget --right foreign`, `--left finance --right culture`)
- [ ] 브라우저 확인판을 다시 묶는다(`build_web.py`).
  - 헤드리스 Chrome(임시 프로필, 끝나면 그 이름이 든 chrome.exe만 멈춘다)으로 연다.
  - 제목, 팀 짜기(여섯 명), 대전 한 판에서 오류가 없는지 본다.
- [ ] 작업 기록에 '4단계 첫 묶음' 절을 쓴다: 무엇을 했는지, 판단(Ruling), 숫자, 사용자 확인 목록, 미룬 지적.
- [ ] 최종 검토를 받는다. 가장 좋은 모델의 새 검토자가 범위 `39ef5bb..HEAD`를 본다. 중요 이상은 재현 시험을 먼저 넣고 고친다.
- [ ] `PY tools/verify.py full`을 통과시키고 실행 ID를 기록한다.
- [ ] 사용자에게 영상과 확인판을 보낸다. 확인할 것은 셋이다.
  - 네 명의 조작감과 기술
  - 결승 '예산 심의'
  - 대회 길이 결정(첫 묶음을 해 본 뒤)
- [ ] 커밋한다: `docs: 정부대전 4단계 첫 묶음 작업 기록`.

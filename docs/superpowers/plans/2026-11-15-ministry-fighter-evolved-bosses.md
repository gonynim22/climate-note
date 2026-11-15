# 「정부대전 2026」 진화 보스 구현 계획

> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 1 끝에서 보스 겉모습 영상 승인을 받은 뒤에만 과제 6을 시작한다.** 승인을 기다리는 동안 과제 2~5를 한다. 과제 7 끝에서 진화 장면 영상 승인을 받는다.

**목표:** 대회를 '팀전 다섯 판 → 중간 보스(재경부·진화) → 최종 보스(기획처·진화)' 일곱 판으로 만들고, 보스 앞 진화 장면·3:1 보스전·우승 뒤 연습에서 보스 열림·오프닝 보스 그림자를 넣는다.

**구조:** 보스는 명단 밖의 숨은 캐릭터 둘(`boss_finance`·`boss_budget`)로 연도판 자료에 둔다. 엔진(캐릭터 자료·도트 시트·기술·컴퓨터·`TeamBout`)은 그대로 쓰고, 3:1은 '상대 팀이 한 명인 겨루기'다. 대회 길이는 상대 목록의 길이로 정해 보스 자료가 들어오기 전(과제 2~5)에는 지금처럼 다섯 판으로 돈다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음. 그림은 Codex(`codex exec -i …`, 대표 그림 README 규칙).

**설계 문서:** [진화 보스 설계](../specs/2026-11-15-ministry-fighter-evolved-bosses-design.md)(승인 2026-11-15). 함께 볼 것: [원 설계](../specs/2026-11-12-ministry-fighter-design.md) 2·4·5·9·13절, [몸 다양화 설계](../specs/2026-11-14-ministry-fighter-body-variety-design.md) 5절(칸 수·환산·대기 상한), [오프닝 설계](../specs/2026-11-15-ministry-fighter-opening-design.md) 5절 장면 5·7절(움직임 끄기)·번쩍임, [선택 화면 설계](../specs/2026-11-15-ministry-fighter-select-screen-design.md)(일러스트 같은 배율), [대표 그림 README](../../../tools/ministry_fighter_art/reference/README.md) '진화 보스 두 장'.

## 이 계획에서 제가 정한 것 (설계 18절이 맡긴 것, 뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 식별자·바탕 | `boss_finance`(바탕 `finance`, 6회전)·`boss_budget`(바탕 `budget`, 7회전) | 설계 4절 |
| 이름 | 정식 이름·약칭은 바탕 그대로(`재정경제부`·`재경부`, `기획예산처`·`기획처`), 딱지 `진화`. 화면에는 `재경부 · 진화`(`labels.fighter_name`) | 설계 6.1 |
| 자료 자리 | `edition.json`에 `bosses` 목록(`id`·`base`·`name`·`short_name`·`tag`·`line`). `final_captains`는 없앤다. 보스전 무대는 지금 `arenas.final`(`cyber`) 이름 그대로 | 결승 주장 고정이 없어진다(설계 5절). 키 이름을 바꾸면 무대 자료·시험이 함께 흔들린다 |
| 대회 길이 | 상대 목록 길이 = 팀전 다섯 + 보스 수. 보스 자료가 없으면 다섯 판 | 과제 2~5를 보스 자료 전에 넣어도 게임이 그대로 돈다 |
| 자세 벌·키·체력 | 둘 다 장비형(`equipped`: 금 주판·펜 창). 44칸·46칸. 체력 600(보통의 2배, 가안) | 설계 6.1·6.2 |
| 결승 보정 | `Cpu(final=…)` 이름은 그대로 두고 대회의 보스 회전(`is_boss`)에서만 참 | 5회전은 보통 회전이 된다(설계 5절). 이름을 바꾸면 균형 도구·시험만 흔들린다 |
| 정체 숨기기 | 5회전을 이긴 결과 화면의 '다음 상대'는 `???`. 진화 장면 전에는 보스 이름·그림을 보이지 않는다 | 설계 2절 '실패로 볼 것' |
| 진화 장면 | 6.5초(390틱): 보통 모습 일러스트(0~1.5초) → 흰 번쩍 한 번(2.0~2.5초) → 진화 일러스트와 오프닝 효과 `burst`·`sparkle`(2.25초~) → 이름 띠(3.5초~) → 한마디(4.5초~) → 대진 소개. 움직임 끄기면 진화 일러스트·띠·한마디를 멈춘 화면으로 3초 | 설계 8절(5~8초) |
| 효과 | 새 셋: `ribbon`·`ribbon_ex`(체크 리본 탄), `coin_rain`(쏟아지는 금화). 금화 묶음 탄은 있는 `coin_ex`를 다시 쓴다 | 새 그림은 꼭 필요한 것만 |
| 아우라 | 도트: 최종 보스만, 몸 둘레 옅은 붉은 점(2칸 건너 하나)과 대기 중 떠오르는 알갱이 두세 개. 불꽃 모양 없음. 일러스트: 알고 있는 바탕색 `#e6e9ee`을 빼 반투명으로 오린다 | 설계 6.2·11절 |
| 연습 보스 칸 | 열린 뒤 연습 고르기에서만 얼굴 칸 아래 다섯째 줄(칸 20·21) | 설계 9절 |
| 보스 열림 알림 | 우승 화면 다음에 한 번 '숨은 캐릭터가 열렸습니다 · 연습에서 고를 수 있습니다' | 엔딩 전이다(설계 9·12절) |
| 이번에 넣지 않는 것 | 엔딩, 승률 맞추기, 4·5묶음, 자유 대전 메뉴, 보스를 팀에 넣기 | 설계 2절 |

### 보스 기술 초안 (사용자 승인 대상, 설계 6.3)

기술 이름은 업무 표어 규칙(재치 둘·정직 둘, 꼬집기·특정 사업·특정 정부 구호 없음)이고 바탕 캐릭터의 이름과 겹치지 않는다. 수치는 해 본 뒤 고치는 첫 값이다.

| 보스 | ↓↘→ | ↓↙← | ↓ 모았다 ↑ | 필살기(기력 100) | 등장 |
|---|---|---|---|---|---|
| 재경부 · 진화 (44칸) | **복리 효과**(재치): 금 주판을 튕겨 금화 묶음이 포물선으로 난다(`coin_ex`, 약 2타·강 멀리 3타·강화판 4타) | **튼튼한 곳간**(재치): 주판을 방패처럼 세워 밀고 나가는 2타(둘째 크게 밀어냄, 강은 넘어뜨림) | **경제 활력**(정직): 주판을 짚고 솟구치며 쳐올리는 대공 2타(0틱부터 무적) | **안정 성장**(정직): 하늘에서 금화 비가 앞쪽으로 쏟아진다(위에서 떨어지는 큰 탄 6타, `coin_rain`, 마지막 넘어뜨림) | 허리를 도는 금화를 손에 받아 주판에 튕긴다 |
| 기획처 · 진화 (46칸) | **꼼꼼한 검토**(정직): 펜 창 끝에서 체크 리본이 곧게 난다(`ribbon` 1타, 강은 빠르게, 강화판 `ribbon_ex` 3타) | **원안 가결**(재치): 계산기 방패를 드는 받는 자세(받아넘기기). 받으면 펜 창으로 도장 찍듯 되받아친다 | **큰 그림**(재치): 펜 창을 크게 그어 올리는 대공(0틱부터 무적, 넘어뜨림) | **나라 살림**(정직): 펜 창 연타 뒤 방패로 밀치고 체크 리본이 터지는 9타(0틱부터 무적, 전진) | 펜 창을 돌려 세우고 체크 리본 셋이 돌며 떠오른다 |

- 기후부 짜임 넷(곧은 탄 + 0틱 무적 특수기 + 전진 2타 ↓↙← + 탄 필살기)을 한데 갖지 않는다: 재경부·진화는 곧은 탄이 없고, 기획처·진화는 ↓↙←가 받는 자세이고 필살기가 타격이다.
- 바탕과 갈린다: 재경부(동전 하나 포물선·물가 안정·경기 반등·민생 경제), 기획처(빨간 펜 첨삭·한 번 더 검토·재정 운용·예산 편성).

### 진화 장면 한마디 초안 (사용자 승인 대상, 설계 8절)

- 재경부 · 진화: "여기까지 오셨군요. 이제 제대로 셈해 봅시다."
- 기획처 · 진화: "이 대회의 마지막 결재는 제가 합니다." (2026-11-15 사용자: 처음 초안 "좋습니다. 마지막 심의를 시작하겠습니다."는 "너무 밋밋해" → 세 후보 가운데 고름)

끝판 심사관·고수의 여유이고 꼬집기·비꼼이 없다. 문구는 `edition.json`의 `bosses[].line`에 모은다.

## 전체 제약

- **승인된 그림을 바꾸지 않는다.** 기후부 시안 대조, 열네 명 시트·효과 시트의 기존 장(`EARLIER_EFFECTS` 지문), 대표 일러스트, `dev_ministry_fighter_bake.py --check`가 계속 통과한다. 효과를 더하기 전 `sound`·`sound_ex`·`sound_low`의 지문도 재어 `EARLIER_EFFECTS`에 더한다.
- 보스는 명단(`characters`) 밖이다. 팀 짜기 얼굴 칸 5×4·상대 팀 뽑기·명단 20명 검사에 들어가지 않는다. 보통 캐릭터 키 33~40칸은 그대로, 보스만 44·46칸이다.
- **보스의 고유 동작은 겉모습 영상 승인 뒤에 만든다**(설계 6.2·원 설계 13절). 기술 이름·내용·한마디는 이 계획의 초안으로 승인받는다.
- 보스가 악당·괴물로 보이거나 이름·한마디가 기획처·재경부를 꼬집지 않는다. 불꽃 모양 아우라는 쓰지 않는다.
- 진화 장면은 어느 1초에도 큰 밝기 변화가 3번 이하다(WCAG 2.3.1, 오프닝과 같은 잣대). 건너뛰기는 시작 뒤 `flow.SKIP_GUARD`틱부터 받는다.
- 어떤 옛 저장도 게임 시작을 막지 않는다: 보스 구성이 다른 대회(옛 다섯 판 포함)는 대회만 버리고 난이도 등은 잇는다. '보스 열림'이 없는 저장은 닫힘이다.
- 승률은 맞추지 않는다(20명 뒤 한 번). 승률 시험 다섯은 계속 꺼 둔다.
- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`·`tests/conftest.py`·`tools/verify.py`를 고치지 않는다.
- 금지: `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`, 문자열 변수 이름 끝 `ip`, `bare except`, `ministry_fighter/`에 손으로 만든 난수 생성기. 규칙 모듈(`inputs`·`content`·`fighter`·`match`·`team`·`tournament`·`progress`·`controllers`·`cpu`·`labels`·`hud`·`screens`·`flow`·새 `evolution`)은 PySide6·시계를 쓰지 않는다.
- 새 캐릭터 자료는 36칸 기준으로 짜서 `tools/dev_ministry_fighter_scale.py --character <id> --from 36 --to <44|46> --write`로 환산한다.
- 그림은 대표 그림 README 규칙을 따른다(Codex에 `-i tools/ministry_fighter_art/reference/<id>.png`, 잘못된 그림은 화소를 고치지 않고 새로 그린다, 손 확대 확인).
- 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌린다.
- `PY` = `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`, ffmpeg = `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`. 작업 폴더 `.claude/worktrees/ministry-fighter`, `cd` 없이 절대 경로. 브랜치 `ministry-fighter`에만 커밋, main 병합·push는 사용자가 말할 때만.
- 검증은 가볍게(사용자 결정 2026-11-14): 과제마다 바꾼 시험 파일만, 묶음 끝에 `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py` 한 번, 다른 AI 검토 한 번.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **옛 저장으로 연다**: 다섯 판 대회가 든 저장(보스 자료가 들어온 뒤)·`bosses_open`이 없는 저장·보스 구성이 다른 저장 → 대회만 버리고 난이도는 잇고 시작한다(과제 4·8).
2. **보스에게 진 뒤 다시 겨룬다**: 보스는 체력·기력 가득, 내 셋 모두 나오고, 순서 바꾸기가 되며, 진화 장면은 다시 나오지 않는다(과제 4·7).
3. **진화 장면 중에 창을 숨겼다 연다**: 오프닝 → 제목, '이어 하기'는 진화 장면 없이 보스 대진 소개로, 대회는 보스 회전 그대로 저장돼 있다(과제 7).
4. **큰 보스가 화면에서 잘린다**: 46칸 보스가 양쪽 벽·점프 정점·대진 소개·결과·연습 고르기 판·진화 장면에서 화면·판 안이다(과제 1·5·6).
5. **내 팀에 재경부·기획처가 있는데 보스가 나온다**: 같은 바탕 캐릭터가 양쪽이어도 그림·이름표(`재경부` 대 `재경부 · 진화`)·컴퓨터가 서로 섞이지 않는다(과제 4·6).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `tools/ministry_fighter_art/looks/boss_{finance,budget}.py`(새), `poses/boss_{finance,budget}.json`(새), `sheet.py`, `effects.py` | 보스 겉모습·대기(과제 1), 고유 동작·효과 셋(과제 6) |
| `ministry_fighter/match.py` | 시간 끝 체력 비율 판정(과제 2) |
| `ministry_fighter/team.py` | 보스 쪽 체력 되찾기 끄기(과제 3) |
| `ministry_fighter/content.py`, `data/2026/edition.json` | 보스 목록·`Edition.bosses`·`fighters`·`boss_lines`, `final_captains` 없앰(과제 3·4·6) |
| `ministry_fighter/tournament.py`, `progress.py`, `labels.py`, `flow.py`, `screens.py`, `hud.py`, `render.py`, `window.py` | 일곱 판·보스 회전·저장(과제 4), 진화 장면(과제 7), 열림(과제 8) |
| `ministry_fighter/evolution.py`(새) | 진화 장면의 시간표·번쩍임(과제 7) |
| `ministry_fighter/data/2026/characters/boss_*.json`·`sprites/boss_*`·`art/boss_*.png`, `tools/ministry_fighter_art/select_art.json` | 보스 자료·시트·일러스트(과제 5·6) |
| `ministry_fighter/data/2026/opening/bosses.png`, `opening_scenes.py` `BOSS_EYES` | 새 그림자(과제 9) |
| `tools/dev_ministry_fighter_{reel,balance}.py` | `--evolve`, 일곱 판 대회 어림(과제 4·7) |
| `tests/test_ministry_fighter_*.py`, `tests/ministry_fighter_variants.py` | 과제마다 |

---

### 과제 1: 보스 겉모습 둘과 줄 세운 영상 (사용자 승인 관문)

**파일:** 만들기 `tools/ministry_fighter_art/looks/boss_finance.py`·`boss_budget.py`, `poses/boss_finance.json`·`boss_budget.json`(`idle`만). 고치기 `tools/ministry_fighter_art/sheet.py`(`CHARACTERS`에 둘), `tools/ministry_fighter_art/select_art.json`은 과제 5. 시험 `tests/test_ministry_fighter_art.py`·`tests/test_ministry_fighter_face.py`.

**Interfaces:**
- Produces: `sheet.CHARACTERS["boss_finance"] = Source(boss_finance.LOOK, ("equipped", "boss_finance"), "equipped", "재경부·진화", dots=44)`, `"boss_budget"`는 `"기획처·진화"`, `dots=46`. 굽기로 `ministry_fighter/data/2026/sprites/boss_*.png·json`.

- [ ] 실패하는 시험을 쓴다(`tests/test_ministry_fighter_art.py`).
  - `BOSS_HEIGHTS = {"boss_finance": 44, "boss_budget": 46}`. `test_bosses_are_drawn_at_their_own_heights`: 두 보스의 `Source.dots`가 위와 같고 서 있기 첫 장 그림 키(`_stand_height`)가 칸 수의 90~100%다. 지금 `HEIGHTS`(33~40) 시험은 보스를 넣지 않는다.
  - `test_bosses_use_the_equipped_stance_and_only_idle`: 자세 벌 `equipped`, 고유 자세 파일은 `idle`만(과제 6 전).
  - `test_only_the_last_boss_has_an_aura`: `boss_budget` 팔레트에 `aura` 키가 있고 대기 장에 그 색 칸이 있다. `boss_finance`와 열네 명의 팔레트에는 `aura`가 없다.
  - 얼굴 칸·두 눈 폭·머리 칸·팔다리 길이·판 시험은 `sheet.CHARACTERS`를 돌므로 두 보스도 본다(얼굴 칸 21×21·18×18에 눈·입이 다 든다. 큰 머리가 안 들면 얼굴을 고친다).
- [ ] 실패를 확인한다: `PY -m pytest tests/test_ministry_fighter_art.py -q -k "boss"` → 보스가 `CHARACTERS`에 없어 실패.
- [ ] 겉모습을 그린다. 대표 그림 `tools/ministry_fighter_art/reference/boss_finance.png`·`boss_budget.png`를 먼저 읽는다.
  - 재경부·진화: 금화 비늘 갑옷, 주판 어깨 보호대, 몸보다 큰 금 주판(장비 봉 자리), 금빛 눈, 실눈 웃음(온화하게), 허리를 도는 금화(대기에 두세 칸).
  - 기획처·진화: 붉은 테 긴 코트, 은 어깨 갑옷, 펜 창(봉 자리), 앞팔의 계산기 방패, 체크 리본 셋, 붉은 눈. 아우라는 '정한 것' 표대로(불꽃 모양 금지).
  - 대기는 각자 다른 서 있는 자세(몸 다양화 설계 5.5.1처럼, `idle.LIMITS` 안).
- [ ] 굽고 시험을 통과시킨다: `PY tools/dev_ministry_fighter_bake.py` 뒤 `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_face.py tests/test_ministry_fighter_render.py -q` → 모두 통과, `PY tools/dev_ministry_fighter_bake.py --check` → 0.
- [ ] 줄 세운 영상: `PY tools/dev_ministry_fighter_reel.py --lineup finance,boss_finance,budget,boss_budget --out output/design/ministry-fighter-<날짜>/lineup-bosses --ffmpeg <ffmpeg>` → `lineup.mp4`를 SendUserFile로 보내고 **승인을 기다린다**(기다리는 동안 과제 2~5).
- [ ] 승인되면 커밋: `feat: 정부대전 진화 보스 겉모습 둘과 줄 세운 영상`.

### 과제 2: 시간 끝 체력 비율 판정

**파일:** 고치기 `ministry_fighter/match.py`(`_judge`). 시험 `tests/test_ministry_fighter_match.py`.

**Interfaces:** Produces: 판 시간이 끝나면 `left.health * right.stats.health`와 `right.health * left.stats.health`를 견줘 작은 쪽이 진다(같으면 `"draw"`). 정수만 쓴다.

- [ ] 실패하는 시험: `test_time_up_is_judged_by_the_share_of_health_left` — 기후부 대 체력 600인 합성 캐릭터(`replace(climate, stats=replace(climate.stats, health=600))`), 시간 끝 직전에 체력 (200, 360): 왼쪽 2/3 대 오른쪽 3/5 → `result == "left"`(절대값이면 오른쪽). (150, 300) → `"draw"`. 기존 시간 끝 시험은 그대로 통과해야 한다.
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_match.py -q -k "time_up"` → `result == "right"`로 실패.
- [ ] `_judge`의 시간 끝 비교를 비율로 바꾼다.
- [ ] `PY -m pytest tests/test_ministry_fighter_match.py tests/test_ministry_fighter_team.py -q` → 통과.
- [ ] 커밋: `feat: 정부대전 시간 끝 판정을 체력 비율로`.

### 과제 3: 보스 자료 형식과 3:1 체력

**파일:** 고치기 `ministry_fighter/content.py`, `ministry_fighter/team.py`, `ministry_fighter/labels.py`, `ministry_fighter/hud.py`(이름표), `tests/ministry_fighter_variants.py`. 시험 `tests/test_ministry_fighter_content.py`·`test_ministry_fighter_team.py`·`test_ministry_fighter_hud.py`·`test_ministry_fighter_labels.py`.

**Interfaces:**
- Produces:
  - `content.Character.tag: str = ""`(보스 딱지), `content.Edition.bosses: dict`(식별자 → Character, 차례 = 6·7회전), `Edition.boss_lines: dict`(식별자 → 한마디), `Edition.fighters`(속성: `{**characters, **bosses}`).
  - `edition.json` `bosses` 항목 `{"id", "base", "name", "short_name", "tag", "line"}`. 검사: `id`가 명단과 겹치지 않음, `base`가 명단에 있음, 글자 칸이 모두 비지 않은 글, 캐릭터 파일은 명단과 같은 `_character` 검사. 하나라도 틀리면 `ContentError`. `bosses`가 없으면 빈 사전.
  - `labels.fighter_name(character) -> str`: 딱지가 있으면 `f"{short_name} · {tag}"`, 없으면 `short_name`. 상태 표시 이름표·대진 소개·결과가 이 이름을 쓴다.
  - `team.TeamBout(characters, teams, *, round_ticks=3600, start=(0, 0), recover=(True, True))`: `recover[side]`가 거짓인 쪽은 판을 이겨도 체력을 되찾지 않는다(기력은 지금처럼 잇는다).
  - `variants.with_bosses(edition) -> Edition`: 시험용. 재경부·기획처 Character를 `replace`해 식별자 `boss_finance`·`boss_budget`, 딱지 `진화`, 체력 600으로 만든 `bosses`와 `boss_lines`를 붙인 연도판(파일 없이 메모리에서).
- [ ] 실패하는 시험을 쓴다.
  - `test_bosses_load_apart_from_the_roster`(content): `tmp_path`에 실제 `data` 폴더를 복사하고 `edition.json`에 `bosses` 두 항목을 더하고 `characters/boss_finance.json`(재경부 자료의 `id`만 바꾼 것)·시트 사본을 둔다 → `edition.bosses` 차례·`tag`·`boss_lines`, `edition.characters`에는 없음, `edition.fighters`에는 있음.
  - `test_bad_boss_entries_are_problems`(매개변수): 명단과 겹치는 id, 명단에 없는 base, 빈 `line`, 캐릭터 파일 없음 → 각각 `ContentError`에 그 id가 든다.
  - `test_a_side_without_recovery_keeps_its_damage`(team): `TeamBout(…, teams=(("climate",)*3, ("defense",)), recover=(True, False))`에서 오른쪽이 첫 판을 이긴 뒤 둘째 판의 오른쪽 체력이 첫 판이 끝났을 때와 같고(되찾지 않음) 기력도 같다. `marks(1)`은 한 칸이다.
  - `test_fighter_name_carries_the_tag`(labels): `재경부 · 진화`, 딱지 없으면 약칭.
  - `test_every_boss_name_fits_the_health_plate`(hud): `variants.with_bosses`의 두 보스 이름표가 상태 표시 판 폭 안이다(지금 열네 명 시험과 같은 잣대).
  - `test_health_bar_shows_the_share_for_a_bigger_pool`(hud): 체력 600 중 300이 남은 보스의 체력 줄 채움 칸 수가 체력 300 중 150이 남은 보통 캐릭터와 같다(줄 길이·모양은 그대로, 설계 7절).
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_team.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_hud.py -q -k "boss or recovery or tag"`.
- [ ] 구현한다. `edition.json`에는 아직 `bosses`를 넣지 않는다(과제 6).
- [ ] 같은 명령에서 `-k`를 빼고 통과시킨다.
- [ ] 커밋: `feat: 정부대전 보스 자료 형식과 3:1 체력`.

### 과제 4: 대회 일곱 판과 저장

**파일:** 고치기 `ministry_fighter/tournament.py`, `progress.py`, `labels.py`, `flow.py`, `screens.py`(대진 소개·결과), `render.py`(그림책·일러스트를 `fighters`로), `window.py`(저장 읽기), `content.py`·`edition.json`(`final_captains` 없앰), `tools/dev_ministry_fighter_balance.py`. 시험 `tests/test_ministry_fighter_{tournament,flow,screens,render,window,tools,cpu,content,labels}.py`(진행 저장 시험은 대회 시험 파일에 있다).

**Interfaces:**
- Consumes: 과제 3의 `Edition.bosses`·`fighters`, `TeamBout(recover=…)`, `labels.fighter_name`.
- Produces:
  - `tournament.TEAM_STAGES = 5`(모듈의 `STAGES`는 없앤다). `Tournament.stages`(속성, `len(opponents)`), `Tournament.is_boss`(`stage >= TEAM_STAGES`), `finished`는 `stage >= stages`. `lost(knocked_out)`의 상한은 `len(opponent) - 1`(보스 회전은 늘 0).
  - `tournament.new_tournament(roster: tuple, team: tuple, dice, *, bosses: tuple = (), arenas: tuple = (), boss_arena: str | None = None) -> Tournament`: 1~5회전은 명단 전체(기획처·재경부 포함)에서 내 팀에 없는 캐릭터를 겹치지 않게(모자라면 지금처럼 다시 채움), 이어서 보스마다 `(boss,)`. 무대는 일반 무대를 섞어 1~5회전에(적으면 되풀이), 보스 회전은 `boss_arena`. `themed_final`은 없앤다.
  - `tournament.arena_of(t, regular, boss_arena)`, `to_dict`(같은 키), `from_dict`: 상대 목록은 셋짜리 다섯 + 한 명짜리 0~2, `stage < len(opponents)`, 무대 목록 길이가 상대 수와 다르면 `()`.
  - `progress.from_dict(raw, roster: tuple, year: int, bosses: tuple = ()) -> (Progress, dropped)`: 저장의 보스 부분(`opponents[5:]`)이 `tuple((b,) for b in bosses)`와 다르거나 이름이 명단·보스에 없으면 대회만 버린다(`dropped`).
  - `labels.stage_name(stage: int) -> str`: `1회전`~`5회전`, `중간 보스`, `최종 보스 · 예산 심의`. `labels.HIDDEN_RIVAL = "???"`. `FINAL_STAGE`·`FINAL_THEME` 자리는 이 셋으로.
  - `flow`: 새 대회는 `bosses=tuple(edition.bosses)`, `boss_arena=edition.final_arena`. 겨루기는 `TeamBout(edition.fighters, …, recover=(True, not saved.is_boss))`, `Cpu(level, dice, final=saved.is_boss)`. 5회전을 이긴 결과 화면의 다음 상대는 보스면 `HIDDEN_RIVAL`.
- [ ] 실패하는 시험을 쓴다(합성 연도판은 `variants.with_bosses`).
  - `test_seven_rounds_end_with_the_two_bosses_alone`: 합성 명단 스무 명(`m00`~`m19`, 지금 대회 시험의 `FULL`처럼)으로 `new_tournament(roster, team, dice, bosses=("boss_finance", "boss_budget"), arenas=ARENAS, boss_arena="cyber")` → 상대 일곱, 1~5회전 열다섯 명이 모두 다르고 내 팀과 겹치지 않음, 6·7은 `("boss_finance",)`·`("boss_budget",)`, 무대 1~5는 일반 다섯을 한 번씩(씨앗 여섯 모두), 6·7은 `cyber`. 실제 열네 명 명단에서는 팀마다 세 명이 서로 다르다(남은 열한 명으로 열다섯 자리를 채우므로 다시 채우기는 지금 규칙대로).
  - `test_bosses_come_even_when_their_base_is_on_my_team`: 내 팀 `("finance", "budget", "climate")`이어도 6·7회전이 보스다. 흐름에서 6회전 겨루기를 열면 왼쪽 `finance`와 오른쪽 `boss_finance`가 다른 Character이고 `labels.fighter_name`이 `재경부`·`재경부 · 진화`로 갈린다.
  - `test_boss_versus_shows_my_three_against_the_boss`(screens): 6회전 대진 소개 층에 내 세 명 몸 그림과 보스 하나, 이름 줄 `재경부 · 진화`, 대진 이름 `중간 보스`.
  - `test_without_bosses_the_tournament_is_five_rounds`: `bosses=()`면 다섯 판(지금 실제 연도판이 그렇다).
  - `test_losing_to_a_boss_retries_at_full_health`: `t` 를 6회전으로 두고 `t.lost(1)`의 `beaten`이 0, `remaining == ("boss_finance",)`.
  - `test_old_five_round_saves_drop_only_the_tournament`(대회 시험 파일의 진행 저장 시험): 다섯 판 대회가 든 저장을 보스 둘이 있는 연도판으로 읽으면 `dropped` 참, 난이도 그대로. 보스 구성이 다른 일곱 판 저장도 버린다. 같은 구성은 그대로 읽는다.
  - `test_round_names`(labels): `stage_name(0) == "1회전"`, `stage_name(4) == "5회전"`, `stage_name(5) == "중간 보스"`, `stage_name(6) == "최종 보스 · 예산 심의"`.
  - `test_a_boss_round_uses_the_boss_computer_and_keeps_boss_damage`(flow): `Game(variants.with_bosses(edition))`로 대회를 6회전까지 옮겨 놓고 `_fight` 뒤 `game.opponent.final`이 참, `game.bout.teams[1] == ("boss_finance",)`, 5회전 이하는 거짓.
  - `test_the_round_before_a_boss_hides_the_next_rival`(screens): 5회전을 이긴 결과 화면 글에 `???`가 있고 `재경부 · 진화`가 없다.
  - `test_tournament_estimate_runs_seven_rounds`(tools): 균형 도구 대회 어림이 보스가 있는 연도판에서 일곱 판을 끝낸다(짧은 씨앗 하나).
  - 지금 `final_captains`·`themed_final`·`STAGES`를 쓰는 시험(대회·흐름·화면·내용·컴퓨터·도구)은 새 이름으로 고치되 단언을 느슨하게 하지 않는다. `test_fourteen_characters_fill_five_rival_teams`는 '결승 주장' 단언 대신 '1~5회전 팀이 세 명씩 서로 다름'으로 바꾼다.
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_labels.py -q` → 새 시험이 이름 없음·인자 없음으로 실패.
- [ ] 구현한다. `window.py`는 `progress_store.from_dict(…, tuple(edition.bosses))`. `render.GamePainter`의 그림책·일러스트 찾기는 `edition.fighters`. 균형 도구의 대회 어림·결승 세기는 보스 회전을 쓴다(`--finals N`: 내 팀 셋 대 보스 3:1을 보통 컴퓨터로 N번).
- [ ] 바꾼 시험 파일을 통과시킨다: `PY -m pytest tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_tools.py -q`.
- [ ] 커밋: `feat: 정부대전 대회 일곱 판(보스 회전·저장)`.

### 과제 5: 보스 일러스트 정리

**파일:** 만들기 `ministry_fighter/data/2026/art/boss_finance.png`·`boss_budget.png`. 고치기 `tools/ministry_fighter_art/select_art.json`, (필요하면) `tools/dev_ministry_fighter_art_card.py`. 시험 `tests/test_ministry_fighter_tools.py`·`test_ministry_fighter_content.py`.

**Interfaces:** Produces: 보스 일러스트 두 장(같은 배율 규칙: 키 칸 수 × `view_math.ART_PX_PER_DOT`, 44·46칸). 과제 6에서 `content`가 `art/boss_*.png`를 읽고, 과제 7·8이 쓴다.

- [ ] 실패하는 시험을 쓴다.
  - `test_boss_art_cards_follow_the_same_scale`(tools): `select_art.json`의 두 보스 `dots`가 44·46이고 정리한 그림 높이가 칸 수 × `ART_PX_PER_DOT`에 맞다(열네 명 시험과 같은 식).
  - `test_the_last_boss_aura_is_translucent_without_a_grey_fringe`(tools): `boss_budget.png`에 알파 1~254 칸이 몸 둘레에 충분히(몸 외곽선 둘레 3도트 띠의 20% 이상) 있고, 알파 255 칸 가운데 바탕색 `#e6e9ee`에서 색 거리 24 안인 칸이 0이다. `boss_finance.png`는 지금 정리 규칙 그대로.
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_tools.py -q -k "boss"`.
- [ ] 원본은 승인된 대표 원본(메인 작업 폴더 `output/design/ministry-fighter-canon/boss_*.png`, 없으면 `reference/boss_*.png`)이다. 재경부는 지금 정리 도구로, 기획처는 알고 있는 바탕색을 빼 반투명으로 오린다(정리 도구에 `--unmix #e6e9ee` 선택지를 더하거나 별도 함수, 그림 화소를 손으로 고치지 않는다).
- [ ] `PY -m pytest tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_content.py -q` → 통과. 오른쪽 판·어두운 `cyber` 무대 위에 두 그림을 얹은 확인 그림을 `output/design/ministry-fighter-<날짜>/boss-art.png`로 남긴다.
- [ ] 커밋: `feat: 정부대전 보스 일러스트 둘(최종 보스 아우라는 반투명)`.

### 과제 6: 보스 고유 동작과 자료 (과제 1 승인 뒤)

**파일:** 고치기 `poses/boss_*.json`(고유 동작), `tools/ministry_fighter_art/effects.py`(`ribbon`·`ribbon_ex`·`coin_rain`), 만들기 `ministry_fighter/data/2026/characters/boss_*.json`. 고치기 `edition.json`(`bosses` 두 항목), 시트. 시험 `tests/test_ministry_fighter_{art,content,match,cpu,render}.py`.

**Interfaces:**
- Consumes: 과제 3 자료 형식, 과제 1 겉모습.
- Produces: 실제 연도판에 보스 둘(이 커밋부터 대회가 일곱 판). 자세: 재경부·진화 `special_compound`·`special_vault`·`special_vigor`·`super`·`intro`, 기획처·진화 `special_review`·`special_motion`·`special_motion_hit`·`special_vision`·`super`·`intro`.
  - 재경부·진화: `qcf`→`special_compound_*`(포물선 탄 `coin_ex`, `rise`·`drop`, 약 2타·강 3타·강화판 4타), `qcb`→`special_vault_*`(전진 2타, 둘째 `push`가 서서 장비 강의 2배 이상, 강 넘어뜨림), `charge_up`→`special_vigor_*`(2타, 0틱부터 무적), `super`(탄 6타, `effect` `coin_rain`, 나오는 높이 60도트 이상·`rise` 0·`drop` 양수로 위에서 떨어짐, 마지막 넘어뜨림). 이름 `복리 효과`·`튼튼한 곳간`·`경제 활력`·`안정 성장`.
  - 기획처·진화: `qcf`→`special_review_*`(곧은 탄 `ribbon`, 강화판 `ribbon_ex` 3타), `qcb`→`special_motion_*`(받는 자세 `counter`, `toss` `special_motion_hit`, 약·강 모두 받는 자세), `charge_up`→`special_vision_*`(0틱부터 무적, 넘어뜨림), `super`(9타, 0틱부터 무적, 전진, 탄 아님). 이름 `꼼꼼한 검토`·`원안 가결`·`큰 그림`·`나라 살림`.
  - 둘 다 `stats.health` 600, `accent`는 보스 일러스트의 주색, `edition.json` `bosses`의 `line`은 위 한마디 초안.
- [ ] 효과를 더하기 전에 `sound`·`sound_ex`·`sound_low` 지문을 재어 `EARLIER_EFFECTS`에 더한다(지금 장 그대로 통과 확인).
- [ ] 실패하는 시험을 쓴다.
  - `test_bosses_join_the_edition_with_their_moves`(content): 실제 연도판의 `bosses` 차례·이름·딱지·한마디·`command_names`(위 표)·체력 600, `edition.characters`에 없음, 필살기 타수(6·9), 재경부 필살기 `projectile.effect == "coin_rain"`, 기획처 `special_motion_*`의 `counter.toss == "special_motion_hit"`.
  - `test_boss_compound_lobs_more_coins_when_heavy`, `test_boss_vault_pushes_far`, `test_boss_coin_rain_falls_from_above_and_hits_six_times`(위에서 떨어지는 탄이 서 있는 상대를 6번 맞힌다), `test_boss_review_ribbon_is_a_straight_shot`, `test_boss_motion_catches_a_strike_and_answers`(받아넘기기, 기획처 시험과 같은 방식), `test_boss_super_is_nine_hits_from_tick_zero_invulnerable`(match). 0틱 무적 대공 둘은 `test_science_and_education_rise_from_tick_zero_invulnerable` 매개변수에 더한다(연도판의 `fighters`로 찾게 고친다).
  - `test_a_normal_last_boss_computer_counters_in_real_matches`(cpu): 보통 `boss_budget` 컴퓨터가 `TUNED` 상대들과 20판에서 원안 가결로 한 번 이상 받는다. `test_a_normal_middle_boss_computer_lobs_coins`: 보통 `boss_finance`가 20판에서 복리 효과를 낸다.
  - `test_bosses_at_the_wall_stay_on_screen`(render): 두 보스의 대기·서서 X·점프 정점 장이 양쪽 벽에서 화면(224칸) 안, 기후부 허용 없이 0도트.
  - `test_boss_figures_fit_the_versus_and_result_screens`(render): 6·7회전 대진 소개(대기·지침)와 보스에게 진·이긴 결과 화면에서 보스 몸 그림의 불투명 칸이 화면 안이고 위쪽 대진 이름 판을 덮지 않는다.
  - 패턴 시험 `test_no_one_but_climate_has_all_four_of_its_pattern`이 보스도 본다(`fighters`).
- [ ] 실패 확인 뒤 구현한다. 36칸으로 짜서 환산 도구로 44·46에. 효과 그림은 4장씩, 기존 효과 지문 그대로.
- [ ] 굽고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_art.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_tournament.py -q`, `bake --check` 0.
- [ ] 동작 모음 영상 둘(`--sheet --character boss_finance`·`boss_budget`).
- [ ] 커밋: `feat: 정부대전 진화 보스 기술과 자료(대회 일곱 판)`.

### 과제 7: 진화 장면 (사용자 승인 관문)

**파일:** 만들기 `ministry_fighter/evolution.py`. 고치기 `flow.py`(화면 `evolve`), `screens.py`(그리기), `render.py`(그림 미리 읽기), `tools/dev_ministry_fighter_reel.py`(`--evolve ID`), 확인판 템플릿이 새 화면을 그리는지. 시험 `tests/test_ministry_fighter_{flow,screens,render,tools}.py`, 새 `tests/test_ministry_fighter_evolution.py`.

**Interfaces:**
- Consumes: 실제 보스 둘(과제 6)·보스 일러스트(과제 5)·오프닝 그림 `burst`·`sparkle`.
- Produces: `evolution.LENGTH = 390`, `evolution.STILL = 180`, `evolution.flash(clock: int) -> int`(흰 덮개 알파 0~255), `evolution.part(clock: int) -> str`(`"normal"`·`"flash"`·`"boss"`·`"band"`·`"line"`). `Game.evolving: str | None`(지금 장면의 보스). 화면 차례는 '정한 것' 표.
- [ ] 실패하는 시험을 쓴다.
  - `test_evolution_follows_a_win_into_a_boss_round`(flow): 5회전을 이긴 결과 화면에서 Z → `mode == "evolve"`, `evolving == "boss_finance"`. `LENGTH`틱 뒤 `mode == "versus"`.
  - `test_no_evolution_on_retry_or_continue`(flow): 보스에게 진 결과에서 `다시 겨루기`, 제목에서 `이어 하기`는 바로 `versus`.
  - `test_evolution_skips_on_a_key_after_the_guard`(flow): `SKIP_GUARD - 1`틱의 키는 무시, 그 뒤 키 한 번이면 `versus`.
  - `test_evolution_without_motion_is_a_still_frame`(flow·screens): `show(False)`면 번쩍 없이 진화 일러스트·띠·한마디가 첫 틱부터 보이고 `STILL`틱 또는 키 한 번에 `versus`.
  - `test_evolution_flashes_at_most_three_times_a_second`(evolution): 매 틱 화면 밝기(덮개 알파)의 큰 변화(오프닝 시험과 같은 문턱)가 어느 60틱 창에서도 3번 이하.
  - `test_hiding_during_evolution_continues_at_the_boss_round`(flow): `evolve` 중 `hidden()` 뒤 `show(True)` → 오프닝 → 제목, `이어 하기 · 중간 보스`, 고르면 진화 없이 `versus`.
  - `test_evolution_screen_keeps_the_boss_hidden_until_the_flash`(screens): 번쩍 전 층에는 `art:boss_*`·보스 이름이 없고 `art:finance`가 있다. 이름 띠 글은 `중간 보스 · 재경부 · 진화`, 한마디는 `edition.boss_lines`.
  - `test_evolution_draws_within_a_tick_at_zoom_six`(render): 오프닝 시험과 같은 방식으로 장면의 가장 무거운 틱을 배율 6에서 16ms 안에 그린다.
- [ ] 실패 확인 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_evolution.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py -q`.
- [ ] 영상 둘: `PY tools/dev_ministry_fighter_reel.py --evolve boss_finance --out … --ffmpeg …`(그리고 `boss_budget`) → SendUserFile로 보내고 **승인을 기다린다**(기다리는 동안 과제 8·9). 의견이 오면 시간표·효과를 고친다.
- [ ] 커밋: `feat: 정부대전 진화 장면`.

### 과제 8: 보스 열림

**파일:** 고치기 `progress.py`, `flow.py`, `screens.py`, `labels.py`. 시험 `tests/test_ministry_fighter_{tournament,flow,screens}.py`.

**Interfaces:** Produces: `Progress.bosses_open: bool = False`(저장 키 `bosses_open`, 없으면 거짓, 참·거짓이 아니면 `ProgressError`). 처음 우승한 틱에 참으로 저장하고 우승 화면 뒤 한 번 `mode == "unlocked"`(`labels.UNLOCKED = "숨은 캐릭터가 열렸습니다"`, `labels.UNLOCKED_HINT = "연습에서 고를 수 있습니다"`). 연습 고르기 `Pick("practice", roster + (bosses if open else ()), 1, False)`.

- [ ] 실패하는 시험을 쓴다.
  - `test_first_championship_opens_the_bosses_once`(flow): 7회전을 이기면 `bosses_open` 참으로 저장, 우승 화면 → Z → `unlocked` → Z → 제목. 두 번째 우승에는 `unlocked`가 없다. 난이도와 무관하다.
  - `test_bosses_appear_only_in_practice_after_opening`(flow): 열리기 전 연습 고르기 칸은 명단만, 연 뒤에는 명단 + 보스 둘(칸 20·21). 팀 짜기 칸은 언제나 명단만. 연습에서 보스를 고르면 보스 대 보스 연습 방이다.
  - `test_saves_without_the_flag_read_closed`(대회 시험 파일): 키가 없는 저장은 거짓, 문자열이면 `ProgressError`, 쓰고 읽으면 그대로.
  - `test_practice_boss_cells_sit_below_the_face_grid`(screens): 연 뒤 연습 고르기의 보스 칸 둘이 얼굴 칸 아래 줄이고 왼쪽 열(x 104 왼쪽)·화면 안이며 다른 판과 겹치지 않는다. 오른쪽 판에 보스 일러스트가 나온다.
- [ ] 실패 확인 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py -q`.
- [ ] 커밋: `feat: 정부대전 우승 뒤 연습에서 보스 열림`.

### 과제 9: 오프닝 보스 그림자

**파일:** 바꾸기 `ministry_fighter/data/2026/opening/bosses.png`, 고치기 `opening_scenes.BOSS_EYES`. 요청서·원본은 `output/design/ministry-fighter-<날짜>/boss-shadow/`. 시험 `tests/test_ministry_fighter_opening.py`.

- [ ] 실패하는 시험을 쓴다: `test_boss_shadow_eyes_sit_inside_the_new_silhouettes` — `BOSS_EYES` 두 점이 새 그림의 불투명 실루엣 안이고 왼쪽(재경부)이 금빛·오른쪽(기획처)이 붉은빛 눈 자리이며, 그림 안에 옷 무늬·얼굴을 읽을 만한 밝은 칸이 없다(실루엣 칸 밝기 상한, 지금 그림자 시험의 잣대).
- [ ] Codex로 새로 그린다: `-i tools/ministry_fighter_art/reference/boss_finance.png -i …/boss_budget.png`, 요청서에 '윤곽과 눈빛만, 옷 무늬·얼굴이 보이지 않는 그림자, 기획처는 윤곽 둘레 옅은 기운만, 불꽃 모양 금지, 왼쪽 재경부(작게)·오른쪽 기획처(크게)'. 바탕 지우기는 지금 오프닝 그림자와 같은 방법. 눈빛 자리를 새로 잰다.
- [ ] `PY -m pytest tests/test_ministry_fighter_opening.py -q` → 통과. 오프닝 영상(`--opening`)을 만들어 둔다.
- [ ] 커밋: `feat: 정부대전 오프닝 보스 그림자를 진화 보스로`.

### 과제 10: 영상·확인판·대회 어림·기록·검토·묶음 끝 검증

**파일:** 작업 기록 `docs/work/2026-11-13-ministry-fighter.md`('진화 보스' 절), 원 설계 3절(일곱 판)·14절·16절, 진화 보스 설계 상태 줄, `output/design/…`(영상·확인판).

- [ ] 영상: 보스 동작 모음 둘, 진화 장면 둘(승인본), 보통 컴퓨터끼리 보스전(`--match --cpu normal --left budget --right boss_budget` 등), 오프닝, 대회 흐름(`--tour --clip 6`으로 6·7회전과 진화 장면이 나오는 씨앗).
- [ ] 확인판을 다시 묶고(`build_web.py`, 머리글 '진화 보스') 로컬 서버(`127.0.0.1`)와 내장 브라우저로 제목 → 팀 짜기 → 대진 소개까지와, 저장 없이 보스 회전을 볼 수 없으므로 자유 대전 대신 시험에 맡긴 것을 적는다. 콘솔 오류가 없어야 한다.
- [ ] 대회 어림 `PY tools/dev_ministry_fighter_balance.py --tournament 6`(일곱 판)을 적는다. 30분을 넘으면 사용자에게 알린다(맞추지 않는다, 설계 14절).
- [ ] 작업 기록: 한 일, 장부의 `Ruling:` 줄, 숫자, 사용자 확인 목록(보스 겉모습·기술·한마디·진화 장면·대회 길이·보스 세기), 미룬 지적.
- [ ] 최종 검토: 가장 좋은 모델의 새 검토자가 이 계획 커밋 다음부터 `HEAD`까지를 본다. 중요 이상은 재현 시험을 먼저 넣고 고친다.
- [ ] 완료 조건: `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py` 통과, 실행 ID를 적는다(돌리는 동안 추적 파일을 고치지 않는다).
- [ ] 사용자에게 영상과 확인판을 보낸다. 확인할 것: 보스 둘의 조작감·세기(보통·쉬움), 일곱 판 대회 길이, 진화 장면, 오프닝 그림자.
- [ ] 커밋: `docs: 정부대전 진화 보스 작업 기록`.

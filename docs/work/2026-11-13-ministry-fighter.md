# 작업 기록: 미니게임 「정부대전 2026」

작성일: 2026-11-13 / 상태: 진행 중(1단계 뼈대)

## 목표와 범위

- 목표: 중앙부처 20곳이 캐릭터로 나오는 2D 대전 격투 미니게임. 설계는 [설계 문서](../superpowers/specs/2026-11-12-ministry-fighter-design.md), 지금 단계는 [1단계 계획](../superpowers/plans/2026-11-13-ministry-fighter-stage1-skeleton.md).
- 변경 대상: 루트 `ministry_fighter/`(새 폴더), `tools/ministry_fighter_art/`·`tools/dev_ministry_fighter_*.py`(개발 도구), `tests/test_ministry_fighter_*.py`, 점검 대상 폴더 목록을 가진 시험 3개.
- 데이터 영향: 없음. 1단계는 파일을 쓰지 않는다. 일정 DB v19·Export v4·salt·설정 키·백업을 바꾸지 않는다.
- 제외 범위(1단계): 저장, 4배 화면 고르기, 초기화 연결, `build.spec`, 주머니 등록 줄, 아이콘, 무대 그림, 20명 명단의 법령 대조, 컴퓨터 상대.
- 시작 시 사용자 변경: 없음. 브랜치 `ministry-fighter`(main `fdb9625`에서), 작업 폴더 `.claude/worktrees/ministry-fighter`. `river-game` 브랜치는 건드리지 않는다.

## 완료 조건

- [ ] 구현할 동작과 유지할 계약: 개발 미리보기로 기후부끼리 1대1을 키보드로 겨룬다. `src/`·`build.spec`·등록부를 고치지 않는다.
- [ ] 관련 자동 검사: `tests/test_ministry_fighter_*.py`, 점검 대상 폴더 시험, `tools/verify.py full`.
- [ ] 필요한 수동 확인: 실제 키보드에서 커맨드가 잘 나가는지, 한글 입력 상태의 키, 속도·거리감, 그림 수준(사용자).

## 결정과 진행

- 2026-11-13: 사용자가 1단계 계획을 승인했다. 이 세션에서 과제 순서대로 직접 구현한다.
- 2026-11-13: 작업 폴더에 `.venv`가 없어 main 작업 폴더의 `.venv\Scripts\python.exe`로 실행한다. 과제마다 관련 시험 파일을 pytest로 돌리고, 단계 끝에 하네스 `full`을 돌린다.
- 2026-11-13: 과제 1. `ministry_fighter/view_math.py`(224×126, 땅 y 104, 무대 320, 도트 정수배, 카메라)와 점검 대상 폴더 등록.
- 2026-11-13: 과제 2. 시안 `character-motion.html`의 그림 방식을 `tools/ministry_fighter_art/`(rig·raster·looks/climate·reference_reel)로 옮겼다. 기준 그림 `tests/data/ministry_fighter/reference_36.png`는 Chrome(chrome-devtools)으로 시안 파일을 열어 `__scene(36, t)` 48장을 한 캔버스에 가로로 이어 `toDataURL`로 받은 것이다(2976×48). Qt로 다시 그린 48장과 칸 단위로 비교해 장마다 다른 칸이 11~27칸(최대 0.9%)이고 모두 가장자리 한 칸씩이다(Chrome과 Qt의 안티앨리어싱 차이). 시험 기준은 1.5%. 비교 영상 `output/design/ministry-fighter-20261113/01-parity.mp4`를 사용자에게 보냈다.
- 2026-11-13: 겉모습은 `tools/` 아래 Python 그리기 코드로 둔다(배포 EXE에 안 들어감). 그리기 도구는 numpy를 쓴다(이미 lock에 있는 패키지, 게임 실행 코드는 쓰지 않는다).
- 2026-11-13: 과제 3·4. 뼈대에 온몸 기울기(`tilt`)·표정(`face`)·앉기(`sit`)·머리 따로 움직이기(`hx`·`hy`)·봉에서 뗀 손(`free`·`freeb`)을 더했다(기본값은 시안과 같아 대조 시험이 그대로 통과한다). 장비 자세 공통 동작 19개(`poses/equipped.json`, 잡기 성공 뒤의 `throw_toss`를 따로 두어 계획의 18개보다 하나 많다)와 기후부 고유 동작 5개(`poses/climate.json`), 효과 5개(`effects.py`)를 `tools/dev_ministry_fighter_bake.py`로 구워 `ministry_fighter/data/2026/sprites/`에 두었다(캐릭터 146장 77×50칸, 효과 17장). `--check`는 저장된 시트가 그림 자료와 같은지 도트 단위로 본다. 동작 모음 영상 `output/design/ministry-fighter-20261113/02-moves.mp4`를 사용자에게 보냈다(`tools/dev_ministry_fighter_reel.py --sheet`). ffmpeg는 PATH에 없어 main 작업 폴더의 `output/design/showreel-20261013/tools/node_modules/ffmpeg-static/ffmpeg.exe`를 썼다.

## 검증 증거

| 명령/범위 | 상태(통과·실패·미실행) | 실행 ID / 결과 경로 | 검사 입력·유의사항 |
|---|---|---|---|
| `tools/verify.py full` | 미실행 | | 1단계 마무리(과제 11)에 실행 |

## 미해결과 인계

- 남은 문제 / 수동 확인: 위 완료 조건의 수동 확인.
- 변경한 정본 문서: 없음(AGENTS.md·ARCHITECTURE·UI_PATTERNS·TESTING 반영은 5단계).
- 다음 행동: 계획의 과제 2부터.
- 배포·커밋·push 여부: 브랜치에만 커밋. main 병합·push는 사용자가 요청할 때만.

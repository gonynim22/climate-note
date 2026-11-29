# 작업 기록: D-Day 달력 표시

작성일: 2026-11-29 / 상태: main 합침·루트 dist 교체, 수동 확인 전

## 목표와 범위

- 목표: 크게 모드에서 D-Day 미니 카드가 작아 잘 안 보인다는 의견(사용자, 2026-11-29)에 따라, 열린 D-Day를 달력 칸과 일정 목록 위에 **보여주기만** 한다.
- 변경 대상: `src/dday_marks.py`(새, 계산), `src/ui_dday_marks.py`(새, 위젯), `src/ui_main.py`(`CalendarDayButton`·일정 패널·갱신 경로), `src/ui_dday.py`(`widget_changed` 시그널).
- 데이터 영향: 없음. DB 쓰기 없음(시험 `test_no_database_writes`), 스키마·설정 키·Export·salt 그대로.
- 제외 범위: 켜고 끄는 설정 스위치, 크게 모드 미니 카드 모양 변경, 달력·목록에서의 편집.
- 시작 시 사용자 변경: main 작업 트리의 `screen_text/` 등 미커밋 변경은 다른 작업이라 건드리지 않았다(작업 폴더 `.claude/worktrees/dday-calendar`, 브랜치 `feat/dday-calendar`).

## 완료 조건

- [x] 중간·크게: 숫자 옆 알약 + 이름 칩(3안), 기본 크기: 접힌 모서리(가), 목록 밖 D-Day 줄
- [x] 갱신: 만들기·플로팅 편집·색·삭제·미니 카드 편집·가져오기, 자정·테마·크기는 `_refresh_calendar` 경유
- [x] 관련 자동 검사: 아래 표
- [ ] 수동 확인: 실제 앱 세 크기 화면, 공휴일 테마 중 색, 혼합 DPI

## 결정과 진행

- 2026-11-29: 시안 비교(1·2·3안, 표식 가·나·다) 뒤 사용자가 3안 + 가 선택. 시안은 claude.ai 디자인 캔버스 '최종안' 페이지, 설계 [D-Day 달력 표시 설계](../superpowers/specs/2026-11-29-dday-calendar-display-design.md), 계획 [구현 계획](../superpowers/plans/2026-11-29-dday-calendar-display.md).
- 2026-11-29: 기존 시험 `test_legacy_format_date_with_pending_options_completes_selection`이 옛 자료 날짜 `2026-7-1` 선택에서 D-Day 조회의 `ValueError`를 잡았다. 고른 날짜를 `strptime("%Y-%m-%d")`로 정규화하도록 고치고 시험 `test_legacy_unpadded_selected_date_still_shows_row`를 더했다.
- 2026-11-29 전체 검토(Opus): ① 여러 날 막대가 주마다 첫 칸 기준 곧은 줄이라 이름 칩이 있는 칸만 내려가면 막대가 이름 칩·홑 일정 칩을 덮었다 → 같은 주 중간·크게 칸이 이름 칩 줄 자리를 똑같이 비움(D-Day가 있는 주는 일정 칩 자리가 한 줄 줄어듦). ② 상수 `ROW_TOOLTIP`이 이름 끝 `ip` 규칙 위반 → `ROW_HINT_TEXT`. ③ 칸을 그대로 두고 갱신하면 칩 수가 처음 그린 달력과 달라짐 → D-Day 변경 때 칸을 다시 만듦. 모두 실패 시험을 먼저 썼다. 작은 것 3건(구분선 때 모서리 1px 틈, 아주 좁은 칸의 긴 알약, 조회 두 번)은 미룸.
- 정한 값: 테두리는 Qt QSS가 소수 px를 쓰지 않아 크게 2px·중간 1px, 같은 날 셋 이상이면 `+N D-Day`로 줄임, 지난 D-Day 불투명도 0.55.

## 검증 증거

| 명령/범위 | 상태(통과·실패·미실행) | 실행 ID / 결과 경로 | 검사 입력·유의사항 |
|---|---|---|---|
| 과제별 pytest(달력 칸·일정 패널·D-Day·데이터 수명 회귀) | 통과(298 / 330 중 1건 실패 → 고친 뒤 통과 / 224) | 작업 폴더 `.superpowers/sdd/…/t2reg.txt`·`t3reg.txt`·`t4reg.txt` | 작업 폴더에서 main `.venv` 사용 |
| `quick --tests`(D-Day·달력·패널·테마·일정 입력·막대·패키징 12개 파일) | 통과(506 passed) — 검토 전, 아래 실행으로 대체 | `20261129-125806-80911b96aa` | 커밋 7501dc7 + 문서 변경 |
| 전체 검토(Opus, 새 맥락) | With fixes → 지적 3건 고침 | 작업 폴더 `.superpowers/sdd/…/progress.md`의 `Final:` 줄 | 막대 겹침·이름 끝 `ip` 상수·갱신 경로 칩 수 차이 |
| `quick --tests`(위 12개 + 보안 규칙·데이터 수명·`test_ui.py`·칸 개수·구분선, 17개 파일) | 통과(727 passed, 0 failures) | `20261129-131303-b6a53e1d6b`, `output/harness/20261129-131303-b6a53e1d6b/summary.md` | 검토 수정 반영 뒤, 작업 폴더에서 main `.venv` 사용 |
| `full`(main `c057a09`을 받은 `2157540`) | 통과(10,142 중 10,135 통과·7 건너뜀) | `20261129-131904-2813782034` | 작업 폴더 `output/harness/` |
| PowerShell `release`(입력 `2157540`) | 통과(pytest 10,135 통과·7 건너뜀, OpenSSL 없는 검사 684 통과·1 건너뜀, 빌드, 격리 실행) | `20261129-134846-b8d5ec6540` | EXE 111,954,221 bytes, SHA-256 `ED179D32…D7BD431`, TOC의 Git·mingw 0 |
| `exe_handoff_check`(`0B819A94…` → 새 EXE → `0B819A94…`) | 통과 | `20261129-142511-7e6575eff1` | v4.9와의 교대는 미실행 |

## 미해결과 인계

- 남은 문제 / 수동 확인: 실제 EXE·소스 실행 화면에서 세 크기 모양, 테마 색, 긴 이름 말줄임 확인.
- 변경한 정본 문서: [UI 계약](../UI_PATTERNS.md) 'D-Day Widgets' 절, [UI 상세 지침](../agent-guides/UI.md).
- 배포·커밋·push 여부: 2026-11-29 사용자 요청으로 main에 합침(`2157540`, ff), release 뒤 루트 `dist/` EXE를 `ED179D32…`로 바꿈(옛 `0B819A94…`는 `output/archive/dist-v5.0-20261129-0B819A94/`). push·Release 게시는 하지 않음. 작업 폴더 `.claude/worktrees/dday-calendar`와 브랜치는 남겨 둠.

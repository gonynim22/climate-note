# 작업 기록: EXE 검사가 C 드라이브에 임시 폴더를 남기지 않게

작성일: 2026-11-26 / 상태: 구현·삭제·`full` 통과, 커밋해 main에 합침(2026-11-27 사용자 승인), push 전

## 목표와 범위

- 목표: 합성 데이터 EXE 검사가 끝난 뒤 시스템 임시 폴더(C)에 onefile 풀림 폴더(`_MEI*`)가 남지 않게 한다.
- 변경 대상: `tools/smoke_release.py`, `tests/test_release_smoke.py`, `docs/TESTING.md`. 11-27에 D 드라이브 몫으로
  `pytest.ini`, `tests/test_verify.py`를 더했다(아래 '이어서').
- 데이터 영향: 없음(앱 코드·EXE 구성·DB 변경 없음).
- 제외 범위: Codex 대화 기록·생성 그림, 가상 메모리 파일, 데이터 단계·pytest·빌드 단계의 임시 자리.
- 시작 시 사용자 변경: main 작업 폴더에서 다른 세션이 `screen_text/layout.py`·그 시험을 고치는 중이어서 별도 작업 폴더
  `.claude/worktrees/release-temp`(브랜치 `fix/release-exe-temp`, 434e759에서 분기)에서 작업했다.

## 원인

- `managed_launch`가 Job을 닫아 EXE 부트로더까지 강제 종료하고, `data_env`는 `LOCALAPPDATA`만 바꿨다.
  부트로더가 `%TEMP%\_MEI*`(약 200MB)를 지울 기회가 없었다.
- 2026-11-26 확인: `%TEMP%\_MEI*` 57개 11.31GB. 만든 시각은 11-20·11-24의 release·교대 검사와, `managed_launch`를
  쓴 임시 확인 실행(`exe_check`, 11-24 22:42~22:49)과 맞았다.

## 완료 조건

- [x] `data_env` 환경으로 띄운 실행은 합성 데이터 폴더 옆 `exe-temp-*`를 임시 자리로 쓰고 끝나면(실패해도) 지운다.
- [x] 지우지 못해도 검사 결과는 바뀌지 않고 경로를 알린다.
- [x] 데이터 단계·합성 데이터가 아닌 실행의 임시 자리는 그대로다.
- [x] 관련 자동 검사: `quick`.
- [x] 실제 EXE 교대 실행 뒤 C 임시 폴더에 새 `_MEI*`가 없다.
- [x] 통과한 시험의 `tmp_path`는 남지 않는다(`pytest.ini`, 11-27 추가).
- [x] `full` 통과(11-27).

## 결정과 진행

- 2026-11-26: 사용자 승인으로 남은 `_MEI*` 57개를 삭제했다. 삭제 전 사용 중 0, 일정·열쇠·백업 이름 파일 0,
  연결 폴더 0을 확인했다. C 남은 공간 26.8GB → 38.0GB.
- 2026-11-26: 폴더 지정은 호출부마다 넣지 않고 `data_env`(표시) + `managed_launch`(만들고 지움)에 두었다.
  검사 도구 밖 임시 확인 스크립트도 이 두 함수를 쓰면 함께 막힌다.
- 새 시험 4개 중 임시 자리를 바꾸는 3개는 고치기 전에 실패(시스템 임시 자리를 씀)함을 확인했다.

## 이어서: D 드라이브 시험 임시 파일(2026-11-27)

- 원인: `output/harness/*/pytest-tmp`가 약 274GB였다(정부대전 작업 폴더 218GB, main 56GB). 정부대전 시험이 게임
  자료를 시험마다 `copytree`하고, pytest 기본 설정은 통과한 시험의 `tmp_path`도 남긴다.
- 삭제(사용자 승인): 2026-11-25까지 실행의 `pytest-tmp`·`pytest-tmp-no-openssl`만. 요약·결과·로그·junit·dist·build는
  남긴다. 연결 폴더 0, 문서가 그 안 파일을 가리키는 곳 0, 삭제 직전 실행 중인 검사 0.
- 재발 방지: `pytest.ini`에 `tmp_path_retention_policy = failed`. 새 시험은 설정 전에 실패(통과한 시험의 파일이
  남음), 설정 뒤 `tests/test_verify.py` 89건 통과.

## 검증 증거

| 명령/범위 | 상태 | 실행 ID / 결과 경로 | 검사 입력·유의사항 |
|---|---|---|---|
| `pytest tests/test_release_smoke.py` | 41 통과·2 실패 | 직접 실행 | 실패 2건은 `test_upgrade_tooling_*`의 데이터 단계 30초 시간 초과. 다른 세션 시험·OCR 평가로 남은 메모리 1.4GB일 때였고, 고치지 않은 main에서도 같은 시험이 같은 이유로 1건 실패했다 |
| `exe_handoff_check.py` v4.9 → v5.0 → v4.9 | 통과 | `20261126-234656-24ac9ed9fe`(작업 폴더) | v5.0 EXE SHA `4b7bf878…`. C 임시 `_MEI*` 0 → 0, 검사 폴더 `exe-temp-*` 0 |
| `verify.py quick --tests` (release_smoke·verify·upgrade_notice·first_run·shortcut_dialogs) | 통과(346건) | `20261126-234800-5b5013ad62`(작업 폴더) | 앞서 시간 초과한 두 시험도 부하가 준 뒤 통과 |
| D 시험 임시 폴더 삭제(2026-11-27) | 완료 | 직접 실행 | 355개 모두 삭제·실패 0. D 남은 공간 118.7GB → 389.3GB. 11-26 이후 약 11.5GB는 남김 |
| `verify.py quick --tests` (정부대전 content·ending·opening) | 통과(548건) | `20261127-113704-6a5964bb09`(작업 폴더) | 남은 `pytest-tmp` 0MB. 같은 세 파일이 설정 전 `20261126-093706-f74490a4a4`(full)에서는 2,631MB |
| `verify.py full` | 중단(미완) | `20261127-130228-48ec6e5017`(작업 폴더) | 11-27 13:02 시작(main `a5c88a7` + 이 수정, 커밋 전). 약 25%까지 실패 표시 없이 가다가 사용자가 다른 작업 중이라 멈춤. 통과 근거가 아니며 `summary.md`는 `running`으로 남음 |
| `verify.py full` | 통과(9,518 통과·7 건너뜀·실패 0, 1,877초) | `20261127-152831-91d2cc7468`(작업 폴더) | main `e97949d` + 이 수정(커밋 전). 남은 `pytest-tmp` 13.9MB(그중 `ministry-fighter-pack0` 13.5MB), 설정 전 full `20261126-093706-f74490a4a4`는 3,882MB. 건너뜀 7건은 그 full과 같음(OpenSSL 차단 실행 전용 1, 휴먼명조 글꼴 없음 6). 끝난 뒤 C 임시 `_MEI*` 0 |
| `release` | 미실행 | | |

## 미해결과 인계

- 남은 문제 / 수동 확인: 다음 release 뒤 C 임시 폴더에 `_MEI*`가 없는지.
- 변경한 정본 문서: `docs/TESTING.md`.
- 다음 행동: `ministry-fighter` 브랜치에 main을 가져가기. 가져가기 전에는 정부대전 작업 폴더의 검사가 예전 동작이다.
- 2026-11-27 합치기: main이 `full` 때와 같은 `e97949d`여서 fast-forward로 합쳤다. 코드·설정 파일은 검사 시작 뒤
  바뀌지 않았고, 이후에 고친 것은 이 작업 기록뿐이다.
- 2026-11-27 `full` 전에 커밋 없이 이 작업 폴더를 `434e759`에서 main의 `a5c88a7`, 다시 `e97949d`(글자 따기 커밋
  3개)까지 앞으로 옮겼다. 겹친 파일은 `docs/TESTING.md` 하나였고, 수정 파일별 더한·뺀 줄 수는 전후가 같다.
- 커밋·main 합치기: 2026-11-27 사용자 승인. push·release: 수행하지 않음 / 별도 승인 범위

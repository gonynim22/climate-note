# 작업 기록: AGENTS.md 자동 읽기 한도 대응

작성일: 2026-11-18 (11월 17일 시작한 세션) / 상태: 완료

## 목표와 범위

- 목표: 자동 주입되는 AGENTS.md를 핵심 규칙과 작업별 안내로 줄이고 상세 계약을 주제별 문서로 이전한다.
- 변경 대상: AGENTS.md, docs/agent-guides/ 상세 지침, 이 작업 기록. main과 ministry-fighter worktree 각각 기존 내용을 기준으로 처리한다.
- 데이터 영향: 없음. 앱 소스·이미지·설정·DB·사용자 데이터·전역 Codex 설정을 변경하지 않는다.
- 시작 시 사용자 변경: 기존 미추적 파일과 worktree 고유 게임 규칙을 보존한다. 작업 전 상태와 AGENTS 원본을 실행 보고서 폴더에 저장했다.

## 완료 조건

- [x] 두 AGENTS.md와 보수적으로 합산한 전역+프로젝트 지침이 32KiB 이내
- [x] 기존 모든 실질 지침의 본문·링크 대상·worktree 차이 보존
- [x] 새 문서 안내와 상대 링크 확인, git diff --check 통과
- [x] 현재 결과의 summary.md·result.json·실행 ID 기록

## 결정과 진행

- 사용자 요청으로 핵심/상세 분리. 원문은 주제별 상세 지침에 옮기고 Markdown 상대 링크만 새 위치에 맞춘다. 상세 지침은 관련 작업 전에 읽어야 하는 유효한 계약이며 단순 보관본이 아니다.
- CLAUDE.md의 @AGENTS.md 연결은 유지한다. 상세 문서 전체를 매번 자동 주입하도록 만들지 않는다.

## 검증 증거

| 명령/범위 | 상태 | 실행 ID / 결과 경로 | 검사 입력·유의사항 |
|---|---|---|---|
| 문서 크기·본문 보존·링크·작업 폴더 차이·diff 확인 | 통과 | `agents-split-20261118-000102` / `D:\04_Project\GC\MyDesktopCalendar\output\harness\agents-split-20261118-000102\summary.md` | 492개 검사, 원문 본문214행·상대 링크 대상 보존, 기존/신규 끊긴 링크0개 |

## 미해결과 인계

- 2026-11-18 사용자 요청으로 AGENTS.md·연결된 상세 지침·이 기록만 로컬 커밋한다. 배포·push는 수행하지 않는다.

## 완료 결과

- 정부대전 작업 폴더(`ministry-fighter` 브랜치)의 AGENTS.md: 75,488 → 10,090 bytes. main 작업 폴더의 AGENTS.md: 72,835 → 9,055 bytes. 상세 지침은 [개발·빌드](../agent-guides/WORKFLOW.md), [데이터](../agent-guides/DATA.md), [UI](../agent-guides/UI.md), [미니앱](../agent-guides/MINI_APPS.md), [글자 따기](../agent-guides/SCREEN_TEXT.md), [저장소](../agent-guides/REPOSITORY.md)로 이전했다.
- 정부대전 브랜치에만 있던 [정부대전 상세 지침](../agent-guides/MINISTRY_FIGHTER.md), 게임 import·주머니6칸·일러스트 PNG 아이콘 예외를 그대로 보존했다. 2026-11-20 버전 관문에서 main을 브랜치로 합치며 두 판을 하나로 모았다.
- 전역+main+게임 worktree의 AGENTS.md를 보수적으로 합산해도 21,399 / 32,768 bytes다. 새 문서 모두 루트 안내표에 연결하고 관련 작업 전 읽도록 명시했다.
- 원문 전체의 본문은 보존했으며 제목·공백 배치와 Markdown 상대 경로만 조정했다. 기존 사용자 미추적 파일은 유지했다. CLAUDE.md·전역 지침·앱·게임 소스·이미지·사용자 데이터는 변경하지 않았다.
- 재검증 명령: `.\.venv\Scripts\python.exe -X utf8 "D:\04_Project\GC\MyDesktopCalendar\output\harness\agents-split-20261118-000102\verify_documents.py"`. 검증 입력 해시·줄별 이전표·작업 전 원본·실제 상세 결과는 같은 폴더의 `inputs.json`, `migration-map.json`, `*-AGENTS-before.md`, `result.json`에 있다.
- 미실행: 앱 테스트·빌드(문서 전용 변경), 새 Codex 세션 UI의 경고 재현(현재 세션을 재시작하지 않음). 다음 세션은 축소된 AGENTS.md를 읽는다. 앞으로 기능별 상세 수정은 관련 문서에서 하고 AGENTS.md에는 핵심과 안내만 남긴다.

## 커밋 전 확인 (2026-11-18)

- `agents-commit-20261118-003901` / `D:\04_Project\GC\MyDesktopCalendar\output\harness\agents-commit-20261118-003901\summary.md`: 329개 검사 통과. 앞선 492개 검사를 통과한 지침 내용의 SHA-256이 그대로임을 확인하고, 두 브랜치 HEAD의 원문·현재 상대 링크·스테이징 범위를 확인했다.
- 캐릭터 제작 기록과 이미지 등 다른 작업은 이 커밋에 포함하지 않는다. 앱 테스트·빌드는 문서 전용 변경이라 실행하지 않았다.

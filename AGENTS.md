# AGENTS.md

기후노트 개발 지침의 진입점입니다. `CLAUDE.md`는 이 파일을 불러옵니다. 아래에서 연결한 **작업별 상세 지침도 이 지침의 일부**이며, 해당 작업을 시작하기 전에 읽습니다. 전체 문서를 매번 일괄로 읽지는 않습니다.

앱 표시 버전·출시일·EXE 이름은 `src/app_info.py`, DB 버전은 `database.CURRENT_SCHEMA_VERSION`이 정본입니다. 현재 v5.0(정부대전 2026 포함, 출시일 2026. 11. 29.)은 로컬 검증본이고, 게시 버전은 v4.9입니다. 검증본 위치·실행 결과·보류 과제는 [릴리스 이력](docs/RELEASE_HISTORY.md)을 확인합니다.

## 작업 순서와 읽을 문서

1. 변경 대상과 사용자 데이터 영향을 확인하고 기존 사용자 변경을 보존한다.
2. 아래 표에서 해당하는 상세 지침과 정본 계약을 읽는다. 여러 영역을 건드리면 각각 읽는다.
3. 여러 단계 작업은 [작업 기록 양식](docs/templates/WORK_NOTE.md)으로 `docs/work/<날짜>-<주제>.md`를 만들어 목표·완료 조건·진행 상태를 남긴다. 작은 문구 수정에는 요구하지 않는다.
4. 관련 검사를 실행하고 실제 실행 ID와 `output/harness/<run-id>/summary.md`를 기록한다. 통과·실패·미실행·수동 미확인을 구분한다.
5. 검증 뒤 코드가 바뀌면 관련 검사를 다시 실행한다. 과거 테스트 수나 다른 입력의 보고서를 현재 통과 근거로 쓰지 않는다.

| 작업 | 먼저 읽을 상세 지침 | 함께 읽을 정본 계약 |
|---|---|---|
| 명령·소스 배치·빌드·의존성·검증 도구 | [개발·빌드·검증](docs/agent-guides/WORKFLOW.md) | [검증](docs/TESTING.md), [아키텍처](docs/ARCHITECTURE.md) |
| DB·암호화·백업·가져오기·종료 저장·일정 저장·PIN | [데이터와 저장 수명](docs/agent-guides/DATA.md) | [아키텍처](docs/ARCHITECTURE.md), [보안 코딩](docs/CODING_STANDARDS.md), [검증](docs/TESTING.md) |
| 캘린더·설정·위젯·폰트·아이콘·Win32·공휴일 테마·새 버전 알림 | [UI 상세 계약](docs/agent-guides/UI.md) | [UI 계약](docs/UI_PATTERNS.md), [아키텍처](docs/ARCHITECTURE.md), [검증](docs/TESTING.md) |
| 미니앱 주머니·단위·날짜·금액·파일 변환 | [미니앱 상세 계약](docs/agent-guides/MINI_APPS.md) | 해당 문서가 연결한 계산·변환 계약, [UI 계약](docs/UI_PATTERNS.md), [검증](docs/TESTING.md) |
| 화면 글자 따기·OCR·정확도·속도·메모리 | [글자 따기 상세 지침](docs/agent-guides/SCREEN_TEXT.md) | [글자 따기 계약](docs/SCREEN_TEXT.md), [검증](docs/TESTING.md) |
| 개인정보 가림(사진·PDF 자동 가림)·가림 모델 | [미니앱 상세 계약](docs/agent-guides/MINI_APPS.md) | [가림 계약](docs/REDACTION.md), [글자 따기 계약](docs/SCREEN_TEXT.md), [검증](docs/TESTING.md) |
| 커밋·push·배포·공개 자료·라이선스·기록 관리 | [저장소와 기록](docs/agent-guides/REPOSITORY.md) | [릴리스 이력](docs/RELEASE_HISTORY.md), 배포 변경이면 [검증](docs/TESTING.md) |
| 정부대전 2026·게임 저장·캐릭터·이미지 | [정부대전 상세 지침](docs/agent-guides/MINISTRY_FIGHTER.md) | [게임 계약](docs/MINISTRY_FIGHTER.md), [대표 일러스트 규칙](tools/ministry_fighter_art/reference/README.md), [검증](docs/TESTING.md) |

## 반드시 유지할 핵심 규칙

- **기존 사용자 데이터는 반드시 보존한다.** 스키마 변경은 멱등한 `ALTER TABLE ... ADD COLUMN`과 버전 승격만 허용하고 DROP/RECREATE를 하지 않는다. 기존 설정 키는 삭제하지 않고 새 키에 기본값 fallback을 둔다. 데이터 변경 기능에는 왕복 검증이 필요하다.
- 보안 점검 지적이라도 키 파생(`security.py`)·암호문·스키마를 바꿔야 없어지는 것은 고치지 않고 소명한다. 승인된 암호화 변경에도 기존 데이터 복호화·재암호화 경로가 필요하며 자동 삭제는 금지다.
- 시작 전 read-only 건강 검사와 보호백업에 실패하면 원본을 유지하고 시작을 중단한다. 암호문이 있는 데이터셋의 salt를 새로 만들지 않는다. 자동백업은 WAL-safe snapshot·원본 salt·검증 manifest를 포함하고 보호본은 회전 삭제하지 않는다.
- 종료·가져오기·내보내기·초기화·스티키 보기 전환은 최신 원본 저장 성공 뒤 진행한다. `large`에서는 미니 패널이 최신 원본이다. 저장 실패 때 작업을 보류하고, 초기화 중 폐기한 객체가 새 DB에 쓰지 않게 한다. Import는 사전검증과 한 트랜잭션 병합을 지킨다.
- PIN 잠금·숨김·트레이·폐기 때 보조 창·팝업·예약 포커스·비동기 작업을 정리한다. 표시 개선 때문에 일정의 canonical 색 3슬롯·이모지 접두·체크박스 표식·암호화 HTML·저장 좌표를 일괄 변환하지 않는다.
- 런타임은 기본 오프라인이다. 설정에서 인터넷 접속을 켠 경우와 AI 법령검색·업데이트 안내의 브라우저 URL 열기 예외만 기존 계약대로 유지한다. `wmux`는 사용하지 않는다.
- DB 연결은 `database._connection()`, 파일은 `with open`, 민감 본문 암호화는 `security.py`를 사용한다. `bare except`와 이유·처리 없는 `except/pass`는 금지다. 무작위 선택은 `secrets.choice`를 쓰고, 점검 대상 코드에 `random` import와 문자열 변수·상수 이름 끝 `ip`를 쓰지 않는다.
- 앱 모듈은 패키지가 아닌 `src/`에 두고 `import database`처럼 가져온다(`src.` 접두 금지). 리소스는 `app_paths.resource_root()`로 찾는다. 경로 주입 위치와 배포 제외는 [개발·빌드 지침](docs/agent-guides/WORKFLOW.md)을 따른다.
- 앱이 import하는 모듈을 `build.spec`의 excludes에 넣지 않는다. 배포 EXE에는 Python용 OpenSSL이 없으므로 앱 코드에서 `ssl`, `hashlib.pbkdf2_hmac`·`scrypt`·`new`를 쓰지 않는다. 엔진 import 변경은 `release`, EXE 구성 변경·버전 마무리는 이전 EXE와 `tools/exe_handoff_check.py` 교대 검증까지 수행한다.
- UI 표시만 바꾸는 기능은 저장값을 바꾸지 않는다. 공휴일은 `holidays.KOREAN_HOLIDAYS` 자료만 사용하고 임의 계산하지 않으며 갱신은 `fetch_data.py` 계약을 따른다. Win+D는 일시 topmost pulse 후 non-topmost 복귀를 유지하고 영구 topmost·WorkerW/SetParent 재부모화를 하지 않는다.
- 테스트·EXE 검증은 실행별 합성 데이터 폴더에서만 한다. 실사용 AppData·DB·salt와 기존 실행 중인 앱을 검사·정리 대상으로 쓰지 않는다.
- 정부대전은 선택형 `ministry_fighter/`와 등록 한 줄로 연결하고 일정 DB·Export·salt·설정 키를 바꾸지 않는다. 게임 저장은 별도 JSON이며 데이터 초기화가 성공한 뒤에만 게임을 폐기·정리한다. 게임의 import와 엔딩 WebP 플러그인을 배포에서 누락하지 않는다.
- 정부대전 이미지 작업 전 대표 일러스트 규칙을 읽고 등장 캐릭터의 기준 그림을 직접 본다. 의상·색·머리·장비·안경류·성별·나이를 유지하고 기준 변경은 사용자 승인 뒤에 한다. 약3.5등신과 단정함을 지킨다. 게임 아이콘은 승인된 기획처 일러스트 PNG이며 일반 미니앱의 SVG·비트맵 금지 규칙에서 제외된다.

## 기본 명령과 검증 선택

프로젝트 루트 PowerShell에서 같은 Python 3.13 가상환경을 사용한다.

```powershell
.\.venv\Scripts\python.exe tools/verify.py doctor
.\.venv\Scripts\python.exe tools/verify.py quick --tests <관련 테스트 파일>
.\.venv\Scripts\python.exe tools/verify.py data
.\.venv\Scripts\python.exe tools/verify.py full
.\.venv\Scripts\python.exe tools/verify.py release
```

- UI 변경: 관련 `quick`; 데이터·스티키 저장 변경: `data`; 공용 실행기·테스트 격리 변경: `full`; 배포 산출물: `release`. `full`의 하위 검사를 중복 실행하지 않는다.
- 문서만 변경했다면 링크·사실·지침 유실을 확인한다. 자동 검사 통과는 배포 승인이 아니다. Win+D·혼합 DPI·KVM·최종 UI 확인은 수동 확인과 구분한다.
- `release`와 일반 빌드는 PowerShell에서 실행한다. 일반 빌드는 `.\.venv\Scripts\python.exe build_app.py` 또는 `build.bat`, 앱 실행은 `python main.py`다. 환경 불일치·빌드 실패는 비영 종료한다.
- 의존성은 같은 가상환경에서 `pip install -r requirements-lock.txt`로 맞춘다. lock을 임의로 갱신하지 않으며 업그레이드는 lock·전체 검증·EXE 재빌드·검증 스냅샷을 함께 처리한다.

## 저장소·자료·지침 관리

- `main`이 정본이고 GitLab `origin`이 먼저, GitHub `github`는 공개 미러다. push 요청은 두 곳을 뜻하되 GitLab 성공 뒤 동일 커밋·태그만 GitHub에 올린다(공공 GitLab 점검 중에만 사용자 결정으로 GitHub 먼저 올린다. 재개되면 같은 커밋·태그로 맞추고 GitLab이 다시 메인이다). 점검 중 외부인이 받는 곳은 GitHub Releases다. 동시 세션의 다른 커밋이 섞였으면 먼저 사용자에게 확인한다. 자세한 명령·재시도 규칙은 [저장소 지침](docs/agent-guides/REPOSITORY.md)을 따른다.
- **`archive/local-v3.5`는 절대 push하지 않는다. `git push --all`·`git push --mirror`는 금지다.** 내부 `security/` 자료와 빌드 EXE는 커밋하지 않는다. GitHub 웹 업로드·직접 편집 커밋을 하지 않는다. Release 게시(GitLab·GitHub)는 사용자가 직접 한다.
- `desgn_claude/`는 탐색·검색·분석에서 제외하고 사용자가 명시적으로 요청하기 전에는 내부를 읽지 않는다. 과거 계획·완료 기록·`output/`을 초기 파악용으로 일괄 읽지 않는다.
- 버전별 검증·EXE 해시·실행 ID·과거 경위는 [릴리스 이력](docs/RELEASE_HISTORY.md)과 작업 기록에 남긴다. 라이선스·SBOM·PySide6/Qt 조건·서명·회사 PC 실기 확인 등 보류 과제를 증빙 없이 완료 처리하거나 삭제하지 않는다.
- 이 파일은 핵심 규칙과 작업별 안내만 유지한다. 기능별 상세 계약·수정 이력은 해당 정본 문서와 `docs/agent-guides/`에 기록하고 안내 링크를 갱신한다. Codex 자동 읽기 기본 합산 한도 32KiB를 넘기지 않도록 크기를 확인한다. 상세 문서를 전부 자동 포함하는 지시를 추가하지 않는다.

# 개발 절차·빌드·검증 상세 지침

[AGENTS.md](../../AGENTS.md)에서 연결하는 유효한 상세 지침입니다. 해당 작업 전에 이 문서와 [검증](../TESTING.md), [아키텍처](../ARCHITECTURE.md)을 읽습니다.

기존 AGENTS.md의 해당 본문과 이력을 옮겼으며 Markdown 상대 링크만 새 위치에 맞췄습니다. 옮긴 본문의 “이 파일”은 AGENTS.md를 뜻합니다. 코드로 표시한 파일 경로는 저장소 루트 기준입니다. 과거 버전 표기는 당시 계약을 설명하며 현재 버전은 AGENTS.md의 정본을 따릅니다. 이 문서는 보관용 사본이 아니라 해당 분야의 유지·수정 대상입니다.

기후노트 개발 지침의 정본입니다. `CLAUDE.md`는 이 파일의 안내 포인터입니다.

앱 표시 버전·출시일·EXE 이름은 `src/app_info.py`, DB 버전은 `database.CURRENT_SCHEMA_VERSION`을 기준으로 합니다.

1. 변경할 파일과 사용자 데이터에 미치는 영향을 확인한다. 기존 사용자 변경은 보존한다.

2. 아래 표의 관련 문서를 읽는다. 상세 계약도 이 지침의 일부이며 영구 결정은 해당 정본 문서에 반영한다.

3. 여러 단계 작업은 [작업 기록 양식](../../docs/templates/WORK_NOTE.md)을 `docs/work/<날짜>-<주제>.md`로 만들어 목표·완료 조건·진행 상태를 기록한다. 작은 문구 수정에는 요구하지 않는다.

4. 작업에 맞는 하네스 명령으로 검증한다. 실패·미실행·수동 확인을 구분하고, 실제 결과의 `summary.md`와 실행 ID를 남긴다.

5. 검증 뒤 코드가 바뀌면 관련 검사를 다시 실행한다. 과거 테스트 수나 다른 입력의 보고서를 현재 통과 근거로 쓰지 않는다.

| 작업 | 먼저 읽을 문서 |
|---|---|
| DB·암호화·백업·가져오기·종료 저장 | [아키텍처와 데이터 계약](../../docs/ARCHITECTURE.md), [보안 코딩](../../docs/CODING_STANDARDS.md), [검증](../../docs/TESTING.md) |
| 캘린더·설정·위젯·폰트·Win32 | [UI 계약](../../docs/UI_PATTERNS.md), [아키텍처](../../docs/ARCHITECTURE.md), [검증](../../docs/TESTING.md) |
| 빌드·리소스·의존성·배포 | [검증](../../docs/TESTING.md), [아키텍처](../../docs/ARCHITECTURE.md), [릴리스 이력과 보류 과제](../../docs/RELEASE_HISTORY.md) |
| 개발 도구·테스트 격리 | [검증](../../docs/TESTING.md) |

프로젝트 루트 PowerShell에서 같은 Python 3.13 가상환경을 사용한다.

```powershell
.\.venv\Scripts\python.exe tools/verify.py doctor
.\.venv\Scripts\python.exe tools/verify.py quick
.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_ui_sticky.py tests/test_ui_sticky_panel.py
.\.venv\Scripts\python.exe tools/verify.py data
.\.venv\Scripts\python.exe tools/verify.py full
.\.venv\Scripts\python.exe tools/verify.py release
```

- UI 변경은 `quick --tests <관련 파일>`, 데이터·스티키 저장 변경은 `data`, 공용 실행기·테스트 격리 변경은 `full`로 검증한다. 배포 산출물은 `release`로 검증한다.

- `full`에 하위 검사를 중복 실행하지 않는다. 문서만 고쳤으면 링크·사실·지침 유실을 확인한다.

- 출력은 `output/harness/<run-id>/`에 보존한다. 자동 검사 통과는 배포 승인이 아니다. Win+D·혼합 DPI·KVM·최종 UI 확인은 [수동 검사](../../docs/TESTING.md)에 남긴다.

- 앱 실행은 `python main.py`, 일반 빌드는 `.\.venv\Scripts\python.exe build_app.py` 또는 `build.bat`, 직접 전체 검사는 `python -m pytest tests -q`도 지원한다. 의존성 재현은 같은 가상환경에서 `pip install -r requirements-lock.txt`로 한다. 하네스와 일반 빌드는 패키지를 자동 설치하거나 lock을 갱신하지 않는다.

- `build.bat`은 작업 디렉터리와 무관하게 프로젝트 `.venv` Python을 실행한다. `build_app.py`는 `tools.verify.doctor()` 사전검사 후 같은 인터프리터의 PyInstaller를 `--clean`으로 실행하며, 환경 불일치·빌드 실패는 비영 종료한다. 전역 Python이나 이전 빌드 캐시의 구형 Qt가 다시 포함되지 않도록 이 경로를 유지한다.

- 앱 코드(`src/`·`screen_text/`·`ministry_fighter/`)가 import하는 모듈은 `build.spec`의 excludes에 넣지 않는다. 빼면 빌드는 성공하고 EXE에서만 그 기능이 멈춘다(2026-11-09 속도 개선이 글자 따기 엔진에 들인 `concurrent.futures`를 excludes가 빼서 EXE의 글자 따기가 '인식 모듈 불러오기 실패'가 됐고, `release` 격리 실행이 잡았다). `tests/test_packaging.py`가 두 폴더의 import와 excludes가 겹치지 않음을 확인한다. 소스 실행·pytest만으로는 보이지 않으므로 엔진 import를 바꾼 작업은 `release`까지 돌린다.

- 배포 EXE에는 Python용 OpenSSL이 없다(v4.9, 2026-11-10 기관 바이너리 검사의 보완 조치). `build.spec`이 `ssl`·`_ssl`·`_hashlib`를 빼고 `build_app.without_openssl`이 `libcrypto-3.dll`·`libssl-3.dll`·`_ssl.pyd`·`_hashlib.pyd`와 Qt의 `qopensslbackend.dll`(안에 OpenSSL 버전 표시가 UTF-16으로 있다), Git Bash에서 섞여 드는 `-x64` 이름을 묶음에서 거른다. 앱 코드(`src/`·`screen_text/`)에서 `ssl`과 `hashlib.pbkdf2_hmac`·`scrypt`·`new`를 쓰지 않는다. 쓰면 소스 실행·pytest는 통과하고 EXE에서만 깨진다(`hashlib.sha256`은 Python 내장 구현이 같은 값을 낸다). `tests/test_packaging.py`가 막고, `release`의 `openssl_check`가 이번 EXE의 파일과 버전 표시(ASCII·UTF-16)를 직접 확인한다(UPX로 압축돼 볼 수 없는 파일이 있으면 실패). 버전 표시는 본문 암호화를 맡는 `cryptography`의 `_rust.pyd`만 가질 수 있다. `data`·`release`는 데이터 검사를 OpenSSL을 막은 프로세스(`tools/run_without_openssl.py`)로 한 번 더 돌리고, `tests/test_openssl_free.py`의 열쇠 재료·백업 해시 고정 값은 고치지 않는다. EXE 구성이 바뀌는 작업은 `tools/exe_handoff_check.py`로 이전 배포 EXE와 교대 실행해 서로의 데이터를 읽는지 본다. 설계는 [EXE에서 Python용 OpenSSL 빼기 설계](../../docs/superpowers/specs/2026-11-10-openssl-free-exe-design.md), 증거는 [작업 기록](../../docs/work/2026-11-10-openssl-free-exe.md)을 따른다.

- 용량 줄이기(2026-11-29 전수 조사): `build_app.py`의 세 목록이 EXE에서 약 17.7MB를 뺀다. `UNUSED_QT_BINARIES`는 Qt 가상 키보드 플러그인과 그것만 끌어오는 DLL 8개(`Qt6Quick`·`Qt6Qml` 계열·`Qt6OpenGL`)와 소프트웨어 OpenGL `opengl32sw.dll`(앱은 OpenGL을 쓰지 않는다. 조사에서 판정이 갈렸고 2026-11-29 사용자가 빼기로 정했다. 앱에 OpenGL 화면(`QOpenGLWidget` 등)을 들이게 되면 이 줄을 되돌린다), `without_unused_datas`는 실행 중 읽지 않는 `icon/` 사본과 한·영 밖의 Qt 번역, `UNUSED_MODULE_EXCLUDES`는 numpy의 `random`·`fft`·`f2py`·`polynomial`·`testing`·`matlib`, Windows 이벤트 로그·메일·FTP 모듈, 다른 OS용 구현이다. 앱 코드에서 `np.random`·`np.fft`처럼 뺀 numpy 묶음을 쓰지 않는다(쓰면 소스 실행·pytest는 되고 EXE에서만 깨진다. `tests/test_packaging.py`가 import 문과 `np.<묶음>` 속성 사용을 막는다). 실행 중 읽는 `icon/` 파일을 늘리면 `RUNTIME_ICON_FILES`에 넣는다. Claude·Codex 독립 조사에서 판정이 갈린 그림 형식 5개·TLS 플러그인·화면 플러그인(`qdirect2d` 등)과, 작업 프로세스가 쓰는 `qoffscreen.dll`·PDF 읽기(`Qt6Pdf`·`qpdf`)·`numpy.ma`는 빼지 않았다. 근거는 [전수 조사 기록](../../docs/work/2026-11-29-size-audit-independent.md)을 따른다.

- `release`와 일반 빌드는 PowerShell에서 실행한다. Git Bash에서 실행하면 PyInstaller가 PATH의 `C:\Program Files\Git\mingw64\bin` OpenSSL DLL(`libcrypto-3-x64.dll`·`libssl-3-x64.dll`)을 EXE에 포함한다(2026-09-28 v3.8c 첫 release에서 확인). EXE 확인 때 `build/build/Analysis-00.toc`의 BINARY 원본 경로와 직전 release 대비 크기를 대조한다. 테스트 프로필(quick/data/full)은 Git Bash에서 실행해도 된다.

- 소스 배치(v4.5a): 앱 모듈은 패키지가 아닌 `src/`에 두고 루트에는 진입 스크립트 `main.py`·`build_app.py`·`fetch_data.py`만 둔다. 새 앱 모듈도 `src/`에 만들고 `import database`처럼 이름으로 import하며 `src.` 접두는 쓰지 않는다. `src` 경로는 `main.py` 맨 위(frozen 제외)·`tests/conftest.py`·`build.spec`·`build_app.py`·`tools/screen_text_lab/__init__.py`에서만 넣는다. 리소스는 `app_paths.resource_root()`로 찾고 `__file__` 경로를 늘리지 않는다. 일반 빌드는 앱 모듈이 빠진 EXE도 성공으로 끝내므로 배포 EXE는 release로 만든다. 상세는 [아키텍처](../../docs/ARCHITECTURE.md)·[검증](../../docs/TESTING.md)·[작업 기록](../../docs/work/2026-11-01-v4.5a-src-layout.md)을 따른다.

- 공휴일 데이터는 추적 중인 `holidays.py`를 사용하고 `fetch_data.py`의 실제 API 데이터로만 갱신한다. 임의 계산 금지. `release`는 시작할 때 공휴일만 다시 받아 추가는 자동 반영하고, 삭제·이름 변경은 멈춘다(수동 `python fetch_data.py`가 그 변경을 받아들이는 경로). 일부만 발표된 새 연도는 제외한다. API 키(`LUNAR_API_KEY`)는 release 공휴일 단계와 수동 `fetch_data.py`에서만 쓰고, pytest·빌드·EXE에는 넘기지 않는다.

- 소스 화면과 사용자 EXE의 이모지 렌더가 다르면 UI를 다시 수정하기 전에 실제 EXE의 SHA-256과 포함된 Qt DLL 버전·해시를 검증 환경과 대조한다. 표시 버전이나 소스 캡처만으로 수정 포함 여부를 판단하지 않는다. EXE 확인도 합성 데이터에서 수행한다.

- 테스트/EXE 검증은 실행별 합성 데이터 폴더에서만 수행한다. 실사용 AppData·DB·salt 또는 기존 실행 중인 앱을 검사·정리 대상으로 쓰지 않는다. hover를 합성해 보는 시험은 창을 `WA_DontShowOnScreen`으로 띄운다(실제 커서가 창 위에 있으면 진짜 Enter가 들어와 결과가 커서 위치에 흔들린다, 2026-11-04 release 실패).

- **환경 드리프트 시 실패하는 검사**: `tests/test_packaging.py::test_requirements_lock_matches_verified_direct_dependencies`. `requirements-lock.txt`는 v3.5 기준에서 v3.7 컬러 이모지 수정용 Qt 계열 4개를 6.11.2로 갱신했고, 2026-10-05 push 보안 검사 1단계에서 `defusedxml`을 추가하고 EXE에 들어가지 않는 pillow·Pygments·pytest·python-dotenv·setuptools를 취약점 해소 최소 버전으로 올린 환경 기록이다. 같은 날 2단계에서 `cryptography`만 50.0.0으로 갱신했으며, 46.0.4 고정 벡터·DB/백업/PIN 파일의 양방향 호환 검증과 EXE 전수 대조는 [2단계 기록](../../docs/work/2026-10-05-push-security-scan-step2.md)을 따른다. 검증 근거는 [글리프 잘림 작업 기록](../../docs/work/2026-09-10-schedule-emoji-glyph-clipping.md)과 [보안 검사 1단계 기록](../../docs/work/2026-10-05-push-security-scan-step1.md)에 남긴다. 2026-10-08 화면 글자 따기에서 `onnxruntime==1.30.0`(하위 `flatbuffers`·`protobuf`)을 직접 의존성으로 추가했다(로컬 OSV 0건, [작업 기록](../../docs/work/2026-10-08-screen-text-capture.md)). 2026-10-21 push 보안 검사 거절(OSV)로 EXE 미포함 하위 패키지 `pillow`만 12.3.0→13.0.0으로 갱신했다([v4.4 최종 빌드 기록](../../docs/work/2026-10-21-v4.4-release.md)). 2026-10-24 push 전 로컬 OSV 1건(Low)으로 EXE 미포함 빌드 도구 `setuptools`만 83.0.0→84.1.0으로 갱신했다(`build.spec` 제외 목록, [v4.4a 기록](../../docs/work/2026-10-24-desktop-click-flicker.md)). 2026-11-09 push 보안 검사의 OSV가 deps.dev에서 pywin32 의존성 자료를 받지 못해(모든 버전 404) 종료 코드 127로 거절해, 두 requirements 파일의 pywin32 줄에 `; sys_platform == "win32"` 표시만 붙였다(버전·설치 집합·EXE 같음, `pywin32==311`은 계속 취약점 대조에 든다). 하네스 `doctor`와 `test_packaging.py`는 `;` 뒤를 버전으로 읽지 않고, `pip freeze`로 lock을 다시 만들면 표시가 빠지므로 `test_pywin32_lines_carry_windows_only_marker`가 막는다. push 전 로컬 OSV는 결과 문구가 아니라 종료 코드 0까지 본다([기록](../../docs/work/2026-11-09-push-osv-pywin32-marker.md)). 로컬 venv 버전이 lock과 다르면 실패하며 lock을 임의로 갱신하지 않는다. 의존성 업그레이드는 lock 갱신 + 전체 재검증 + EXE 재빌드 + 검증 스냅샷 갱신을 한 묶음으로 처리한다. `pip install -r requirements-lock.txt`로 맞추면 통과한다.

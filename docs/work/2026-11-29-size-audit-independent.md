# 작업 기록: 용량 줄이기 전수 조사(Claude·Codex 독립 조사 뒤 비교)

작성일: 2026-11-29 / 상태: 조사 끝, 동의분 + `opengl32sw.dll` 적용·release·교대 실행 통과(EXE 100.3MB, 수동 확인 남음)

## 목표와 범위

- 목표: 기능·모양·성능은 그대로 두고 없어도 되는 것을 전부 찾는다. EXE 내용물과 프로젝트 코드 둘 다. 사용자 지시로 Claude와 Codex가 나누지 않고 **각자 전체를 독립으로** 조사한 뒤 비교했다.
- 대상: `dist/기후노트_v5.0.exe` 117,979,259바이트(SHA-256 앞 421C3139, 내용물 761개), 현재 작업 트리의 앱 코드 130파일.
- 데이터 영향: 없음. **코드·빌드 설정·자료를 하나도 고치지 않았다.** 실사용 AppData·DB·salt, 실행 중인 앱은 건드리지 않았다.
- 산출물: `output/size-audit-independent-20261129/`의 `claude-result.md`(Codex 결과를 보기 전에 고정), `codex-result.md`(gpt-6.2-astra · ultra · read-only), `codex-request.md`.

## 비교 결과

크기는 EXE 안 압축 크기다.

### 둘 다 뺄 수 있다고 본 것 — 약 9.9MB

| 항목 | 크기 | 비고 |
|---|---:|---|
| Qt 가상 키보드와 그것만 끌어오는 DLL 8개(`Qt6Quick`·`Qt6Qml`·`Qt6QmlModels`·`Qt6OpenGL`·`Qt6VirtualKeyboard`·`Qt6QmlMeta`·`Qt6QmlWorkerScript`·`qtvirtualkeyboardplugin`) | 6,085,935 | 두 쪽 모두 PE import로 같은 결론. Claude는 Qt 창을 띄워 안 올라오는 것도 확인 |
| Qt 번역(`PySide6/translations`) | 1,936,459 | 읽는 코드 0건. Codex는 한·영 6개(54K)를 남기는 계산(1,881,955) |
| numpy의 안 쓰는 하위 모듈(`random`·`fft`·`f2py`·`polynomial`·`testing`·`matlib` 등) | 약 1,390,000 | import 뒤 안 올라옴(Claude 실행 확인). `numpy.ma`는 `np.median`이 올리므로 남김(양쪽 일치) |
| `icon/` 사본 6개 | 227,241 | 런타임은 `icon_fixed_32.ico`만 읽음 |
| Windows 이벤트 로그 경로(`winerror`·`win32evtlog`·`win32evtlogutil`) | 151,076 | Codex가 찾음. Claude 확인: 앱 사용 0건, `logging.handlers`의 이벤트 로그 핸들러만 끌어옴 |
| 다른 OS용 모듈·`smtplib`·`ftplib`·`sqlite3.__main__`·`colorthief`·`concurrent.futures.process` 등 소형 | 약 120,000 | Codex가 찾음. 하나씩 실행 확인 필요 |

### 판정이 갈린 것

| 항목 | 크기 | Claude | Codex | 정리 |
|---|---:|---|---|---|
| `PySide6/opengl32sw.dll` | 7,660,525 | 빼도 됨 | 회사 PC·원격에서 확인 뒤 | 끌어오는 DLL 0개, 앱 OpenGL 사용 0건, Qt 창에서 시스템 `opengl32.dll`조차 안 올라옴 → OpenGL을 아예 안 쓰므로 대체용 DLL도 필요 없다는 게 Claude 판단. Codex는 `qwindows.dll` 안에 파일명 문자열이 있다는 점을 들었다. **빼고 업무 PC에서 한 번 확인**으로 정리 |
| `qdirect2d`·`qminimal`·`qtuiotouchplugin` | 534,839 | 빼도 됨 | 확인 필요 | 실행 인자로 `-platform direct2d`를 주는 경우만 달라짐. 앱은 그렇게 띄우지 않는다 |
| `qoffscreen.dll` | 47,727 | **빼면 안 됨** | 뺄 후보 | Codex 오류. 변환·가림 작업 프로세스가 `-platform offscreen`으로 뜬다(`src/file_conversion_worker.py:49`, `redaction/worker.py:105`) |
| TLS 2개·네트워크 상태 플러그인 | 190,825 | 가능성 높음 | 확인 필요 | 앱의 Qt 네트워크 사용은 로컬 통로(`QLocalServer`)뿐 |
| 그림 형식 5개(`qtiff`·`qicns`·`qgif`·`qtga`·`qwbmp`) | 259,532 | 가능성 높음 → 확인 필요로 낮춤 | 확인 필요 | 스티키가 붙여넣기를 Qt에 맡겨, 붙여 넣은 HTML 속 그림이 이 형식이면 달라질 수 있다(Codex 지적이 맞음) |

### Codex만 찾은 것

- 게임 시트의 같은 그림 칸 합치기 952,122바이트: Claude가 시트 46장을 잘라 세어 보니 5,752칸 중 3,104칸(54%)이 같은 그림이었다(중복은 사실). 줄어드는 양은 Codex 측정값. 게임 포장기와 시트 검사(`tests/test_ministry_fighter_pack.py:188`)를 바꿔야 한다.
- qfluentwidgets 내장 PNG 73개 348,852바이트: 라이브러리 자원 모듈을 빌드 때 바꿔 끼우는 방식이라 **권하지 않음**(남의 라이브러리 내용을 고친 배포가 됨).
- Pretendard 4개를 TTC 한 파일로 묶기 113,142바이트, PNG 3장 무손실 재압축 26,054바이트: 소액, 확인 필요.

### Claude만 확인한 것

- 게임 그림을 '투명 화소 색 버리기'로 다시 묶어도 12,118바이트(0.09%)만 준다 → 그림 압축 자체는 여지 없음.
- 일반 Qt 위젯 창에서 실제로 올라오는 DLL 목록(가상 키보드·QML·OpenGL·TLS·PDF·그림 형식 플러그인 안 올라옴).

### 빼면 안 되는 것(양쪽 일치)

모델 4개(21.6MB), `onnxruntime` 확장, OpenBLAS, `numpy.ma`, `Qt6Pdf`+`qpdf`, `Qt6Network`, `cryptography`, Pretendard 4굵기와 Font Awesome(사용자 입력 글자·옛 스티키 서식), 게임 장면 자료, 공휴일 자료 89개, 고지·라이선스, 옛 설정 키·옛 암호문 복호화 경로.

### 줄였을 때 크기

| 범위 | 줄어드는 양 | EXE |
|---|---:|---:|
| 둘 다 동의한 것만 | 약 9.9MB | 약 108MB |
| + `opengl32sw`·화면 플러그인 3개·TLS | 약 18.3MB | 약 99.7MB |
| + 게임 시트 중복 칸 합치기 | 약 19.2MB | 약 98.7MB |

그 아래로는 기능을 빼지 않고는 못 내려간다. 남는 것은 모델 21.6MB, 게임 자료 약 19MB, 필수 Qt 약 22MB, 추론 엔진 6.8MB, numpy 약 7.5MB, 글꼴 4.9MB 등이다.

## 프로젝트 코드의 불필요한 요소(용량 영향은 수 KB — 사실상 0)

양쪽이 같은 목록을 냈다. 통째로 안 쓰는 모듈은 없다(130개 모두 `main.py`에서 이어짐).

- 아무도 안 부르는 것: `database.get_all_schedule_dates`(`src/database.py:1066`), `StickyNoteWindow.show_window`(`src/ui_sticky.py:1301`), 상수 `INPUT_BORDER`(`src/ui_settings.py:54`)·`SCOPES`(`src/money_notation.py:109`)·`HUD_INK`(`ministry_fighter/render.py:30`), `ColorPickerPopup`(`src/ui_sticky.py:185`, "하위 호환" 주석).
- 쓰고 다시 안 읽는 속성(Codex): `src/ui_main.py:661 self._day`, `src/ui_sticky.py:1189 self._text_color`, `src/ui_settings.py:292 self.slot_index`, `src/ui_document_converter.py:488 self.content_layout`.
- 안 쓰는 import: `src/database.py:13 timedelta`, `src/security.py:10 datetime`, `src/file_conversion.py:9 QColor`, `src/ui_dday.py:2,11`, `src/ui_dday_panel.py:6 QSize`, `src/ui_main.py:20,402`, `src/ui_search.py:2,9`, `src/ui_settings.py:3,24`, `src/holidays.py:3 date`, `ministry_fighter/ending_scenes.py:28 _ease`, `ministry_fighter/render.py:25`의 `TEXT_*` 5개(Claude만).
- 시험에서만 부르는 것: `database.get_all_schedule_date_colors`·`get_all_schedule_date_counts`·`get_schedules_for_month`·`get_memo`·`save_memo`·`get_focus_sessions`·`optimize_database`, `render.reset_game_family` 등. 지우면 시험 계약이 바뀐다.
- 같은 구현이 두 군데(Codex): `_sha256`(`redaction/detect.py:405`, `screen_text/engine.py:120`), `show_near`·`hide_owned_popups`·`eventFilter`(`src/ui_date_time_calculator.py:686`, `src/ui_money_notation.py:560`). 둘 다 실제로 쓰여 정리 대상일 뿐 용량과 무관.
- 남겨야 하는 것: 옛 설정 키(`SETTING_DESKTOP_MODE` 등)와 fallback, 옛 암호문 복호화 — 데이터 보존 규칙.

## 적용(2026-11-29 밤, 사용자 결정 '동의분만 적용')

- 뺀 것: 위 "둘 다 뺄 수 있다고 본 것" 표 그대로. Qt 번역은 Codex 쪽 계산대로 한·영 6개를 남겼다.
- 남긴 것: `opengl32sw.dll`, `qdirect2d`·`qminimal`·`qtuiotouchplugin`, TLS·네트워크 상태 플러그인, 그림 형식 5개, 게임 시트 중복 칸, 프로젝트 코드의 안 쓰는 함수·import(용량과 무관해 건드리지 않음).
- 바꾼 파일: `build_app.py`(`UNUSED_QT_BINARIES`·`RUNTIME_ICON_FILES`·`KEPT_QT_TRANSLATION_SUFFIXES`·`UNUSED_MODULE_EXCLUDES`, `without_unused_qt`·`without_unused_datas`), `build.spec`(세 곳에서 부름), `tools/verify.py`(`bundle_check`가 뺀 Qt 파일을 건너뛰고 EXE에 남아 있으면 실패), `tests/test_packaging.py`(시험 7개), `tests/test_verify.py`(시험 2개), `docs/agent-guides/WORKFLOW.md`, `docs/RELEASE_HISTORY.md`.
- 다시 못 생기게 막은 것: 앱 코드가 뺀 모듈을 import하거나 `np.random`처럼 뺀 numpy 묶음을 속성으로 부르면 `test_packaging.py`가 실패한다. 실행 중 읽는 아이콘이 `main.py`에 있는지도 본다.
- 결과: EXE 118,017,357 → **107,943,112바이트(10,074,245 줄어듦)**, 내용물 761 → 637개, SHA-256 `DC9A7044…`. 루트 `dist/`에 두고 직전 EXE는 `output/archive/dist-v5.0-20261129-472C7577/`에 보관.
- 경위: 첫 release `20261129-193319-079143678a`는 pytest·빌드 통과 뒤 `bundle_check`의 `KeyError: 'pyside6/qt6virtualkeyboard.dll'`로 멈췄다(묶기 전 목록의 Qt DLL을 전부 EXE에서 찾던 가정). 검사를 고친 뒤 그 EXE를 고친 검사와 격리 실행 8장면으로 먼저 점검하고(통과) release를 처음부터 다시 돌렸다.

## 검증 증거

| 명령/범위 | 상태 | 결과 경로 | 유의사항 |
|---|---|---|---|
| PowerShell `tools/verify.py release` | 통과 | `output/harness/20261129-200122-90d0cec88b/summary.md` | pytest 10,506개(10,499 통과·7 건너뜀), 묶음 검사, 격리 실행 8장면. 입력은 `1843844` 위 미커밋 변경 |
| 교대 실행: 직전 v5.0(`472C7577`) ↔ 줄인 EXE | 통과 | `output/harness/20261129-202817-fead3b2d2f/` | 이전 → 이번 → 이전 |
| 교대 실행: 게시된 v4.9(`79C6C9FA`) ↔ 줄인 EXE | 통과 | `output/harness/20261129-203058-d3ff8a185b/` | 이전 → 이번 → 이전 |
| 수동 확인(한글 입력, 실제 화면, 업무 PC) | 미확인 | — | 가상 키보드 묶음을 뺐으므로 한글 조합 입력을 한 번 본다 |
| EXE 내용물 761개·PYZ 638개 나열 | 통과 | `output/size-audit-independent-20261129/claude-result.md` | 읽기 전용 |
| DLL 106개 PE import 관계 | 통과 | 같은 파일 | `.venv` 사본 기준 |
| Qt 창 띄워 올라오는 DLL 확인 | 통과 | 같은 파일 | 앱이 아닌 작은 창. **실제 EXE 실행 확인은 아님** |

## 추가 결정(2026-11-29 밤): `opengl32sw.dll`도 뺀다

- 사용자 질문과 답: 가속이 없는 PC는 실물로는 사실상 없고 가상 데스크톱·원격 접속·드라이버 미설치 때 생긴다. 앱이 OpenGL을 쓰지 않으므로 그런 PC에서도 이 예비 파일은 불리지 않는다는 것이 Claude 판단(가상 데스크톱 실기 확인은 아님). 틀려도 그 화면만 비고 데이터와 무관하며 이전 EXE로 되돌릴 수 있다.
- 사용자 결정: "그럼 빼자. 릴리즈는 일단 나중에".
- 반영: `build_app.UNUSED_QT_BINARIES`에 `pyside6/opengl32sw.dll` 추가, `tests/test_packaging.py`의 거르기 시험 갱신, `WORKFLOW.md` 문구 갱신. `tests/test_packaging.py`·`tests/test_verify.py` 115개 통과.
- release(같은 날 밤 늦게, 사용자 요청): `20261129-210846-f29d541cd4`(입력 main `66d85cd`) 통과 — pytest 10,512개(10,505 통과·7 건너뜀), 묶음 검사(뺀 Qt 파일 9개 EXE에 없음), 격리 실행 8장면. EXE **100,282,872바이트**(SHA-256 `286237A2…`, 내용물 636개, 날짜 `2026. 11. 29.` 확인). 줄이기 전 118,017,357에서 모두 17,734,485바이트 줄었다.
- 교대 실행: 직전 v5.0(`DC9A7044`) ↔ 새 EXE `20261129-213647-0fe9cc7140` 통과, 게시된 v4.9(`79C6C9FA`) ↔ 새 EXE `20261129-213717-758aa349e6` 통과.
- 루트 `dist/`에 새 EXE를 두고 직전 EXE는 `output/archive/dist-v5.0-20261129-DC9A7044/`에 보관.
- 수동 확인 남음: 한글 입력, 실제 화면, 업무 PC(가상 데스크톱·원격 접속)에서 화면이 평소와 같은지.
- 남긴 것은 그대로: `qdirect2d`·`qminimal`·`qtuiotouchplugin`, TLS·네트워크 상태 플러그인, 그림 형식 5개.

## 미해결과 인계

- 더 줄이려면: `opengl32sw.dll`(7.66MB)·화면 플러그인 3개·TLS까지 빼면 약 99.7MB. 뺀 뒤 업무 PC·원격 접속에서 띄워 보는 확인이 필요하다(사용자 결정).
- 수동 확인: 줄인 EXE에서 한글 입력, 평소 화면.
- 배포·커밋·push 여부: 커밋·push 하지 않음. 루트 `dist/` EXE만 교체.

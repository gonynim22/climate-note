# 「정부대전 2026」 선택형 미니게임 계약

기후노트 미니앱 주머니에 들어가는 **걷어낼 수 있는** 2D 격투 미니게임이다. 혼자 20~30분, 3대3, 일곱 판(1~5회전 팀전, 6회전 중간 보스, 7회전 최종 보스). 명단은 정부조직법 순서의 19부와 기획예산처, 진화 보스 둘이다. 설계의 정본은 [게임 설계](superpowers/specs/2026-11-12-ministry-fighter-design.md)이고, 진행 기록은 [작업 기록](work/2026-11-13-ministry-fighter.md)이다. 이 문서는 기후노트 본체와 맞닿는 계약만 적는다.

## 붙는 방식

- 연결은 두 곳뿐이다: 루트의 `ministry_fighter/` 폴더와 `src/optional_mini_apps.py`의 등록 줄 `from ministry_fighter.app import APP as MINISTRY_FIGHTER_APP`.
- 등록 정보는 `ministry_fighter/app.py`에 둔다(패키지 `__init__`이 아니다). 그래서 Qt 없는 게임 규칙 모듈과 개발 도구가 기후노트 화면 모듈을 불러오지 않는다. 창 모듈은 타일을 눌렀을 때만 import한다(앱 시작 시간에 영향 없음).
- `ui_main`에는 게임 전용 분기가 없다. 공용 연결(`MiniAppSpec`)은 이 게임 때문에 선택 항목 셋을 더했다.
  - `clear_data`: 데이터 초기화가 성공한 뒤 앱 자기 데이터를 지운다. 그 실행에서 창을 연 적이 없어도 부른다.
  - `reset_note`: 초기화 확인 문구에 '… 기록도 함께 지워집니다'로 들어갈 이름(`정부대전 2026 진행`).
  - 창의 `discard()`: 초기화 성공 때 저장하지 않고 폐기한다. 없는 창(화면 글자 따기)은 지금처럼 `shutdown()`.
- 주머니는 앱 여섯 개, 3줄(390px)이다. 타일 제목 `정부대전\n2026`, 접근 이름 `정부대전 2026 실행`.
- **아이콘은 미니앱 아이콘 규칙의 예외다**(사용자 결정 2026-11-17: "게임 아이콘처럼, 캐릭터 얼굴로", "도트 말고 일러스트", 기획예산처). `ministry_fighter/icon.png`(256px PNG)이며 `tools/dev_ministry_fighter_icon.py`로 대표 일러스트에서 다시 만든다. 남색 그라데이션 둥근 사각(48 기준 rx 12.5)과 안쪽 흰 테두리는 다른 미니앱과 같다. 게임 창 제목줄도 같은 아이콘이다.

## 저장

- 위치는 앱 데이터 폴더의 `ministry_fighter/`다(`security.APP_DIR / "ministry_fighter"`). 파일은 `save.json`(지금), `save.bak.json`(직전 세대), `save.tmp`(쓰는 중), `save.corrupt-<n>.json`(읽지 못해 이름만 바꿔 남긴 것)뿐이다.
- 내용은 판 번호(`SAVE_VERSION = 1`)와 확인값(`hashlib.sha256`, OpenSSL 불필요)이 붙은 JSON이다: 난이도, 우리 기관, 본 엔딩, 보스 열림과 알림, 진행 중인 대회(대전 도중의 체력·위치는 넣지 않는다).
- 일정 DB·salt·설정 키·PC 이동 파일(.enc)·자동백업(.cnbak)과 무관하다. 새 설정 키가 없다. 저장 파일은 게임을 처음 열 때 읽고, 앱 시작 때는 읽지 않는다.
- 읽지 못하면 직전 세대로 잇는다. 둘 다 못 읽으면 지우지 않고 이름을 바꿔 남긴 뒤 새로 시작할지 묻는다. 더 새로운 판의 저장이면 아무것도 쓰지 않고 게임만 멈춘다.
- **다른 프로그램이 저장 파일을 잡고 있으면**(공유 위반) 깨진 것으로 보지 않는다. 아무 파일도 옮기거나 쓰지 않고, 안내 뒤 그 실행은 저장 없이 논다.
- 명단에 없는 우리 기관(연도판에서 이름이 바뀐 부처)은 '아직 묻지 않음'으로 읽어 다시 묻는다. 같은 엔딩이 두 번 든 저장은 한 번만 센다. 어떤 옛 저장도 시작을 막지 않는다.
- **음악 켬(`music`, 2026-11-18)**: 없으면 켬이다. 참·거짓이 아니면 켬으로 보고 나머지 진행은 그대로 읽는다(다른 참·거짓 키와 달리 저장 전체를 읽지 못한 저장으로 돌리지 않는다: 소리 설정 하나 때문에 새로 시작하라고 묻지 않는다). 옛 판은 모르는 키를 읽지 않으므로 새 저장을 읽어도 깨지지 않는다.

## 데이터 초기화

1. 기존 순서 그대로: 최신 저장 → 보호백업 → 이전 객체 폐기(이때 게임 창은 멈추고 저장하고 숨는다) → DB/salt 초기화.
2. 성공 신호(`reset_succeeded`) 뒤에만: 게임 창을 저장 없이 폐기(`discard`)하고, `clear_data`가 저장 폴더의 게임 파일을 모두 지운다(비면 폴더도). 폐기한 창은 그 뒤 저장 파일을 다시 만들지 않는다.
3. 초기화가 실패하면 게임 저장은 그대로다.
4. 지우기가 실패해도 이미 끝난 초기화를 실패로 보이지 않는다. 오류 종류만 `app_error`에 남긴다. **남는 위험**: 그 순간 다른 프로그램이 저장 파일을 잡고 있어 지우지 못하면, 다음에 게임을 열 때 그 저장으로 이어질 수 있다(지우기를 막는 잠금은 이름 바꾸기도 막는다).

## 수명

| 상황 | 게임 |
|---|---|
| 잠금 | 멈춤·저장·숨김·비활성. 잠금 화면 위에 보이지 않는다 |
| 트레이·사이드바 숨김·크기 변경·초기화 전·메인 창 숨김 | 멈춤·저장·숨김 |
| 화면 변경 | 화면에 맞춰 다시 놓는다(숨기지 않음) |
| 앱 종료 | 저장 후 폐기 |
| 초기화 성공 | 저장 없이 폐기, 그 뒤 게임 저장 삭제 |
| 창 비활성 | 멈춤(타이머 정지) |

숨겼다 다시 보이면 멈춤 메뉴에서 이어진다. 일정 편집 저장이 실패하면 열지 않는다(기존 미니앱 게이트).

음악은 창 비활성이면 일시정지했다가 다시 활성이면 이어지고, 숨김(잠금·트레이·사이드바·메인 창 숨김 모두 창 숨김을 거친다)·창 닫기면 재생 장치를 닫아 바로 멈춘 뒤 다시 보일 때 지금 화면의 곡을 처음부터 튼다. 앱 종료(`shutdown`)·초기화 성공(`discard`)이면 음악을 끝내고 다시 틀지 않는다. 화면이 바뀔 때 불리는 `hide_owned_popups`에는 걸지 않는다.

## 음악(2026-11-18)

- 설계는 [음악 설계](superpowers/specs/2026-11-18-ministry-fighter-music-design.md), 곡 13개(제목·팀 짜기·대진 소개·보스 진화·무대 여섯·이김·짐·우승 엔딩). 곡 자료는 `ministry_fighter/data/music/<곡 id>.mid`(표준 미디 파일, 합계 약 79KB)이고 채널이 곧 악기다.
- 게임이 직접 옛 게임기 소리로 굽고(`ministry_fighter/synth.py`, numpy, 32kHz 모노) Windows `winmm.dll`의 waveOut으로 튼다(`ministry_fighter/sound.py`). 새 DLL·Qt 멀티미디어를 쓰지 않는다. 굽기는 작업 스레드 하나, waveOut 호출은 Qt 주 스레드에서만 한다.
- 화면별 곡은 `ministry_fighter/cues.py`(순수 함수)가 고른다. 멈춤 메뉴·기술표에서는 무대 곡을 일시정지했다가 돌아오면 이어 간다. 같은 곡이 이어지면 다시 시작하지 않는다.
- 소리 크기는 구울 때 표본에 곱한다(`sound.VOLUME`). `waveOutSetVolume`은 곡이 아니라 Windows 볼륨 믹서의 앱 소리 크기를 바꾸고 그 값이 남으므로 쓰지 않는다(사용자가 믹서에서 정한 기후노트 소리 크기를 덮지 않는다).
- 켬·끔: **M 키**(어느 화면에서나, 한글 입력 상태의 가상 키 0x4D도), 멈춤 메뉴의 `음악 켬/끔` 줄. 제목 메뉴에는 줄이 없고 아래 안내 글이 `↑↓ 고르기 · Z 확인 · M 음악`이다(사용자 결정 2026-11-18). 처음은 켬.
- 소리 장치를 열지 못하거나 쓰다 오류가 나면, numpy가 없으면 한 번 기록하고 그 창의 음악만 끈다. 장치 오류로 꺼진 것은 창을 숨겼다 보이거나 M으로 껐다 켜면 한 번 더 시도한다(numpy가 없는 것은 다시 시도하지 않는다). 곡 파일이 없거나 깨졌으면 그 곡만 조용하다. 게임은 언제나 그대로 논다.
- 게임 창을 처음 만들 때 곡 파일 열셋이 있는지 보고, 작은 곡(`lose`) 하나를 작업 스레드에서 굽기만 한다(재생하지 않는다). 실패하면 `app_error`에 남긴다. 음악을 끈 저장이어도 한다(EXE 시나리오가 이 기록으로 EXE 안의 numpy·합성을 확인한다).
- **안내 화면**(읽지 못한 저장·더 새로운 판·잠김·옮기지 못함, 그 앞 오프닝 포함) 동안은 M으로 음악을 바꿔도 저장하지 않는다. 확인 전에 쓰면 읽지 못한 저장과 보관본을 덮는다. 새로 시작하면 끈 음악은 그대로다.
- 곡을 고칠 때는 `tools/ministry_fighter_music/<곡 id>.py`를 고치고 `tools/dev_ministry_fighter_music.py`로 `.mid`를 다시 쓴다(`--check`가 저장소 파일이 최신인지, `--preview <폴더>`가 들어 볼 WAV를 만든다). 웹 체험판에는 음악이 없다(멈춤 메뉴의 음악 줄은 보인다).

## 화면에서 지키는 것(5단계 ②)

- **우리 기관**: 새 대회에서 묻지 않는다. 새 대회는 바로 팀 짜기다(사용자 2026-11-18 '일반 격투 게임처럼 처음부터 캐릭터를 고르게', 우리 기관 고르기와 팀 짜기가 이어져 '처음에 두 번 고른다'는 의견). 제목 메뉴 `우리 기관 · <약칭>`(고르지 않았으면 `· 고르기`)에서 스무 곳 가운데 고르고 언제든 바꾼다. `고르지 않음` 칸은 없앴다(스무 곳에 없는 기관 재직자는 이번 판에서 고르지 않은 채로 쓴다). 팀 짜기·연습 고르기 커서가 그 칸에서 시작하고 칸에 금색 표시, 이름 띠에 `우리 기관` 딱지가 붙는다. 저장값은 식별자 또는 없음(null). 예전 `"none"`(고르지 않음)과 이 판 명단에 없는 식별자는 없음으로 읽는다(옛 저장도 그대로 열린다).
- **결재 도장**(2026-11-18 '크게, 기울여'): 끝내는 판에서 큰 글자(VICTORY·DEFEAT·DRAW)와 재치 글을 왼쪽으로 30도트 옮기고, 오른쪽에 −10도 기울인 큰 도장(승인·반려·보류, 92×59)이 글자 끝에 10도트 걸쳐 0.5초 뒤 1.12배에서 내려앉는다. 결과 판 모서리에는 1.25배(56×36) 기울인 도장. 도장 그림은 `tools/dev_ministry_fighter_banners.py`가 16px 글자를 두 배(1.25배)로 키워 4배 크기에서 기울인 뒤 줄여 굽는다.
- **보스 패배 안내**(사용자 결정 2026-11-17): 보통·어려움에서 같은 보스 회전에 두 번째로 지거나 비기면 결과 화면에 `보스가 버거우면 난이도를 한 단계 낮춰 보세요`와 `난이도 낮추기 · <한 단계 아래>` 줄이 나온다. 고르면 낮추고 같은 보스와 바로 다시 겨룬다. 센 수는 메모리 전용이다(보스는 다시 맞추지 않았다).
- 다른 화면에서 제목으로 오면 0.2초(12틱) 동안 확인 키를 버린다(빨리 두 번 눌러 새 대회로 들어가지 않게).
- 보스 회전(3:1)의 문구는 '팀'이라 하지 않는다(`중간 보스 · 재경부 · 진화에게`, 대진 소개 상대 칸 `보스`).

## 빌드

- `build.spec`은 `ministry_fighter/` 폴더가 있을 때만 게임 자료·`fonts`·`icon.png`·`licenses`를 묶는다. 게임 코드가 import하는 모듈은 excludes에 넣지 않는다(`tests/test_packaging.py`).
- **게임 자료는 저장소 폴더를 그대로 넣지 않고 EXE용 묶음을 넣는다**(2026-11-18 용량 줄이기). `build.spec`이 `build_app.ministry_fighter_data`로 `tools/ministry_fighter_pack.py`를 불러 `build/ministry_fighter_data`(저장소에 넣지 않음)를 만들고 그것을 `ministry_fighter/data` 자리에 넣는다. 저장소의 `ministry_fighter/data`는 PNG 그대로다(개발 도구·시험·브라우저 체험판이 읽고 쓴다).
  - PNG는 같은 이름의 무손실 WebP(`.webp`)가 된다. 묶음 도구가 다시 풀어 RGBA가 화소 하나까지 같은지 확인하고, 다르면 빌드가 멈춘다. 목록(`.json`) 안의 파일 이름은 `.png` 그대로이고, 게임은 PNG가 없으면 같은 이름 `.webp`를 읽는다(`content.image_file`). 새 그림 파일을 읽는 코드를 더하면 이 함수를 거쳐야 EXE에서 보인다.
  - 옛 도트 시트 그림(`<연도>/sprites/<id>.png`)은 새 그림이 그 캐릭터의 대전 시트·메뉴 시트·얼굴 모음·얼굴 칸을 모두 맡을 때만 뺀다(지금 스물두 명 모두). 목록(`<id>.json`)과 효과 시트는 넣는다. 그래서 **EXE에는 '새 그림을 못 읽으면 옛 도트로' 물러날 그림이 없다**(소스 실행에는 있다). 옛 도트 그림은 처음 그릴 때만 읽는다(`render.Atlas`).
  - 엔딩 그림은 원래 WebP(손실, 품질 75)라 그대로 복사한다. 곡 자료(`music/*.mid`)도 그대로 복사한다.
- numpy는 글자 따기 폴더나 게임 폴더가 있으면 넣는다(`build.spec`의 `_NUMPY`, 음악 합성이 쓴다). 둘 다 걷어낸 빌드에서만 뺀다.
- 게임 그림이 모두 WebP라 Qt의 `imageformats/qwebp.dll`이 EXE에 있어야 한다. 빠지면 빌드는 성공하고 EXE에서만 게임 그림이 사라진다. `release`의 묶음 검사가 게임 파일·묶음 계획과 정확히 같은 게임 자료(PNG나 옛 도트 그림이 남아도 실패)·엔딩 WebP 스물셋·게임 모듈·이 플러그인을 확인하고, EXE 시나리오 `ministry_fighter`가 실제 EXE에서 타일을 눌러 게임 창이 뜨는지와 오류 기록에 정부대전 줄이 없는지 본다.
- 묶음이 화면을 바꾸지 않는다는 것은 `tests/test_ministry_fighter_pack.py`가 본다: 묶음의 모든 그림을 Qt로 풀어 저장소 PNG와 견주고, 묶음으로 그린 화면(대전 스물두 명·무대 여섯·오프닝·엔딩·일러스트·얼굴 칸)을 저장소 자료로 그린 화면과 견준다.
- 글꼴 Neo둥근모(SIL OFL 1.1)는 `ministry_fighter/fonts/`에 원문 고지와 함께 있고, 설정의 라이선스 창 목록은 `ministry_fighter/licenses/components.json`에서 읽는다(폴더가 없으면 빠진다).
- 개발 도구(`tools/dev_ministry_fighter_*.py`, `tools/ministry_fighter_art/`)는 EXE에 넣지 않는다(`tests/test_source_layout.py`).

## 검증

- 게임 시험은 `tests/test_ministry_fighter_*.py`다. 앱에 붙는 부분은 `tests/test_ministry_fighter_app.py`(실제 등록부·실제 게임 창)와 `tests/test_optional_mini_apps.py`(가짜 앱으로 공용 연결)다.
- **자동 검사는 소리를 내지 않는다**: `tests/conftest.py`가 모든 시험에서 `sound.make_player`를 소리 없는 재생기로 바꾸고, `release`의 EXE 시나리오는 게임을 열기 전에 합성 데이터 폴더의 게임 저장에 음악 끔을 쓴다(`tools/smoke_release.write_quiet_ministry_fighter_save`).
- 균형 시험 둘(`tests/test_ministry_fighter_cpu.py`)은 코어 수로 나눠 돈다(12코어 약 100·200초, 시험당 한도 400초, Windows 일꾼 상한 61).
- 개발 중에는 가볍게(설계 12·16절): 과제마다 바꾼 파일의 시험, 묶음 끝 `quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`. main에 합치기 전에는 `full`과 PowerShell `release`, 그리고 `tools/exe_handoff_check.py`로 이전 배포 EXE와 교대 실행한다.

## 걷어내기

1. `ministry_fighter/` 폴더를 지운다.
2. `src/optional_mini_apps.py`에서 정부대전 등록 줄을 지우고 `OPTIONAL_MINI_APPS`에서 뺀다.
3. 게임 전용 시험(`tests/test_ministry_fighter_*.py`, `tests/ministry_fighter_variants.py`)과 개발 도구(`tools/dev_ministry_fighter_*.py`, `tools/ministry_fighter_art/`, `tools/ministry_fighter_music/`)를 지운다. `tests/conftest.py`의 음악 fixture는 게임이 없으면 아무것도 하지 않으니 그대로 둬도 된다. `tests/test_source_layout.py`의 개발 도구 목록에서도 뺀다. 묶음 도구 `tools/ministry_fighter_pack.py`는 게임 폴더가 없으면 불리지 않으니 그대로 둬도 된다. 지우려면 `build_app.ministry_fighter_data`·`build.spec`의 import·`tools/verify.py`의 `_ministry_fighter_data_names`와 그 시험(`tests/test_packaging.py`·`tests/test_verify.py`)도 같이 지운다.
4. `build.spec`·라이선스 창·`release` 묶음 검사·EXE 시나리오는 폴더가 없으면 스스로 빠진다. `tests/test_security_scan_rules.py`·`tests/test_packaging.py`의 검사 폴더 목록에서 `ministry_fighter`를 뺀다.
5. `tools/verify.py release`로 걷어낸 EXE를 확인한다. 이미 배포된 PC의 게임 저장(`ministry_fighter/` 폴더)은 그대로 남지만 일정 데이터와 무관하다.

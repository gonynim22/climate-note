# 기후노트 상세 안내

> 짧은 소개와 받는 방법은 [README.md](README.md)에 있습니다. 이 문서는 버전별 변경·검증, 기능 상세, 소스 실행·테스트·빌드를 다룹니다.

Windows 바탕화면에서 쓰는 **오프라인 전용** 캘린더·메모·위젯 앱입니다.
일정과 메모를 하드웨어 바인딩 암호화로 로컬에만 저장하며, 외부 서버로 아무것도 보내지 않습니다.

현재 소스 버전 **v5.0** (2026. 11. 29.) — 개인정보 가림 미니앱, 미니게임 「정부대전 2026」, D-Day 달력 표시, 화면 글자 따기 정확도(데이터 형식 변경 없음)

> 아래 그림은 **v5.0 화면**입니다. [소개 슬라이드](https://gonynim22.github.io/climate-note/climate-note-intro/climate-note-intro.html) · [소개 영상(90초)](https://gonynim22.github.io/climate-note/climate-note-intro/climate-note-video.html)

<img src="climate-note-intro/v5.0/slides/00-cover.gif" alt="기후노트 v5.0 소개 슬라이드 1: 모니터 안에서 기본·중간·크게로 바뀌는 캘린더">

<img src="climate-note-intro/v5.0/slides/01-desk.gif" alt="소개 슬라이드 2: 늘 그 자리에 — Win+D를 눌러도 남는 바탕화면 고정">

<img src="climate-note-intro/v5.0/slides/02-schedule.gif" alt="소개 슬라이드 3: 일정 — 시각·기간·반복·알림">

<img src="climate-note-intro/v5.0/slides/03-sticky.gif" alt="소개 슬라이드 4: 스티키 노트 — 할 일 체크·파일 연결·휴지통">

<img src="climate-note-intro/v5.0/slides/04-dday-focus.gif" alt="소개 슬라이드 5: D-Day와 집중 모드">

<img src="climate-note-intro/v5.0/slides/05-holiday.gif" alt="소개 슬라이드 6: 공휴일 — 공휴일 테마·음력">

<img src="climate-note-intro/v5.0/slides/06-find.gif" alt="소개 슬라이드 7: 찾고 여는 곳 — 바로가기·일정 검색·AI 법령">

<img src="climate-note-intro/v5.0/slides/07-screen.gif" alt="소개 슬라이드 8: 내 화면에 맞게 — 칸 구분선·투명도·위치">

<img src="climate-note-intro/v5.0/slides/08-tools.gif" alt="소개 슬라이드 9: 업무 도구 넷 — 단위 환산·날짜 계산·금액 표기·파일 변환">

<img src="climate-note-intro/v5.0/slides/09-ai.gif" alt="소개 슬라이드 10: PC 안에서 도는 AI 둘 — 화면 글자 따기·개인정보 가림">

<img src="climate-note-intro/v5.0/slides/10-secure.gif" alt="소개 슬라이드 11: 안심 — 암호화·PIN·오프라인">

<img src="climate-note-intro/v5.0/slides/11-keep.gif" alt="소개 슬라이드 12: 바꿔도, 옮겨도 그대로 — 새 버전 알림·자동 백업·PC 옮기기">

<img src="climate-note-intro/v5.0/slides/12-closing.png" alt="소개 슬라이드 13: 그리고 하나 더 — 미니게임 예고와 받는 곳">

바탕화면에 캘린더 본체와 스티키 노트·D-Day·집중 모드 위젯을 따로 띄워 쓰는 구조입니다.
캘린더 왼쪽은 자주 쓰는 파일·폴더를 등록하는 바로가기 사이드바입니다.

---

## 다운로드

실행 파일은 **[Releases](https://github.com/gonynim22/climate-note/releases/latest)** 페이지에서 받습니다. 공공기관 업무망 PC는 온나라 커뮤니티(지식 › 업무용 프로그램에서 '기후노트' 검색) 게시글의 첨부파일로 받습니다. v4.9 이하 EXE는 [공공 GitLab Releases](https://gitlab.aigov.go.kr/whrhkdrh/climate-note/-/releases)에 있습니다.

**v5.0은 개인정보 가림 미니앱, 미니게임 「정부대전 2026」, D-Day 달력 표시를 더한 버전입니다.** 개인정보 가림은 사진·PDF 속 이름·연락처·주민등록번호·얼굴을 찾아 테두리로 보여 주고, 확인한 뒤 가려서 같은 형식으로 저장합니다(PC 안 소형 AI 모델로만 처리하며 원본은 그대로 둡니다). 「정부대전 2026」은 부처 스무 곳의 캐릭터로 겨루는 3대3 격투 미니게임으로, 평일 근무시간에는 잠깁니다. 열린 D-Day는 달력 날짜 칸에도 D-값으로 보입니다(화면 표시만 바뀌고 저장값은 그대로입니다). 화면 글자 따기는 2단 문서·통계표·단위 붙은 수를 더 잘 읽고, 작은 글씨를 넓게 고르면 2배로 다시 읽기를 권합니다. 데이터 형식(DB v19·내보내기 v4)은 v4.5 이상과 같아 EXE만 바꾸면 됩니다.

버전별 주요 변경은 아래와 같습니다. 버전별 EXE 크기·SHA-256·검증 실행 ID는 [릴리스 이력](docs/RELEASE_HISTORY.md)과 각 버전의 릴리스 설명에 있습니다.

| 버전 | 주요 변경 |
|:--|:--|
| **v5.0** | 개인정보 가림 미니앱, 미니게임 「정부대전 2026」, D-Day 달력 표시, 화면 글자 따기 정확도(2단·통계표·작은 글씨 2배 읽기 권함), 크게 크기 스티키 패널의 노트별 높이, 화면 움직임 다듬기 |
| **v4.9** | 날짜 칸 구분선, 캘린더·위젯 투명도 따로 정하기, 일정 편집 줄 앞 색 원, Python용 OpenSSL을 뺀 EXE(새 버전 확인은 Windows 내장 통신), 화면 글자 따기 표 칸·글머리 |
| **v4.8** | 화면 글자 따기 정확도(표 선 격자·병합 칸, 숫자 구두점·단위·로마 숫자·낫표 같은 기호) |
| **v4.7** | 새 버전 알림(설정 → 시스템의 '인터넷 접속'을 켠 PC에서만) |
| **v4.6** | 공휴일 테마(13개 공휴일, 화면 전용) |
| **v4.5 · v4.5a** | 반복 일정 '이 날만 수정', DB v19·내보내기 v4, 소스 폴더 정리(v4.5a, `src/`) |
| **v4.4 · v4.4a · v4.4b** | 파일 변환 미니앱 확장(사진·PDF·CSV/TXT), 바탕화면 클릭 깜빡임과 Win+D 가림 수정, 새 앱 아이콘 |
| **v4.3** | 저장 실패 처리·반복 일정 경계·PIN 보호 보완, 12자 이상 내보내기 암호 |
| **v4.2** | 일정 세부 설정 카드 정리 |
| **v4.1** | 일정 시작 시각·알림·반복·여러 날 기간(DB v18·내보내기 v3) |
| **v4.0 · v4.0a** | 화면 글자 따기 표 행·열 배치 개선, 백업 검증용 임시 파일 정리 |

**v4.5 호환 안내:** DB는 v19, 내보내기는 v4입니다. 마이그레이션은 일정 표에 연결 열 두 개만 추가하며 기존 본문·암호문·salt를 재작성하지 않습니다. v4.4b 이하 EXE는 v19 DB를 변경하지 않고 시작을 멈춥니다. 새 데이터는 v4.5로 여세요. v4 내보내기는 이전 EXE에서 읽을 수 없으며, v4.5는 기존 v1~v3 파일도 읽습니다.

v18에서 업데이트한 뒤 되돌려야 한다면 `backups\calendar_pre_v19_v18.db`가 업데이트 직전 보호본입니다(v4.0a 이하의 v17에서 올렸다면 `calendar_pre_v19_v17.db`이며, 같은 방법으로 바꾼 뒤 v4.0a를 실행합니다). **업데이트 후 입력·수정한 내용은 이 사본에 없습니다.** 트레이에서 완전히 종료한 뒤 데이터 폴더 전체를 다른 곳에 복사해 보관하세요. 현재 `calendar.db`와 존재하는 `calendar.db-wal`·`calendar.db-shm`을 별도 보관 폴더로 옮긴 다음 보호본을 `calendar.db` 이름으로 복사합니다. 원래 `.salt`는 유지하고 v4.4b를 실행합니다. 실행 중인 앱의 파일을 교체하지 마세요. 신규 v19 데이터에는 v18 보호본이 없습니다.

v4.3의 새 내보내기는 **12자 이상의 긴 암호**를 사용하며, 기존 4자리 PIN 파일은 계속 가져올 수 있습니다. 화면 잠금은 기존 4자리 PIN 그대로 해제하지만, DB에는 원래 PIN 대신 검증값을 저장합니다. 첫 실행 때 보호백업을 만든 뒤 이 값만 바꾸며 일정·메모·salt는 그대로입니다. **승격된 잠금 PIN과 새 긴 암호 파일은 v4.3 이상에서 사용하세요.** 이전 EXE는 새 검증값으로 잠금을 해제하지 못합니다. 초기 잠금 PIN은 `0000`이며 설정에서 변경할 수 있습니다.

v4.0a부터는 데이터 폴더에 쌓이던 백업 검증용 임시 파일을 자동으로 정리합니다. 정상 데이터 파일인 `calendar.db-wal`·`calendar.db-shm`은 지우지 마세요.

설치 과정이 없는 단일 실행 파일입니다. 원하는 위치에 두고 실행하면 됩니다.
기존 사용자는 실행 중인 기후노트를 완전히 종료한 뒤 새 파일로 교체하세요.
데이터는 `%LOCALAPPDATA%\MyDesktopCalendar\`에 그대로 유지됩니다.

v4.5부터 v5.0까지는 DB v19를 씁니다(v4.5에서 일정 표에 열만 추가했고 기존 값은 바꾸지 않았습니다). 암호화 방식·salt·기존 설정 키·바로가기 6슬롯은 유지합니다.
버전 교체를 위해 데이터 초기화나 별도 가져오기를 실행할 필요는 없습니다.

> **처음 실행할 때 Windows SmartScreen 경고가 뜰 수 있습니다.** 코드 서명이 되어 있지 않기 때문입니다.
> `추가 정보` → `실행`을 누르면 진행됩니다.
> 받은 파일의 해시는 해당 버전의 검증 기록 또는 릴리스 정보의 SHA-256와 비교하세요. 확인 명령은 다음과 같습니다. GitHub Releases에서 받은 파일은 `climate-note_v5.0.exe`, 온나라에서 받은 파일은 `기후노트_v5.0.exe`이며 이름만 다르고 같은 파일입니다.
>
> ```powershell
> Get-FileHash climate-note_v5.0.exe -Algorithm SHA256
> Get-FileHash 기후노트_v5.0.exe -Algorithm SHA256
> ```

---

## 주요 기능

- **캘린더** — 기본·중간·크게 3단계 크기. 처음 실행할 때 크기를 고르고 설정에서 바꿀 수 있습니다. 중간/크게에서는 날짜 칸에 일정이 색상 칩으로, 여러 날 일정은 이어진 막대로 표시됩니다. 크게에서는 오른쪽 칸에 일정·D-Day·집중·스티키 패널이 함께 나옵니다
- **날짜 칸 구분선(v4.9)** — 설정 → 화면 표시의 '칸 구분선'을 켜면 세 크기 모두 날짜 칸 사이에 옅은 선이 생깁니다. 처음에는 꺼져 있습니다
- **투명도(v4.9)** — 캘린더와 떠 있는 위젯(스티키·D-Day·집중)의 투명도를 30~100% 사이에서 따로 정합니다
- **공휴일 테마(v4.6)** — 공휴일 3일 전부터 마지막 날까지 캘린더·D-Day·스티키·집중 위젯이 그 공휴일의 색과 장식으로 바뀝니다. 공휴일 당일에는 인사말이 나오고 집중 위젯 토마토가 모자를 씁니다. 화면에만 적용되며 설정 → 화면 표시에서 끌 수 있습니다
- **캘린더 이동** — 평소에는 위치가 고정됩니다. 머리줄의 십자 화살표를 누르고 머리줄을 끌어 옮긴 뒤 '완료'(또는 Esc)를 누릅니다
- **일정 이모지** — 색상 원과 같은 22px 테두리 스마일에서 이모지를 선택합니다
- **일정 색(v4.9)** — 일정을 고칠 때 줄 앞 색 원을 누를 때마다 세 가지 색이 차례로 바뀝니다
- **일정 시각·알림·반복·기간(v4.1)** — 스마일 옆 시계 버튼에서 시작 시각, 알림(정시~하루 전, 하루 종일은 오전 9시), 반복(매일·평일·매주·매월·매년, 끝 날짜), 여러 날 기간을 고릅니다. 반복 일정은 '이 날만 삭제'와 '반복 전체 삭제'를 고를 수 있습니다
- **일정 알림 카드** — 시각이 되면 화면 오른쪽 아래 카드로 알립니다('5분 뒤 다시'·'확인'). 꺼져 있던 동안의 알림은 다음 실행 때 지난 12시간 것만 보여 주며, PIN 잠금 중에는 내용을 숨깁니다
- **스티키 노트** — 서식·할 일 체크박스를 지원하는 바탕화면 메모. 닫으면 휴지통으로 이동해 복구할 수 있습니다. 크게 크기의 오른쪽 패널에서는 노트마다 높이를 조절합니다(v5.0)
- **스티키 파일 링크(v3.7b)** — 문구 선택 후 연결 버튼 또는 파일 드롭으로 로컬 파일을 연결합니다. 작은 파일 종류 배지가 있는 둥근 라벨로 표시하며, Ctrl+클릭으로 엽니다. 정상 링크 뒤에는 짧은 간격만 두며, 다른 PC나 끊긴 연결은 점선·주의 표시에서 다시 연결할 수 있습니다. 파일 자체는 백업에 포함하지 않습니다
- **D-Day 위젯** — 최대 5개. 진한 커버색 카드로 남은 날짜를 표시합니다
- **D-Day 달력 표시(v5.0)** — 열린 D-Day를 달력 날짜 칸에도 보여 줍니다. 중간·크게는 날짜 옆 D-값 알약과 이름 칩, 기본 크기는 칸 아래 작은 D-값 알약입니다. 화면 표시만 바뀌고 저장값은 그대로입니다
- **집중 모드** — 짧은 집중(25/5)·깊은 집중(50/10)·몰입 블록(75/15) 중 골라 쓰는 타이머. 집중·휴식 세션을 기록합니다
- **바로가기 사이드바** — 자주 쓰는 파일·폴더 6개를 등록해 바로 실행합니다
- **미니앱 주머니** — 사이드바 최상단 버튼으로 앱 런처를 엽니다
  - 단위 환산기 — 25개 분류·182개 항목(ppm 등 환경 단위 포함)
  - 날짜·시간 계산기 — 시간 차이·날짜 연산·근무일·시간 합산
  - 금액·숫자 표기 — 공문서 병기(예: 금113,560원(금일십일만삼천오백육십원))·큰 수 읽기
  - 파일 변환 — 사진·PDF·CSV/TXT 변환. HWP → HWPX에는 **한글과 한컴 공식 HWPX 변환기 설치**가 필요하며 원본/기존 결과를 보존합니다. XLS 등 다른 형식은 아직 지원하지 않습니다
  - 화면 글자 따기 — 이미지·스캔 글자 인식, 표 모양 복사. PC 안 소형 AI 모델로만 처리합니다
  - 개인정보 가림 — 사진·PDF의 이름·연락처·주민등록번호·얼굴을 찾아 테두리로 보여 주고, 확인한 뒤 가려서 같은 형식으로 저장합니다. PC 안 소형 AI 모델로만 처리하며 원본은 그대로 둡니다
  - 정부대전 2026(v5.0) — 부처 스무 곳의 캐릭터로 겨루는 3대3 격투 미니게임(혼자 20~30분). 평일 근무시간(09:00~18:00)에는 잠기고, 점심시간(12:00~13:00)·출근 전·퇴근 뒤·주말·공휴일에 열립니다. 게임 저장은 일정 데이터와 따로 두며 PC 옮기기(내보내기)에는 실리지 않고, 데이터 초기화가 성공하면 함께 지웁니다
- **전역 검색** — 일정을 한 번에 찾습니다(예전 버전의 날짜 메모도 함께 찾습니다). 스티키 노트 내용은 검색하지 않습니다
- **AI 법령정보 검색** — 머리줄 검색창에 키워드를 넣으면 국가법령정보센터 검색 결과를 브라우저로 엽니다. 설정에서 숨길 수 있습니다
- **Privacy Lock** — PC 절전 해제나 Windows 잠금 해제 시 PIN을 요구합니다
- **바탕화면 고정** — `Win+D`(바탕화면 보기)를 눌러도 기후노트가 남습니다
- **트레이 상주** — 창을 닫아도 트레이에 남으며 `Ctrl+Shift+H`로 즉시 숨기고 꺼낼 수 있습니다. 설정에서 Windows 시작 시 자동 실행을 켤 수 있습니다
- **새 버전 알림(v4.7)** — 설정 → 시스템의 '인터넷 접속'을 켠 PC에서만 새 버전을 확인합니다(처음에는 꺼져 있습니다). 새 버전이 있으면 캘린더 위에 알림이 뜨고, '받기'를 누르면 업무망·외부망별로 받는 곳을 안내합니다

공휴일·음력 데이터는 앱에 내장되어 있어 인터넷 연결 없이 동작합니다. 자료의 마지막 해 12월부터는 새 버전을 받으라는 안내가 뜹니다.

---

## 요구 환경

- Windows 10 이상 (Windows 11 권장)
- Python 3.13 (개발·검증에 사용한 버전. 최소 지원 버전은 별도로 정해두지 않았습니다)

이 앱은 Windows 전용입니다. `winreg`, `msvcrt`, Win32 API를 직접 사용하므로 다른 OS에서는 동작하지 않습니다.

---

## 소스에서 실행 (개발자용)

```bash
git clone https://github.com/gonynim22/climate-note.git
cd climate-note

python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt
python main.py
```

정확한 버전을 재현하려면 `requirements.txt` 대신 `requirements-lock.txt`를 사용합니다.

`.env` 파일은 필요하지 않습니다. 공휴일 데이터(`holidays.py`)가 저장소에 포함되어 있어
API 키 없이 실행·테스트·빌드가 모두 가능합니다.

---

## 테스트

v3.7부터는 [개발 하네스](docs/TESTING.md)를 기본 검증 경로로 사용합니다.
`requirements-lock.txt`와 일치하는 Windows / Python 3.13 가상환경에서 실행합니다.

```powershell
.\.venv\Scripts\python.exe tools/verify.py doctor
.\.venv\Scripts\python.exe tools/verify.py quick
.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_ui_sticky.py
.\.venv\Scripts\python.exe tools/verify.py data
.\.venv\Scripts\python.exe tools/verify.py full
```

DB·암호화·UI·보안·스트레스를 포함한 10,000개 이상의 테스트가 있습니다(v5.0 release 기준 10,512개).
실행별 격리 데이터와 검사 결과는 `output/harness/<run-id>/`에 보존합니다.
`summary.md`에서 결과를, `result.json`에서 입력 해시·환경·실행 명령을 확인합니다.
기존 `python -m pytest tests -q` 직접 실행도 지원합니다.

---

## 빌드

```powershell
.\.venv\Scripts\python.exe build_app.py     # 또는 build.bat
```

PyInstaller 단일 실행 파일이 `dist/기후노트_v5.0.exe`로 생성됩니다.
파일명의 버전은 `app_info.py`의 `APP_VERSION`을 따릅니다.
`build.bat`도 같은 프로젝트 `.venv`를 사용합니다. 빌드 전에 Python 3.13·고정 의존성을 검사하고,
일치할 때만 같은 Python의 PyInstaller를 `--clean`으로 실행합니다. 패키지를 자동 설치하지 않습니다.

배포 전 자동 검증은 `.\.venv\Scripts\python.exe tools/verify.py release`로 실행합니다.
전체 테스트 후 **실행 전용 폴더에 새로 빌드한 EXE**를 합성 데이터로 검사합니다.
격리된 창이 잠시 표시되며 기존 `dist/`와 실사용 데이터는 보존합니다.
자동 통과와 [수동 배포 확인](docs/TESTING.md)은 별개이며 게시·업로드는 수행하지 않습니다.

---

## 프로젝트 구조

저장소 루트에는 진입 스크립트 `main.py`·`build_app.py`·`fetch_data.py`만 있고, 아래 앱 모듈(`.py`)은 `src/`에 있습니다(v4.5a).

| 파일 | 역할 |
|---|---|
| `main.py` | 진입점. 단일 인스턴스 잠금, DB 초기화, 트레이, 전역 단축키 |
| `database.py` | SQLite CRUD, 스키마 마이그레이션, 백업, Export/Import |
| `security.py` | 키 유도, Fernet 암복호화, 경로 검증, 감사 로그 |
| `ui_main.py` | 메인 캘린더 창, 위젯 배치와 자동 정렬 |
| `ui_sticky.py` · `ui_dday.py` · `ui_focus.py` | 스티키 노트 · D-Day · 집중 모드 위젯 |
| `ui_settings.py` · `ui_search.py` · `ui_trash.py` | 설정 · 전역 검색 · 휴지통 창 |
| `schedule_rules.py` · `ui_schedule_options.py` · `ui_schedule_alarm.py` · `ui_calendar_spans.py` | 일정 시각·알림·반복·기간 규칙 · 세부 설정 카드 · 알림 카드 · 여러 날 막대 |
| `ui_dday_panel.py` · `ui_focus_panel.py` · `ui_sticky_panel.py` | 크게 크기 오른쪽 패널 |
| `ui_mini_apps.py` · `ui_mini_app_frame.py` · `optional_mini_apps.py` | 미니앱 주머니 · 공용 창 틀 · 선택형 미니앱 등록 |
| `unit_converter.py` · `date_time_calculator.py` · `money_notation.py` (+ 각 `ui_*.py`) | 단위 환산 · 날짜·시간 계산 · 금액 표기 계산과 창 |
| `file_conversion*.py` · `hwp_conversion*.py` · `ui_document_converter.py` | 파일 변환(별도 작업 프로세스) |
| `screen_text/` | 화면 글자 따기(선택형 미니앱, PC 안 OCR) |
| `redaction/` | 개인정보 가림(선택형 미니앱, 별도 작업 프로세스, 글자 따기 엔진 사용) |
| `ministry_fighter/` | 정부대전 2026(선택형 미니게임, 게임 저장은 별도 JSON) |
| `ui_first_run.py` · `holiday_notice.py` · `screen_placement.py` | 첫 실행 크기 선택 · 공휴일 자료 만료 안내 · 모니터별 위치 복원 |
| `holiday_theme.py` · `holiday_decor.py` · `ui_holiday_theme.py` · `ui_holiday_decor.py` | 공휴일 테마 판정·색표 · 장식 배치표 · 화면 적용 · 장식 그리기(v4.6) |
| `sticky_file_links.py` | 스티키 파일 링크 |
| `dday_marks.py` · `ui_dday_marks.py` | D-Day 달력 표시(v5.0) |
| `update_check.py` · `ui_update_check.py` · `winhttp_get.py` | 새 버전 알림 · Windows 내장 WinHTTP 통신 |
| `ui_motion.py` · `ui_calendar_motion.py` | 짧은 화면 움직임 공용 도우미 · 달력 위 움직임(달 넘기기·오늘 물결 등, v5.0) |
| `show_desktop_guard.py` | `Win+D` 이후에도 창을 유지하는 Win32 레이어 제어 |
| `holidays.py` | 공휴일·음력 데이터 (생성물, `fetch_data.py`로만 갱신) |
| `app_info.py` | 표시 버전·출시일(EXE 파일 이름도 여기서 정함) |
| `tools/verify.py` | 검증 하네스(quick·data·full·release) |
| `diagnostics/` | 특정 PC 멈춤 현상 진단 도구 |

`large` 모드에서는 오른쪽에 일정·D-Day·집중·스티키 미니 패널이 나타나고,
떠 있던 위젯은 숨겨진 뒤 패널과 동기화됩니다.

---

## 데이터 저장 위치

```
%LOCALAPPDATA%\MyDesktopCalendar\
  calendar.db      SQLite 데이터베이스
  .salt            암호화 키 유도용 salt
  backups/         자동 백업 (.cnbak)
  ministry_fighter/ 정부대전 2026 게임 저장 (내보내기에 실리지 않음)
  error.log        오류 로그
```

데이터는 **PC와 Windows 계정에 묶여 있습니다.** 하드웨어 정보와 사용자명으로 키를 유도하기 때문에
`calendar.db`만 다른 PC로 옮기면 열리지 않습니다. PC를 옮길 때는 설정의 **내보내기/가져오기**를 사용하세요.

---

## 개발 참여

코드를 고치기 전에 **[`AGENTS.md`](AGENTS.md)를 반드시 읽어주세요.** 이 프로젝트의 규칙이 모두 여기 있습니다.

특히 다음 두 가지는 예외 없이 지켜야 합니다.

- **기존 사용자 데이터는 반드시 보존됩니다.** 스키마 변경은 `ALTER TABLE ... ADD COLUMN`만 허용하며
  테이블·컬럼 삭제와 재생성은 금지입니다. 데이터가 바뀌는 기능에는 왕복 검증 테스트를 함께 추가합니다.
- **보안 코딩 규칙**([`docs/CODING_STANDARDS.md`](docs/CODING_STANDARDS.md))을 따릅니다.
  `bare except` 금지, `except` + `pass` 단독 금지, 파일은 `with open`, DB는 `_connection()` 사용.

| 문서 | 내용 |
|---|---|
| [`AGENTS.md`](AGENTS.md) | 핵심 개발 규칙, 작업별 필수 문서, 완료 기준 |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 데이터 흐름, 보안, DB 스키마 |
| [`docs/UI_PATTERNS.md`](docs/UI_PATTERNS.md) | UI 컴포넌트 패턴과 색상 |
| [`docs/TESTING.md`](docs/TESTING.md) | 하네스 명령, 테스트 구조, 수동 배포 확인 |
| [`docs/RELEASE_HISTORY.md`](docs/RELEASE_HISTORY.md) | 과거 검증 증빙, 미해결 조사·보류 과제 |
| [`docs/templates/WORK_NOTE.md`](docs/templates/WORK_NOTE.md) | 여러 단계 개발 작업의 진행·검증·인계 양식 |
| [`docs/CODING_STANDARDS.md`](docs/CODING_STANDARDS.md) | 행안부 CODEMIND 5개 보안 규칙 |

---

## 라이선스

이 프로젝트는 **GNU General Public License v3.0**을 따릅니다. 전문은 [`LICENSE`](LICENSE)를 참조하세요.

UI 프레임워크로 사용하는 `PySide6-Fluent-Widgets`가 GPLv3이므로, 이를 사용하는 기후노트도
같은 조건으로 배포됩니다.

번들된 제3자 구성요소와 각 라이선스 원문은 [`licenses/`](licenses/)에 있습니다.

앱의 **설정 → 라이선스**에서 구성요소별 출처와 원문을 인터넷 연결 없이 읽고 복사할 수 있습니다. 화면 글자 따기를 포함한 배포본은 PaddleOCR 모델·한국어 사전, ONNX Runtime 및 NumPy 고지도 함께 제공합니다. 모델 가중치를 자체 학습한 것으로 표시하지 않으며 [모델 출처](screen_text/licenses/MODEL-ATTRIBUTION.txt)와 [기본 구성요소 목록](licenses/components.json)을 참조하세요.

본 제품은 한컴의 HWP 문서 파일(.hwp) 공개 문서를 참고하여 개발하였습니다.

문서 형식 변환은 별도 설치된 한글과 공식 HWPX 변환기를 이용하며 해당 제품의 사용권은 별도로 적용됩니다. 기후노트는 한컴 엔진이나 설치 프로그램을 포함하지 않습니다. [한컴 명세 사용권](https://www.store.hancom.com/support/downloadCenter/hwpOwpml)

소스는 공개 저장소 [GitHub](https://github.com/gonynim22/climate-note)에서 받을 수 있습니다(공공 GitLab이 정본이며 GitHub는 공개 미러입니다). 배포자는 전달한 EXE와 일치하는 소스·빌드 자료 및 필요한 의존 구성요소의 대응 소스를 제공할 경로를 함께 안내해야 합니다. [소스 안내](licenses/APP-NOTICE.txt)

만든이: 기후에너지환경부 보문산불주먹

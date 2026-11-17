# 저장소·배포·기록 상세 지침

[AGENTS.md](../../AGENTS.md)에서 연결하는 유효한 상세 지침입니다. 해당 작업 전에 이 문서와 [릴리스 이력](../RELEASE_HISTORY.md), [보안 코딩](../CODING_STANDARDS.md)을 읽습니다.

기존 AGENTS.md의 해당 본문과 이력을 옮겼으며 Markdown 상대 링크만 새 위치에 맞췄습니다. 옮긴 본문의 “이 파일”은 AGENTS.md를 뜻합니다. 코드로 표시한 파일 경로는 저장소 루트 기준입니다. 과거 버전 표기는 당시 계약을 설명하며 현재 버전은 AGENTS.md의 정본을 따릅니다. 이 문서는 보관용 사본이 아니라 해당 분야의 유지·수정 대상입니다.

- **origin**: `https://gitlab.aigov.go.kr/whrhkdrh/climate-note` — 기관 내부 GitLab, visibility **Public**

- **github**: `https://github.com/gonynim22/climate-note` — GitLab의 공개 미러(2026-11-03 연결, `main`과 태그만). "push"는 두 곳 모두를 뜻한다. `git push origin main`이 성공한 뒤에만 `git push github main`을 실행한다(GitLab push 보안 검사가 거절한 커밋을 GitHub에 먼저 올리지 않도록 `origin`에 pushurl을 묶지 않는다). 새 태그는 `git push origin <태그>` 성공 후 `git push github <태그>`로 하나씩 올린다. EXE는 GitHub에 올리지 않고 README의 GitLab Releases 링크를 쓴다. **GitHub 웹 화면에서 파일 올리기·편집으로 직접 커밋하지 않는다.** GitHub는 항상 GitLab에 먼저 push한 커밋만 `git push github main`으로 받는다. 2026-11-04 웹 업로드 커밋 `1df3872`이 GitLab 커밋과 같은 파일인데도 기록이 갈라져 `git push github main`이 거절됐고, `git push --force-with-lease=main:<GitHub에만 있는 커밋> github main`으로 GitHub를 GitLab에 맞췄다. 다시 갈라지면 GitHub에만 있는 커밋의 내용이 GitLab에 이미 있는지 먼저 확인하고 같은 방법으로 맞춘다.

- **동시 세션**: 여러 Claude 세션이 같은 로컬 `main`에 커밋한다. push 직전과 재시도 직전에 `git log origin/main..main`으로 올라갈 커밋을 확인하고, 커밋을 지정해 올린다(`git push origin <해시>:refs/heads/main` 성공 뒤 `git push github <origin/main 해시>:refs/heads/main`). 내 것이 아닌 커밋이 섞이면 먼저 사용자에게 묻는다. 2026-11-08 GitLab push가 HTTP 502로 끊긴 23초 사이 다른 세션의 README 커밋이 쌓여 재시도에 함께 올라갔다(서버 보안 검사가 2분 가까이 걸리면 502가 나지만 다시 시도하면 통과한다). 로컬과 원격이 갈라지면 `git rebase --autostash origin/main`으로 다시 쌓는다(같은 변경의 커밋은 자동으로 빠진다).

- **제품 소개 슬라이드**(2026-11-04): `climate-note-intro/climate-note-intro.html`은 글꼴·스크립트를 모두 넣은 한 파일 빌드 결과이고, 소스는 추적하지 않는 `output/design/promo-slides-20261103/`다(재생성은 그 폴더 `REHEARSAL.md`). GitLab·GitHub 모두 저장소 HTML을 화면으로 그리지 않으므로 README 버튼은 GitHub Pages(`main` 루트) 주소 `https://gonynim22.github.io/climate-note/climate-note-intro/climate-note-intro.html`을 열고, 인터넷이 막힌 PC용으로 GitLab raw `?inline=false` 내려받기 링크를 함께 둔다. 루트의 빈 `.nojekyll`은 Pages가 저장소를 Jekyll로 변환하지 않게 하는 파일이라 지우지 않는다. 제품 소개 영상(2026-11-08)은 같은 폴더의 `climate-note-video.html`(75초, 음악을 넣은 약 2.9MB 한 파일, 시작 화면을 눌러야 소리와 함께 재생)이고 README 버튼은 슬라이드처럼 Pages 주소를 연다. 소스는 추적하지 않는 `output/design/contest-intro-75s-20261025/`이고, 그 폴더 `NOTES.md` 순서로 만든 `out/` 파일을 `make_web.py`로 바꿔 넣는다. 원본에 넣었던 Microsoft Bahnschrift는 다시 배포할 수 없어 PC 글꼴(`local`)로만 쓰고, Pretendard는 파일에 넣지 않고 저장소 `fonts/`를 읽는다(넣으면 17.6MB가 되어 GitLab push 보안 검사가 2분을 넘겨 HTTP 502로 끊긴다). 그래서 글꼴 폴더가 없는 곳에서 연 파일은 시작하지 않으므로 내려받기 링크는 두지 않는다.

- `main`이 정본이다. v3.5 시점의 부모 없는 orphan 커밋에서 시작하므로 v3.5 이전 개발 이력은 원격에 없고 로컬 `archive/local-v3.5` 브랜치에만 있다.

> 🚫 **`archive/local-v3.5`는 절대 push하지 않는다.** 이 브랜치의 첫 커밋에 `security/` 폴더가 들어 있고 그 안에 금강청 소스코드 취약점 점검 상세·요약 보고서와 CODEMIND 반론서가 있다. 저장소가 Public이므로 push하면 그대로 노출된다. `git push --all`과 `git push --mirror`는 이 브랜치까지 올리므로 **사용 금지**. push는 항상 `git push origin main`처럼 브랜치를 명시한다.

- **`security/`는 저장소에 없다.** CODEMIND 점검 원본 자료는 기관 내부 문서이므로 담당자가 저장소 외부에서 별도 관리하며 `.gitignore` 대상이다. 보안 코딩 규칙은 [`docs/CODING_STANDARDS.md`](../../docs/CODING_STANDARDS.md)에 자체 완결적으로 남아 있다.

- **`holidays.py`는 추적 대상이다.** 공공데이터포털 API 키 없이도 클론 직후 실행·테스트·빌드가 가능해야 한다는 결정이다. 갱신은 종전대로 `fetch_data.py`로만 하며 임의 계산은 여전히 금지다. `release`가 시작할 때 공휴일만 다시 받아 추가는 자동 반영하고 삭제·변경은 멈추며, 수동 `python fetch_data.py`가 삭제·변경을 받아들인다. 일부만 발표된 새 연도는 제외하고, API 키는 release 공휴일 단계와 수동 `fetch_data.py`에서만 쓰며 pytest·빌드·EXE에는 넘기지 않는다.

- 루트 `LICENSE`는 **GPLv3**다. `PySide6-Fluent-Widgets`가 GPLv3이고, 기관 내부 소스 공개와 기관 내부 EXE 배포로 제공 범위가 일치한다. 다만 SBOM·PySide6/Qt 고지·Authenticode 서명은 [릴리스 이력의 보류 과제](../../docs/RELEASE_HISTORY.md)에 그대로 남아 있다.

- `main`은 보호 브랜치다. push/merge는 Maintainer 이상, 강제 push는 비활성이다. 동료는 Developer 권한으로 Merge Request를 통해 기여한다.

- **빌드 산출물은 git에 커밋하지 않는다.** `dist/`는 `.gitignore` 대상이며 EXE 배포는 **GitLab Releases**(`/-/releases`)를 쓴다. EXE 하나가 약 55.6 MiB이고 PyInstaller 산출물은 델타 압축이 거의 되지 않아, 커밋하면 릴리스마다 통짜 블롭이 히스토리에 영구 누적된다(5개 릴리스면 약 300 MiB). 소스만 받으려는 사람도 전부 내려받게 되고, 나중에 빼려면 히스토리 재작성이 필요하다.

- 전환 설계와 근거: [`docs/superpowers/specs/2026-08-18-gitlab-public-migration-design.md`](../../docs/superpowers/specs/2026-08-18-gitlab-public-migration-design.md)

- 버전별 검증 결과·실행 ID·EXE 크기와 해시는 [릴리스 이력](../../docs/RELEASE_HISTORY.md)과 해당 작업 기록에 남기고, 이 파일에는 영구 규칙과 현재 계약만 둔다. 현재 버전의 최신 검증·EXE는 릴리스 이력 맨 위 항목, 현재 검증은 하네스 보고서와 해당 작업 기록을 본다. 릴리스 이력에는 v3.3~v3.6b 검증·미해결 조사·보류 항목과 2026-10-30에 이 절에서 옮긴 v3.7~v4.5 기록('AGENTS.md에서 옮긴 기록')이 있다.

- GitLab Release 게시는 사용자가 직접 한다.

- `desgn_claude/`는 임시 디자인 작업 폴더이며 Git 추적 대상이 아니다. 프로젝트 탐색·검색·분석 시 제외하고, 사용자가 해당 폴더를 명시적으로 요청하기 전에는 내부 파일을 읽지 않는다.

- 프로젝트 초기 파악 시 과거 구현 계획·완료된 작업 기록·`output/` 결과를 일괄로 읽지 않는다. 현재 작업에 필요한 지침과 관련 자료만 선택해서 읽는다.

- 설정/휴지통 특정 PC 멈춤, 회사 PC 모니터 식별·혼합 DPI/KVM 실기 확인은 별도 후속 과제다. 임시 WAL/SHM 누적은 v4.0a에서 수정했다.

- 라이선스·SBOM·PySide6/Qt 조건·서명 후속 과제는 증빙 없이 완료 처리하거나 삭제하지 않는다.

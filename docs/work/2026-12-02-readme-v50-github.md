# 작업 기록: README·소개 자료 v5.0 최신화와 GitHub 먼저 올리기

작성일: 2026-12-02 / 상태: GitHub 반영·Release v5.0 공개 끝, GitLab 맞추기 남음

## 목표와 범위

- 목표: 외부인이 v5.0을 받을 수 있게 README·상세 안내·소개 슬라이드·소개 영상을 v5.0으로 바꾸고, 공공 GitLab이 점검으로 닫힌 동안 GitHub에 먼저 올린다.
- 변경 대상: `README.md`, `README_detail.md`, `climate-note-intro/`(보기 페이지 둘, `v5.0/` 슬라이드 13장·영상·포스터), `readme/슬라이드*.PNG`(v3.5 그림 6개 삭제), `docs/agent-guides/REPOSITORY.md`, `AGENTS.md` 한 줄, 이 기록.
- 데이터 영향: 없음. 앱 코드·EXE·DB·설정 키를 바꾸지 않는다.
- 제외 범위: 앱 안 새 버전 알림·받기 안내의 GitLab 주소(바꾸면 EXE 다시 빌드), 슬라이드 마무리 장·영상 끝 화면의 '온나라 · GitLab' 문구, README 맨 위 대표 그림 `readme/app.png`.
- 시작 시 사용자 변경: 추적 안 하는 작업 기록 25개·`harness/`·`motion/`은 그대로 둔다.

## 사용자 결정(2026-12-02)

- 공공 GitLab이 11-12부터 점검 중(재개 미정)이라 "일단 GitHub를 최신화, GitLab은 풀리면 맞추기".
- README를 업데이트: 소개 슬라이드, 소개 영상(`output/design/showreel-dynamic-90s-20261201/out/kihu-note-v50-dynamic-90s_share.mp4`), 상세 안내를 v5.0에 맞게.

## 완료 조건

- [x] README 받기 링크가 GitHub Releases(`/releases/latest`)를 연다. 업무망 PC는 온나라 첨부로 받는다고 안내한다.
- [x] 소개 슬라이드 버튼이 v5.0 13장, 소개 영상 버튼이 90초 영상을 연다(같은 Pages 주소 유지).
- [x] 상세 안내 맨 위 v3.5 그림을 v5.0 13장으로 바꾸고 받는 곳·clone 주소·시험 수·소스 받는 곳을 고친다.
- [x] 로컬 OSV 종료 코드 0, 링크·파일 존재 확인, 보기 페이지 브라우저 확인.
- [x] GitHub에 main과 태그 `v5.0` push, Pages에서 두 페이지가 열림.
- [x] GitHub Release v5.0 공개, EXE 첨부(2026-12-02, 아래 진행 참고).
- [ ] GitLab이 열리면 같은 커밋·태그 push와 GitLab Release(사용자).

## 결정과 진행

- 2026-12-02: GitLab 점검 안내 페이지 다시 확인(제목 '공공 GitLab 점검 안내', 재개 '추후 별도 공지'), `git ls-remote origin` 실패. GitHub 저장소는 공개이고 Release는 하나도 없다. GitLab Release 첨부는 로그인 없이 404라(2026-11-09 확인) 외부인 받는 곳은 GitHub Releases가 맞다고 정리했다.
- 올릴 범위: `origin/main`(`fdb9625`) 뒤 705커밋, 새 파일 내용 약 232MB, 20MB 넘는 파일 없음, `security/`·EXE·`.env` 없음.
- 슬라이드는 `output/design/v50-promo-20261130/slides/out/`의 최종판(게시용 폴더와 바이트가 같음)을 영문 번호 이름으로 복사했다(GIF 12장 약 17.3MB, 마무리 PNG 0.3MB).
- 영상은 지정한 `_share.mp4`(26,992,113 bytes)를 그대로 썼다. H.264·AAC, `moov`가 앞에 있어 웹에서 바로 재생된다. 포스터는 같은 폴더 `poster.jpg`.
- 보기 페이지: 같은 주소(`climate-note-intro.html`·`climate-note-video.html`)를 새 내용으로 바꿨다. 흰 바탕, 화살표·키보드·밀기·점으로 넘김, `#번호`로 바로 열기. GIF는 받은 파일로 새 주소를 만들어 처음 장면부터 재생하고, 파일을 직접 열면(받기 실패) 그냥 주소로 보여 준다. 옛 '인터넷이 막힌 PC는 슬라이드 파일 받기' 줄은 GitLab raw 링크라 지우고 온나라 안내로 바꿨다.
- 태그 `v5.0`: 루트 `dist` EXE `286237A2…`는 release `20261129-210846-f29d541cd4`(입력 `66d85cd`)에서 나왔고, 그 뒤 커밋은 문서·소개 자료뿐이라 앱 코드는 같다.
- 2026-12-02(게시 뒤): 사용자 "소개 슬라이드는 이전 꺼로 복원, 그게 좋아" → `climate-note-intro/climate-note-intro.html`을 `b2c2bdf`(2026-11-04 판 11장)와 바이트 같게 되돌렸다. v5.0 그림 13장은 상세 안내 맨 위에만 쓰고, 상세 안내 문구를 '아래 그림은 v5.0 화면' · [소개 슬라이드] · [소개 영상]으로 맞췄다. 소개 영상(90초)은 그대로다. 되돌린 슬라이드의 '돌아가기'(기록이 없을 때)와 받기 링크는 GitLab 주소 그대로다.
- 2026-12-02(오후): 사용자 "하단 v5.0 표시"로 되돌린 슬라이드 하단만 `기후노트 v5.0`으로 고침(`3ce7b69`). 상세 안내 해시 명령에 GitHub 파일 이름 `climate-note_v5.0.exe`를 더함(`8d187c5`). dist EXE(95.6MB)는 원격 전송 한도 30MB를 넘어, 사용자 승인으로 GitHub 초안 Release를 저장된 git 로그인 토큰·API로 만들고 EXE를 첨부했다(GitHub digest `286237a2…` 일치). 사용자 "릴리즈 노트가 너무 길어, README와 중복 제거" → 글을 새 기능 넷·SHA-256·README 안내 한 줄로 줄여 PATCH했는데, 그 시각(04:14:32 UTC)에 Release가 공개로 바뀌었다(`draft` 값을 빼고 고친 것이 원인으로 보임, 초안을 고칠 때는 `"draft": true`를 함께 보낸다). 사용자 "그대로 공개". 로그인 없이 `releases/latest`·직접 받기 주소가 열린다.
- 2026-12-02(오후): 사용자 "소개 슬라이드 안의 받기 링크는 없애줘, 너무 산만해" → 11번째 장의 '최신 버전 받기' 버튼과 아래 두 줄(약 90MB·GPL-3.0)을 뺐다. 배포 HTML은 그 한 줄만 바이트로 고쳤다(받기 주소 선언 포함, 줄 끝 CRLF 13개 유지). 원본 `S11Closing.tsx`·`s11.css`도 같이 고쳤다. 로컬 서버에서 11장 확인, 링크는 '돌아가기' 하나, 콘솔 오류 없음. 사용자: "GitLab이 풀리면 다시 동기화하고 GitLab이 메인이 되어야 해" → `AGENTS.md`·저장소 지침에 '점검 중에만 GitHub 먼저, 재개 뒤 GitLab이 다시 메인'을 적었다. README 받기 링크를 GitLab으로 되돌릴지는 그때 묻는다.
- 알아 둘 점: 앱의 새 버전 알림은 GitLab API를 보므로 GitLab이 열리고 GitLab Release가 올라가기 전에는 v4.9 사용자에게 알림이 가지 않는다(오류 표시 없음). 슬라이드 마무리 장과 영상 끝 화면은 '온나라 · GitLab에서 받기'로 앱 안내와 같다.

## 검증 증거

| 명령/범위 | 상태(통과·실패·미실행) | 실행 ID / 결과 경로 | 검사 입력·유의사항 |
|---|---|---|---|
| 보기 페이지 브라우저 확인(로컬 서버 8768) | 통과 | — | 슬라이드 1→2 넘김, End로 13장, `#7` 바로 열기, 휴대폰 폭 375 가로 넘침 없음, 콘솔 오류 없음. 영상 90초·1920×1080 메타데이터 읽힘 |
| 상대 링크·그림 경로(README·상세 안내·저장소 지침·보기 페이지 JS 목록) | 통과 | — | 없는 경로 0 |
| 로컬 OSV-Scanner `scan source --lockfile requirements.txt:requirements-lock.txt` | 통과 | `output/harness/20260911-212909-security-6420ac33/bin/` 실행 파일 | 35개 패키지, No issues found, 종료 코드 0 |
| 빌드 입력 대비 코드 차이 `git diff 66d85cd e1f65fd`(문서·`readme`·`climate-note-intro` 밖) | 통과 | — | 차이 없음 |
| GitHub push | 통과 | main `fdb9625..e1f65fd`, 태그 `v5.0` → `e1f65fd` | 커밋을 지정해 올림(`git push github e1f65fd:refs/heads/main`) |
| GitHub Pages 실제 주소 | 통과 | — | 두 페이지·GIF·mp4 응답(부분 받기 206, `image/gif`·`video/mp4`), 슬라이드 10번 받은 파일로 표시, 영상 90초·1920 메타데이터 |
| GitHub 저장소 화면 | 통과 | — | README 받기 링크 `releases/latest`, 깨진 그림 0, 상세 안내 슬라이드 13장 모두 표시 |
| 하네스(quick/data/full) | 미실행 | — | 앱 코드·테스트를 바꾸지 않았다 |

## 미해결과 인계

- 남은 문제 / 수동 확인: GitLab 재개 뒤 맞추기, 온나라에서 영상 재생 확인, 되돌린 소개 슬라이드 안 받기 링크가 GitLab 주소(점검 중이라 안 열림).
- 변경한 정본 문서: [저장소 지침](../agent-guides/REPOSITORY.md)(GitHub 먼저 예외·외부 받는 곳·소개 자료 구성), `AGENTS.md` 저장소 줄.
- 다음 행동: GitLab이 열리면 `git push origin <해시>:refs/heads/main`, `git push origin v5.0`, GitLab Release 게시.
- 배포·커밋·push 여부: 사용자 요청으로 GitHub에 push(main `e1f65fd`·태그 `v5.0`, 이 기록 커밋도 뒤이어 GitHub에). GitLab은 점검 중이라 못 올림. Release 글 초안과 영문 이름 EXE 사본은 `output/release/v5.0-github/`(추적 안 함).

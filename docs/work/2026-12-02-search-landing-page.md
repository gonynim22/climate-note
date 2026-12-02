# 작업 기록: 검색용 첫 페이지(GitHub Pages)

작성일: 2026-12-02 / 상태: 페이지·사이트 지도·저장소 주제어·홈페이지 주소 반영 끝. 검색엔진 등록(사용자 몫) 남음

## 목표와 범위

- 목표: 구글·네이버에서 '바탕화면 달력' 같은 일반 검색어로 기후노트가 나오게 한다. 한국어만 지원하므로 한국인을 대상으로 한다(사용자 2026-12-02).
- 배경: Pages 첫 주소(`/climate-note/`)가 404였다. 저장소에는 주제어·홈페이지 주소가 비어 있었다.
- 변경 대상: 루트 `index.html`·`sitemap.xml`(새로 만듦), `climate-note-intro/web/`(그림 15개, 약 3.4MB), 영상 페이지 머리 이름을 첫 페이지 링크로, [저장소 지침](../agent-guides/REPOSITORY.md) 소개 자료 절, 이 기록.
- 데이터 영향: 없음. 앱 코드·EXE·DB·설정 키를 바꾸지 않는다.
- 제외 범위: 다른 제품(DesktopCal) 이름은 공개 페이지에 쓰지 않는다. 그 제품에서 나왔다는 뜻으로 읽힐 수 있어서다. 그 이름은 비교가 목적인 바깥 사이트(AlternativeTo 등)에서만 쓴다.

## 결정과 진행

- 제목 「기후노트 — 무료 윈도우 바탕화면 달력 · 일정 · 메모 프로그램」. 설명·og(카카오톡·네이버 공유 미리보기용 `og.jpg` 1200×600)·canonical을 두었다. 구조화 데이터는 WebSite, SoftwareApplication(DesktopEnhancementApplication, 가격 0원, Windows 10·11), FAQPage다. 평점은 없는 값이라 넣지 않았다.
- 본문은 README·소개 슬라이드 문구에서 사실만 옮겼다: 첫 화면·한눈에 넷·기능 여섯(움직이는 그림)·그 밖에 여섯·만든 까닭(README 앱의 목적)·받기(SHA-256)·자주 묻는 질문 여섯.
- 디자인: 흰 바탕이다. 배경에 옅은 달력 칸 무늬를 깔고, '오늘'에는 빨간 펜 동그라미를 그린다. 기능 번호는 날짜 칸 모양이고, 만든 까닭은 포스트잇 두 장으로 보여 준다. 글꼴은 Pretendard(jsdelivr), 받기 버튼은 README와 같은 `#2563EB`다.
- 그림: ffmpeg가 없어 Pillow로 GIF의 왼쪽 장면(0~835px)만 잘라 움직이는 WebP로 바꿨다. 예: 일정 1.73MB GIF → 417KB. 화면에 가까워질 때 불러온다.

## 검증 증거

| 명령/범위 | 상태 | 결과 | 유의사항 |
|---|---|---|---|
| 로컬 서버(8768) 브라우저 확인 1024폭 | 통과 | 첫 화면·기능·카드·포스트잇·받기·질문·바닥 화면 확인 | Pretendard 적용, 구조화 데이터 JSON 해석 3종, 콘솔 오류 없음 |
| 휴대폰 폭 375 | 통과 | 가로 넘침 0, 제목·버튼·받기 상자 정상 | |
| 그림·링크·사이트 지도 응답 | 통과 | 같은 사이트 주소 21개 모두 200 | |
| 하네스 | 미실행 | — | 앱 코드·테스트를 바꾸지 않았다 |

## 미해결과 인계

- 저장소 설정(사용자 "응, 넣어줘", 2026-12-02): 홈페이지 `https://gonynim22.github.io/climate-note/`, 주제어 calendar · d-day · desktop-calendar · korean · ocr · offline · pomodoro · sticky-notes · todo · windows. 저장된 git 로그인 토큰으로 API를 호출했고(둘 다 HTTP 200), 로그인 없이 조회해 반영을 확인했다. 설명 문구는 그대로 두었다.
- 사용자 몫: 네이버 서치어드바이저·구글 서치 콘솔 등록. URL 접두어 `https://gonynim22.github.io/climate-note/`로 등록하고 HTML 태그 방식으로 소유를 확인한다(받은 meta 태그를 `index.html` head에 넣어 올림). 사이트 지도 `https://gonynim22.github.io/climate-note/sitemap.xml`을 제출한다. 그 밖에 AlternativeTo 등록, 블로그 글, 유튜브 영상.
- 구글 서치 콘솔: 사용자가 HTML 태그 방식을 골랐다. 받은 `google-site-verification` 태그를 `index.html` head에 넣었다(`4704c30`). 실제 주소에 반영된 것을 확인한 뒤 사용자가 '확인'을 누른다. 이 태그는 지우면 소유 확인이 풀리니 남겨 둔다.
- `robots.txt`는 도메인 맨 위(`gonynim22.github.io/robots.txt`)에만 둘 수 있어 만들지 않았다. 사이트 지도는 검색엔진 도구에서 직접 제출한다.
- GitLab이 다시 열려 받기 링크를 바꾸게 되면 이 페이지의 받기 링크 셋도 함께 바꾼다.

# 작업 기록: 개인정보 가림 미니앱

작성일: 2026-11-28 / 상태: 진행 중

## 목표와 범위

- 목표: 사진(JPG·PNG·WEBP·BMP)과 PDF의 개인정보·얼굴을 찾아 테두리로 보여 주고, 사람이 고쳐 확정한 뒤 같은 형식으로 내보내는 선택형 미니앱 `redaction/`. [설계](../superpowers/specs/2026-11-28-redaction-miniapp-design.md), [계획](../superpowers/plans/2026-11-28-redaction-miniapp.md), 앞선 실험 [기록](2026-11-28-auto-redaction-trial.md).
- 변경 대상: 새 폴더 `redaction/`, `main.py`(worker 갈래), `src/optional_mini_apps.py`, `src/ui_mini_apps.py`(주머니 4줄), `src/ui_licenses.py`, `build.spec`, `.gitattributes`, `screen_text/layout.py`·`engine.py`(돌린 각도 돌려주기만), 문서.
- 데이터 영향: 없음. 일정 DB·Export·salt·설정 키·바로가기 6슬롯을 바꾸지 않는다. 가림은 저장하는 자기 데이터가 없다.
- 제외 범위: 한글·오피스·TXT·CSV, 여러 파일 한꺼번에, 가림 규칙 저장.
- 시작 시 사용자 변경: 본 폴더 `main`에 글자 따기 미커밋 변경(`engine.py`·`layout.py`·`table_lines.py` 등)이 있다. 이 작업은 `main` 커밋 `120d5da`에서 가른 `feat/redaction`(작업 폴더 `.claude/worktrees/redaction`)에서 하며 그 변경을 건드리지 않는다.

## 완료 조건

- [ ] 구현할 동작과 유지할 계약: 계획의 과제 0~10, 설계의 받아들이는 기준(합성 글 확실 단계 99.0%·헛가림 0, DDA 그림 99.0%·0, 얼굴 22/22).
- [ ] 관련 자동 검사: `tests/test_redaction_*.py`, 마무리 `full`, `release`와 교대 검증.
- [ ] 필요한 수동 확인: 실제 스캔 문서·휴대폰 사진, 125/150% 배율, 작은 화면, 잠금 중 동작.

## 결정과 진행

- 2026-11-28 과제 0 기준 다시 재기: 작업 폴더 엔진(`120d5da`, 미커밋 변경 없음)으로 실험실 스크립트 사본을 돌림. 바른 글자 `ctx_auto` 99.0%·헛가림 0, DDA 그림 64쪽 `ctx_auto` 99.0%·헛가림 상자 0(DDA 56.9초). 실험 때(미커밋 변경이 얹힌 본 폴더)와 같다. 이 값을 기준으로 삼는다.
- 2026-11-28 과제 0 PDF 주석·입력란 시험: 손으로 쓴 최소 PDF 둘(글자를 덮은 검은 `/Square` 주석, 값이 든 `/Widget` 글 입력란, 둘 다 `/AP` 포함)을 `file_conversion.pdf_reader`로 그림. **둘 다 그려지지 않는다.** 주석 밑의 글자가 그대로 보이고, 입력란 값은 그림에 없다. 결과에서 값이 새지는 않지만(그림에 없으므로) 입력란 내용이 말없이 빠지고, 주석으로 덮어 둔 곳이 벗겨져 보인다. 처리 방법은 설계대로 사용자에게 묻는다. 묻기 전까지는 "알리고 계속"(파일 바이트에서 입력란·주석 흔적을 찾아 확인 화면에 경고)으로 만든다. "받지 않기"로 바꾸는 것은 `pages.open_source`의 한 갈래다.

- 2026-11-28 과제 1~2: 번호 꼴 규칙과 이름·주소 두 단계를 `redaction/detect.py`로 옮김. 합성 64쪽에서 번호 135/135·헛가림 0, 확실 단계 291/294 이상·헛가림 0(`tests/test_redaction_rules.py`·`test_redaction_detect.py`). 모델 4개는 `redaction/models/`에 MANIFEST(크기·SHA-256)와 함께 둠. 내려받은 개정 해시는 기록이 없어 MANIFEST에 저장소 주소만 적었다(보류).
- 2026-11-28 과제 3: 얼굴 찾기(`redaction/faces.py`)는 PIL 대신 `screen_text.engine.resize_bilinear`로 줄인다. 가상 인물 사진 4장(실험실) 측정: 1·6·13·3 = 상자 23개, 얼굴 22/22·헛잡음 0·같은 얼굴 겹친 상자 1(실험과 같다). 장당 0.13~0.19초.

- 2026-11-28 과제 4: 엔진이 기운 그림을 세워 읽었을 때 `RecognizedBoxes.turned`(각도·두 그림 크기·배율·잘라 낸 띠)와 `to_source(x, y)`를 준다. 판독은 그대로다(글자 따기 기존 시험 302개 통과: speed·engine·deskew·deskew_rules·layout). 2도 돌린 합성 화면을 실제 엔진으로 읽어 되돌린 자리가 글자 위에 놓이는지 `tests/test_redaction_textmap.py`가 본다. 본 폴더 `main`의 미커밋 변경도 `RecognizedBoxes.__init__`을 고치므로(rules 인수) 합칠 때 그 한 줄이 겹친다.
- 2026-11-28 과제 5: 쪽 그림·가림·내보내기(`redaction/pages.py`). 결과 PDF 용량(200dpi, A4 10쪽): 글만 있는 쪽 0.56MB/쪽(원본 0.28MB → 5.65MB), 스캔처럼 잡음 있는 쪽 1.02MB/쪽(8.47MB → 10.15MB). 쪽당 2MB 기준 안이라 해상도는 200dpi 그대로 둔다. 내보내기는 10쪽에 0.8~1.4초. PDF 입력란·주석은 파일 바이트(압축된 객체 묶음 포함)에서 흔적을 찾아 `Source.hidden`으로 알린다.

## 검증 증거

| 명령/범위 | 상태(통과·실패·미실행) | 실행 ID / 결과 경로 | 검사 입력·유의사항 |
|---|---|---|---|
| 실험실 `eval_text.py`·`eval_image.py`(작업 폴더 엔진) | 통과(기준과 같음) | 스크래치 실행, 저장 안 함 | 엔진 `120d5da` |
| quick·full·release | 미실행 | | |

## 미해결과 인계

- 남은 문제 / 수동 확인: PDF 입력란·주석 처리 방법(사용자 결정 대기).
- 변경한 정본 문서: 없음(마무리 때 `docs/REDACTION.md` 등).
- 다음 행동: 계획의 과제 1부터.
- 배포·커밋·push 여부: `feat/redaction`에만 커밋. push·main 합치기는 하지 않음.

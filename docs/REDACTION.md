# 개인정보 가림 계약

사진과 PDF에서 개인정보·얼굴을 찾아 테두리로 보여 주고, 사람이 고쳐 확정한 뒤 같은 형식으로 내보내는 **선택형 미니앱**이다. [설계](superpowers/specs/2026-11-28-redaction-miniapp-design.md)와 [구현·검증 기록](work/2026-11-28-redaction-miniapp.md), 앞선 [실험 기록](work/2026-11-28-auto-redaction-trial.md)을 따른다.

## 범위

| 넣는 것 | 내보내는 것 | 방법 |
|---|---|---|
| 사진 JPG/JPEG·PNG·WEBP·BMP | 같은 형식(JPEG는 `.jpg`) | Qt 이미지 플러그인. 픽셀만 새 표면에 그려 EXIF·위치·글 메타데이터를 넘기지 않는다 |
| PDF(100쪽까지) | 그림으로 된 PDF | `QImageReader`의 pdf reader로 쪽마다 200dpi로 그려 `QPdfWriter`로 쓴다. 원래의 글자 층·주석·첨부·작성자 정보는 넘어가지 않는다 |

- 한 번에 파일 하나다. 100MB 넘는 파일, 암호·손상 PDF, 다른 형식은 받지 않는다.
- 한글(HWP·HWPX)·워드·엑셀·TXT·CSV, 여러 파일 한꺼번에, 가림 규칙 저장, 손글씨·도장·서명·바코드 찾기는 범위 밖이다.
- 결과 이름은 `<원래 이름>_가림.<확장자>`이고 같은 이름이 있으면 ` (1)`을 붙인다(`file_conversion.publish_output`). **원본을 덮어쓰거나 바꾸지 않는다.**
- 런타임 오프라인이다. 네트워크 호출·텔레메트리가 없고, 새 패키지를 쓰지 않는다(`onnxruntime`·`numpy`는 화면 글자 따기와 같이 쓴다. `tokenizers`·PIL·QtPdf Python 모듈은 쓰지 않는다).
- 일정 DB·Export·salt·설정 키·바로가기 6슬롯을 바꾸지 않는다. 가림은 저장하는 자기 데이터가 없다(`clear_data`·`reset_note` 없음).

## 찾기

글자 읽기는 화면 글자 따기 엔진(`screen_text.engine.OcrEngine`)을 빌려 쓴다. **가림 쪽 사정으로 엔진의 판독을 바꾸지 않는다.** 엔진에서 받는 것은 글자 상자와, 기운 스캔본을 세워 읽었을 때의 되돌림(`RecognizedBoxes.turned`·`to_source`)뿐이다.

1. **쪽 그림**(`pages.render`): 사진은 EXIF 방향을 바로 세운 그림, PDF는 200dpi(긴 변 4,096px까지).
2. **글자표**(`textmap.assemble`): 글자 상자를 줄로 묶어 글 하나로 만든다. 같은 줄의 상자는 공백 두 칸으로 잇는다(표 칸 경계). 글자마다의 자리는 상자 폭을 글자 폭 가중치(한글 1.0·영숫자 0.55·공백 0.3·문장부호 0.35)로 나눈 어림이다.
3. **번호 꼴 규칙**(`detect.rule_spans`): 주민등록번호, 전화(휴대·지역·070), 전자우편, 카드, 계좌("계좌" 낱말 뒤), 차량번호(번호판 글자만), 생년월일("생" 앞·"생년월일" 뒤). 엔진이 숫자 사이에 끼운 공백은 빼고 맞춘다. 모두 "확실"이다.
4. **이름·주소 모델**(`detect.NameModel`): KoELECTRA 개인정보 NER(int8). 이름·주소 판정만 쓰고 확률 0.9 이상만 받는다.
5. **두 단계**(`detect.tiers`·`context_names`)
   - 확실: 이름표 뒤(성명·담당자·환자명·예금주·사무관·과장 …), "성명" 열의 표 칸, 호칭·직함 앞(님·씨·주무관·…장/…관), 소속 괄호·인용 연도, 이름 뒤 전화 괄호. 주소는 시·도+시·군·구 꼴이나 "주소·소재지" 뒤. 모델이 놓쳐도 강한 이름표 뒤·"성명" 칸의 3자 이름 꼴은 잡는다. 확실히 잡은 3자 이상 이름이 같은 쪽에 맥락 없이 또 나오면 그것도 확실이다(낱말 경계가 맞을 때).
   - 확인 필요: 이름 꼴이고 낱말 경계는 맞지만 맥락이 없는 것, 꼴만 맞는 주소.
   - 버림: 낱말 한가운데(안**지오텐**신), 글자 띄운 두 글자(유 동), 4자(두 글자 성만 허용), 도시계획 도로 이름(대로2-5), 머리글 행·칸 이름.
6. **얼굴**(`faces.FaceFinder`): YuNet 2023mar float. 긴 변을 640으로 줄여 한 번 보고, 큰 그림은 640 조각(128 겹침)으로도 본다. 문턱 0.6, 겹침 0.3. 얼굴은 모두 확실이다.
7. **네모**(`textmap.span_rects`): 구간이 걸친 상자마다 하나. 위아래로 상자 높이의 10%, 좌우로 상자 높이의 50%를 넓힌다(글자 자리가 어림이라 번호 끝자리가 남지 않게). 기운 쪽은 넣은 그림의 좌표로 되돌린 기운 네모를 감싸는 바른 네모다.

규칙·낱말 목록을 고칠 때는 `tests/test_redaction_detect.py`의 수치(합성 64쪽 확실 단계 291/294 이상·헛가림 0)와 실제 문서 측정(작업 기록의 방법)을 함께 본다. 합성 글은 쉬운 자료다. 실제 문서의 헛가림(약 이름·"천원"·토지 지번)은 실제 문서로만 보인다.

읽지 못하는 쪽: 엔진 한도(글자 상자 1,024개·상자 종횡비)에 걸리거나 메모리가 모자란 쪽은 `unread`로 알리고 얼굴만 찾는다. 그 쪽은 "이 쪽은 자동으로 읽지 못했습니다. 직접 가려 주세요."로 보이고 직접 그리기와 내보내기를 막지 않는다.

PDF의 입력란 값과 주석은 pdf reader가 그리지 않는다(2026-11-28 확인). 쪽 그림에 없으므로 결과에서도 빠진다. 파일 바이트(압축된 객체 묶음 포함)에서 흔적을 찾으면 확인 화면에 알린다(`Source.hidden`).

## 가림 보장

- 가림은 쪽 그림 위의 **불투명 화소**다. 검은 상자는 `#000000` 채움, 모자이크는 그 자리를 굵은 칸(짧은 변/6, 최소 8px)의 평균색으로 바꾼다. 반투명·흐림은 쓰지 않는다. 글자는 검은 상자가 기본이고 모자이크는 얼굴에만 고를 수 있다(작은 글자의 모자이크는 되살린 사례가 있다).
- 상자 자리는 쪽 기준 0~1 비율이라 보는 배율과 무관하게 같은 자리를 가린다.
- 내보낸 뒤 결과를 다시 열어 쪽 수·크기를 확인한다. 원본이 읽기 시작 뒤에 바뀌었으면(크기·수정 시각) 내보내지 않는다.
- "확실한 것 모두 가리기"는 확실 단계만 가린다. 확인 필요는 대부분 헛것이라 한꺼번에 가리지 않는다.
- 화면은 "자동 찾기는 놓칠 수 있습니다. 내보내기 전에 쪽마다 확인하세요."를 늘 보인다. 끝 화면은 가리지 않고 남긴 확인 필요 수와 읽지 못한 쪽을 알린다.

## 구조와 수명

```
redaction/
  __init__.py   APP (타일을 눌렀을 때만 창 모듈을 불러온다)
  window.py     창: 넣기 → 읽는 중 → 확인 → 끝, 수명 규약
  canvas.py     쪽 그림과 상자(누르기·옮기기·크기·그리기). 기록을 고치지 않고 신호만 낸다
  marks.py      상자 기록과 되돌리기(순수 Python)
  detect.py     규칙·글자 쪼개기·이름 모델·두 단계, 모델 무결성 확인
  faces.py      얼굴 찾기
  textmap.py    글자표와 글자 구간 → 네모
  pages.py      쪽 그림·가림 칠하기·내보내기
  protocol.py   본체와 worker가 주고받는 틀
  runner.py     본체 쪽: worker 띄우기·시키기·결과 확정
  worker.py     별도 프로세스: 파일 풀기·읽기·찾기·내보내기
  models/       ner.onnx, tokenizer.json, ner_config.json, face.onnx, MANIFEST.json
  licenses/     components.json, MODEL-ATTRIBUTION.txt, Apache-2.0.txt
```

- **별도 프로세스**: `main.py --redaction-worker <파이프 이름> <Job 이름>`이 DB·보안·트레이 import 전에 갈린다. 본체는 파일을 풀지 않는다(깨진 파일이 달력 본체를 죽이지 못한다). worker는 Job 가입 → 파이프 연결 → 본체의 `go` 뒤에만 Qt 디코더와 모델을 부른다. 본체의 Job에 묶여 본체가 죽으면 같이 끝난다. 어떤 틀도 없이 60초가 지나면 끝낸다.
- **주고받는 길**: 본체의 `QLocalServer`(이 사용자만 붙는 이름 있는 파이프)와 worker의 pywin32 파이프. 가리기 전의 쪽 그림과 읽은 글자는 이 길로만 오가고 **디스크·로그·클립보드에 쓰지 않는다.** 디스크에 쓰는 것은 내보내기 결과뿐이고, 저장 폴더 안의 숨김 작업 폴더(`.climatenote-redact-…`)에 다 쓴 뒤 옮긴다. 실패·취소면 지운다.
- **모델 무결성**: `redaction/models/MANIFEST.json`의 크기·SHA-256이 맞을 때만 연다. 다르면 "가림 기능 파일이 손상되었습니다"로 멈춘다.
- **수명 규약**(선택형 미니앱 공용): 숨김·잠금·트레이(`cancel_work`)는 worker를 끝내고 읽은 쪽·고친 내용·되돌리기 기록을 남긴다. 다시 보이면 남은 쪽부터 이어 읽는다. 내보내는 중이었으면 취소한다. 종료·데이터 초기화·사용자가 창을 닫음(`shutdown`)은 worker를 끝내고 모든 상태를 버린다. Esc로는 닫지 않는다(닫으면 고친 내용을 버리므로).
- **주머니**: 타일이 일곱·여덟 개면 4줄(본체 500px)이다. 여섯 이하의 모양(2줄 280·3줄 390)은 그대로다.

## 걷어내기

1. `redaction/` 폴더 삭제
2. `src/optional_mini_apps.py`의 등록 줄, `main.py`의 `--redaction-worker` 갈래, `src/ui_licenses.py`의 `OPTIONAL_LICENSE_FOLDERS`에서 `redaction`, `.gitattributes`의 모델 줄 삭제
3. `tests/test_redaction_*.py`와 `tests/redaction_corpus.py` 삭제. `tests/test_ministry_fighter_app.py`의 등록부 순서와 `tests/test_screen_text_ui.py`의 가림 예외 줄을 되돌린다
4. `AGENTS.md`·`README_detail.md`·`docs/ARCHITECTURE.md`·`docs/TESTING.md`·`docs/agent-guides/MINI_APPS.md`의 해당 항목과 이 문서 삭제
5. `build.spec`은 폴더가 없으면 자동으로 가림 자료를 뺀다. `ui_mini_apps.MAX_VISIBLE_ROWS`(4)와 `RecognizedBoxes.turned`는 그대로 둬도 된다
6. `full` → PowerShell `release`(빌드·격리 실행)로 EXE 크기 감소와 시작을 확인한다

화면 글자 따기를 걷어낼 때는 가림도 함께 걷어낸다(엔진을 빌려 쓴다). `build.spec`도 글자 따기 폴더가 없으면 가림 자료를 넣지 않는다.

## 검증

- `tests/test_redaction_rules.py`·`test_redaction_detect.py`(규칙·두 단계, 합성 64쪽 수치), `test_redaction_faces.py`, `test_redaction_marks.py`, `test_redaction_textmap.py`(기운 스캔 되돌림, 실제 엔진), `test_redaction_pages.py`(네 형식·PDF 왕복, EXIF·투명도·모자이크), `test_redaction_protocol.py`, `test_redaction_runner.py`(실제 worker 프로세스), `test_redaction_canvas.py`, `test_redaction_ui.py`(가짜 runner), `test_redaction_app.py`(등록·아이콘·빌드·고지), `test_redaction_pipeline.py`(그린 문서 → 엔진 → 네모).
- quick·data에는 이 파일들이 없다. 가림을 고치면 `quick --tests tests/test_redaction_*.py`, 주머니·본체 연결·빌드를 건드리면 `full`과 PowerShell `release`다.
- 시험은 합성 글·합성 그림만 쓴다(지어낸 이름·번호). 실제 문서와 가상 인물 사진 측정은 gitignore된 실험실 자료로 하고 결과만 작업 기록에 남긴다. 실제 사람의 문서·사진을 저장소에 넣지 않는다.
- 수동 확인(자동과 구분): 실제 스캔 문서·휴대폰 사진, 125/150% 배율과 혼합 DPI, 작은 화면, 잠금 중 동작.

## 남은 한계

- 실제 문서에서 **놓친** 이름이 얼마나 되는지는 정답이 없어 재지 못했다. 그래서 확인 필요 단계, 직접 그리기, "같은 글자 모두 가리기"를 둔다.
- 엔진은 화면 글자에 맞췄다. 흐리거나 많이 기운 휴대폰 사진, 손글씨는 읽지 못해 가림도 놓친다.
- 글자 자리는 어림이라 네모가 이웃 글자를 반 자쯤 더 가릴 수 있다.
- 역사·소설 속 인물 이름도 이름으로 잡는다.
- 모델 라이선스 원문 일부와 내려받은 개정 해시는 아직 넣지 못했다([릴리스 이력](RELEASE_HISTORY.md)의 보류 과제).

# 「정부대전 2026」 엔딩 구현 계획

> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 3 끝에서 글꼴 바꾼 화면 승인(관문 0)을 받은 뒤에만 과제 8을 시작한다.** 기다리는 동안 과제 4~7을 한다. 과제 5(Codex 그림)는 과제 4가 끝나면 뒤에서 돌리고, 그동안 엔진은 임시 그림으로 만든다.

**목표:** 최종 보스를 이기면 약 65초 서정적 엔딩(보스 둘이 정신을 차림 → 흑화 이유 → 연말 겨울밤 → 주장 장면 → 봄 파티 → 크레딧)이 나오고, 본 엔딩을 제목의 `엔딩 모음`에서 다시 보며, 게임 안 모든 글자를 Neo둥근모로 그린다.

**구조:** 오프닝과 같은 짜임이다. Qt 없는 `ending.py`(자료)·`ending_scenes.py`(틱 → 층)가 장면을 내고, `flow.Game`의 새 화면 `ending`·`endings`가 흐름을 맡고, `render.GamePainter`가 칠한다. 글꼴 크기는 Qt 없는 `view_math.glyph_pixels`가 화면 배율마다 16의 배수로 정한다.

**기술:** Python 3.13, PySide6 6.11.2(그림 읽기에 Qt의 `qwebp`), pytest. 새 의존성 없음. 글꼴 Neo둥근모 v1.600(SIL OFL 1.1). 그림은 Codex(`codex exec -i …`, 대표 그림 README 규칙). 개발 도구만 Pillow.

**설계 문서:** [엔딩 설계](../specs/2026-11-16-ministry-fighter-ending-design.md)(승인 2026-11-16). 함께 볼 것: [오프닝 설계](../specs/2026-11-15-ministry-fighter-opening-design.md) 7·8절(숨김·건너뛰기·그리기), [진화 보스 설계](../specs/2026-11-15-ministry-fighter-evolved-bosses-design.md) 9·12절, [원 설계](../specs/2026-11-12-ministry-fighter-design.md) 2·7·9절, [대표 그림 README](../../../tools/ministry_fighter_art/reference/README.md).

## 이 계획에서 제가 정한 것 (설계 13절이 맡긴 것, 뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 글자 크기 식 | `glyph_pixels(px, k)` = px·k에 가장 가까운 16의 배수(같으면 작은 쪽, 최소 16). 16이 px·k의 1.5배를 넘으면 `None`(맑은 고딕으로 그림) | 도트가 또렷한 크기만 쓴다. 배율 1·2의 작은 글자가 두세 배로 커지지 않게 |
| 판 짜기 폭 | `glyph_dots(px)` = 배율 3·4·5·6에서 그 글자의 도트 높이 가운데 가장 큰 값. `screens.text_width`가 한글 한 자를 이만큼, 나머지를 그 절반으로 잰다 | 판 배치는 배율과 무관한 도트라, 가장 큰 경우(배율 5: 작은 글자 6.4도트)에 맞춘다 |
| 글꼴 자리 | `ministry_fighter/fonts/neodgm.ttf`·`LICENSE.txt`(neodgm 저장소 원문)·`NOTICE.txt`(판·출처·SHA-256·저작권 고지). `.gitattributes`에 `ministry_fighter/fonts/* -text` | 게임을 빼면 같이 빠진다. 바이트를 지켜 해시가 맞는다 |
| 테두리 | 픽셀 글꼴이면 테두리 칸 = 글꼴 한 칸(`size // 16` 화소) | 테두리도 도트로 또렷하게 |
| 엔딩 시간표 | 길이 3900틱(65초). 장면 시작 `[0, 540, 1440, 2100, 2700, 3360]`(① 0초·② 9초·③ 24초·④ 35초·⑤ 45초·⑥ 56초) | 설계 5절 |
| 글 띠 | 한 번에 한 줄. 장면의 줄을 장면 길이에 고르게 나눈다(①은 180틱 뒤부터, 나머지는 30틱 뒤부터). 24틱에 걸쳐 떠오르고 다음 줄 24틱 전부터 옅어진다. 글자 크기 6(배율 3에서 16화소) | 설계 5절 '글 띠 규칙' |
| ① 기운 걷힘 | 120~180틱에 두 보스 둘레에만 흰 상자(알파 0→110→0)와 오프닝 그림 `sparkle`, 150틱에 몸 그림을 원래 모습으로 바꾼다. 몸 그림은 `exhausted` 마지막 장(주저앉음). 화면 전체를 덮지 않는다 | 번쩍임 없이(설계 3절). `Figure`에 투명도를 더하지 않는다 |
| 그림 움직임 | ② 1.00→1.06배로 다가감, ③ 1.08배 그림이 아래로 내려옴(눈길이 위로), ④ 1.06배 그림이 옆으로 흐름, ⑤ 1.06→1.00배로 물러남, 장면 사이 30틱 겹쳐 바뀜. 눈송이(③)·꽃잎(⑤⑥) 40개는 틱과 번호로만 정하는 식(난수 없음) | 설계 5절·6.3. 녹화·시험이 늘 같다 |
| 말하는 사람 색 | 대표색을 흰색과 섞어 상대 밝기 0.45 이상이 될 때까지 밝힌다(`speaker_color`) | 설계 9.2 |
| 엔딩 그림 이름 | `data/2026/ending/{dusk,night,spring}.webp`, `captain_<id>.webp` 스물. 모두 1344×756, WebP 품질 90 | 설계 6.2 |
| 이름 자료 | 협업 상대 약칭·대표색은 오프닝 출전 순서(`opening.roll_call`, 스무 명)에서 읽는다. 오프닝 자료를 못 읽으면 엔딩도 없다(우승 화면으로) | 명단 밖 여섯도 짝으로 나온다(노동부의 짝 성평등부) |
| 엔딩 기록 조건 | 보스 회전이 있는 대회를 끝냈고 엔딩 자료가 있으며 주장이 엔딩 자료에 있을 때만 `endings`에 넣고 엔딩을 튼다. 그 밖은 지금처럼 우승 화면 | 보스 없는 시험용 다섯 판 대회는 그대로 |
| 엔딩 모음 칸 | 스무 칸 = 명단 차례(`edition.characters`) + 남은 칸 `?`. 저장에 있어도 명단·엔딩 자료에 없는 식별자는 세지 않는다 | 설계 7.5 |
| 화면 사진 도구 | `tools/dev_ministry_fighter_reel.py --screens`(배율 3, 제목·팀 짜기·대진 소개·겨루기·이긴 결과·진 결과·멈춤·기술표·우승) | 관문 0의 전후 비교 |

## 전체 제약

- **일정 데이터·앱 본체를 건드리지 않는다**: 일정 DB·salt·설정 키·백업·Export, `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`·`tests/conftest.py`·`tools/verify.py`를 고치지 않는다. 게임은 아직 배포 빌드에 들어가 있지 않다(라이선스 창 목록 연결은 원 설계 14절 5단계).
- 규칙 모듈(`content`·`ending`·`ending_scenes`·`flow`·`screens`·`progress`·`labels`·`hud`·`view_math`·`opening_scenes` 등)은 PySide6·시계·파일 쓰기를 쓰지 않는다(브라우저 확인판이 같은 모듈을 돌린다).
- 금지: `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`, 문자열 변수 이름 끝 `ip`, `bare except`, 이유 없는 `except: pass`.
- 글꼴: Neo둥근모 v1.600 기본 판 `neodgm.ttf`를 https://github.com/neodgm/neodgm/releases/download/v1.600/neodgm.ttf 에서, 라이선스 원문을 https://github.com/neodgm/neodgm/blob/v1.600/LICENSE.txt 에서 받는다(사용자가 설계 승인으로 허락). 글꼴 파일을 고치지 않는다. 16화소 배수·안티에일리어싱 끔·흉내 낸 굵게 끔.
- 엔딩에 흰 번쩍이 없다. 어느 1초에도 큰 밝기 변화가 3번 이하(오프닝 시험의 `_transitions` 잣대). 배율 6에서 한 틱 그리기 16ms 이하.
- 엔딩 그림: WebP 품질 90, 1344×756, 전체 8MB 이하. Codex 원본·요청서는 메인 작업 폴더 `output/design/ministry-fighter-ending/<이름>/`(추적 안 함)에 두고 `manifest.json`에 SHA-256.
- 그림 규칙: 대표 그림 README 규칙 1~8(등장하는 캐릭터마다 `-i tools/ministry_fighter_art/reference/<id>.png`, "Keep each fighter exactly as in the attached reference illustration…" 문장, 글자·숫자·로고·정부 상징 없음, 단정한 자세, 손 확대 확인, 잘못 그린 그림은 화소를 고치지 않고 새로 그림). 견본 `night`는 승인됐으니 다시 그리지 않는다.
- Codex 실행: `codex exec -s workspace-write --skip-git-repo-check -C <폴더> -i <기준 그림>… -o codex_last.txt - < codex_prompt.md > codex_log.txt 2>&1`(설정 gpt-6.1-sol·medium). 뒤에서 돌리고 끝날 때 결과를 본다. 한 장당 다시 그리기는 한 번까지 묻지 않는다.
- 엔딩 문구는 설계 5절·5.1의 글 그대로(사용자 승인). 바꾸면 사용자에게 묻는다. 크레딧의 '만든이' 줄은 사용자 결정이다.
- `PY` = `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`, ffmpeg = `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`. 작업 폴더 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`에서 실행한다. 브랜치 `ministry-fighter`에만 커밋하고, main 병합·push는 사용자가 말할 때만.
- 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌린다(기존 도구와 같다).
- 검증은 가볍게(사용자 결정 2026-11-14): 과제마다 바꾼 시험 파일만, 묶음 끝에 `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py` 한 번, 다른 AI의 코드 검토 한 번. 승률 시험은 계속 꺼 둔다.
- 커밋 메시지는 `feat: 정부대전 …`처럼 한국어, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **엔딩 도중 창을 닫거나 앱을 끈다**: 다시 열면 오프닝 → 보스 열림 알림(처음 우승이었으면, 한 번만) → 제목, 엔딩 모음에는 그 엔딩이 있다(과제 6·7 시험).
2. **마지막 타격 때 공격 키를 누르고 있거나 연타한다**: 엔딩이 넘어가지 않는다. Esc만, 60틱 뒤부터(과제 7 시험).
3. **작은 화면(배율 1·2)과 150%·175% 화면(배율 5)**: 배율 1·2는 맑은 고딕으로, 배율 5에서도 모든 화면의 글이 판 안에 든다(과제 2·3 시험).
4. **주장이 기획처·재경부이거나 짝이 명단 밖(성평등부)**: 장면 ④의 이름·색이 오프닝 출전 순서에서 오고, 장면 ①은 보스 둘만이다(과제 8 시험).
5. **옛 저장·다른 판의 저장**: `unlock_notice`가 없는 저장은 거짓, `endings`에 지금 명단에 없는 식별자가 있어도 열리고 엔딩 모음은 그것을 세지 않는다(과제 6·9 시험).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `ministry_fighter/fonts/neodgm.ttf`·`LICENSE.txt`·`NOTICE.txt`(새), `.gitattributes` | 글꼴(과제 2) |
| `ministry_fighter/view_math.py`, `content.py`(`font_file`), `render.py` | 글자 크기 식·글꼴 읽기·또렷한 글자(과제 2), 엔딩 그리기(과제 8) |
| `ministry_fighter/screens.py`, `hud.py`, `labels.py` | 새 글꼴에 맞춘 배치(과제 3), 엔딩 모음 화면·문구(과제 9) |
| `ministry_fighter/ending.py`(새), `data/2026/ending/ending.json`·`*.webp`(새) | 엔딩 자료(과제 4·5) |
| `ministry_fighter/progress.py` | `unlock_notice`, `with_ending`(과제 6) |
| `ministry_fighter/flow.py`, `window.py` | 엔딩·엔딩 모음 흐름, 알림 저장(과제 7·9) |
| `ministry_fighter/ending_scenes.py`(새) | 틱마다 엔딩 층(과제 8) |
| `tools/dev_ministry_fighter_ending_art.py`(새), `tools/ministry_fighter_art/ending_prompt.md`·`ending_art.json`(새) | 그림 정리·요청서 틀(과제 4·5) |
| `tools/dev_ministry_fighter_reel.py`, `tools/dev_ministry_fighter_preview.py` | `--screens`(과제 1), `--ending`·`--start ending`(과제 10) |
| `tests/test_ministry_fighter_{view_math,render,screens,ending,tournament,flow,window,tools,content}.py`, `tests/test_packaging.py`, `tests/test_source_layout.py` | 과제마다 |
| `docs/work/2026-11-13-ministry-fighter.md`, 설계 문서들, 대표 그림 README | 과제 10 |
| `output/design/ministry-fighter-20261113/web/`(추적 안 함) | 브라우저 확인판(과제 10) |

---

### Task 1 (과제 1): 화면 사진 도구와 바꾸기 전 사진

**파일:** 고치기 `tools/dev_ministry_fighter_reel.py`. 시험 `tests/test_ministry_fighter_tools.py`.

**Interfaces:** Produces: `write_screens(out: Path, k: int = 3) -> Path` — `out/screens/`에 `title.png`·`pick.png`·`versus.png`·`fight.png`·`result_win.png`·`result_loss.png`·`paused.png`·`movelist.png`·`champion.png`(모두 224k×126k)를 쓰고 폴더를 돌려준다. 명령줄 `--screens`.

- [ ] 실패하는 시험: `test_write_screens_covers_the_menu_screens(qapp, tmp_path)` — 아홉 파일이 있고 각각 `QImage` 크기가 672×378이다.
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_tools.py -q -k write_screens` → `write_screens` 없음.
- [ ] 구현: 실제 자료로 `flow.Game`을 만들어(씨앗 고정) 각 화면 상태로 옮긴 뒤 `render.GamePainter.frame(game, k)`로 저장한다. 상태 만들기는 `tests/test_ministry_fighter_flow.py`의 `saved`·`to_fight`·`end_bout`와 같은 방법(겨루기는 몇 틱 돌린 뒤 찍는다).
- [ ] 통과 확인: 같은 명령 → 통과.
- [ ] **바꾸기 전 사진**: `PY tools/dev_ministry_fighter_reel.py --screens --out output/design/ministry-fighter-ending/screens-before` → 아홉 장.
- [ ] 커밋: `feat: 정부대전 영상 도구 --screens(메뉴 화면 사진)`.

### Task 2 (과제 2): Neo둥근모 들이기와 또렷한 글자

**파일:** 만들기 `ministry_fighter/fonts/neodgm.ttf`·`LICENSE.txt`·`NOTICE.txt`. 고치기 `.gitattributes`, `ministry_fighter/view_math.py`, `ministry_fighter/content.py`, `ministry_fighter/render.py`. 시험 `tests/test_ministry_fighter_view_math.py`·`test_ministry_fighter_render.py`.

**Interfaces:**
- Produces:
  - `view_math.GLYPH = 16`, `view_math.glyph_pixels(px: int, k: int) -> int | None`, `view_math.glyph_dots(px: int) -> float`(정한 것 표).
  - `content.font_file() -> Path` = `resource_root() / "ministry_fighter" / "fonts" / "neodgm.ttf"`.
  - `render.game_family() -> str | None`: 글꼴을 `QFontDatabase.addApplicationFont`로 처음 한 번 읽어 가족 이름을 기억한다. 없거나 못 읽으면 `None`이고 `app_error`에 `정부대전 글꼴을 읽지 못했습니다` 한 줄(처음 한 번). `render.reset_game_family()`(시험용).
  - `render.text_font(text, k)`: 가족이 있고 `glyph_pixels(text.px, k)`가 있으면 그 가족·그 화소·`NoAntialias`·`PreferNoHinting`·굵게 끔, 아니면 지금 맑은 고딕 식 그대로.
  - `render.text_rect(text: Text, k: int) -> tuple[int, int, int, int]`(화면 화소 x, y, 폭, 높이): `draw_text`와 같은 자리 계산을 쓴다.
  - `draw_text`: 픽셀 글꼴이면 그리는 동안 `TextAntialiasing`을 끄고 테두리 칸을 `size // 16`으로.
- [ ] 글꼴을 받는다: 위 주소의 `neodgm.ttf`와 `LICENSE.txt`(원문 그대로)를 `ministry_fighter/fonts/`에 둔다. `NOTICE.txt`에 판(v1.600)·출처 주소·두 파일의 SHA-256·고지 "Copyright © 2017-2024, Eunbin Jeong (Dalgona.), with Reserved Font Names 'Neo둥근모' and 'NeoDunggeunmo'."를 적는다. `.gitattributes`에 `ministry_fighter/fonts/* -text`.
- [ ] 실패하는 시험(view_math): `test_glyph_pixels_pick_the_nearest_multiple_of_16` — `(5,3)→16, (6,3)→16, (9,3)→32, (12,3)→32, (14,3)→48, (15,3)→48, (5,4)→16, (6,4)→16, (9,4)→32, (5,5)→32, (6,5)→32, (5,6)→32, (6,2)→16, (5,2)→None, (5,1)→None`. `test_glyph_dots_is_the_biggest_of_scales_3_to_6` — `glyph_dots(5) == glyph_dots(6) == 6.4`, `glyph_dots(9) == pytest.approx(32 / 3)`.
- [ ] 실패하는 시험(render, `qapp`):
  - `test_game_text_uses_neodgm_at_multiples_of_16` — 위 표의 `None` 아닌 쌍마다 `text_font(Text(0, 0, "가", px), k)`의 `families()[0] == game_family()`, `pixelSize() % 16 == 0`, `bold()`가 거짓.
  - `test_pixel_text_has_no_soft_edges` — 검은 바탕 그림에 `Text(2, 2, "가나A", 5, color=WHITE, outline=None)`을 배율 3으로 그리면 쓰인 색이 검정·흰색 둘뿐이다.
  - `test_tiny_scales_fall_back_to_the_system_font` — `(5, 1)`·`(5, 2)`는 `families()[0] == "Malgun Gothic"`.
  - `test_a_missing_font_falls_back_once(monkeypatch, caplog)` — `content.font_file`을 없는 경로로, `reset_game_family()` 뒤 `game_family()`가 `None`, 글자는 맑은 고딕, 오류 줄은 두 번 불러도 한 번.
  - `test_text_rect_matches_where_draw_text_paints` — 배율 3·5에서 흰 글자를 그린 칠한 화소의 경계 상자가 `text_rect` 안이다.
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_view_math.py tests/test_ministry_fighter_render.py -q -k "glyph or neodgm or soft_edges or fall_back or text_rect"`.
- [ ] 구현한다. `_warm_text`도 새 글꼴로 한 번 그린다.
- [ ] 통과 확인: `PY -m pytest tests/test_ministry_fighter_view_math.py tests/test_ministry_fighter_render.py -q` → 기존 시험 포함 통과(글자 자리 픽셀을 보는 기존 시험이 깨지면 과제 3에서 함께 고치고 여기서는 그 이름을 적어 둔다).
- [ ] 커밋: `feat: 정부대전 글꼴 Neo둥근모(16화소 배수, 또렷하게)`.

### Task 3 (과제 3): 모든 화면을 새 글꼴에 맞추기 (관문 0)

**파일:** 고치기 `ministry_fighter/screens.py`(`text_width`·배치), `ministry_fighter/hud.py`(상태 표시 글자 자리), `ministry_fighter/labels.py`(글꼴에 없는 글자를 바꿀 때만), `render.py`(`FALLBACK_OK`). 시험 `tests/test_ministry_fighter_screens.py`·`test_ministry_fighter_render.py`.

**Interfaces:**
- Consumes: `view_math.glyph_dots`, `render.text_rect`, `render.game_family`.
- Produces: `screens.text_width(words: str, px: int) -> int` = `ceil(한글·전각 수 × glyph_dots(px) + 나머지 수 × glyph_dots(px) / 2)`. `render.FALLBACK_OK: frozenset[str]` — 글꼴에 없어 맑은 고딕으로 그리기를 허락한 글자(처음엔 빈 집합. 글꼴 가족 목록은 `[neodgm, "Malgun Gothic", "Segoe UI Symbol"]`이라 Qt가 그 글자만 대신 그린다).
- [ ] 실패하는 시험:
  - `test_text_width_follows_the_pixel_font`(screens): `text_width("가나", 5) == 13`, `text_width("ab", 5) == 7`, `text_width("가a", 5) == 10`.
  - `test_every_game_string_is_in_the_font`(render, `qapp`): `labels` 모듈의 모든 글(str, 그리고 tuple·list·dict 안의 str을 끝까지)과 `ministry_fighter/data/2026/**/*.json`의 모든 str 값의 글자 가운데 `QFontMetrics(neodgm).inFontUcs4`가 거짓인 글자가 `FALLBACK_OK` 밖에 없다.
  - `test_every_screen_text_fits_its_panel_at_scales_3_to_6`(render, `qapp`, 매개변수 k=3·4·5·6): 제목·새 대회 묻기·팀 짜기·연습 고르기·순서 바꾸기·대진 소개(보통·보스)·겨루기(상태 표시 글자 포함)·이긴 결과·진 결과·우승·보스 열림 알림·안내·멈춤(대회·연습)·기술표(열네 명 모두)·진화 장면 마지막 틱에서, `screens.layers(game)`(겨루기는 `hud` 글자도)의 글자마다 `text_rect`가 화면 안이고, 글자의 기준점이 어떤 판 바탕 상자(`PLATE` 색 상자) 안이면 그 상자 안에 든다(1도트 여유).
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py -q -k "text_width or in_the_font or fits_its_panel"` → 넘치는 글자·없는 글자 목록이 나온다. 목록을 작업 기록 초안에 적는다.
- [ ] 없는 글자를 고친다: 먼저 같은 뜻의 글꼴 안 글자로 바꾼다(`labels`·자료 json). 기술표 방향 표시처럼 바꾸면 뜻이 흐려지는 글자만 `FALLBACK_OK`에 넣고 그 까닭을 주석 한 줄로 적는다.
- [ ] 넘치는 글자를 고친다: A안 모양(판·금색 강조·자리 차례)은 유지하고 판 크기·줄 간격·글자 크기(`px`)만 고친다. 같은 화면 안 글자 크기 차례는 지킨다.
- [ ] 통과 확인: `PY -m pytest tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_hud.py -q` → 통과.
- [ ] **관문 0**: `PY tools/dev_ministry_fighter_reel.py --screens --out output/design/ministry-fighter-ending/screens-after`로 찍고, 바꾸기 전·뒤를 화면마다 좌우로 붙인 한 장(scratchpad 스크립트, Pillow)을 SendUserFile로 보낸다. **승인을 기다린다**(기다리는 동안 과제 4~7). 고치라는 것이 있으면 고치고 다시 보낸다.
- [ ] 승인되면 커밋: `feat: 정부대전 모든 화면을 Neo둥근모에 맞춤`.

### Task 4 (과제 4): 엔딩 자료와 그림 정리 도구

**파일:** 만들기 `ministry_fighter/ending.py`, `ministry_fighter/data/2026/ending/ending.json`, 임시 그림 `data/2026/ending/*.webp` 스물셋, `tools/dev_ministry_fighter_ending_art.py`, `tools/ministry_fighter_art/ending_prompt.md`·`ending_art.json`. 고치기 `tests/test_source_layout.py`(개발 도구 목록에 새 도구), `tests/test_packaging.py`. 시험 `tests/test_ministry_fighter_ending.py`(새)·`test_ministry_fighter_tools.py`.

**Interfaces:**
- Consumes: `opening.RollEntry`(`id`·`short_name`·`accent`), `content.ContentError`·`_read`·`Edition`.
- Produces:
  - `ending.SCENE_KEYS = ("wake", "dusk", "night", "captain", "spring", "credits")`, `ending.COMMON = ("dusk", "night", "spring")`, `ending.PICTURE_SIZE = (1344, 756)`, `ending.LIMIT_BYTES = 8 * 1024 * 1024`.
  - `@dataclass(frozen=True) Line(who: str | None, text: str)`, `Captain(id: str, partner: str, lines: tuple)`(두 줄 str), `Ending(length: int, scenes: tuple, lines: dict, captains: dict, credits: tuple, farewell: tuple, names: dict, pictures: dict)`. `lines`는 장면 키(`wake`·`dusk`·`night`·`spring`) → `Line` 튜플, `credits`는 (역할, 이름) 튜플들, `names`는 식별자 → (약칭, 대표색)(스무 명), `pictures`는 그림 이름(`dusk`·`night`·`spring`·`captain_<id>`) → Path.
  - `ending.image_size(path: Path) -> tuple | None`: WebP 머리의 (폭, 높이). `RIFF…WEBP` 다음 덩어리가 `VP8 `이면 바이트 26~29의 14비트 둘, `VP8L`이면 바이트 21~24의 14비트 둘(+1), `VP8X`면 바이트 24~29의 24비트 둘(+1). 그 밖·읽기 실패는 `None`.
  - `ending.load_ending(folder: Path, edition: Edition, roll_call: tuple, year: int = 2026) -> Ending`. 문제가 하나라도 있으면 `ContentError`. 검사: `length`·여섯 `scenes`가 늘어나는 정수이고 마지막이 `length`보다 작다, `lines`의 네 키, 말하는 사람은 명단 식별자이거나 `null`, 글은 빈 글이 아니다, `captains` 키 집합 = 출전 순서 스무 식별자, 짝은 출전 순서 안·자기 아님·스물이 모두 다름, 주장 글 두 줄, `credits` 넷 이상의 (역할, 이름), `farewell` 두 줄, 그림 스물셋이 있고 `image_size == PICTURE_SIZE`.
  - 도구: `SIZE = (1344, 756)`, `QUALITY = 90`, `prepare(source: Path, out: Path, name: str) -> Path`(16:9 가운데 자르기 → LANCZOS → WebP 품질 90·method 6, `ending_art.json`에 원본 SHA-256 앞 16자), `placeholder(out: Path, name: str) -> Path`(글자 없는 단순 그라데이션·도형, 이름마다 색이 다름), `contact(folder: Path, out: Path) -> Path`(주장 스물을 출전 순서 5×4로, 칸 밑에 식별자). 명령줄 `source --name`, `--placeholder`, `--contact PNG`.
- [ ] `ending.json`을 쓴다: 설계 5절의 대사·이야기 글(①은 `wake`, 말하는 사람 `finance`·`budget`), 5.1 표의 주장 스물(짝·두 줄), 5절 ⑥의 크레딧 넷(만든이·그림 도움·만들기 도움·글꼴)과 마지막 인사 둘. 시간표는 정한 것 표.
- [ ] `ending_prompt.md`: 견본 요청서(`output/design/ministry-fighter-ending/sample-night/codex_prompt.md`)의 머리·그림체·규칙·크기 절을 틀로 옮기고 장면 절·등장인물 절 자리를 비워 둔다. 손 확인 문장(어느 손이 그림의 어느 쪽, 엄지 방향)과 "아래 25%는 글 띠 자리로 조용히"를 넣는다.
- [ ] 실패하는 시험(`test_ministry_fighter_ending.py`):
  - `test_shipped_ending_loads_with_twenty_captains` — 출전 순서 스물이 모두 주장, `length == 3900`, `scenes == (0, 540, 1440, 2100, 2700, 3360)`, `captains["climate"].partner == "industry"`, `captains["defense"].partner == "interior"`, 짝 스물이 서로 다르다, `credits[0] == ("만든이", "기후에너지환경부 보문산불주먹")`, `farewell[-1] == "내년 대회에서 다시 만나요."`.
  - `test_bad_ending_data_are_problems`(매개변수, `tmp_path`에 자료 복사 후 고침): 짝이 자기 자신, 짝 겹침, 주장 하나 빠짐, 명단 밖 말하는 사람, 빈 글, 그림 하나 없음, 그림 크기 다름, 장면 시작이 줄지 않음 → 각각 `ContentError`.
  - `test_image_size_reads_three_webp_kinds(tmp_path)` — Pillow로 만든 손실(`VP8 `)·무손실(`VP8L`)·알파 있는 손실(`VP8X`) WebP 셋의 크기가 맞고, PNG·빈 파일은 `None`.
  - `test_ending_pictures_fit_the_size_limit` — `data/2026/ending/*.webp` 합이 `LIMIT_BYTES` 이하.
  - (tools) `test_placeholder_writes_twenty_three_webp_pictures(tmp_path)`, `test_prepare_crops_to_sixteen_by_nine(tmp_path)`(1672×941 → 1344×756 WebP, 표에 해시).
  - (packaging) `test_qt_webp_reader_is_not_excluded` — `build.spec` 글에 `qwebp`·`imageformats`가 없다.
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_tools.py tests/test_packaging.py -q -k "ending or webp or placeholder or prepare"`.
- [ ] 구현하고 `PY tools/dev_ministry_fighter_ending_art.py --placeholder`로 임시 그림 스물셋을 만든다(그다음 `night`는 바로 견본에서 `prepare`).
- [ ] 통과 확인: 같은 명령에서 `-k`를 빼고, `tests/test_source_layout.py`도 함께 → 통과.
- [ ] 커밋: `feat: 정부대전 엔딩 자료와 그림 정리 도구(임시 그림)`.

### Task 5 (과제 5): Codex 엔딩 그림 스물둘 (관문 2, 뒤에서)

**파일:** 메인 작업 폴더 `output/design/ministry-fighter-ending/<이름>/`(요청서·기준 그림 사본·원본·기록), `manifest.json`. 저장소: `data/2026/ending/*.webp`, `tools/ministry_fighter_art/ending_art.json`.

- [ ] 공통 둘의 요청서를 `ending_prompt.md` 틀로 쓴다. `dusk`: 설계 6.2 표의 내용, 기준 그림 `reference/budget.png`·`finance.png`, 오프닝 `quality_reference.png`·`venue_reference.png`(견본 폴더에 있다). `spring`: 스무 명(오프닝 `group-b/codex_prompt.md`의 등장인물 스무 줄을 그대로), `reference/roster.png`·`quality_reference.png`·`venue_reference.png`, 위 35% 비움.
- [ ] 둘을 뒤에서 그린다(전체 제약의 Codex 실행). 끝나면 손·얼굴·글자 없음·옷과 색을 확대해 확인하고, 틀린 것은 한 번 다시 그린다.
- [ ] 두 장을 SendUserFile로 보내고 **승인을 기다린다**. 승인 전에는 주장 그림을 시작하지 않는다.
- [ ] 주장 스물의 요청서를 쓴다: 장면 = 5.1 표의 그림 칸(영어로), 주장 왼쪽·짝 오른쪽, 같은 크기, 두 기준 그림 `reference/<주장>.png`·`reference/<짝>.png`와 `quality_reference.png`. 성평등부는 정령(README 표), 해수부 안대·교육부 안경·국토부 선글라스를 적는다.
- [ ] 다섯 장씩 뒤에서 그리고, 끝날 때마다 확인한다(틀리면 한 번 다시).
- [ ] 스물이 모이면 `prepare`로 바꾸고 `--contact output/design/ministry-fighter-ending/captains_contact.png`를 SendUserFile로 보낸다. **승인을 기다린다**. 고치라는 그림만 다시 그린다.
- [ ] 공통 셋·주장 스물을 모두 `prepare`로 `data/2026/ending/`에 넣고, `manifest.json`(이름 → 원본 SHA-256)을 쓴다. `PY -m pytest tests/test_ministry_fighter_ending.py -q` → 통과(크기 8MB 이하 포함).
- [ ] 커밋: `feat: 정부대전 엔딩 그림 스물셋`.

### Task 6 (과제 6): 보스 열림 알림과 본 엔딩 저장

**파일:** 고치기 `ministry_fighter/progress.py`. 시험 `tests/test_ministry_fighter_tournament.py`(진행 저장 시험이 있는 곳).

**Interfaces:** Produces: `Progress.unlock_notice: bool = False`(맨 끝 칸). `to_dict`에 `"unlock_notice"`. `from_dict`: 없으면 거짓, 참·거짓이 아니면 `ProgressError("보스 열림 알림이 맞지 않습니다")`. `progress.with_ending(p: Progress, captain: str) -> Progress`: `endings`에 없으면 끝에 더한다.

- [ ] 실패하는 시험: `test_unlock_notice_round_trips_and_defaults_to_false`(옛 저장 사전에 키 없음 → 거짓, 참 왕복), `test_a_bad_unlock_notice_is_a_bad_save`(`"yes"` → `ProgressError`), `test_with_ending_adds_each_captain_once`(`climate` 두 번 → `("climate",)`, 이어 `defense` → 차례 유지), `test_unknown_ending_ids_load`(`endings: ["future_ministry"]` → 그대로 읽는다).
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_tournament.py -q -k "unlock_notice or with_ending or unknown_ending"`.
- [ ] 구현. 모듈 설명의 '5단계에서 채운다' 줄을 고친다.
- [ ] 통과 확인: `PY -m pytest tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_savefile.py -q`.
- [ ] 커밋: `feat: 정부대전 보스 열림 알림과 본 엔딩을 저장`.

### Task 7 (과제 7): 엔딩 흐름

**파일:** 고치기 `ministry_fighter/flow.py`, `ministry_fighter/window.py`. 시험 `tests/test_ministry_fighter_flow.py`·`test_ministry_fighter_window.py`.

**Interfaces:**
- Consumes: `ending.Ending`·`load_ending`, `progress.with_ending`, `Progress.unlock_notice`.
- Produces:
  - `Game(…, ending=None)`, `Game.ending`, `Game.ending_captain: str | None`, `Game.skip_hint: bool`(속성: 엔딩에서 Esc 아닌 키를 누른 뒤 `SKIP_HINT_TICKS`틱 동안 참).
  - `flow.ENDING_SKIP_GUARD = 60`, `flow.SKIP_HINT_TICKS = 120`. 새 화면 `"ending"`.
  - 대회가 끝나는 `_settle`: 보스 회전이 있고(`advanced.stages > TEAM_STAGES`) `self.ending`이 있고 주장(`advanced.team[0]`)이 `ending.captains`에 있으면 `with_ending`·`ending_captain`·`_after_bout = "ending"`, 아니면 `"champion"`. 보스가 처음 열리면 `bosses_open`과 `unlock_notice`를 참으로(같은 저장). `_unlocked_now`는 없앤다.
  - `ending`: `clock >= ending.length`이면 우승 화면. Esc(`menu`)는 `ENDING_SKIP_GUARD`틱부터 우승 화면으로, 다른 키는 `skip_hint`만 켠다.
  - 우승 화면 확인 → `unlock_notice`면 `unlocked`, 아니면 제목. `unlocked` 확인 → `unlock_notice` 거짓·저장·제목.
  - `_end_opening`: 안내 → `unlock_notice`면 `unlocked` → 제목.
  - `window`: `_read_ending(edition, opening)`(오프닝이 없으면 `None`, `ContentError`면 `app_error`에 `정부대전 엔딩 자료 오류: %s건`·`None`), `Game(…, ending=…)`, `render.GamePainter(edition, opening, ending)`(과제 8 전에는 세 번째 인자를 받아 두기만).
- [ ] 실패하는 시험(flow, 실제 자료의 `opening`·`ending`과 `variants.with_bosses`·`boss_saved(6)`):
  - `test_beating_the_final_boss_plays_the_ending_then_the_champion` — 마지막 겨루기 뒤 `mode == "ending"`, `ending_captain == "climate"`, `saves.last["endings"] == ["climate"]`, `run(game, ending.length)` 뒤 `"champion"`.
  - `test_the_ending_is_recorded_once_per_captain` — 같은 주장으로 두 번 우승해도 `["climate"]`.
  - `test_only_escape_skips_the_ending_after_one_second` — 30틱에 Esc → 그대로, 100틱에 `main_light`·`main_heavy`·`confirm` → 그대로이고 `skip_hint` 참, 그 뒤 Esc → `"champion"`.
  - `test_attack_keys_held_through_the_ko_do_not_skip_the_ending` — 마지막 겨루기 동안 `main_light`를 누른 채로 두고 엔딩 120틱을 돌려도 `"ending"`.
  - `test_hiding_during_the_ending_brings_the_notice_after_the_opening` — 첫 우승 엔딩 도중 `hidden()`·`show(True)` → `"opening"`, 오프닝 길이만큼 → `"unlocked"`, 확인 → `"title"`, `saves.last["unlock_notice"] is False`, `"climate"`이 `endings`에 있다.
  - `test_the_notice_survives_a_restart` — `Progress(bosses_open=True, unlock_notice=True)`로 새 `Game(play_opening=True)` → 오프닝 뒤 `"unlocked"`.
  - `test_a_second_win_shows_no_stale_notice` — 알림을 본 뒤 다시 우승하면 엔딩 → 우승 → 제목.
  - `test_without_ending_data_the_champion_comes_straight` — `ending=None` → 지금처럼 `"champion"`, `endings` 그대로.
  - `test_five_round_tournaments_skip_the_ending` — 보스 없는 `saved(4)` → `"champion"`.
  - `test_the_ending_plays_with_motion_off` — `show(False)`인 창에서도 `"ending"`이고 같은 길이로 끝난다.
  - 기존 `test_first_championship_opens_the_bosses_once`는 `ending` 없이 그대로 통과해야 한다(알림이 저장으로 바뀐 것만 확인을 더한다).
  - (window) `test_window_reads_the_ending_with_the_opening`, `test_a_broken_ending_still_opens_the_game`(합성 폴더에서 `ending.json`을 깨면 게임은 열리고 오류 한 줄).
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_window.py -q -k "ending or notice or skip or stale"`.
- [ ] 구현한다(`screens._SCREENS`에 `"ending"`이 아직 없으면 빈 층을 내게 둔다. 그림은 과제 8).
- [ ] 통과 확인: `PY -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_screens.py -q`.
- [ ] 커밋: `feat: 정부대전 엔딩 흐름과 보스 열림 알림 지키기`.

### Task 8 (과제 8): 엔딩 장면 그리기 (관문 0 승인 뒤)

**파일:** 만들기 `ministry_fighter/ending_scenes.py`. 고치기 `ministry_fighter/render.py`, `ministry_fighter/screens.py`(`"ending"`은 장면 모듈이 그린다). 시험 `tests/test_ministry_fighter_ending.py`·`test_ministry_fighter_render.py`.

**Interfaces:**
- Consumes: `opening_scenes.Scene`·`Stage`·`_Layer`·`_ease`, `ending.Ending`, `render.text_rect`, `Game.ending_captain`·`Game.motion`.
- Produces:
  - `ending_scenes.scene(ending: Ending, edition: Edition, captain: str, clock: int, motion: bool = True) -> opening_scenes.Scene`.
  - `ending_scenes.pictures(captain: str) -> tuple` = `("ending:dusk", "ending:night", f"ending:captain_{captain}", "ending:spring")`.
  - `ending_scenes.speaker_color(accent: str) -> str`, 색 상수 `NARRATION = "#FFF3DC"`, `NIGHT = "#DCEBFF"`, `BLOSSOM = "#FFC8DA"`, `ROLE = "#F4D58D"`, `TEXT_PX = 6`.
  - `render.GamePainter(edition, opening=None, ending=None)`: `"ending:<이름>"` 그림은 `ending.pictures`에서 읽는다. 화면 `"ending"`은 `_ending_frame`(오프닝의 `_opening_frame`처럼 무대를 도트 크기로 그려 키운 뒤 `scene.layers`를 칠하고, 그 위에 `screens.layers(game)`(과제 9의 건너뛰기 안내)를 칠한다). 엔딩 첫 네 틱에 그림 넷을 한 장씩 미리 읽고, 엔딩·엔딩 모음을 벗어나면 엔딩 그림을 버린다(로고 둘은 남김).
- [ ] 실패하는 시험:
  - `test_every_ending_tick_stays_on_screen`(ending) — 장면마다 시작·가운데 틱에서 상자·그림·글자 기준점이 화면 안(그림은 화면을 덮는 상자 허용).
  - `test_only_the_captain_scene_changes_with_the_captain` — `climate`·`defense`·`budget`의 `scene`이 ④ 밖 틱에서 같고 ④ 안 틱에서 다르다.
  - `test_the_wake_scene_shows_only_the_two_bosses` — ①의 몸 그림이 149틱에 `boss_finance`·`boss_budget`, 151틱에 `finance`·`budget`이고 그 밖의 캐릭터가 없다. 주장이 `budget`이어도 같다.
  - `test_the_captain_tag_names_both_ministries` — `labor` 주장 ④에 `노동부`와 짝 `성평등부`(명단 밖) 글과 두 대표색 점.
  - `test_one_line_at_a_time_in_the_right_colours` — ② 대사 중 글자 층에 대사 한 줄과 금색 아닌 말하는 사람 색, ③은 `NIGHT`, ⑤ 마지막 줄은 `BLOSSOM`, ⑥ 역할은 `ROLE`. 한 화면의 글 색이 셋 이하.
  - `test_speaker_colours_are_readable` — 스무 대표색 모두 `speaker_color`의 상대 밝기 ≥ 0.45.
  - `test_motion_off_holds_still_within_a_line` — `motion=False`이면 같은 줄이 보이는 두 틱의 `scene`이 같고 눈송이·꽃잎이 없다.
  - (render, `qapp`) `test_ending_has_no_white_flash` — 배율 1로 모든 틱을 그려 `_transitions`가 어느 60틱에도 6개(번쩍 셋) 이하.
  - (render) `test_every_ending_line_fits_at_scales_3_to_6` — 모든 줄(`lines`·주장 스물·크레딧·인사)의 `text_rect`가 화면 폭 안(양쪽 4도트 여백).
  - (render) `test_ending_pictures_are_dropped_after_the_ending` — 엔딩을 다 그린 뒤 제목을 그리면 `picture_cache_size()`가 로고 둘.
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_render.py -q -k "ending or captain or wake or colour or motion_off"`.
- [ ] 구현한다(정한 것 표의 시간표·움직임·색. 크레딧은 ⑤ 그림을 알파 150으로 가라앉히고 위 가운데에 `logo_title`·`logo_year`를 작게, 줄이 아래에서 올라와 마지막 인사 둘이 가운데에 멈춘 뒤 180틱 머문다).
- [ ] 통과 확인: `PY -m pytest tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py -q`.
- [ ] 그리기 시간: 과제 10의 `--ending … --time`을 먼저 만들어 배율 6 가장 느린 틱이 16ms 이하인지 잰다(넘으면 그림 미리 줄이기 등으로 고친다). 값은 작업 기록에.
- [ ] 커밋: `feat: 정부대전 엔딩 장면(65초)`.

### Task 9 (과제 9): 엔딩 모음

**파일:** 고치기 `ministry_fighter/flow.py`, `ministry_fighter/screens.py`, `ministry_fighter/labels.py`. 시험 `tests/test_ministry_fighter_flow.py`·`test_ministry_fighter_screens.py`.

**Interfaces:**
- Produces:
  - `labels.TITLE_ENDINGS = "엔딩 모음"`, `ENDINGS_SEEN = "본 엔딩"`, `ENDING_PARTNER = "함께한 부처"`, `ENDING_UNSEEN = "아직 보지 못한 엔딩"`, `ENDING_SKIP = "Esc: 건너뛰기"`.
  - 제목 줄: `ending`이 있으면 `연습` 다음에 `엔딩 모음`.
  - 새 화면 `"endings"`. `Game.gallery_cursor: int`, `Game.gallery_entries() -> tuple`(스무 칸: 명단 식별자 차례 + 남은 칸 `None`), `Game.seen_endings() -> tuple`(저장의 `endings` 가운데 명단·엔딩 자료에 있는 것).
  - 방향키는 `Pick.move`와 같은 규칙(5열), 본 칸에서 확인 → 그 주장의 `"ending"`(엔딩 모음에서 왔다는 표시), 못 본 칸·빈 칸 확인은 아무 일 없음, 돌아가기(`main_heavy`) → 제목. 엔딩 모음에서 튼 엔딩은 끝나거나 Esc면 `"endings"`(커서 그대로), 우승 화면·알림을 거치지 않고 저장하지 않는다.
  - `screens._endings(game)`: A안 위 제목 판(`엔딩 모음`, `본 엔딩 n/20`), 얼굴 칸 5×4(본 칸은 얼굴, 아니면 `?`), 아래 띠(본 칸: `기후부 · 함께한 부처: 산업부`, 못 본 칸: `아직 보지 못한 엔딩`), 안내 줄. `screens._SCREENS`의 `"ending"`은 오른쪽 아래 `skip_hint` 글만 낸다(장면은 `ending_scenes`).
- [ ] 실패하는 시험: `test_the_title_lists_endings_only_with_ending_data`, `test_gallery_counts_only_known_seen_endings`(`endings: ["climate", "future_ministry"]` → `본 엔딩 1/20`), `test_confirming_a_seen_ending_replays_it_and_returns`(끝까지 → `"endings"`, 커서 그대로, 저장 내용 그대로), `test_unseen_cells_do_nothing`, `test_back_leaves_the_gallery_for_the_title`, `test_gallery_layers_fit_on_screen`(배율 3·5 글자 맞춤은 과제 3의 판 시험에 `"endings"` 상태를 더해서), `test_the_skip_hint_shows_after_a_wrong_key`.
- [ ] 실패 확인: `PY -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py -q -k "gallery or endings or skip_hint"`.
- [ ] 구현한다.
- [ ] 통과 확인: 같은 세 파일을 `-k` 없이.
- [ ] 커밋: `feat: 정부대전 엔딩 모음`.

### Task 10 (과제 10): 도구·확인판·문서·영상·검토·묶음 끝 검증 (관문 3)

**파일:** 고치기 `tools/dev_ministry_fighter_reel.py`(`--ending ID`, `--time`과 함께 `ending_paint_times`), `tools/dev_ministry_fighter_preview.py`(`--start ending --captain ID`, 개발 미리보기 전용), 브라우저 확인판 `output/design/ministry-fighter-20261113/web/`(`build_web.py`가 `.webp`·`.ttf`도 넣고 `RULES`에 `ending.py`·`ending_scenes.py`, `glue.py`가 엔딩·엔딩 모음 장면을 넘기고, `template.html`이 `@font-face`로 Neo둥근모를 넣어 `glyph_pixels`와 같은 크기 규칙으로 그린다), 문서, `docs/work/2026-11-13-ministry-fighter.md`. 시험 `tests/test_ministry_fighter_tools.py`.

- [ ] 실패하는 시험(tools): `test_write_ending_covers_every_tick_step(qapp, tmp_path)`(장 수 = 3900 / 2), `test_ending_paint_times_cover_every_tick(qapp)`, `test_preview_can_start_at_the_ending`(`--start ending --captain climate --check-only`가 성공, 없는 주장은 2).
- [ ] 구현·통과: `PY -m pytest tests/test_ministry_fighter_tools.py tests/test_source_layout.py -q`.
- [ ] 영상: `PY tools/dev_ministry_fighter_reel.py --ending climate --time --out output/design/ministry-fighter-ending/video-climate --ffmpeg <ffmpeg>`, 같은 식으로 `defense`, 그리고 `--tour --stage 6`으로 최종 보스부터 엔딩·우승까지. 엔딩 모음 사진 한 장. 확인판을 다시 묶는다.
- [ ] **관문 3**: MP4 둘·엔딩 모음 사진·확인판을 SendUserFile로 보내고 시각·글 속도·글 띠·색을 본다. **승인을 기다리고** 고치라는 것을 고친다.
- [ ] 문서: 엔딩 설계 상태를 '구현 끝'으로. 원 설계 3절 6번·7절(화면 종류·글꼴 줄)·16절 결정 기록·17절 남은 질문(설계 12절). 진화 보스 설계 12절 순서. 대표 그림 README 규칙 6 옆에 '꽉 찬 엔딩 그림은 부드러운 빛 허용'. 작업 기록에 '엔딩' 절(글꼴 SHA-256, 없는 글자와 처리, 넘친 화면과 고친 것, 그림 크기 합, 그리기 시간, 관문 승인 날짜, 미해결과 인계: 라이선스 창 목록 연결은 5단계, 5단계 EXE 크기 어림 약 106MB).
- [ ] 다른 AI의 코드 검토: 새 문맥의 가장 좋은 모델에 `git diff a56954e..HEAD`와 설계·계획을 주고 검토받는다. 중요 지적은 고치고 다시 바뀐 파일의 시험을 돌린다. 사소한 것은 작업 기록 '미해결과 인계'에.
- [ ] 묶음 끝 검증: `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py` → 통과, 실행 ID를 작업 기록에.
- [ ] 커밋: `docs: 정부대전 엔딩 작업 기록과 설계 반영`.

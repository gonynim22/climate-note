# 정부대전 2026 상세 지침

[AGENTS.md](../../AGENTS.md)에서 연결하는 유효한 상세 지침입니다. 해당 작업 전에 이 문서와 [정부대전 계약](../MINISTRY_FIGHTER.md), [대표 일러스트 규칙](../../tools/ministry_fighter_art/reference/README.md)을 읽습니다.

기존 AGENTS.md의 해당 본문과 이력을 옮겼으며 Markdown 상대 링크만 새 위치에 맞췄습니다. 옮긴 본문의 “이 파일”은 AGENTS.md를 뜻합니다. 코드로 표시한 파일 경로는 저장소 루트 기준입니다. 과거 버전 표기는 당시 계약을 설명하며 현재 버전은 AGENTS.md의 정본을 따릅니다. 이 문서는 보관용 사본이 아니라 해당 분야의 유지·수정 대상입니다.

- 정부대전 2026(선택형 미니게임, 5단계 ②)은 `ministry_fighter/` 폴더와 `src/optional_mini_apps.py`의 등록 한 줄(`ministry_fighter.app.APP`)로만 붙는다. 일정 DB·Export·salt·설정 키를 바꾸지 않고 저장은 앱 데이터 폴더의 `ministry_fighter/` 별도 JSON이다(PC 이동·자동백업 제외, 앱 시작 때 읽지 않음, 다른 프로그램이 잡고 있으면 옮기거나 쓰지 않음). 선택형 미니앱 공용 연결은 이 게임으로 `clear_data`·`reset_note`·창의 `discard()`를 더했다: 데이터 초기화가 **성공한 뒤에만** 게임 창을 저장 없이 폐기하고 게임 저장을 지운다(열지 않았어도, 지우기 실패는 초기화를 실패로 보이지 않고 종류만 남긴다). 확인 문구에 '정부대전 2026 진행 기록도 함께 지워집니다'가 들어간다. `build.spec`은 폴더가 있을 때만 게임 자료를 묶고, 엔딩 WebP 때문에 Qt WebP 읽기 플러그인을 빼지 않는다(`release` 묶음 검사·EXE 시나리오 `ministry_fighter`가 확인). 음악(2026-11-18)은 게임이 미디 곡을 직접 합성해 winmm으로 튼다: 새 DLL 없음, 자동 검사는 소리를 내지 않음(`tests/conftest.py`·EXE 시나리오의 음악 끔 저장), 저장 키 `music`은 틀린 값이어도 진행을 버리지 않는다. 걷어내기·저장·수명·화면 계약은 [정부대전 계약](../../docs/MINISTRY_FIGHTER.md), 설계는 [게임 설계](../../docs/superpowers/specs/2026-11-12-ministry-fighter-design.md), 증거는 [작업 기록](../../docs/work/2026-11-13-ministry-fighter.md)을 따른다.

- **「정부대전 2026」 대표 일러스트**(개발 중 미니게임, 2026-11-15 사용자 결정): `tools/ministry_fighter_art/reference/`의 캐릭터 스무 장이 대표 이미지다. Claude·Codex로 이 게임의 이미지(선택 화면·오프닝·엔딩·스토리·홍보·대전 도트 겉모습)를 만들 때 등장 캐릭터의 그림을 반드시 보고(Codex는 `-i`로 붙인다) 옷·색·머리·장비·안경류·성별·나이를 그대로 둔다. 새 캐릭터는 일러스트를 먼저 승인받고 그 옷·색·실루엣으로 도트를 그린다. 여성 캐릭터는 다리 벌린 자세·엉덩이·몸 곡선 강조 없이 단정하게, 약 3.5등신. 그림을 바꾸는 것은 사용자 승인 뒤에만 하고 README 표와 함께 고친다. 상세는 [README](../../tools/ministry_fighter_art/reference/README.md)를 따른다.

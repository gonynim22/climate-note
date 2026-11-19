"""「정부대전」 단추 이름·기술표·동작 이름(창과 브라우저 확인판이 같이 쓴다)."""
import ast
from pathlib import Path

import pytest

from ministry_fighter import content, inputs, labels

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"


@pytest.fixture(scope="module")
def climate():
    return content.load_edition(DATA).characters["climate"]


def test_button_names_follow_the_stance():
    assert [labels.button_label("equipped", button) for button in inputs.BUTTONS] == [
        "장비 약", "장비 강", "몸 약", "몸 강"]
    assert [labels.button_label("bare", button) for button in inputs.BUTTONS] == ["손 약", "손 강", "발 약", "발 강"]
    assert [labels.short_label("equipped", button) for button in inputs.BUTTONS] == ["장약", "장강", "몸약", "몸강"]
    assert [labels.short_label("bare", button) for button in inputs.BUTTONS] == ["손약", "손강", "발약", "발강"]


def test_normals_are_named_by_posture_and_button(climate):
    assert labels.display_name(climate, "stand_main_light") == "서서 장비 약"
    assert labels.display_name(climate, "crouch_sub_heavy") == "앉아 몸 강"
    assert labels.display_name(climate, "jump_main_heavy") == "점프 장비 강"
    assert len({labels.display_name(climate, name) for name in content.NORMALS}) == 12


def test_specials_show_their_version_and_the_super_only_its_name(climate):
    expected = {
        "special_breeze_light": "바람도 출근한다(약)", "special_breeze_heavy": "바람도 출근한다(강)",
        "special_breeze_ex": "바람도 출근한다(강화)", "special_spin_light": "자원 순환(약)",
        "special_spin_heavy": "자원 순환(강)", "special_spin_ex": "자원 순환(강화)",
        "special_rise_light": "새싹 쑥쑥(약)", "special_rise_heavy": "새싹 쑥쑥(강)", "special_rise_ex": "새싹 쑥쑥(강화)",
        "super": "탄소중립 2050", "throw": "잡기", "throw_toss": "잡기", "intro": "intro",
    }
    assert {name: labels.display_name(climate, name) for name in expected} == expected


def test_move_list_has_eleven_lines_with_the_names_from_the_data(climate):
    assert labels.move_list_lines(climate) == [
        "장비 약 Z   장비 강 X",
        "몸 약 A   몸 강 S",
        "앉아서·공중에서도 단추마다 다른 기본기",
        "달리기 → →   뒤로 빠지기 ← ←",
        "잡기 붙어서 → + 장비 강   막기 ← 또는 ↙",
        "바람도 출근한다 — ↓↘→ + 약·강",
        "자원 순환 — ↓↙← + 약·강",
        "새싹 쑥쑥 — ↓ 모았다 ↑ + 약·강",
        "강화판 — 같은 커맨드 + 같은 줄 약·강 함께 (기력 절반)",
        "이어 넣기 — 기본기가 닿은 순간 커맨드",
        "탄소중립 2050 — ↓↘→ ↓↘→ + 단추 (기력 가득)",
    ]


def test_counter_and_grab_moves_are_marked_in_the_move_list():
    """받아넘기기·붙잡기 기술은 기술표 줄 끝에 쓰임을 붙인다(4단계 새 규칙)."""
    from dataclasses import replace
    edition = content.load_edition(DATA)
    lines = labels.move_list_lines(edition.characters["budget"])
    assert "한 번 더 검토 — ↓↙← + 약·강 (받아넘기기)" in lines
    assert "빨간 펜 첨삭 — ↓↘→ + 약·강" in lines
    defense = edition.characters["defense"]
    grabbing = replace(defense, moves={**defense.moves, "special_rush_light": replace(
        defense.moves["special_rush_light"], throw=True)})
    assert "5분 대기 — ↓↘→ + 약·강 (붙잡기)" in labels.move_list_lines(grabbing)


def test_super_lines_show_their_use():
    """5묶음 계획 과제 3(4묶음 사소 2): 필살기 줄에도 쓰임 꼬리표를 붙인다. 받아넘기기 필살기·붙잡기 필살기·그 밖."""
    edition = content.load_edition(DATA)
    last = {ident: labels.move_list_lines(edition.characters[ident])[-1] for ident in ("justice", "ocean", "climate")}
    glyphs = labels.MOTION_GLYPHS["super"]
    assert last["justice"] == f"법 앞에 평등 — {glyphs} + 단추 (기력 가득·받아넘기기)"
    assert last["ocean"] == f"만선 귀항 — {glyphs} + 단추 (기력 가득·붙잡기)"
    assert last["climate"] == f"탄소중립 2050 — {glyphs} + 단추 (기력 가득)"


def test_keys_hint_names_the_one_layout():
    assert labels.KEYS_HINT == "방향키 이동 · A S Z X 공격 · Esc 멈춤"


def test_labels_module_does_not_use_qt_or_random():
    tree = ast.parse(Path(labels.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert "PySide6" not in names and "random" not in names


def test_bare_handed_move_list_names_hands_and_feet():
    defense = content.load_edition(DATA).characters["defense"]
    lines = labels.move_list_lines(defense)
    assert lines[:2] == ["손 약 Z   손 강 X", "발 약 A   발 강 S"]
    assert lines[4] == "잡기 붙어서 → + 손 강   막기 ← 또는 ↙"
    assert lines[5:8] == ["5분 대기 — ↓↘→ + 약·강", "철통 경계 — ↓↙← + 약·강", "기상 나팔 — ↓ 모았다 ↑ + 약·강"]
    assert lines[-1] == "마지막 구호는 생략 — ↓↘→ ↓↘→ + 단추 (기력 가득)"
    assert labels.display_name(defense, "special_axe_ex") == "철통 경계(강화)"


def test_level_names_follow_the_cpu_levels():
    from ministry_fighter import cpu
    assert list(labels.LEVEL_NAMES) == list(cpu.LEVELS)
    assert labels.LEVEL_NAMES == {"easy": "쉬움", "normal": "보통", "hard": "어려움"}


def test_screen_words_live_in_labels():
    """3단계 새 화면의 글은 labels에 모은다(5단계 훑어보기는 labels·hud 두 파일을 본다)."""
    assert (labels.TITLE_CONTINUE, labels.TITLE_NEW, labels.TITLE_PRACTICE, labels.MENU_LEVEL) == (
        "이어 하기", "새 대회", "연습", "난이도")
    assert labels.SUBTITLE == "범정부 친선 무술 대회"
    assert (labels.CONFIRM_NEW, labels.ASK_NO, labels.ASK_YES) == ("지금 대회를 지우고 새로 시작할까요?", "아니오", "예")
    assert (labels.PICK_TEAM, labels.PICK_ORDER, labels.PICK_PRACTICE, labels.CAPTAIN) == (
        "세 명을 고르세요 · 첫째가 주장", "나가는 순서를 고르세요", "연습할 캐릭터를 고르세요", "주장")
    assert (labels.RESULT_NEXT, labels.RESULT_RETRY, labels.RESULT_REORDER, labels.RESULT_QUIT) == (
        "Z: 다음 상대", "다시 겨루기", "순서 바꾸기", "그만두기")
    assert (labels.CHAMPION, labels.TO_TITLE) == ("우승!", "Z: 제목으로")
    assert labels.NOTICE_NEWER == "더 새로운 기후노트에서 저장한 대회라 열 수 없습니다."
    assert labels.NOTICE_UNREADABLE == "저장한 대회를 읽지 못했습니다. Z: 새로 시작(읽지 못한 저장은 이름을 바꿔 남깁니다)"
    assert labels.NOTICE_KEEP_FAILED == "읽지 못한 저장을 옮기지 못해 시작할 수 없습니다."
    assert labels.STATUS_SAVE_FAILED == "저장하지 못했습니다"


def test_menu_words_moved_from_the_window_keep_their_text():
    from ministry_fighter import controllers
    assert (labels.MENU_TITLE, labels.MENU_RESUME, labels.MENU_MOVES, labels.MENU_RESTART) == (
        "멈춤", "계속하기", "기술표", "다시 겨루기")
    assert (labels.MENU_HINT, labels.MOVES_HINT) == ("↑↓ 고르기 · Z 확인 · Esc 계속", "Z · X · Esc 돌아가기")
    assert labels.NOTICE_CONTENT == "게임 자료를 읽지 못했습니다."
    assert (labels.MENU_DUMMY, labels.MENU_TO_TITLE, labels.MENU_QUIT) == ("상대", "제목으로", "그만두기")
    assert labels.DUMMY_NAMES == {"stand": "가만히", "crouch": "앉기", "block": "막기", "jump": "점프",
                                  "attack": "번갈아 치기"}
    assert list(labels.DUMMY_NAMES) == list(controllers.KINDS)


def test_foreign_handshake_is_marked_as_a_grab_in_the_move_list():
    lines = labels.move_list_lines(content.load_edition(DATA).characters["foreign"])
    assert "반갑게 악수 — ↓↘→ + 약·강 (붙잡기)" in lines
    assert "상호 존중 — ↓↙← + 약·강" in lines


def test_fighter_name_carries_the_boss_tag(climate):
    """진화 보스 설계 6.1: 보스는 약칭 뒤에 딱지(`재경부 · 진화`), 딱지가 없으면 약칭 그대로."""
    from dataclasses import replace
    boss = replace(climate, short_name="재경부", tag="진화")
    assert labels.fighter_name(boss) == "재경부 · 진화"
    assert labels.fighter_name(climate) == "기후부"


# ── 5단계 ② 과제 4: 회전 이름·보스 회전 문구 ──
def test_stage_names_follow_team_stages(monkeypatch):
    """회전 이름은 대회의 팀 회전 수(tournament.TEAM_STAGES)를 따른다(예전에는 문구 쪽에 따로 박혀 있었다)."""
    from ministry_fighter import tournament
    assert [labels.stage_name(stage) for stage in (0, 4, 5, 6)] == ["1회전", "5회전", "중간 보스", "최종 보스 · 예산 심의"]
    monkeypatch.setattr(tournament, "TEAM_STAGES", 4)
    assert [labels.stage_name(stage) for stage in (3, 4, 5)] == ["4회전", "중간 보스", "최종 보스 · 예산 심의"]


def test_a_lone_boss_is_never_called_a_team():
    """3:1 보스 회전은 '… 팀에게'·'… 팀과'가 아니라 보스 이름에 바로 조사를 붙인다(받침에 따라 과·와)."""
    assert labels.bout_with("국방부", drawn=False, alone=False) == "국방부 팀에게"
    assert labels.bout_with("국방부", drawn=True, alone=False) == "국방부 팀과"
    assert labels.bout_with("재경부 · 진화", drawn=False, alone=True) == "재경부 · 진화에게"
    assert labels.bout_with("재경부 · 진화", drawn=True, alone=True) == "재경부 · 진화와"
    assert labels.bout_with("보스 셋", drawn=True, alone=True) == "보스 셋과"


# ── 받아넘기기 설명 줄(2026-11-19 표시 설계 4절) ──

@pytest.mark.parametrize("ident", ["budget", "justice", "veterans", "boss_budget"])
def test_counter_fighters_explain_the_counter_once(ident):
    """받아넘기기가 있는 캐릭터는 특수기 줄 바로 뒤(강화판 줄 앞)에 설명 한 줄을 한 번 둔다."""
    lines = labels.move_list_lines(content.load_edition(DATA).fighters[ident])     # 보스는 fighters에만 있다
    assert labels.COUNTER_HELP == "받아넘기기 — 몸이 빛날 때 닿은 타격을 되받아친다"
    assert lines.count(labels.COUNTER_HELP) == 1
    assert lines[lines.index(labels.COUNTER_HELP) + 1].startswith("강화판 — ")


@pytest.mark.parametrize("ident", ["climate", "ocean", "foreign"])
def test_other_fighters_have_no_counter_line(ident):
    assert labels.COUNTER_HELP not in labels.move_list_lines(content.load_edition(DATA).characters[ident])

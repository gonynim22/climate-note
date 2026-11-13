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
        "special_breeze_light": "산들바람(약)", "special_breeze_heavy": "산들바람(강)",
        "special_breeze_ex": "산들바람(강화)", "special_spin_light": "바람개비 돌려치기(약)",
        "special_spin_heavy": "바람개비 돌려치기(강)", "special_spin_ex": "바람개비 돌려치기(강화)",
        "special_rise_light": "솟바람(약)", "special_rise_heavy": "솟바람(강)", "special_rise_ex": "솟바람(강화)",
        "super": "맑은 하늘 큰바람", "throw": "잡기", "throw_toss": "잡기", "intro": "intro",
    }
    assert {name: labels.display_name(climate, name) for name in expected} == expected


def test_move_list_has_eleven_lines_with_the_names_from_the_data(climate):
    assert labels.move_list_lines(climate) == [
        "장비 약 Z·J   장비 강 X·K",
        "몸 약 C·U   몸 강 V·I",
        "앉아서·공중에서도 단추마다 다른 기본기",
        "달리기 → →   뒤로 빠지기 ← ←",
        "잡기 붙어서 → + 장비 강   막기 ← 또는 ↙",
        "산들바람 — ↓↘→ + 약·강",
        "바람개비 돌려치기 — ↓↙← + 약·강",
        "솟바람 — ↓ 모았다 ↑ + 약·강",
        "강화판 — 같은 커맨드 + 같은 줄 약·강 함께 (기력 절반)",
        "이어 넣기 — 기본기가 닿은 순간 커맨드",
        "맑은 하늘 큰바람 — ↓↘→ ↓↘→ + 단추 (기력 가득)",
    ]


def test_keys_hint_names_both_layouts():
    assert labels.KEYS_HINT == "방향키·WASD 이동 · Z X C V / J K U I 공격 · Esc 멈춤"


def test_labels_module_does_not_use_qt_or_random():
    tree = ast.parse(Path(labels.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert "PySide6" not in names and "random" not in names

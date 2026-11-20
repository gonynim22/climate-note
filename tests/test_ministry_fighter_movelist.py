"""「정부대전」 기술표 자료(2026-11-20 기술표 C안 설계): 줄·종류·막는 법 딱지·설명과 시범 시간표."""
from pathlib import Path

import pytest

from ministry_fighter import content, labels, movelist

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


def _entry(edition, ident: str, motion: str):
    return next(entry for entry in movelist.entries(edition.fighters[ident]) if entry.motion == motion)


# ── 기술표 줄 ──

def test_every_fighter_lists_specials_then_super(edition):
    assert len(edition.fighters) == 22
    for character in edition.fighters.values():
        found = movelist.entries(character)
        assert [entry.motion for entry in found] == [m for m in movelist.MOTIONS if m in character.commands]
        assert [entry.is_super for entry in found] == [False] * (len(found) - 1) + [True]
        assert all(entry.title == character.command_names[entry.motion] for entry in found)
        assert all(entry.family == movelist.FAMILIES[entry.kind] for entry in found)


def test_counters_and_grabs_are_named_from_the_data(edition):
    kinds = {(ident, entry.motion): entry.kind for ident, character in edition.fighters.items()
             for entry in movelist.entries(character)}
    counters = {key for key, kind in kinds.items() if kind == "counter"}
    grabs = {key for key, kind in kinds.items() if kind == "grab"}
    assert counters == {("budget", "qcb"), ("justice", "qcb"), ("veterans", "qcb"), ("boss_budget", "qcb"),
                        ("justice", "super")}
    assert grabs == {("foreign", "qcf"), ("unification", "qcf"), ("ocean", "qcf"), ("ocean", "super")}


def test_kind_follows_the_heavy_version_shown_in_the_demo(edition):
    """약 판은 제자리, 강 판은 앞으로 나가는 넷은 시범(강 판)과 같이 돌진이다(검토자 지적, 설계 결정)."""
    for ident, motion in (("defense", "qcb"), ("culture", "qcb"), ("industry", "qcf"), ("land", "qcb")):
        character = edition.fighters[ident]
        assert not character.moves[character.commands[motion]["light"]].advance
        entry = _entry(edition, ident, motion)
        assert entry.kind == "rush" and entry.text == labels.KIND_TEXT["rush"]
    for character in edition.fighters.values():
        for entry in movelist.entries(character):
            assert entry.move == character.commands[entry.motion]["heavy"]


def test_guard_tags_follow_both_versions(edition):
    mixed = _entry(edition, "agriculture", "qcf")
    assert mixed.tags[0] == labels.TAG_MIXED and mixed.guard_text == "아래·위를 섞어 친다"
    assert _entry(edition, "education", "qcb").tags[0] == labels.TAG_HIGH
    assert _entry(edition, "education", "qcb").guard_text == "서서만 막힌다"
    assert _entry(edition, "finance", "qcb").tags[0] == labels.TAG_LOW
    assert _entry(edition, "interior", "qcb").tags[0] == labels.TAG_LOW          # 탄은 탄의 높이
    assert _entry(edition, "foreign", "qcf").tags[0] == labels.TAG_GRAB
    assert _entry(edition, "budget", "qcb").tags[0] == labels.TAG_COUNTER
    assert _entry(edition, "budget", "qcb").guard_text == ""
    assert _entry(edition, "climate", "qcf").tags == ()


def test_invincible_special_gets_a_tag_but_super_gets_meter(edition):
    assert labels.TAG_INVINCIBLE in _entry(edition, "climate", "charge_up").tags
    assert labels.TAG_INVINCIBLE not in _entry(edition, "climate", "qcb").tags
    for character in edition.fighters.values():
        last = movelist.entries(character)[-1]
        assert last.tags[0] == labels.TAG_SUPER and labels.TAG_INVINCIBLE not in last.tags


def test_super_keeps_its_kind_tag_after_meter(edition):
    assert _entry(edition, "justice", "super").tags == (labels.TAG_SUPER, labels.TAG_COUNTER)
    assert _entry(edition, "ocean", "super").tags == (labels.TAG_SUPER, labels.TAG_GRAB)


def test_arc_projectile_uses_the_arc_text(edition):
    assert _entry(edition, "finance", "qcf").text == labels.KIND_TEXT["arc"]
    assert _entry(edition, "climate", "qcf").text == labels.KIND_TEXT["shot"]
    assert _entry(edition, "budget", "qcb").text == labels.KIND_TEXT["counter"]

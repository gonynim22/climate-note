"""「정부대전」 기술표 자료(2026-11-20 기술표 C안 설계): 줄·종류·막는 법 딱지·설명과 시범 시간표."""
from dataclasses import replace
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
    assert counters == {("budget", "qcb"), ("justice", "qcb"), ("veterans", "qcb"), ("boss_budget", "qcb")}
    assert grabs == {("foreign", "qcf"), ("unification", "qcf"), ("ocean", "qcf"), ("ocean", "super")}


def test_justice_super_is_listed_as_a_rush_that_catches(edition):
    """법 앞에 평등(2026-11-22 치면서 받기)은 받기만 하는 자세가 아니라 돌진이고, 설명이 그 사이 받아친다고 알린다."""
    entry = _entry(edition, "justice", "super")
    assert (entry.kind, entry.family) == ("rush", "attack")
    assert entry.text == labels.KIND_TEXT["rush_counter"] and entry.tags == (labels.TAG_SUPER, labels.TAG_COUNTER)


def test_kind_follows_the_heavy_version_shown_in_the_demo(edition):
    """약 판은 제자리, 강 판은 앞으로 나가는 넷은 시범(강 판)과 같이 돌진이다(검토자 지적, 설계 결정)."""
    for ident, motion in (("defense", "qcb"), ("culture", "qcb"), ("industry", "qcf"), ("land", "qcb")):
        character = edition.fighters[ident]
        assert not character.moves[character.commands[motion]["light"]].advance
        entry = _entry(edition, ident, motion)
        assert entry.kind == "rush" and entry.text == labels.KIND_TEXT["rush"]
    for character in edition.fighters.values():
        for entry in movelist.entries(character):
            # 올려치기가 있는 캐릭터의 솟구치는 기술만 약 판을 보인다(→↓→ + 강은 올려치기라 강 판을 낼 수 없다, 콤보 설계 11.5절)
            split = entry.motion == "charge_up" and "launch" in character.commands
            assert entry.move == character.commands[entry.motion]["light" if split else "heavy"]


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


def test_justice_super_demo_strikes_then_tosses_without_counter_words(edition):
    """법 앞에 평등 시범(2026-11-22): 나가는 동안 받는 창 빛은 보이되 '받는 자세'·'닿으면 되받아침'·'회수!'는 받기만 하는
    기술의 글이라 쓰지 않는다(앞으로 나간 그림이 오른쪽 위 글과 겹쳤다). 저울 뒤에는 넘기는 동작이 이어진다."""
    character = edition.fighters["justice"]
    entry = _entry(edition, "justice", "super")
    move = character.moves[entry.move]
    frames = [movelist.demo(edition, character, entry, movelist.LEAD_TICKS + t) for t in range(move.total)]
    assert any(frame.glow for frame in frames) and all(frame.note == "" for frame in frames)
    after = movelist.demo(edition, character, entry, movelist.LEAD_TICKS + move.total + 1)
    assert after.anim == character.moves[move.counter.toss].anim and not after.caught and after.note == ""
    still = movelist.demo(edition, character, entry, 0, motion=False)
    assert still.note == ""


def test_super_keeps_its_kind_tag_after_meter(edition):
    # 치면서 받는 돌진(2026-11-22)도 잡기·탄을 받지 못한다는 딱지를 단다(검토 사소: 설명만으로는 알 수 없었다)
    assert _entry(edition, "justice", "super").tags == (labels.TAG_SUPER, labels.TAG_COUNTER)
    assert _entry(edition, "justice", "qcb").tags == (labels.TAG_COUNTER,)
    assert _entry(edition, "ocean", "super").tags == (labels.TAG_SUPER, labels.TAG_GRAB)


def test_arc_projectile_uses_the_arc_text(edition):
    assert _entry(edition, "finance", "qcf").text == labels.KIND_TEXT["arc"]
    assert _entry(edition, "climate", "qcf").text == labels.KIND_TEXT["shot"]
    assert _entry(edition, "budget", "qcb").text == labels.KIND_TEXT["counter"]


# ── 시범 시간표 ──

def _heavy(edition, ident: str, motion: str):
    character = edition.fighters[ident]
    return character, character.moves[character.commands[motion]["heavy"]]


def _advance_until(move, tick: int) -> int:
    """fighter.py와 같은 틱 규칙(move_tick을 1부터 세고 total 앞에서 멈춘다)으로 tick까지 앞으로 간 거리(1/16 도트)."""
    return sum(speed for u in range(1, min(tick, move.total - 1) + 1)
               for first, last, speed in move.advance if first <= u <= last)


def test_demo_length_is_lead_move_after_and_tail(edition):
    lead, tail = movelist.LEAD_TICKS, movelist.TAIL_TICKS
    character, move = _heavy(edition, "climate", "qcf")
    assert movelist.demo_length(character, _entry(edition, "climate", "qcf")) == lead + move.total + tail
    character, move = _heavy(edition, "budget", "qcb")
    toss = character.moves[move.counter.toss]
    assert movelist.demo_length(character, _entry(edition, "budget", "qcb")) == lead + move.total + toss.total + tail
    character, move = _heavy(edition, "ocean", "qcf")
    toss = character.moves[move.toss]
    assert movelist.demo_length(character, _entry(edition, "ocean", "qcf")) == lead + move.total + toss.total + tail


def test_demo_is_a_pure_function_of_the_clock(edition):
    for ident in ("climate", "budget", "finance", "ocean", "industry", "justice"):
        character = edition.fighters[ident]
        for entry in movelist.entries(character):
            length = movelist.demo_length(character, entry)
            for clock in range(0, length + 5, 7):
                first = movelist.demo(edition, character, entry, clock)
                assert first == movelist.demo(edition, character, entry, clock)
                assert first == movelist.demo(edition, character, entry, clock + length)


def test_demo_plays_idle_then_the_move(edition):
    character, move = _heavy(edition, "climate", "qcb")
    entry = _entry(edition, "climate", "qcb")
    assert movelist.demo(edition, character, entry, 0).anim == "idle"
    for t in range(move.total):
        frame = movelist.demo(edition, character, entry, movelist.LEAD_TICKS + t)
        assert (frame.anim, frame.frame) == (move.anim, move.frame_at(t))
    end = movelist.demo(edition, character, entry, movelist.LEAD_TICKS + move.total)
    assert end.anim == "idle"


def test_rush_moves_forward_with_the_advance_data(edition):
    from ministry_fighter.view_math import SUB
    character, move = _heavy(edition, "industry", "qcf")
    entry = _entry(edition, "industry", "qcf")
    assert movelist.demo(edition, character, entry, 0).x == 0
    for t in (0, 3, 9, move.total - 1):
        assert movelist.demo(edition, character, entry, movelist.LEAD_TICKS + t).x == _advance_until(move, t) // SUB
    final = _advance_until(move, move.total) // SUB
    assert final > 0
    assert movelist.demo(edition, character, entry, movelist.demo_length(character, entry) - 1).x == final
    assert movelist.demo(edition, character, entry, movelist.demo_length(character, entry)).x == 0


def test_counter_glows_only_in_its_window_and_then_shows_caught(edition):
    character, move = _heavy(edition, "budget", "qcb")
    entry = _entry(edition, "budget", "qcb")
    first, last = move.counter.window
    for t in range(move.total):
        frame = movelist.demo(edition, character, entry, movelist.LEAD_TICKS + t)
        assert frame.glow == (first <= t <= last and (t - first) % 6 < 4), t
        assert (frame.note, frame.caught) == (labels.DEMO_STANCE, False)
    toss = character.moves[move.counter.toss]
    for t in range(toss.total):
        frame = movelist.demo(edition, character, entry, movelist.LEAD_TICKS + move.total + t)
        assert (frame.anim, frame.frame) == (toss.anim, toss.frame_at(t))
        assert frame.caught and frame.note == labels.DEMO_CAUGHT and not frame.glow
    assert movelist.demo(edition, character, entry, 0).note == ""


def test_grab_plays_its_toss_without_caught(edition):
    character, move = _heavy(edition, "ocean", "super")
    entry = _entry(edition, "ocean", "super")
    toss = character.moves[move.toss]
    frame = movelist.demo(edition, character, entry, movelist.LEAD_TICKS + move.total)
    assert frame.anim == toss.anim and not frame.caught and frame.note == ""


def test_shot_appears_at_its_tick_and_flies(edition):
    from ministry_fighter.view_math import SUB
    character, move = _heavy(edition, "climate", "qcf")
    entry, shot = _entry(edition, "climate", "qcf"), move.projectile
    lead = movelist.LEAD_TICKS
    assert movelist.demo(edition, character, entry, lead + shot.at - 1).shots == ()
    for age in (0, 1, 5):
        found = movelist.demo(edition, character, entry, lead + shot.at + age).shots
        assert len(found) == 1
        assert (found[0].x, found[0].y) == ((shot.x * SUB + age * shot.speed) // SUB, shot.y)
        assert found[0].effect == shot.effect
        assert found[0].frame == age // 4 % len(edition.effects.animations[shot.effect])


def test_arc_shot_falls_and_disappears_below_the_ground(edition):
    from ministry_fighter.view_math import SUB
    character, move = _heavy(edition, "finance", "qcf")
    entry, shot = _entry(edition, "finance", "qcf"), move.projectile
    assert shot.drop > 0
    seen_gone = False
    for age in range(0, 120):
        clock = movelist.LEAD_TICKS + shot.at + age
        if clock >= movelist.demo_length(character, entry):
            break
        found = movelist.demo(edition, character, entry, clock).shots
        height = shot.y * SUB + age * shot.rise - shot.drop * age * (age - 1) // 2
        if height < 0 or age >= shot.life:
            assert found == ()
            seen_gone = True
        else:
            assert found[0].y == height // SUB
    assert seen_gone


def test_still_demo_when_motion_is_off(edition):
    cases = {("climate", "qcb"): lambda m: m.hits[0].active[0], ("climate", "qcf"): lambda m: m.projectile.at,
             ("budget", "qcb"): lambda m: m.counter.window[0], ("ocean", "qcf"): lambda m: m.hits[0].active[0]}
    for (ident, motion), key in cases.items():
        character, move = _heavy(edition, ident, motion)
        entry = _entry(edition, ident, motion)
        frames = {movelist.demo(edition, character, entry, clock, motion=False) for clock in (0, 17, 40, 99)}
        assert len(frames) == 1
        still = frames.pop()
        assert (still.anim, still.frame) == (move.anim, move.frame_at(key(move)))
        assert still.glow == (motion == "qcb" and ident == "budget")
        assert len(still.shots) == (1 if move.projectile else 0)


# ── →↓→ 묶음(콤보 설계 11.5절): 솟구치는 기술 줄 아래에 올려치기 줄 ──

def test_launcher_gets_its_own_row_right_after_the_rising_special(edition):
    climate = edition.characters["climate"]
    found = movelist.entries(climate)
    assert [entry.motion for entry in found] == ["qcf", "qcb", "charge_up", "launch", "super"]
    launch = found[3]
    assert (launch.title, launch.move, launch.kind, launch.family) == ("올려치기", "launch", "hit", "attack")
    assert launch.tags == (labels.TAG_LAUNCH,) and launch.text == labels.LAUNCH_TEXT and not launch.is_super
    assert launch.buttons == labels.STRENGTHS["heavy"]
    assert [entry.motion for entry in movelist.entries(_without_launcher(edition))] == ["qcf", "qcb", "charge_up", "super"]


def _without_launcher(edition):
    """올려치기 커맨드를 뺀 재경부(22명 모두 올려치기가 있다: 콤보 둘째 묶음). 없는 캐릭터의 기술표 길을 본다."""
    finance = edition.characters["finance"]
    return replace(finance, commands={motion: versions for motion, versions in finance.commands.items()
                                      if motion != "launch"})


def test_rising_special_row_shows_the_buttons_and_version_a_player_can_use(edition):
    """올려치기가 있으면 →↓→ + 강은 올려치기라 솟구치는 기술 줄은 '약'과 약 판 시범이다. 없으면 '약·강'과 강 판 그대로."""
    climate, finance = edition.characters["climate"], _without_launcher(edition)
    with_launcher = next(entry for entry in movelist.entries(climate) if entry.motion == "charge_up")
    without = next(entry for entry in movelist.entries(finance) if entry.motion == "charge_up")
    assert (with_launcher.buttons, with_launcher.move) == (labels.STRENGTHS["light"], climate.commands["charge_up"]["light"])
    assert (without.buttons, without.move) == (labels.BUTTON_STRENGTHS, finance.commands["charge_up"]["heavy"])
    assert labels.TAG_INVINCIBLE in with_launcher.tags
    others = [entry.buttons for entry in movelist.entries(climate) if entry.motion in ("qcf", "qcb", "super")]
    assert others == [labels.BUTTON_STRENGTHS, labels.BUTTON_STRENGTHS, labels.BUTTON_ANY]


def test_launcher_demo_plays_the_launcher(edition):
    climate = edition.characters["climate"]
    launch = next(entry for entry in movelist.entries(climate) if entry.motion == "launch")
    shown = movelist.demo(edition, climate, launch, movelist.LEAD_TICKS + 8)
    move = climate.moves["launch"]
    assert (shown.anim, shown.frame) == (move.anim, move.frame_at(8))

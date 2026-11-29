"""「정부대전」 연도판 자료 읽기와 검사."""
import ast
import json
from pathlib import Path
import shutil

import pytest

from ministry_fighter import content
from ministry_fighter.content import ContentError

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "ministry_fighter" / "data"
# 2026판 명단의 정식 이름 → 화면 약칭(설계 5절, 2026-11-14 확인. 출처는 작업 기록 '4단계 첫 묶음')
OFFICIAL_2026 = {
    "재정경제부": "재경부", "과학기술정보통신부": "과기정통부", "교육부": "교육부", "외교부": "외교부",
    "통일부": "통일부", "법무부": "법무부", "국방부": "국방부", "행정안전부": "행안부", "국가보훈부": "보훈부",
    "문화체육관광부": "문체부", "농림축산식품부": "농식품부", "산업통상부": "산업부", "보건복지부": "복지부",
    "기후에너지환경부": "기후부", "고용노동부": "노동부", "성평등가족부": "성평등부", "국토교통부": "국토부",
    "해양수산부": "해수부", "중소벤처기업부": "중기부", "기획예산처": "기획처",
}


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


@pytest.fixture
def copy(tmp_path):
    folder = tmp_path / "data"
    shutil.copytree(DATA, folder)
    return folder


def _edit(folder: Path, relative: str, change) -> None:
    path = folder / "2026" / relative
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _problems(folder: Path) -> str:
    with pytest.raises(ContentError) as caught:
        content.load_edition(folder)
    assert caught.value.problems
    return "\n".join(caught.value.problems)


# ── 실제 자료 ──

def test_data_folder_is_found_through_resource_root():
    assert content.data_folder() == DATA


def test_edition_2026_loads_without_problems(edition):
    assert (edition.year, edition.title) == (2026, "정부대전 2026")
    climate = edition.characters["climate"]
    assert (climate.name, climate.short_name, climate.lineage, climate.stance) == (
        "기후에너지환경부", "기후부", (), "equipped")


def test_roster_names_are_official(edition):
    """설계 5절: 명단의 정식 이름과 약칭은 정부조직법과 부처가 쓰는 약칭 그대로다(지어내지 않는다)."""
    assert len(OFFICIAL_2026) == 20 and len(set(OFFICIAL_2026.values())) == 20
    for character in edition.characters.values():
        assert OFFICIAL_2026.get(character.name) == character.short_name, (character.name, character.short_name)


def test_the_pick_board_follows_the_government_organization_act(edition):
    """선택판·연습·엔딩 모음은 명단 순서이고, 명단은 오프닝 출전 순서(정부조직법: 기획예산처 제23조, 행정각부 제29조
    순)와 같다(5단계 ① 과제 1, 사용자 결정 2026-11-17)."""
    from ministry_fighter.opening import load_opening
    assert tuple(edition.characters) == tuple(entry.id for entry in load_opening(DATA, edition).roll_call)


def test_defense_joins_the_roster_and_fights_bare_handed(edition):
    assert {"climate", "defense"} <= set(edition.characters)
    defense = edition.characters["defense"]
    assert (defense.name, defense.short_name, defense.lineage, defense.stance) == ("국방부", "국방부", (), "bare")
    assert defense.command_names == {"qcf": "5분 대기", "qcb": "철통 경계", "charge_up": "기상 나팔",
                                     "super": "마지막 구호는 생략", "launch": "올려치기"}
    assert defense.stats.health == edition.characters["climate"].stats.health
    assert set(content.REQUIRED_MOVES) <= set(defense.moves)


def test_gear_is_read_from_the_roster(edition):
    """팀 짜기 소개 판의 '형 · 무기' 줄(설계 5절 표의 무기·특기)."""
    assert (edition.characters["climate"].gear, edition.characters["defense"].gear) == ("바람개비 봉", "특공무술")


@pytest.mark.parametrize("value", [5, "", ["봉"]])
def test_gear_must_be_a_name(copy, value):
    _edit(copy, "edition.json", lambda data: data["characters"][0].update(gear=value))
    assert "명단 항목이 맞지 않거나" in _problems(copy)


def test_gear_may_be_left_out(copy):
    _edit(copy, "edition.json", lambda data: next(row for row in data["characters"] if row["id"] == "climate").pop("gear"))
    assert content.load_edition(copy).characters["climate"].gear == ""


def test_climate_numbers_are_the_planned_ones(edition):
    climate = edition.characters["climate"]
    stats = climate.stats
    assert (stats.health, stats.walk_forward, stats.walk_back) == (144, 20, 16)       # 240 × 0.6(손질 2묶음 2026-11-17)
    assert (stats.prejump, stats.air_ticks, stats.jump_height, stats.jump_speed, stats.width) == (4, 38, 34, 24, 14)
    assert stats.throw_range == 18

    def timing(name):                    # (시동, 유지, 회복)
        move = climate.moves[name]
        first, last = move.hits[0].active
        return first, last - first + 1, move.total - last - 1

    assert timing("stand_main_light") == (4, 3, 7) and climate.moves["stand_main_light"].hits[0].damage == 4
    assert timing("stand_main_heavy") == (9, 4, 15) and climate.moves["stand_main_heavy"].hits[0].damage == 14
    assert timing("crouch_main_heavy") == (7, 4, 16) and climate.moves["crouch_main_heavy"].hits[0].guard == "low"
    assert climate.moves["jump_main_heavy"].hits[0].guard == "high" and climate.moves["jump_main_heavy"].hits[0].damage == 11
    assert timing("throw") == (3, 2, 20) and climate.moves["throw"].hits[0].guard == "none"
    assert climate.moves["throw"].throw and climate.moves["throw"].hits[0].damage == 12


def test_climate_has_twelve_normals_with_the_planned_numbers(edition):
    moves = edition.characters["climate"].moves
    assert set(content.NORMALS) <= set(moves) and set(content.NORMALS) <= set(content.REQUIRED_MOVES)
    planned = {                          # 피해, 막는 법, 맞음 경직, 막음 경직, 밀림(강은 손질 2묶음에서 피해 1.5배)
        "stand_main_light": (4, "any", 12, 9, 6), "stand_main_heavy": (14, "any", 18, 13, 10),
        "stand_sub_light": (3, "any", 11, 8, 5), "stand_sub_heavy": (12, "any", 17, 13, 14),
        "crouch_main_light": (3, "any", 11, 8, 5), "crouch_main_heavy": (11, "low", 14, 12, 8),
        "crouch_sub_light": (3, "low", 11, 8, 5), "crouch_sub_heavy": (12, "any", 16, 12, 8),
        "jump_main_light": (4, "high", 12, 9, 6), "jump_main_heavy": (11, "high", 14, 10, 6),
        "jump_sub_light": (3, "high", 11, 8, 5), "jump_sub_heavy": (9, "high", 14, 10, 6),
    }
    for name, numbers in planned.items():
        hit = moves[name].hits[0]
        assert (hit.damage, hit.guard, hit.hitstun, hit.blockstun, hit.push) == numbers, name
    assert [name for name in content.NORMALS if moves[name].hits[0].knockdown] == ["crouch_main_heavy"]


def test_rising_kick_covers_the_space_above_the_other_crouching_normals(edition):
    moves = edition.characters["climate"].moves
    top = moves["crouch_sub_heavy"].hits[0].box[3]
    assert top >= 22
    assert all(top > moves[name].hits[0].box[3] for name in content.CROUCH_NORMALS if name != "crouch_sub_heavy")


def test_cancel_window_must_be_a_whole_number_that_is_not_negative(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_light"].update(cancel=-1))
    assert "stand_main_light" in _problems(copy)


def test_run_and_backstep_numbers(edition):
    stats = edition.characters["climate"].stats
    assert (stats.run_speed, stats.backstep_ticks, stats.backstep_speed) == (44, 16, 40)


def test_missing_run_number_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["stats"].pop("run_speed"))
    assert "stats" in _problems(copy)


def test_enhanced_specials_cost_half_the_meter_and_only_change_numbers(edition):
    climate = edition.characters["climate"]
    moves = climate.moves
    for motion, base in (("qcf", "special_breeze"), ("qcb", "special_spin"), ("charge_up", "special_rise")):
        ex = moves[climate.commands[motion]["ex"]]
        assert (ex.name, ex.anim, ex.cost, ex.spark) == (f"{base}_ex", base, 50, "ex_spark")
    assert "ex" not in climate.commands["super"]
    shot = moves["special_breeze_ex"].projectile
    assert (shot.at, shot.effect, shot.speed, shot.hits, shot.gap, shot.damage, shot.knockdown) == (
        10, "breeze_ex", 52, 2, 6, 8, False)                  # 피해 6 × 1.25(손질 2묶음, 사용자 '강화판도')
    spin = moves["special_spin_ex"]
    assert spin.advance == ((8, 17, 72),)
    assert [(hit.damage, hit.knockdown) for hit in spin.hits] == [(8, False), (9, True)]
    rise = moves["special_rise_ex"]
    assert rise.invulnerable == (0, 9)
    assert [(hit.damage, hit.knockdown) for hit in rise.hits] == [(9, False), (9, True)]
    assert moves["special_breeze_light"].spark is None


def test_enhanced_command_must_point_at_a_move_that_costs_meter(copy):
    _edit(copy, "characters/climate.json", lambda data: data["commands"]["qcf"].update(ex="special_breeze_light"))
    assert "qcf" in _problems(copy)


def test_unknown_command_version_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["commands"]["qcf"].update(extra="special_breeze_light"))
    assert "qcf" in _problems(copy)


def test_spark_must_be_an_effect_on_the_sheet(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["special_spin_ex"].update(spark="glitter"))
    assert "special_spin_ex" in _problems(copy)


def test_missing_new_normal_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"].pop("jump_sub_light"))
    assert "jump_sub_light" in _problems(copy)


def test_climate_specials_and_super(edition):
    moves = edition.characters["climate"].moves
    breeze_light, breeze_heavy = moves["special_breeze_light"], moves["special_breeze_heavy"]
    assert (breeze_light.projectile.at, breeze_light.total) == (12, 30)
    assert (breeze_light.projectile.speed, breeze_heavy.projectile.speed) == (32, 52)        # 2, 3.25 도트/틱
    assert (breeze_light.projectile.damage, breeze_light.projectile.chip) == (8, 1)
    assert breeze_heavy.projectile.at == 15                                                  # 세게는 시동 +3
    assert [hit.damage for hit in moves["special_spin_light"].hits] == [5, 5]
    assert moves["special_rise_light"].invulnerable == (0, 5)
    assert moves["special_rise_light"].hits[0].knockdown and moves["special_rise_light"].hits[0].damage == 11
    assert (moves["super"].cost, moves["super"].projectile.hits, moves["super"].projectile.damage) == (100, 4, 6)
    assert moves["intro"].total == 90 and not moves["intro"].hits


def test_commands_map_motions_and_buttons_to_moves(edition):
    commands = edition.characters["climate"].commands
    assert commands["qcf"] == {"light": "special_breeze_light", "heavy": "special_breeze_heavy",
                                 "ex": "special_breeze_ex"}
    assert commands["qcb"] == {"light": "special_spin_light", "heavy": "special_spin_heavy",
                                 "ex": "special_spin_ex"}
    assert commands["charge_up"] == {"light": "special_rise_light", "heavy": "special_rise_heavy",
                                 "ex": "special_rise_ex"}
    assert commands["super"] == {"light": "super", "heavy": "super"}


def test_every_command_has_a_display_name_for_the_move_list(edition):
    climate = edition.characters["climate"]
    assert climate.command_names == {"qcf": "바람도 출근한다", "qcb": "자원 순환", "charge_up": "새싹 쑥쑥",
                                     "super": "탄소중립 2050", "launch": "올려치기"}


def test_command_without_a_name_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["names"].pop("qcb"))
    assert "qcb" in _problems(copy)


def test_every_move_has_one_duration_per_sheet_frame(edition):
    climate = edition.characters["climate"]
    for name, move in climate.moves.items():
        cells = len(climate.sheet.animations[move.anim])
        if move.frames is None:
            assert len(move.ticks) == cells, name
        else:                                # 장을 골라 쓰는 동작(올려치기): 틱마다 그림 안의 장 번호 하나
            assert len(move.frames) == len(move.ticks) and max(move.frames) < cells, name
    assert set(content.REQUIRED_COMMON) | {"intro"} <= set(climate.sheet.animations)
    assert len(content.REQUIRED_COMMON) == 29 and not hasattr(content, "REQUIRED_UNIQUE")
    for name, frames in content.STATE_FRAMES.items():
        assert len(climate.sheet.animations[name]) == frames, name


def test_state_frames_are_the_counts_the_fighter_draws():
    assert content.STATE_FRAMES == {
        "idle": 16, "walk_f": 8, "walk_b": 8, "crouch": 8, "win": 8, "jump": 5, "fall": 5, "getup": 4,
        "exhausted": 8, "block_stand": 3, "block_crouch": 3, "hit_high": 3, "hit_low": 3}
    assert set(content.STATE_FRAMES) <= set(content.REQUIRED_COMMON)


def test_frame_at_follows_the_durations(edition):
    light = edition.characters["climate"].moves["stand_main_light"]
    assert light.ticks == (2, 2, 3, 4, 3)
    assert [light.frame_at(tick) for tick in (0, 1, 2, 4, 6, 7, 13)] == [0, 0, 1, 2, 2, 3, 4]
    assert light.frame_at(99) == 4                         # 끝난 뒤에는 마지막 장


def test_effects_sheet_is_loaded(edition):
    assert set(edition.effects.animations) >= {"breeze", "gale", "hit_star", "block_puff", "dust"}
    assert edition.effects.path.is_file()


# ── 고장 난 자료는 문제 목록과 함께 거절한다 ──

def test_missing_required_move(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"].pop("stand_main_heavy"))
    assert "stand_main_heavy" in _problems(copy)


def test_missing_required_animation(copy):
    _edit(copy, "sprites/climate.json", lambda data: data["animations"].pop("getup"))
    assert "getup" in _problems(copy)


def test_tick_count_must_match_sheet_frames(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_light"]["ticks"].append(3))
    assert "stand_main_light" in _problems(copy)


def test_active_window_outside_the_move(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_light"]["hits"][0].update(active=[4, 99]))
    assert "stand_main_light" in _problems(copy)


def test_negative_damage(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_heavy"]["hits"][0].update(damage=-1))
    assert "stand_main_heavy" in _problems(copy)


def test_unknown_guard_value(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_heavy"]["hits"][0].update(guard="middle"))
    assert "stand_main_heavy" in _problems(copy)


def test_inverted_hit_box(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_heavy"]["hits"][0].update(box=[28, 14, 12, 25]))
    assert "stand_main_heavy" in _problems(copy)


def test_missing_sheet_image(copy):
    """옛 도트 그림은 새 그림이 대전 시트·메뉴 시트·얼굴 모음·얼굴 칸을 모두 맡는 캐릭터만 없어도 된다(EXE에는 넣지
    않는다, 2026-11-18 용량 줄이기). 효과 시트 그림은 늘 있어야 한다."""
    (copy / "2026" / "sprites" / "climate.png").unlink()
    edition = content.load_edition(copy)
    assert not edition.characters["climate"].sheet.path.is_file()
    (copy / "2026" / "faces" / "climate.png").unlink()                # 얼굴 칸을 새 그림이 맡지 못하면 옛 도트가 있어야 한다
    assert "climate.png" in _problems(copy)


def test_missing_sheet_image_without_new_art(copy):
    (copy / "2026" / "sprites" / "climate.png").unlink()
    (copy / "2026" / "sprites_hd" / "menu" / "climate.json").unlink()
    assert "climate.png" in _problems(copy)


def test_missing_effects_image(copy):
    (copy / "2026" / "sprites" / "effects.png").unlink()
    assert "effects.png" in _problems(copy)


def test_roster_id_without_character_file(copy):
    _edit(copy, "edition.json", lambda data: data["characters"].append(
        {"id": "ghost", "name": "없는 부", "short_name": "없는부", "lineage": []}))
    assert "ghost" in _problems(copy)


def test_character_file_id_must_match_roster(copy):
    _edit(copy, "characters/climate.json", lambda data: data.update(id="other"))
    assert "climate" in _problems(copy)


def test_command_pointing_at_a_missing_move(copy):
    _edit(copy, "characters/climate.json", lambda data: data["commands"]["qcf"].update(light="nothing"))
    assert "nothing" in _problems(copy)


def test_a_character_may_name_its_own_unique_moves(copy):
    """고유 동작의 그림 이름은 캐릭터 자료가 정한다(자료 검사에 박힌 이름이 없다)."""
    def rename_sheet(data):
        data["animations"]["special_gust"] = data["animations"].pop("special_breeze")

    def rename_moves(data):
        for move in data["moves"].values():
            if move["anim"] == "special_breeze":
                move["anim"] = "special_gust"
    _edit(copy, "sprites/climate.json", rename_sheet)
    _edit(copy, "sprites_hd/climate.json", rename_sheet)      # 새 시트도 같은 동작 이름이어야 한다(2026-11-18)
    _edit(copy, "characters/climate.json", rename_moves)
    moves = content.load_edition(copy).characters["climate"].moves
    assert moves["special_breeze_light"].anim == "special_gust"


def test_state_animation_needs_its_fixed_frame_count(copy):
    _edit(copy, "sprites/climate.json", lambda data: data["animations"]["idle"].pop())
    problems = _problems(copy)
    assert "idle" in problems and "16" in problems


def test_commands_need_one_super_and_three_specials(copy):
    _edit(copy, "characters/climate.json", lambda data: (data["commands"].pop("qcb"), data["names"].pop("qcb")))
    assert "필살기 하나와 특수기 셋" in _problems(copy)


def test_every_command_needs_a_light_and_a_heavy_version(copy):
    _edit(copy, "characters/climate.json", lambda data: data["commands"]["super"].pop("heavy"))
    assert "super" in _problems(copy)


def test_unreadable_sheet_image_is_a_problem(copy):
    (copy / "2026" / "sprites" / "climate.png").write_bytes(b"not a png")
    assert "climate.png: 그림 시트를 읽지 못했습니다" in _problems(copy)


def test_projectile_effect_must_exist(copy):
    _edit(copy, "characters/climate.json",
          lambda data: data["moves"]["super"]["projectile"].update(effect="tornado"))
    assert "tornado" in _problems(copy)


def test_hit_without_damage_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_heavy"]["hits"][0].pop("damage"))
    assert "stand_main_heavy" in _problems(copy)


def test_projectile_without_a_launch_tick_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["super"]["projectile"].pop("at"))
    assert "super" in _problems(copy)


def test_hits_that_are_not_a_list_are_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_light"].update(hits=3))
    assert "stand_main_light" in _problems(copy)


def test_command_target_that_is_not_a_name_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["commands"]["qcf"].update(light=["a"]))
    assert "qcf" in _problems(copy)


def test_jump_too_short_to_animate_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["stats"].update(air_ticks=2))
    assert "air_ticks" in _problems(copy)


def test_broken_json_is_reported_not_raised_raw(copy):
    (copy / "2026" / "edition.json").write_text("{", encoding="utf-8")
    assert "edition.json" in _problems(copy)


def test_missing_edition_folder(tmp_path):
    assert "edition.json" in _problems(tmp_path)


def test_all_problems_are_collected_at_once(copy):
    def spoil(data):
        data["moves"].pop("stand_main_heavy")
        data["moves"]["stand_main_light"]["hits"][0]["damage"] = -1
    _edit(copy, "characters/climate.json", spoil)
    text = _problems(copy)
    assert "stand_main_heavy" in text and "stand_main_light" in text


def test_content_module_does_not_use_qt_or_random():
    tree = ast.parse(Path(content.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert "PySide6" not in names and "random" not in names


# ── 4단계: 붙잡기 특수기 자료(toss·hold) ──

def test_a_throw_move_may_set_its_toss_and_hold(copy):
    def change(data):
        data["moves"]["throw"].update({"toss": "throw_toss", "hold": 12})
    _edit(copy, "characters/climate.json", change)
    throw = content.load_edition(copy).characters["climate"].moves["throw"]
    assert (throw.toss, throw.hold) == ("throw_toss", 12)


def test_swing_flag_is_read_and_checked(copy):
    """휘돌림 표시(잡기 붙잡아 던지기 2026-11-27): 참·거짓만 받는다."""
    def swing(value):
        return lambda data: data["moves"]["special_handshake_toss"].update({"swing": value})
    _edit(copy, "characters/foreign.json", swing(True))
    assert content.load_edition(copy).characters["foreign"].moves["special_handshake_toss"].swing is True
    _edit(copy, "characters/foreign.json", swing("yes"))
    assert "휘돌림(swing)은 참·거짓입니다" in _problems(copy)


def test_only_the_foreign_handshake_toss_swings(edition):
    swinging = {(c.id, n) for c in edition.fighters.values() for n, m in c.moves.items() if m.swing}
    assert swinging == {("foreign", "special_handshake_toss")}


def test_moves_toss_to_the_normal_throw_by_default(edition):
    throw = edition.characters["climate"].moves["throw"]
    assert (throw.toss, throw.hold) == ("throw_toss", 0)


@pytest.mark.parametrize("extra", [{"toss": "throw_toss"}, {"hold": 10}])
def test_toss_and_hold_only_on_throw_moves(copy, extra):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["stand_main_light"].update(extra))
    assert "동작 stand_main_light: toss·hold는 잡기 동작에만 씁니다" in _problems(copy)


def test_toss_must_name_a_move_of_the_character(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["throw"].update({"toss": "nothing"}))
    assert "동작 throw: 넘기는 동작 nothing가 없습니다" in _problems(copy)


def test_hold_must_be_a_whole_number(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["throw"].update({"hold": -1}))
    assert "동작 throw: 0 이상의 정수여야 합니다(hold)" in _problems(copy)


# ── 4단계: 받아넘기기 자료(counter) ──

def _counter_stance(change, versions=("light", "heavy")):
    """기후부 자원 순환의 versions 판을 받는 자세로 바꾸고 change로 약 판을 더 고친다."""
    def edit(data):
        for version in versions:
            move = data["moves"][f"special_spin_{version}"]
            move.pop("hits", None)
            move.pop("advance", None)
            move["counter"] = {"window": [2, 15], "damage": 16, "toss": "throw_toss", "hold": 14}
        change(data["moves"]["special_spin_light"])
    return edit


def test_a_move_may_counter_with_a_window_damage_and_toss(copy):
    _edit(copy, "characters/climate.json", _counter_stance(lambda move: None))
    stance = content.load_edition(copy).characters["climate"].moves["special_spin_light"]
    assert stance.counter == content.Counter((2, 15), 16, "throw_toss", 14) and not stance.hits


def test_moves_do_not_counter_by_default(edition):
    assert all(move.counter is None for move in edition.characters["climate"].moves.values())


@pytest.mark.parametrize("change, problem", [
    (lambda move: move["counter"].update({"window": [2, 999]}), "받는 창(window)이 동작 길이 밖입니다"),
    (lambda move: move["counter"].pop("damage"), "0 이상의 정수여야 합니다(damage)"),
    (lambda move: move["counter"].pop("toss"), "되받아치는 동작(toss)이 맞지 않습니다"),
    (lambda move: move["counter"].update({"toss": "nothing"}), "되받아치는 동작 nothing가 없습니다"),
    (lambda move: move["counter"].update({"hold": -1}), "0 이상의 정수여야 합니다(hold)"),
])
def test_counter_needs_a_window_damage_and_toss(copy, change, problem):
    _edit(copy, "characters/climate.json", _counter_stance(change))
    assert f"동작 special_spin_light: {problem}" in _problems(copy)


BREEZE_SHOT = {"at": 12, "effect": "breeze", "x": 26, "y": 18, "speed": 32, "box": [-5, -5, 5, 5], "hits": 1, "gap": 0,
               "damage": 8, "chip": 1, "guard": "any", "hitstun": 16, "blockstun": 12, "push": 8, "life": 150}


@pytest.mark.parametrize("extra", [{"throw": True}, {"projectile": BREEZE_SHOT}])
def test_counter_stance_does_not_shoot_or_grab(copy, extra):
    _edit(copy, "characters/climate.json", _counter_stance(lambda move: move.update(extra)))
    assert "동작 special_spin_light: 받는 동작은 탄을 쏘거나 잡지 않습니다" in _problems(copy)


def test_counter_stance_may_also_strike(copy):
    """법 앞에 평등(2026-11-22 치면서 받기): 받는 창이 있는 동작도 칠 수 있다."""
    strike = {"hits": [{"active": [3, 5], "box": [0, 0, 10, 10], "damage": 1, "guard": "any"}]}
    _edit(copy, "characters/climate.json", _counter_stance(lambda move: move.update(strike)))
    move = content.load_edition(copy).characters["climate"].moves["special_spin_light"]     # 문제 없이 읽힌다
    assert move.hits and move.counter is not None


# ── 4단계 최종 검토 M4: 컴퓨터·판정이 기대는 자료 모양(2묶음 전에 막는다) ──

def test_the_counter_window_is_not_invulnerable(copy):
    """무적 틱에는 몸 상자가 없어 닿는 타격이 없으므로 받는 창과 겹치면 받지 못한다."""
    _edit(copy, "characters/climate.json", _counter_stance(lambda move: move.update({"invulnerable": [0, 4]})))
    assert "동작 special_spin_light: 받는 창(window)에 무적 틱(invulnerable)이 겹칩니다" in _problems(copy)


def test_invulnerability_before_the_counter_window_is_allowed(copy):
    _edit(copy, "characters/climate.json", _counter_stance(lambda move: move.update({"invulnerable": [0, 1]})))
    assert content.load_edition(copy).characters["climate"].moves["special_spin_light"].invulnerable == (0, 1)


def test_a_throw_move_needs_a_grab_box(copy):
    """잡는 상자(hits)가 없는 잡기는 잡지 못하고, 컴퓨터가 붙잡기 손이 닿는 거리를 재다 멈춘다."""
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["throw"].pop("hits"))
    assert "동작 throw: 잡기 동작에는 잡는 타격(hits)이 있어야 합니다" in _problems(copy)


@pytest.mark.parametrize("versions", [("light",), ("heavy",)])
def test_a_counter_command_counters_in_both_versions(copy, versions):
    """컴퓨터는 약 판으로 받아넘기기 커맨드를 가르고 강 판의 받는 창으로 뛰어든 상대를 받는다(한쪽만이면 멈춘다)."""
    _edit(copy, "characters/climate.json", _counter_stance(lambda move: None, versions))   # 한 판만 받는 자세
    assert "커맨드 qcb: 받아넘기기 커맨드는 약·강 판이 모두 받는 자세여야 합니다" in _problems(copy)


# ── 4단계: 포물선 탄 자료(rise·drop) ──

def test_a_projectile_may_lob(copy):
    def change(data):
        data["moves"]["special_breeze_light"]["projectile"].update({"rise": 56, "drop": 4})
    _edit(copy, "characters/climate.json", change)
    shot = content.load_edition(copy).characters["climate"].moves["special_breeze_light"].projectile
    assert (shot.rise, shot.drop) == (56, 4)


def test_projectiles_fly_straight_by_default(edition):
    shot = edition.characters["climate"].moves["special_breeze_light"].projectile
    assert (shot.rise, shot.drop) == (0, 0)


def test_lob_needs_drop(copy):
    def change(data):
        data["moves"]["special_breeze_light"]["projectile"].update({"rise": 56})
    _edit(copy, "characters/climate.json", change)
    assert "동작 special_breeze_light: 포물선 탄은 drop이 있어야 합니다" in _problems(copy)


def test_rise_and_drop_are_whole_numbers(copy):
    def change(data):
        data["moves"]["special_breeze_light"]["projectile"].update({"rise": -1, "drop": 4})
    _edit(copy, "characters/climate.json", change)
    assert "동작 special_breeze_light: 0 이상의 정수여야 합니다(rise)" in _problems(copy)


# ── 4단계 첫 묶음: 기획예산처·재정경제부 ──

def test_budget_and_finance_join_the_roster_with_their_moves(edition):
    budget, finance = edition.characters["budget"], edition.characters["finance"]
    assert (budget.name, budget.stance, budget.gear) == ("기획예산처", "equipped", "빨간 펜·계산기 방패")
    assert (finance.name, finance.stance, finance.gear) == ("재정경제부", "equipped", "주판·동전")
    assert budget.command_names == {"qcf": "빨간 펜 첨삭", "qcb": "한 번 더 검토", "charge_up": "재정 운용",
                                    "super": "예산 편성", "launch": "올려치기"}
    assert finance.command_names == {"qcf": "티끌 모아 태산", "qcb": "물가 안정", "charge_up": "경기 반등",
                                     "super": "민생 경제", "launch": "올려치기"}
    assert budget.moves["special_review_light"].counter.toss == "special_review_hit"
    assert all(finance.moves[f"special_coin_{version}"].projectile.drop for version in ("light", "heavy", "ex"))
    assert {character.stats.health for character in edition.characters.values()} == {144}   # 240 × 0.6(손질 2묶음)


def test_foreign_and_culture_join_the_roster_with_their_moves(edition):
    foreign, culture = edition.characters["foreign"], edition.characters["culture"]
    assert (foreign.name, foreign.short_name, foreign.stance, foreign.gear) == ("외교부", "외교부", "bare", "악수 메치기")
    assert (culture.name, culture.short_name, culture.stance, culture.gear) == ("문화체육관광부", "문체부", "bare", "태권도")
    assert foreign.command_names == {"qcf": "반갑게 악수", "qcb": "상호 존중", "charge_up": "의전은 완벽하게",
                                     "super": "평화 외교", "launch": "올려치기"}
    assert culture.command_names == {"qcf": "흥 돋우기", "qcb": "국민 체육 진흥", "charge_up": "한류 상승세",
                                     "super": "문화가 있는 날", "launch": "올려치기"}
    assert foreign.moves["special_handshake_light"].toss == "special_handshake_toss"
    assert (len(foreign.moves["super"].hits), len(culture.moves["super"].hits)) == (6, 7)


# ── 몸 다양화 과제 2: 시트 목록의 얼굴 기준점(설계 5.1) ──

def test_character_sheets_carry_a_face_point(edition):
    assert edition.characters["climate"].sheet.face == (30, 22)
    assert edition.effects.face is None                                  # 효과 시트에는 없다


@pytest.mark.parametrize("value", [[-1, 22], [30, 50], [30], ["30", 22], None])
def test_a_face_point_must_sit_inside_the_cell(copy, value):
    def change(data):
        if value is None:
            data.pop("face")
        else:
            data["face"] = value
    _edit(copy, "sprites/climate.json", change)
    assert "climate.json: 얼굴 기준점(face)이 맞지 않습니다" in _problems(copy)


# ── 4단계 2묶음: 과학기술정보통신부·교육부 ──

def test_science_and_education_join_the_roster_with_their_moves(edition):
    science, education = edition.characters["science"], edition.characters["education"]
    assert (science.name, science.short_name, science.stance, science.gear) == (
        "과학기술정보통신부", "과기정통부", "equipped", "안테나 봉·드론")
    assert (education.name, education.short_name, education.stance, education.gear) == (
        "교육부", "교육부", "equipped", "지시봉·큰 책")
    assert science.command_names == {"qcf": "신호 양호", "qcb": "전파 관리", "charge_up": "기술 혁신",
                                     "super": "초고속 인터넷", "launch": "올려치기"}
    assert education.command_names == {"qcf": "요점 정리", "qcb": "숙제 검사", "charge_up": "학년 진급",
                                       "super": "백년지대계", "launch": "올려치기"}
    assert science.moves["special_drone_ex"].projectile.effect == "drone_ex"
    assert (len(science.moves["super"].hits), len(education.moves["super"].hits)) == (8, 6)
    assert {"science", "education"} <= set(edition.characters)   # 명단 순서는 정부조직법 순서(5단계 ① 과제 1)
    assert {character.stats.health for character in edition.characters.values()} == {144}   # 240 × 0.6(손질 2묶음)


def _climate_pattern(character) -> dict:
    """기후부 짜임의 넷(설계 5절): 곧은 탄 특수기, 0틱부터 무적인 특수기, 전진하며 2타 이상 치는 ↓↙←, 탄 필살기."""
    specials = [character.moves[name] for motion, versions in character.commands.items() if motion != "super"
                for name in versions.values()]
    qcb = [character.moves[name] for name in character.commands["qcb"].values()]
    supers = [character.moves[name] for name in character.commands["super"].values()]
    return {
        "곧은 탄": any(move.projectile is not None and not move.projectile.drop for move in specials),
        "무적 솟구치기": any(move.invulnerable is not None and move.invulnerable[0] == 0 for move in specials),
        "전진 2타 ↓↙←": any(move.advance and len(move.hits) >= 2 for move in qcb),
        "탄 필살기": any(move.projectile is not None for move in supers),
    }


def test_no_one_but_climate_has_all_four_of_its_pattern(edition):
    """설계 5절(사용자 결정 2026-11-14): 기후부 말고는 기후부 짜임의 넷을 한데 갖지 않는다(명단 전체를 지킨다)."""
    patterns = {ident: _climate_pattern(character) for ident, character in edition.fighters.items()}   # 보스 포함
    assert all(patterns["climate"].values()), patterns["climate"]
    assert [ident for ident, found in patterns.items() if all(found.values())] == ["climate"], patterns


# ── 4단계 2묶음: 국가보훈부·고용노동부 ──

def test_veterans_and_labor_join_the_roster_with_their_moves(edition):
    veterans, labor = edition.characters["veterans"], edition.characters["labor"]
    assert (veterans.name, veterans.short_name, veterans.stance, veterans.gear) == ("국가보훈부", "보훈부", "bare", "정권·손바닥")
    assert (labor.name, labor.short_name, labor.stance, labor.gear) == ("고용노동부", "노동부", "bare", "어깨 들이받기")
    assert veterans.command_names == {"qcf": "국가유공자 예우", "qcb": "받들어 모십니다", "charge_up": "아직 현역",
                                      "super": "호국 보훈", "launch": "올려치기"}
    assert labor.command_names == {"qcf": "정시 퇴근", "qcb": "안전 제일", "charge_up": "출근 도장", "super": "노사 상생", "launch": "올려치기"}
    assert all(veterans.moves[f"special_courtesy_{version}"].counter.toss == "special_courtesy_toss"
               for version in ("light", "heavy", "ex"))
    assert (len(veterans.moves["super"].hits), len(labor.moves["super"].hits)) == (5, 6)
    assert veterans.moves["super"].invulnerable[0] == 0 and labor.moves["super"].invulnerable[0] == 0
    assert {"veterans", "labor"} <= set(edition.characters)   # 명단 순서는 정부조직법 순서(5단계 ① 과제 1)
    assert {character.stats.health for character in edition.characters.values()} == {144}   # 240 × 0.6(손질 2묶음)


# ── 4단계 3묶음: 국토교통부·산업통상부 ──

def test_land_and_industry_join_the_roster_with_their_moves(edition):
    land, industry = edition.characters["land"], edition.characters["industry"]
    assert (land.name, land.short_name, land.stance, land.gear) == ("국토교통부", "국토부", "equipped", "도로 표지판")
    assert (industry.name, industry.short_name, industry.stance, industry.gear) == (
        "산업통상부", "산업부", "equipped", "렌치")
    assert land.command_names == {"qcf": "반나절 생활권", "qcb": "일단 멈춤", "charge_up": "교통 안전",
                                  "super": "국토 균형 발전", "launch": "올려치기"}
    assert industry.command_names == {"qcf": "규제 풀기", "qcb": "공급망 안정", "charge_up": "선적 완료",
                                      "super": "수출 강국", "launch": "올려치기"}
    assert (len(land.moves["super"].hits), len(industry.moves["super"].hits)) == (6, 9)
    assert land.moves["super"].invulnerable[0] == 0 and industry.moves["super"].invulnerable[0] == 0
    assert land.moves["super"].projectile is None and industry.moves["super"].projectile is None
    assert {"land", "industry"} <= set(edition.characters)   # 명단 순서는 정부조직법 순서(5단계 ① 과제 1)
    assert {character.stats.health for character in edition.characters.values()} == {144}   # 240 × 0.6(손질 2묶음)
    assert (land.accent, industry.accent) == ("#7c8fa3", "#9e2f4f")               # 일러스트의 옷 주색(오프닝 가안 그대로)


# ── 4단계 3묶음: 통일부·행정안전부 ──

def test_unification_and_interior_join_the_roster_with_their_moves(edition):
    unification, interior = edition.characters["unification"], edition.characters["interior"]
    assert (unification.name, unification.short_name, unification.stance, unification.gear) == (
        "통일부", "통일부", "bare", "씨름 메치기")
    assert (interior.name, interior.short_name, interior.stance, interior.gear) == (
        "행정안전부", "행안부", "equipped", "확성기")
    assert unification.command_names == {"qcf": "교류 협력", "qcb": "다리 놓기", "charge_up": "어깨동무",
                                         "super": "남북 화합", "launch": "올려치기"}
    assert interior.command_names == {"qcf": "안내 방송", "qcb": "질서 있는 대피", "charge_up": "안전 점검",
                                      "super": "골든 타임", "launch": "올려치기"}
    holds = [unification.moves[f"special_hold_{version}"] for version in ("light", "heavy", "ex")]
    assert all(move.throw and move.toss == "special_hold_toss" for move in holds)
    together = unification.moves["super"]                                          # 붙잡기가 아닌 타격 6타
    assert len(together.hits) == 6 and together.invulnerable[0] == 0 and not together.throw
    golden = interior.moves["super"]                                               # 탄 필살기 5타
    assert golden.projectile is not None and golden.projectile.hits == 5 and golden.projectile.effect == "sound_ex"
    assert {"unification", "interior"} <= set(edition.characters)   # 명단 순서는 정부조직법 순서(5단계 ① 과제 1)
    assert {character.stats.health for character in edition.characters.values()} == {144}   # 240 × 0.6(손질 2묶음)
    assert (unification.accent, interior.accent) == ("#e0609a", "#f2c12e")         # 오프닝 가안 그대로


# ── 4단계 4묶음: 성평등가족부·중소벤처기업부 ──

def test_family_and_sme_join_the_roster_with_their_moves(edition):
    family, sme = edition.characters["family"], edition.characters["sme"]
    assert (family.name, family.short_name, family.stance, family.gear) == ("성평등가족부", "성평등부", "bare", "불꽃 몸")
    assert (sme.name, sme.short_name, sme.stance, sme.gear) == (
        "중소벤처기업부", "중기부", "equipped", "노트북·로켓 운동화")
    assert family.command_names == {"qcf": "따뜻한 안부", "qcb": "든든한 울타리", "charge_up": "일·가정 양립",
                                    "super": "가족 친화", "launch": "올려치기"}
    assert sme.command_names == {"qcf": "스타트업", "qcb": "판로 개척", "charge_up": "투자 유치", "super": "강소기업", "launch": "올려치기"}
    assert (len(family.moves["super"].hits), len(sme.moves["super"].hits)) == (7, 6)
    assert family.moves["super"].invulnerable[0] == 0 and sme.moves["super"].invulnerable[0] == 0
    assert {"family", "sme"} <= set(edition.characters)   # 명단 순서는 정부조직법 순서(5단계 ① 과제 1)
    assert {character.stats.health for character in edition.characters.values()} == {144}   # 240 × 0.6(손질 2묶음)
    assert (family.accent, sme.accent) == ("#d94a6a", "#d63c4e")                   # 오프닝 가안 그대로
    with open(content.data_folder() / "2026" / "opening" / "opening.json", encoding="utf-8") as handle:
        extra = json.load(handle)["extra"]
    assert not {"family", "sme"} & set(extra)                                     # 명단 캐릭터는 캐릭터 자료에서 읽는다


# ── 4단계 4묶음: 해양수산부 ──

def test_ocean_joins_the_roster_with_its_moves(edition):
    ocean = edition.characters["ocean"]
    assert (ocean.name, ocean.short_name, ocean.stance, ocean.gear) == ("해양수산부", "해수부", "equipped", "노·그물")
    assert ocean.command_names == {"qcf": "그물 한가득", "qcb": "깨끗한 바다", "charge_up": "뱃길 안전",
                                   "super": "만선 귀항", "launch": "올려치기"}
    nets = [ocean.moves[f"special_net_{version}"] for version in ("light", "heavy", "ex")]
    assert all(move.throw and move.toss == "special_net_toss" for move in nets)
    assert ocean.moves["super"].throw and ocean.moves["super"].toss == "super_toss"
    assert {"ocean"} <= set(edition.characters)   # 명단 순서는 정부조직법 순서(5단계 ① 과제 1)
    assert len(edition.characters) == 20                                          # 5묶음 과제 3 뒤 스무 명
    assert {character.stats.health for character in edition.characters.values()} == {144}   # 240 × 0.6(손질 2묶음)
    assert ocean.accent == "#2e86ab"                                               # 오프닝 가안 그대로
    with open(content.data_folder() / "2026" / "opening" / "opening.json", encoding="utf-8") as handle:
        assert "ocean" not in json.load(handle)["extra"]


def test_ocean_net_reaches_as_far_as_a_handshake_but_starts_later(edition):
    """그물 한가득 강은 외교부 반갑게 악수 강만큼 닿되 잡는 판정이 더 늦게 켜지고, 명단의 붙잡기 특수기 강 가운데 피해가 가장
    크다. 만선 귀항이 닿는 거리는 그물 한가득 강과 같다."""
    net, shake = edition.characters["ocean"].moves["special_net_heavy"], edition.characters["foreign"].moves[
        "special_handshake_heavy"]
    assert net.hits[0].box[2] == shake.hits[0].box[2]
    assert net.hits[0].active[0] > shake.hits[0].active[0]
    heavies = {ident: character.moves[character.commands["qcf"]["heavy"]].hits[0].damage
               for ident, character in edition.characters.items()
               if ident != "ocean" and character.moves[character.commands["qcf"]["heavy"]].throw}
    assert heavies and net.hits[0].damage > max(heavies.values()), heavies
    assert edition.characters["ocean"].moves["super"].hits[0].box[2] == net.hits[0].box[2]


def test_ocean_walks_slowest(edition):
    """잡기형 노인은 명단에서 가장 느리게 걷는다(보스는 명단 밖)."""
    ocean = edition.characters["ocean"].stats.walk_forward
    assert all(ocean < character.stats.walk_forward for ident, character in edition.characters.items()
               if ident != "ocean")


def test_sme_super_travels_farthest(edition):
    """강소기업은 명단과 보스의 모든 필살기 가운데 가장 멀리 나간다(로켓 최대 출력, 4묶음 계획 과제 3)."""
    def stride(move) -> int:
        return sum((last - first + 1) * speed for first, last, speed in move.advance)
    others = {ident: stride(character.moves["super"]) for ident, character in edition.fighters.items() if ident != "sme"}
    assert stride(edition.characters["sme"].moves["super"]) > max(others.values()), others



# ── 4단계 5묶음: 농림축산식품부·보건복지부 ──

def test_agriculture_and_welfare_join_the_roster_with_their_moves(edition):
    agriculture, welfare = edition.characters["agriculture"], edition.characters["welfare"]
    assert (agriculture.name, agriculture.short_name, agriculture.stance, agriculture.gear) == (
        "농림축산식품부", "농식품부", "equipped", "삽·쌀 포대")
    assert (welfare.name, welfare.short_name, welfare.stance, welfare.gear) == ("보건복지부", "복지부", "bare", "지압 연타")
    assert agriculture.command_names == {"qcf": "제철 수확", "qcb": "산지 직송", "charge_up": "농촌 활력", "super": "밥심", "launch": "올려치기"}
    assert welfare.command_names == {"qcf": "건강 검진", "qcb": "찾아가는 복지", "charge_up": "백세 시대",
                                     "super": "국민 건강", "launch": "올려치기"}
    assert (len(agriculture.moves["super"].hits), len(welfare.moves["super"].hits)) == (6, 12)
    assert agriculture.moves["super"].invulnerable[0] == 0 and welfare.moves["super"].invulnerable[0] == 0
    assert agriculture.moves["super"].hits[-1].knockdown and welfare.moves["super"].hits[-1].knockdown
    assert {"agriculture", "welfare"} <= set(edition.characters)   # 명단 순서는 정부조직법 순서(5단계 ① 과제 1)
    assert {character.stats.health for character in edition.characters.values()} == {144}   # 240 × 0.6(손질 2묶음)
    assert (agriculture.accent, welfare.accent) == ("#6cbf5a", "#a98be0")          # 농식품부는 볏잎 초록(5묶음 승인)
    with open(content.data_folder() / "2026" / "opening" / "opening.json", encoding="utf-8") as handle:
        extra = json.load(handle)["extra"]
    assert not {"agriculture", "welfare"} & set(extra)                            # 명단 캐릭터는 캐릭터 자료에서 읽는다


@pytest.mark.parametrize("version", ["light", "heavy", "ex"])
def test_agriculture_harvest_mixes_low_then_high(edition, version):
    """제철 수확(↓↘→): 첫 타는 앉아서, 둘째 타는 서서 막는다. 둘째 타는 첫 타보다 16틱 이상 뒤에 켜진다(보고 일어설 시간,
    5묶음 계획 '정한 것')."""
    move = edition.characters["agriculture"].moves[f"special_harvest_{version}"]
    assert [hit.guard for hit in move.hits] == ["low", "high"]
    assert move.hits[1].active[0] - move.hits[0].active[0] >= 16
    if version != "light":
        assert move.hits[1].knockdown


def test_agriculture_delivery_pushes_farthest_on_block(edition):
    """산지 직송(↓↙←) 강·강화판은 막혀도 보스를 뺀 명단의 다른 모든 특수기 타격보다 멀리 밀어낸다."""
    def pushes(character):
        return [hit.push for motion, versions in character.commands.items() if motion != "super"
                for name in versions.values() for hit in character.moves[name].hits]
    others = max(push for ident, character in edition.characters.items() if ident != "agriculture"
                 for push in pushes(character))
    agriculture = edition.characters["agriculture"]
    for version in ("heavy", "ex"):
        move = agriculture.moves[f"special_delivery_{version}"]
        assert max(hit.push for hit in move.hits) > others, (version, others)
        assert move.advance and move.hits[-1].knockdown


def test_welfare_checkup_starts_before_the_other_rapid_fighters(edition):
    """건강 검진(↓↘→) 약은 다른 빠른 연타형(문체부 흥 돋우기·산업부 규제 풀기)의 약보다 일찍 켜진다(3틱 이상). 약 4타·강 6타."""
    welfare = edition.characters["welfare"]
    light = welfare.moves["special_checkup_light"]
    others = (edition.characters["culture"].moves["special_kicks_light"],
              edition.characters["industry"].moves["special_loosen_light"])
    assert 3 <= light.hits[0].active[0] < min(move.hits[0].active[0] for move in others)
    assert (len(light.hits), len(welfare.moves["special_checkup_heavy"].hits)) == (4, 6)


def test_welfare_super_has_the_most_hits(edition):
    """국민 건강은 명단·보스의 다른 모든 필살기보다 타수가 많다."""
    others = {ident: len(character.moves["super"].hits) for ident, character in edition.fighters.items()
              if ident != "welfare"}
    assert len(edition.characters["welfare"].moves["super"].hits) > max(others.values()), others


def test_welfare_walks_fastest(edition):
    """번개 할머니는 명단에서 가장 빨리 걷는다."""
    welfare = edition.characters["welfare"].stats.walk_forward
    assert all(welfare > character.stats.walk_forward for ident, character in edition.characters.items()
               if ident != "welfare")


# ── 4단계 5묶음: 법무부(받아넘기기형, 받아넘기기 필살기) ──

def test_justice_joins_the_roster_with_its_moves(edition):
    justice = edition.characters["justice"]
    assert (justice.name, justice.short_name, justice.stance, justice.gear) == ("법무부", "법무부", "equipped", "저울·법전")
    assert justice.command_names == {"qcf": "증거 제출", "qcb": "공정한 저울질", "charge_up": "바로 세우기",
                                     "super": "법 앞에 평등", "launch": "올려치기"}
    scales = [justice.moves[f"special_scales_{version}"] for version in ("light", "heavy", "ex")]
    assert all(move.counter is not None and move.counter.toss == "special_scales_toss" for move in scales)
    final = justice.moves["super"]
    assert final.counter is not None and final.counter.toss == "super_toss" and final.cost == 100
    # 2026-11-22 치면서 받기: 저울을 내밀며 나가고(한 번 친다), 13틱부터 타격 끝까지 받는다. 무적은 없다(무적 0~12를
    # 두면 보통 컴퓨터끼리 법무부만 912판 중 597승으로 기준 547을 넘었다. 무적을 빼면 476승. 상대 컴퓨터 _stance를 고친 뒤 값)
    assert len(final.hits) == 1 and final.hits[0].damage == 30 and final.hits[0].chip == 1
    assert final.invulnerable is None and final.advance
    assert final.counter.window == (13, final.hits[0].active[1]) and final.counter.damage == 30
    assert {"justice"} <= set(edition.characters) and len(edition.characters) == 20   # 명단 순서는 정부조직법 순서(5단계 ① 과제 1)
    assert justice.accent == "#d4af37" and justice.stats.health == 144                # 오프닝 가안 그대로, 체력 240 × 0.6(손질 2묶음)
    with open(content.data_folder() / "2026" / "opening" / "opening.json", encoding="utf-8") as handle:
        assert json.load(handle)["extra"] == {}                                    # 스무 명이 다 명단에 있다


def test_justice_evidence_lunges_and_starts_after_the_red_pen(edition):
    """증거 제출(↓↘→): 크게 내디디며 법전을 내미는 1타. 기획처 빨간 펜 첨삭보다 늦게 켜지고, 강은 넘어뜨린다."""
    justice = edition.characters["justice"]
    light, heavy = justice.moves["special_evidence_light"], justice.moves["special_evidence_heavy"]
    pen = edition.characters["budget"].moves["special_pen_light"]
    assert len(light.hits) == 1 and light.advance and light.hits[0].active[0] > pen.hits[0].active[0]
    assert heavy.hits[-1].knockdown and len(justice.moves["special_evidence_ex"].hits) == 2


def test_justice_scales_window_sits_between_the_light_and_heavy_counters(edition):
    """공정한 저울질 약의 받는 창은 기획처·보훈부 약(둘 다 13틱)보다 길고 그 둘의 강(19틱)보다 짧다(5묶음 계획: 두 받아넘기기형의
    창이 약·강마다 같아 그 사이에 둔다)."""
    def length(move):
        return move.counter.window[1] - move.counter.window[0]
    light = length(edition.characters["justice"].moves["special_scales_light"])
    lights = [length(edition.characters[ident].moves[name]) for ident, name in (("budget", "special_review_light"),
                                                                                ("veterans", "special_courtesy_light"))]
    heavies = [length(edition.characters[ident].moves[name]) for ident, name in (("budget", "special_review_heavy"),
                                                                                 ("veterans", "special_courtesy_heavy"))]
    assert max(lights) < light < min(heavies), (lights, light, heavies)


def test_justice_upright_reaches_above_the_head_without_invulnerability(edition):
    """바로 세우기(↓ 모았다 ↑): 무릎을 곧게 세워 쳐올리는 1타. 무적이 없고, 판정이 서 있는 몸 상자 위끝보다 높다."""
    justice = edition.characters["justice"]
    for version in ("light", "heavy"):
        move = justice.moves[f"special_upright_{version}"]
        assert move.invulnerable is None and len(move.hits) == 1
        assert move.hits[0].box[3] > justice.stats.hurt_stand[3]


def test_justice_super_counter_is_the_biggest_counter(edition):
    """법 앞에 평등의 받은 피해는 명단·보스의 다른 모든 받아넘기기(약·강·강화판)보다 크다."""
    others = [move.counter.damage for ident, character in edition.fighters.items() for name, move in character.moves.items()
              if move.counter is not None and not (ident == "justice" and name == "super")]
    assert edition.characters["justice"].moves["super"].counter.damage > max(others), others


# ── 무대(무대 설계 7절) ──

def test_river_arena_is_listed_with_its_layers_and_wade(edition):
    from ministry_fighter.content import Wade
    river = edition.arenas["river"]
    assert (river.id, river.name) == ("river", "얕은 강물")
    assert [layer.speed for layer in river.layers] == [150, 350, 650, 1000]
    assert [len(layer.frames) for layer in river.layers] == [1, 1, 1, 2] and river.layers[3].every == 24
    assert river.wade == Wade(4, "#6dc3c9", 175, "#f6f5eb")
    assert all(path.is_file() for layer in river.layers for path in layer.frames)


def test_an_edition_without_arenas_keeps_the_plain_backdrop(copy):
    _edit(copy, "edition.json", lambda data: data.pop("arenas"))
    edition = content.load_edition(copy)
    assert (edition.arenas, edition.regular_arenas, edition.final_arena, edition.menu_arena) == ({}, (), None, None)


def _arena_png(path: Path, size=(320, 126)) -> None:
    from PIL import Image
    Image.new("RGBA", size, (120, 160, 200, 255)).save(path)


def _spoil_river(copy: Path, change) -> None:
    _edit(copy, "arenas/river/arena.json", change)


@pytest.mark.parametrize("spoil, words", [
    (lambda copy: _edit(copy, "edition.json", lambda d: d["arenas"].update(regular=["nowhere"])), "nowhere"),
    (lambda copy: _arena_png(copy / "2026" / "arenas" / "river" / _first_frame(copy), (300, 126)), "320×126"),
    (lambda copy: (copy / "2026" / "arenas" / "river" / _first_frame(copy)).write_bytes(b"no png"), "읽지 못했습니다"),
    (lambda copy: _edit(copy, "edition.json", lambda d: d["arenas"].update(regular=["river", "river"])), "겹"),
    (lambda copy: _edit(copy, "edition.json", lambda d: d["arenas"].update(regular=[])), "regular"),
    (lambda copy: _edit(copy, "edition.json", lambda d: d["arenas"].update(menu="river")), "menu"),
    (lambda copy: _spoil_river(copy, lambda d: d["layers"][0].update(speed=1001)), "speed"),
    (lambda copy: _spoil_river(copy, lambda d: d["layers"][3].pop("every")), "every"),
    (lambda copy: _spoil_river(copy, lambda d: d["wade"].update(water="blue")), "wade"),
    (lambda copy: _spoil_river(copy, lambda d: d.update(layers=[])), "layers"),
])
def test_bad_arena_data_is_reported(copy, spoil, words):
    spoil(copy)
    assert words in _problems(copy)


def _first_frame(copy: Path) -> str:
    raw = json.loads((copy / "2026" / "arenas" / "river" / "arena.json").read_text(encoding="utf-8"))
    return raw["layers"][0]["frames"][0]


def test_real_arena_pngs_are_binary_alpha_and_the_first_layer_is_full(edition):
    """게임은 PNG 머리·크기만 본다. 알파 0·255, 첫 층 빈칸 없음, 무대마다 128색 이하는 실제 자료로 여기서 지킨다."""
    import numpy as np
    from PIL import Image
    for ident, arena in edition.arenas.items():
        colors = set()
        for index, layer in enumerate(arena.layers):
            for path in layer.frames:
                image = Image.open(path).convert("RGBA")
                assert image.size == (320, 126), (ident, path.name)
                pixels = np.asarray(image)
                alphas = set(np.unique(pixels[:, :, 3]).tolist())
                assert alphas <= {0, 255}, (ident, path.name, alphas)
                if index == 0:
                    assert alphas == {255}, (ident, path.name)
                colors |= set(map(tuple, pixels[pixels[:, :, 3] == 255][:, :3].tolist()))
        assert len(colors) <= 128, (ident, len(colors))


def test_floor_layers_have_nothing_floating_above_them(edition):
    """바닥 층(첫 층이 아니고 speed 1000)의 불투명 화소는 꽉 찬 첫 줄보다 2줄 넘게 위에 없다(무대 도구가 위 끝을
    2도트까지 늘린다). 강가 바닥 층에 징검다리 물 조각(y 72~87)이 들어가 화면이 움직일 때 뒤 층의 징검다리와 따로
    떠다녔다(사용자 2026-11-17 '가운데 부분 물로 보이는 도트가 떠있음')."""
    import numpy as np
    from PIL import Image
    for ident, arena in edition.arenas.items():
        for index, layer in enumerate(arena.layers):
            if index == 0 or layer.speed != 1000:
                continue
            for path in layer.frames:
                solid = np.asarray(Image.open(path).convert("RGBA"))[:, :, 3] == 255
                full = int(np.flatnonzero(solid.all(axis=1))[0])
                top = int(np.flatnonzero(solid.any(axis=1))[0])
                assert top >= full - 2, (ident, path.name, top, full)


SEJONG_WATER = range(72, 87)       # 세종청사 앞 연못 줄(도트). 건물 반영이 비친다
SEJONG_SHINE = range(72, 75)       # 그 가운데 갈대·난간이 닿지 않고 반영만 있는 위 줄


def _sejong_layers(edition):
    import numpy as np
    from PIL import Image
    arena = edition.arenas["sejong"]
    return [(layer.speed, np.asarray(Image.open(layer.frames[0]).convert("RGBA"))[:, :, 3] == 255)
            for layer in arena.layers]


def test_sejong_pond_moves_with_the_building(edition):
    """세종청사 앞 연못(건물 반영이 비침)은 건물과 같은 먼 층에 있다. 연못이 난간·갈대 층(더 빠름)에 있어 화면이 움직이면
    반영이 건물보다 두 배 빨리 미끄러져 건물이 위아래로 갈라져 보였다(사용자 2026-11-19 '세종청사 반으로 갈라짐, 캡처보다
    영상으로 봐야'). 메뉴 화면은 카메라가 무대 가운데에 서서 모든 층이 맞물려 보이지 않았다."""
    layers = _sejong_layers(edition)
    building = next(solid for speed, solid in layers if speed == 300)
    front = next(solid for speed, solid in layers if speed == 600)
    assert building[SEJONG_WATER.start:SEJONG_WATER.stop].all()          # 연못이 건물 층에 빈틈없이 있다
    shine = front[SEJONG_SHINE.start:SEJONG_SHINE.stop, 40:280]            # 양 끝 나무를 뺀 가운데
    assert shine.mean() <= 0.10, shine.mean()                              # 앞 층에는 반영이 남지 않는다


def test_sejong_front_layers_leave_no_sky_gap_at_any_camera(edition):
    """연못을 먼 층으로 옮겨도 어느 카메라에서나 연못·데크 줄(y 71~96)에 하늘(첫 층)이 비치지 않는다(render.Backdrop의
    층 왼쪽 끝 = 48 + (camera − 48) × speed // 1000)."""
    import numpy as np
    from ministry_fighter.view_math import STAGE_W, VIEW_W
    layers = _sejong_layers(edition)[1:]
    middle = (STAGE_W - VIEW_W) // 2
    for camera in range(STAGE_W - VIEW_W + 1):
        covered = np.zeros((126, VIEW_W), bool)
        for speed, solid in layers:
            left = middle + (camera - middle) * speed // 1000
            covered |= solid[:, left:left + VIEW_W]
        rows = covered[71:97]
        assert rows.all(), (camera, int((~rows).sum()))


def test_the_six_arenas_are_listed(edition):
    """무대 다섯과 결승 무대, 메뉴는 세종청사 앞(무대 설계 5·7절). 물 무대는 강물 하나다."""
    assert edition.regular_arenas == ("assembly", "sejong", "parade", "river", "gym")
    assert (edition.final_arena, edition.menu_arena) == ("cyber", "sejong")
    assert {ident: arena.name for ident, arena in edition.arenas.items()} == {
        "assembly": "국회의사당 앞", "sejong": "세종청사 앞", "parade": "군대 연병장", "river": "얕은 강물",
        "gym": "체육관 안쪽", "cyber": "사이버 공간"}
    assert [ident for ident, arena in edition.arenas.items() if arena.wade is not None] == ["river"]
    drifting = {ident for ident, arena in edition.arenas.items() if any(layer.drift for layer in arena.layers)}
    assert drifting == {"assembly", "sejong", "parade", "cyber"}



# ── 캐릭터 일러스트(팀 짜기 소개 판, 2026-11-15) ──

def test_every_character_has_its_select_art(edition):
    """선택 화면 오른쪽 판 일러스트: 명단 모두에게 있고(3묶음 새 캐릭터도 겉모습 승인 뒤 더한다) 한 장 400KB 이하."""
    for ident, character in edition.characters.items():
        assert character.art is not None and character.art.name == f"{ident}.png", ident
        assert character.art.stat().st_size <= 400 * 1024, (ident, character.art.stat().st_size)


ART_BACKGROUND = (224, 228, 235)        # Codex 원본의 옅은 회청색 바탕(테두리 중앙값, 캐릭터마다 ±3)


def test_no_art_keeps_a_trapped_background_pocket():
    """팔·소품·고리에 갇혀 지워지지 않은 원본 바탕(옅은 회청색 덩어리)이 일러스트에 남지 않는다(2026-11-20 사용자:
    '산업부 스패너 근처가 투명하지 않고 단색으로 채워져 있다'. 오리기 도구의 --hole로 함께 지운다)."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    found = {}
    for path in sorted((DATA / "2026" / "art").glob("*.png")):
        with Image.open(path) as image:
            pixels = np.asarray(image.convert("RGBA")).astype(int)
        near = (pixels[..., 3] >= 200) & np.all(np.abs(pixels[..., :3] - ART_BACKGROUND) <= 8, axis=2)  # 팔레트라 253~254
        labels, count = ndimage.label(near)
        biggest = int(ndimage.sum(near, labels, range(1, count + 1)).max()) if count else 0
        if biggest > 150 and path.stem not in ART_PALE_PARTS:
            found[path.stem] = biggest
    assert not found, found


ART_PALE_PARTS = {"finance": "옅은 하늘색 셔츠의 밝은 면", "labor": "형광 조끼의 회색 반사띠"}   # 바탕색과 비슷한 진짜 그림(눈으로 확인)


def test_a_broken_art_file_is_reported(copy):
    (copy / "2026" / "art" / "climate.png").write_bytes(b"not a png")
    assert "art/climate.png" in _problems(copy)


# ── 선택 화면 대표색·일러스트 크기(2026-11-15 선택 화면 다시 짜기) ──

def test_every_character_has_an_accent_color(edition):
    accents = [character.accent for character in edition.characters.values()]
    assert all(content._is_color(accent) for accent in accents), accents
    assert edition.characters["climate"].accent == "#25a797"
    assert len(set(accents)) == len(accents)


@pytest.mark.parametrize("value", [None, "teal", "#12345"])
def test_a_missing_or_bad_accent_is_reported(copy, value):
    def change(data):
        if value is None:
            data.pop("accent", None)
        else:
            data["accent"] = value
    _edit(copy, "characters/climate.json", change)
    problems = _problems(copy)
    assert any(line.startswith("climate:") and "accent" in line for line in problems.splitlines()), problems


def test_art_size_comes_from_the_png_header(edition):
    from PIL import Image
    climate = edition.characters["climate"]
    with Image.open(climate.art) as image:
        assert climate.art_size == image.size
    assert all(character.art_size is None for character in edition.characters.values() if character.art is None)


# ── 진화 보스(진화 보스 설계 6.1): 명단 밖의 숨은 캐릭터 ──

BOSS_ENTRIES = (
    {"id": "boss_finance", "base": "finance", "name": "재정경제부", "short_name": "재경부", "tag": "진화",
     "line": "여기까지 오셨군요."},
    {"id": "boss_budget", "base": "budget", "name": "기획예산처", "short_name": "기획처", "tag": "진화",
     "line": "마지막 결재는 제가 합니다."},
)


def _add_bosses(folder: Path, entries) -> None:
    """보스 항목을 더하고, 두 보스의 캐릭터 자료·시트는 바탕 캐릭터 것을 id만 바꿔 둔다(진화 보스 과제 6 전의 시험용)."""
    base = folder / "2026"
    for ident, origin in (("boss_finance", "finance"), ("boss_budget", "budget")):
        raw = json.loads((base / "characters" / f"{origin}.json").read_text(encoding="utf-8"))
        raw["id"] = ident
        (base / "characters" / f"{ident}.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        for sheets in ("sprites", "sprites_hd"):                      # 새 시트도 같은 바탕으로(2026-11-18부터 보스도 있다)
            for suffix in (".png", ".json"):
                if (base / sheets / f"{origin}{suffix}").is_file():
                    shutil.copyfile(base / sheets / f"{origin}{suffix}", base / sheets / f"{ident}{suffix}")
    _edit(folder, "edition.json", lambda raw: raw.update(bosses=[dict(entry) for entry in entries]))


def test_bosses_load_apart_from_the_roster(copy):
    _add_bosses(copy, BOSS_ENTRIES)
    edition = content.load_edition(copy)
    assert list(edition.bosses) == ["boss_finance", "boss_budget"]
    boss = edition.bosses["boss_finance"]
    assert (boss.id, boss.name, boss.short_name, boss.tag) == ("boss_finance", "재정경제부", "재경부", "진화")
    assert edition.boss_lines == {"boss_finance": "여기까지 오셨군요.", "boss_budget": "마지막 결재는 제가 합니다."}
    assert not set(edition.bosses) & set(edition.characters)
    assert edition.fighters == {**edition.characters, **edition.bosses}
    assert edition.characters["finance"].tag == ""


def test_an_edition_without_bosses_has_none(copy):
    _edit(copy, "edition.json", lambda raw: raw.pop("bosses", None))
    edition = content.load_edition(copy)
    assert edition.bosses == {} and edition.boss_lines == {} and edition.fighters == edition.characters
    assert edition.boss_bases == {}


@pytest.mark.parametrize("change, needle", [
    (lambda entries: entries[0].update(id="finance"), "finance"),             # 명단과 겹치는 id
    (lambda entries: entries[0].update(base="nobody"), "nobody"),             # 명단에 없는 바탕
    (lambda entries: entries[1].update(line=""), "boss_budget"),              # 빈 한마디
    (lambda entries: entries[1].update(tag=7), "boss_budget"),                # 글이 아닌 딱지
    (lambda entries: entries.append({**entries[0], "id": "boss_ghost"}), "boss_ghost"),   # 캐릭터 파일 없음
])
def test_bad_boss_entries_are_problems(copy, change, needle):
    entries = [dict(entry) for entry in BOSS_ENTRIES]
    change(entries)
    _add_bosses(copy, entries)
    assert needle in _problems(copy)


def test_bosses_join_the_edition_with_their_moves(edition):
    """진화 보스 계획 과제 6: 실제 연도판의 보스 둘(명단 밖, 6·7회전 차례), 이름·딱지·한마디·기술 이름(사용자 승인)."""
    assert list(edition.bosses) == ["boss_finance", "boss_budget"] and not set(edition.bosses) & set(edition.characters)
    middle, last = edition.bosses["boss_finance"], edition.bosses["boss_budget"]
    assert (middle.name, middle.short_name, middle.tag, middle.stance) == ("재정경제부", "재경부", "진화", "equipped")
    assert (last.name, last.short_name, last.tag, last.stance) == ("기획예산처", "기획처", "진화", "equipped")
    assert edition.boss_lines == {"boss_finance": "여기까지 오셨군요. 이제 제대로 셈해 봅시다.",
                                  "boss_budget": "이 대회의 마지막 결재는 제가 합니다."}
    assert middle.command_names == {"qcf": "복리 효과", "qcb": "튼튼한 곳간", "charge_up": "경제 활력", "super": "안정 성장", "launch": "올려치기"}
    assert last.command_names == {"qcf": "꼼꼼한 검토", "qcb": "원안 가결", "charge_up": "큰 그림", "super": "나라 살림", "launch": "올려치기"}
    assert (middle.stats.health, last.stats.health) == (372, 372)                      # 620 × 0.6(손질 2묶음 2026-11-17)
    rain = middle.moves["super"]
    assert rain.projectile.effect == "coin_rain" and rain.projectile.hits == 6 and not rain.hits
    assert len(last.moves["super"].hits) == 9 and last.moves["super"].invulnerable[0] == 0
    assert all(last.moves[f"special_motion_{version}"].counter.toss == "special_motion_hit"
               for version in ("light", "heavy", "ex"))
    assert (middle.accent, last.accent) == ("#d9a520", "#c8202a")
    assert edition.boss_bases == {"boss_finance": "finance", "boss_budget": "budget"}     # 진화 장면의 보통 모습


# ── 5단계 ① 과제 3: 결과를 바꾸는 자료 결함 ──

def test_every_advance_starts_from_tick_one(edition):
    """엔진은 동작 틱 1부터 민다. 모든 캐릭터·보스 동작의 전진 구간 첫 틱은 1 이상이다(3묶음 사소 4: 질서 있는 대피
    [0, 9, -23]의 첫 틱 0은 쓰이지 않아 자료와 실제 거리가 달랐다)."""
    for ident, character in edition.fighters.items():
        for move in character.moves.values():
            assert all(first >= 1 for first, _last, _speed in move.advance), (ident, move.name, move.advance)


def test_an_advance_from_tick_zero_is_refused(copy):
    _edit(copy, "characters/climate.json",
          lambda data: data["moves"]["stand_main_light"].__setitem__("advance", [[0, 3, 10]]))
    assert "stand_main_light" in _problems(copy) and "전진(advance)" in _problems(copy)


def test_heart_embers_do_not_linger(edition):
    """4묶음 사소 ④: 성평등부 따뜻한 안부의 하트 불씨는 맞지 않으면 다 살 때까지 다음 ↓↘→가 기본기로 나간다. 약·강·강화판
    life는 100·90·90 이하다(기후부 바람은 최대 거리에서도 약 95틱)."""
    family = edition.characters["family"]
    lives = {version: family.moves[f"special_regards_{version}"].projectile.life for version in ("light", "heavy", "ex")}
    assert lives["light"] <= 100 and lives["heavy"] <= 90 and lives["ex"] <= 90, lives


# ── 5단계 ② 과제 5: 보스 자료 검사 빈틈(진화 보스 최종 검토 사소 ②·③) ──
def test_missing_boss_art_is_a_content_error(copy):
    (copy / "2026" / "art" / "boss_finance.png").unlink()
    assert "boss_finance" in _problems(copy) and "일러스트" in _problems(copy)


def test_missing_base_art_of_a_boss_is_a_content_error(copy):
    (copy / "2026" / "art" / "budget.png").unlink()
    assert "budget" in _problems(copy)


def test_more_than_two_bosses_is_a_content_error(copy):
    def third(raw):
        extra = dict(raw["bosses"][0], id="boss_third")
        raw["bosses"].append(extra)
    _edit(copy, "edition.json", third)
    assert "둘" in _problems(copy)


# ── 손질 2묶음: 체력과 약·강 피해(사용자 2026-11-17 '에너지가 너무 많다', '약, 강 데미지 차이가 거의 없음' → 나안) ──
def test_health_is_three_fifths_of_before(edition):
    """명단 144, 보스 372(240·620의 0.6배). 보통 컴퓨터끼리 판의 거의 모두가 시간 끝으로 끝났다(40판 중 36)."""
    assert {character.stats.health for character in edition.characters.values()} == {144}
    assert {character.stats.health for character in edition.bosses.values()} == {372}


def test_heavy_normals_hit_far_harder_than_light(edition):
    """캐릭터마다 강 기본기 평균 피해가 약 기본기의 2.5배 이상(바꾸기 전 1.8~3.0배)."""
    for ident, character in edition.fighters.items():
        def mean(kind):
            values = [sum(hit.damage for hit in character.moves[f"{posture}_{row}_{kind}"].hits)
                      for posture in ("stand", "crouch", "jump") for row in ("main", "sub")]
            return sum(values) / len(values)
        assert mean("heavy") >= 2.5 * mean("light"), (ident, mean("light"), mean("heavy"))


def test_heavy_specials_hit_harder_than_light(edition):
    """특수기 강판의 피해 합(타격 + 탄 + 받아넘기기)이 약판보다 크다(필살기 빼고)."""
    def total(move):
        shot = move.projectile.damage * move.projectile.hits if move.projectile is not None else 0
        back = move.counter.damage if move.counter is not None else 0
        return sum(hit.damage for hit in move.hits) + shot + back

    for ident, character in edition.fighters.items():
        for motion, versions in character.commands.items():
            if motion != "super" and {"light", "heavy"} <= set(versions):
                light, heavy = total(character.moves[versions["light"]]), total(character.moves[versions["heavy"]])
                assert heavy > light, (ident, motion, light, heavy)


def test_blocking_heavy_specials_does_not_melt_health(edition):
    """손질 2묶음 Review Focus 4: 강판 막힘 피해를 1.25배로 올려도 막기만 하는 사람(체력 144)이 상대의 어느 강판 특수기를
    10번 막아도 체력이 절반 넘게 남는다(한 번에 깎이는 양 = 타격 chip 합 + 탄 chip × 탄 타격 수, 가장 큰 것 6)."""
    for ident, character in edition.fighters.items():
        for motion, versions in character.commands.items():
            if motion == "super" or "heavy" not in versions:
                continue
            move = character.moves[versions["heavy"]]
            chip = sum(hit.chip for hit in move.hits)
            if move.projectile is not None:
                chip += move.projectile.chip * move.projectile.hits
            assert 10 * chip < 144 // 2, (ident, motion, chip)


def test_enhanced_specials_hit_at_least_as_hard_as_heavy(edition):
    """기력 절반을 쓴 강화판이 강판보다 덜 깎이지 않는다(손질 2묶음 최종 검토 중요 1 → 사용자 '응, 강화판도': 강판만
    1.25배였을 때 22/66개가 강판보다 약했다). 농식품부 ↓↘→는 손질 전에도 강화판이 약했다(강판 20 대 강화판 18)."""
    def total(move):
        shot = move.projectile.damage * move.projectile.hits if move.projectile is not None else 0
        back = move.counter.damage if move.counter is not None else 0
        return sum(hit.damage for hit in move.hits) + shot + back

    weaker = sorted((ident, motion) for ident, character in edition.fighters.items()
                    for motion, versions in character.commands.items()
                    if motion != "super" and {"heavy", "ex"} <= set(versions)
                    and total(character.moves[versions["ex"]]) < total(character.moves[versions["heavy"]]))
    assert weaker == [("agriculture", "qcf")], weaker



# ── 128픽셀 새 시트(sprites_hd, 기후부 시험 교체 2026-11-18) ──
def test_climate_has_a_fine_sheet_three_art_pixels_per_dot(edition):
    climate = edition.characters["climate"]
    hd = climate.sheet_hd
    assert hd is not None and hd.dot_scale == 3
    assert (hd.cell, hd.origin, hd.columns) == ((256, 208), (128, 184), 16)
    assert hd.animations == climate.sheet.animations          # 같은 이름·같은 칸 번호
    assert climate.sheet.dot_scale == 1


def test_every_fighter_and_boss_has_a_fine_sheet(edition):
    """2026-11-18 나머지 21명(진화 보스 둘 포함)도 128 새 그림 시트를 받았다. 모두 새 그림 3화소 = 도트 1칸."""
    assert len(edition.fighters) == 22
    assert [ident for ident, c in edition.fighters.items() if c.sheet_hd is None] == []
    assert {c.sheet_hd.dot_scale for c in edition.fighters.values()} == {3}


def test_fine_sheet_must_match_the_dot_sheet(copy):
    _edit(copy, "sprites_hd/climate.json", lambda data: data["animations"]["idle"].pop())
    assert "도트 시트와 다릅니다" in _problems(copy)


# ── 메뉴용 작은 새 그림 시트·얼굴 모음(sprites_hd/menu, 2026-11-18 오프닝·선택 화면 새 그림) ──
def test_every_fighter_has_a_menu_sheet_with_the_menu_animations(edition):
    for ident, character in edition.fighters.items():
        menu = character.sheet_menu
        assert menu is not None, ident
        assert tuple(menu.animations) == content.MENU_ANIMATIONS, ident
        assert all(len(menu.animations[anim]) == len(character.sheet.animations[anim])
                   for anim in content.MENU_ANIMATIONS), ident
        assert menu.dot_scale == 3 and menu.cell[0] < character.sheet_hd.cell[0], ident   # 메뉴 장만, 작게 자른다


def test_portraits_hold_one_face_for_every_fighter(edition):
    portraits = edition.portraits
    assert portraits is not None and portraits.dot_scale == 3
    assert set(portraits.animations) == set(edition.fighters)
    assert all(len(cells) == 1 for cells in portraits.animations.values())
    assert portraits.origin == (portraits.cell[0] // 2, portraits.cell[1] // 2)    # 기준점 = 얼굴 가운데 = 칸 가운데


def test_menu_sheet_must_have_the_dot_sheet_frame_counts(copy):
    _edit(copy, "sprites_hd/menu/climate.json", lambda data: data["animations"]["win"].pop())
    assert "장 수가 도트 시트와 다릅니다(win)" in _problems(copy)


def test_menu_sheet_needs_every_menu_animation(copy):
    _edit(copy, "sprites_hd/menu/climate.json", lambda data: data["animations"].pop("run"))
    assert "동작 그림이 없습니다(run)" in _problems(copy)


def test_portraits_must_hold_every_fighter_with_a_menu_sheet(copy):
    _edit(copy, "sprites_hd/menu/portraits.json", lambda data: data["animations"].pop("defense"))
    assert "portraits.json: 동작 그림이 없습니다(defense)" in _problems(copy)


def test_menu_sheets_are_optional(copy):
    shutil.rmtree(copy / "2026" / "sprites_hd" / "menu")
    edition = content.load_edition(copy)
    assert edition.portraits is None
    assert all(character.sheet_menu is None for character in edition.fighters.values())


@pytest.mark.parametrize("value", [None, 0, 1, "3"])
def test_fine_sheet_needs_a_dot_scale_of_two_or_more(copy, value):
    def change(data):
        if value is None:
            del data["dot_scale"]
        else:
            data["dot_scale"] = value
    _edit(copy, "sprites_hd/climate.json", change)
    assert "dot_scale" in _problems(copy)


def test_every_fighter_has_a_face_box_for_the_super_cutin(edition):
    """초필살기 컷인은 face_boxes.json(얼굴 칸 굽기와 같은 표)으로 일러스트 얼굴을 띠에 맞춘다: 명단 스물·보스 둘 모두 있다."""
    missing = [ident for ident, character in edition.fighters.items() if character.face_box is None]
    assert len(edition.fighters) == 22 and not missing


# ── 올려치기(콤보 설계 4.2절·5절, 2026-11-20): 띄우는 타격·장 고르기·launch 커맨드 ──

def test_climate_and_defense_have_the_launcher(edition):
    for who in ("climate", "defense"):
        character = edition.characters[who]
        move = character.moves[content.LAUNCH]
        assert character.commands[content.LAUNCH] == {"heavy": content.LAUNCH}
        assert character.command_names[content.LAUNCH] == "올려치기"
        assert move.total == 30 and move.cancel == 0 and move.invulnerable is None
        assert [hit.launch for hit in move.hits] == [56]
        assert move.hits[0].active[0] == 7 and move.hits[0].guard == "any" and not move.hits[0].knockdown
        assert move.hits[0].blockstun == 10


def test_every_fighter_has_the_launcher(edition):
    """둘째 묶음(콤보 설계 7절): 명단 20명과 진화 보스 둘 모두 올려치기가 있다(강 판 하나, 이름 '올려치기')."""
    for ident, character in edition.fighters.items():
        assert character.commands[content.LAUNCH] == {"heavy": content.LAUNCH}, ident
        assert character.command_names[content.LAUNCH] == "올려치기", ident


def test_missing_launch_move_is_reported(copy):
    _edit(copy, "characters/finance.json", lambda data: (data["moves"].pop("launch"), data["commands"].pop("launch"),
                                                         data["names"].pop("launch")))
    assert "필수 동작" in _problems(copy) and "launch" in _problems(copy)


def test_launch_move_without_its_command_is_reported(copy):
    _edit(copy, "characters/finance.json", lambda data: (data["commands"].pop("launch"), data["names"].pop("launch")))
    assert "launch" in _problems(copy)


def test_frames_pick_cells_of_the_animation(copy):
    """장 고르기(frames): 올려치기가 빌린 장을 고르던 기능. 22명이 전용 그림을 쓴 뒤에도 자료 형식으로 남는다."""
    _edit(copy, "characters/climate.json",
          lambda data: data["moves"]["launch"].update(anim="special_rise", frames=[0, 1, 4, 5, 6]))
    climate = content.load_edition(copy).characters["climate"]
    move = climate.moves[content.LAUNCH]
    assert move.frames == (0, 1, 4, 5, 6) and len(move.frames) == len(move.ticks)
    assert move.frame_at(0) == move.frames[0] and move.frame_at(move.total + 5) == move.frames[-1]
    plain = climate.moves["stand_main_light"]
    assert plain.frames is None and plain.frame_at(0) == 0


def test_frames_outside_the_animation_are_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["launch"].update(frames=[0, 1, 2, 99, 2, 1]))
    assert "frames" in _problems(copy)


def test_frames_must_match_the_ticks(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["launch"].update(frames=[0, 1, 2]))
    assert "frames" in _problems(copy)


def test_launch_hit_belongs_to_the_launch_move_only(copy):
    _edit(copy, "characters/climate.json",
          lambda data: data["moves"]["stand_main_light"]["hits"][0].update(launch=56))
    assert "stand_main_light" in _problems(copy) and "launch" in _problems(copy)


def test_launch_command_has_only_the_heavy_version(copy):
    _edit(copy, "characters/climate.json", lambda data: data["commands"]["launch"].update(light="launch"))
    assert "launch" in _problems(copy)


def test_launch_move_without_a_launching_hit_is_reported(copy):
    _edit(copy, "characters/climate.json", lambda data: data["moves"]["launch"]["hits"][0].pop("launch"))
    assert "launch" in _problems(copy)


def test_launch_command_needs_a_display_name(copy):
    _edit(copy, "characters/climate.json", lambda data: data["names"].pop("launch"))
    assert "launch" in _problems(copy)


# ── 맞수 여섯 쌍(손질 다섯 설계 6.1절, 2026-11-25) ──
SIX_RIVALS = (
    ("climate", "industry", "굴뚝 연기부터 줄이시죠!", "공장은 돌아가야죠!"),
    ("labor", "sme", "퇴근 시간은 지켜야죠!", "납기도 지켜야죠!"),
    ("foreign", "defense", "말로 풀 수 있습니다.", "대비는 제가 합니다."),
    ("agriculture", "ocean", "밥상엔 역시 한우죠!", "제철 생선이 먼저죠!"),
    ("education", "culture", "숙제는 다 하셨나요?", "놀 땐 놀아야죠!"),
    ("welfare", "budget", "예산이 더 필요합니다!", "재원은 마련하셨나요?"),
)


def test_shipped_rivals_are_the_six_pairs(edition):
    assert tuple((r.first, r.second, r.lines[r.first], r.lines[r.second]) for r in edition.rivals) == SIX_RIVALS
    assert all(len(line) <= content.RIVAL_LINE_MAX == 14 for r in edition.rivals for line in r.lines.values())


def test_an_edition_without_rivals_has_none(copy):
    _edit(copy, "edition.json", lambda raw: raw.pop("rivals", None))
    assert content.load_edition(copy).rivals == ()


def _rivals(change):
    def edit(raw):
        change(raw["rivals"])
    return edit


@pytest.mark.parametrize("change, needle", [
    (lambda rivals: rivals[0].update(pair=["climate", "nobody"]), "nobody"),                    # 명단 밖
    (lambda rivals: rivals[0].update(pair=["climate", "climate"]), "rivals"),                   # 같은 캐릭터 둘
    (lambda rivals: rivals[0].update(pair=["climate", "boss_budget"],
                                     lines={"climate": "가", "boss_budget": "나"}), "boss_budget"),   # 보스
    (lambda rivals: rivals.append({"pair": ["industry", "climate"],
                                   "lines": {"industry": "가", "climate": "나"}}), "rivals"),    # 같은 짝 두 번(순서만 바꿈)
    (lambda rivals: rivals[0]["lines"].pop("industry"), "industry"),                             # 대사 없음
    (lambda rivals: rivals[0]["lines"].update(industry=" "), "industry"),                        # 빈 글
    (lambda rivals: rivals[0]["lines"].update(industry="가" * 15), "industry"),                  # 15자
    (lambda rivals: rivals.append("climate"), "rivals"),                                         # 모양이 틀림
])
def test_bad_rivals_are_reported(copy, change, needle):
    _edit(copy, "edition.json", _rivals(change))
    assert needle in _problems(copy)


# ── 보스 받아치기(보스 말풍선 설계 6절, 2026-11-27) ──

def test_shipped_bosses_have_a_reply_from_every_fighter(edition):
    for boss in ("boss_finance", "boss_budget"):
        replies = edition.boss_replies[boss]
        assert set(replies) == set(edition.characters)
        assert all(line.strip() and len(line) <= content.RIVAL_LINE_MAX for line in replies.values())
    assert edition.boss_replies["boss_finance"]["finance"] == "제 주판이 더 빠릅니다!"
    assert edition.boss_replies["boss_budget"]["sme"] == "결재 늦으면 납기 놓쳐요!"


def _replies(change):
    def edit(raw):
        change(raw["bosses"][0]["replies"])
    return edit


@pytest.mark.parametrize("change, needle", [
    (lambda replies: replies.pop("climate"), "climate"),                    # 한 명 빠짐
    (lambda replies: replies.update(nobody="안녕하세요!"), "nobody"),         # 명단 밖
    (lambda replies: replies.update(climate="가" * 15), "climate"),          # 15자
    (lambda replies: replies.update(climate="  "), "climate"),               # 빈 글
    (lambda replies: replies.update(climate=3), "climate"),                  # 글이 아님
])
def test_bad_boss_replies_are_reported(copy, change, needle):
    _edit(copy, "edition.json", _replies(change))
    problems = _problems(copy)
    assert "받아치기" in problems and needle in problems


def test_boss_replies_must_be_a_mapping(copy):
    _edit(copy, "edition.json", lambda raw: raw["bosses"][0].update(replies=["climate"]))
    assert "받아치기" in _problems(copy)


def test_bosses_without_replies_still_load(copy):
    _edit(copy, "edition.json", lambda raw: raw["bosses"][0].pop("replies"))
    edition = content.load_edition(copy)
    assert "boss_finance" not in edition.boss_replies and "boss_budget" in edition.boss_replies



@pytest.mark.parametrize("line", ["가나다라마바사아자차카타파하거너더", "가나다라마바사아자 차카타파하거너더러머버서어저처커터퍼허"])
def test_boss_lines_must_fit_two_bubble_rows(copy, line):
    _edit(copy, "edition.json", lambda raw: raw["bosses"][0].update(line=line))
    assert "두 줄" in _problems(copy)

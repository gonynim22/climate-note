"""「정부대전」 그림 방식(도형 → 도트)이 승인된 시안(character-motion.html)과 같은지 본다.

기준 그림 `tests/data/ministry_fighter/reference_36.png`는 시안을 Chrome으로 열어 `__scene(36, t)` 48장을
가로로 이은 것이다(작업 기록 docs/work/2026-11-13-ministry-fighter.md).
"""
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QImage

from tools.ministry_fighter_art import raster, reference_reel, rig
from tools.ministry_fighter_art.looks import climate

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "tests" / "data" / "ministry_fighter" / "reference_36.png"
CELL_W, CELL_H, FRAMES = 62, 48, 48
MAX_DIFFERENT = 0.015           # 장마다 다른 칸의 비율(Chrome과 Qt의 가장자리 판정 차이, 실제 최대 0.9%)


def _rgba(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4).copy()


def _hex(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _scene(frame) -> np.ndarray:
    """시안의 scene(): 하늘·바닥·그림자 위에 캐릭터 한 장을 얹는다."""
    art = _rgba(frame.image)
    height, width = art.shape[0] + 6, art.shape[1]
    canvas = np.zeros((height, width, 3), np.uint8)
    canvas[:] = _hex("#dff1fb")
    canvas[22:] = _hex("#eef8fd")                      # round(48 × 0.45)
    canvas[frame.feet_y] = _hex(climate.PAL["line"])
    canvas[frame.feet_y + 1:] = _hex("#d2c9bb")
    left = frame.origin_x + frame.shadow_x - 11
    canvas[frame.feet_y + 2:frame.feet_y + 4, left:left + 22] = _hex("#aea392")
    solid = art[:, :, 3] == 255
    canvas[:art.shape[0]][solid] = art[:, :, :3][solid]
    return canvas


@pytest.fixture(scope="module")
def frames(qapp):
    return reference_reel.frames(36)


@pytest.fixture(scope="module")
def reference(qapp):
    image = QImage(str(REFERENCE))
    assert (image.width(), image.height()) == (CELL_W * FRAMES, CELL_H)
    return _rgba(image)[:, :, :3]


def test_reel_has_48_frames_of_the_reference_size(frames):
    assert len(frames) == FRAMES
    assert {(f.image.width(), f.image.height()) for f in frames} == {(CELL_W, CELL_H - 6)}


@pytest.mark.parametrize("index", range(FRAMES))
def test_qt_port_matches_the_approved_mockup(frames, reference, index):
    ours = _scene(frames[index])
    theirs = reference[:, index * CELL_W:(index + 1) * CELL_W]
    different = np.any(ours != theirs, axis=2).mean()
    assert different <= MAX_DIFFERENT, f"{index}번 장: 다른 칸 {different:.1%}"


def test_every_dot_is_a_palette_color_and_fully_opaque_or_empty(frames):
    palette = {_hex(color) for color in climate.PAL.values()}
    for frame in frames:
        art = _rgba(frame.image)
        assert set(np.unique(art[:, :, 3])) <= {0, 255}
        used = {tuple(color) for color in art[art[:, :, 3] == 255][:, :3]}
        assert used <= palette, used - palette


def test_both_eyes_keep_the_same_width_in_every_frame(frames):
    eye = np.array(_hex(climate.PAL["eye"]))
    for index, frame in enumerate(frames):
        head = _rgba(frame.image)[:frame.feet_y - 18]        # 어깨 위(다리의 어두운 칸이 눈 색으로 맞춰질 수 있다)
        columns = np.flatnonzero(np.all(head[:, :, :3] == eye, axis=2).any(axis=0))
        groups = np.split(columns, np.flatnonzero(np.diff(columns) > 1) + 1)
        assert [len(group) for group in groups] == [2, 2], f"{index}번 장: 눈 칸 {columns.tolist()}"


def test_upper_body_moves_in_whole_dots():
    for skeleton in reference_reel.skeletons(36):
        for value in (skeleton.ux, skeleton.uy):
            assert abs(value * 0.36 - round(value * 0.36)) < 1e-9


def test_knees_and_elbows_keep_their_bone_lengths():
    hip, ankle = (0.0, 70.0), (10.0, 93.0)
    knee = rig.ik(hip, ankle, 16, 12.5, lambda a, b: a[0] >= b[0])
    assert np.hypot(knee[0] - hip[0], knee[1] - hip[1]) == pytest.approx(16)
    assert np.hypot(knee[0] - ankle[0], knee[1] - ankle[1]) == pytest.approx(12.5)


def test_render_is_repeatable(qapp):
    skeleton = reference_reel.skeletons(36)[19]
    look = reference_reel.LOOK
    first, second = raster.render(look, skeleton, 36), raster.render(look, skeleton, 36)
    assert np.array_equal(_rgba(first.image), _rgba(second.image))


# ── 과제 3: 뼈대 확장, 장비 자세 공통 동작, 시트 ──

from ministry_fighter import content  # noqa: E402
from tools.ministry_fighter_art import poses, sheet  # noqa: E402

RENAMED = ("stand_main_light", "stand_main_heavy", "crouch_main_heavy", "jump_main_heavy")   # 1단계 그림 그대로
NEW_NORMALS = ("stand_sub_light", "stand_sub_heavy", "crouch_main_light", "crouch_sub_light", "crouch_sub_heavy",
               "jump_main_light", "jump_sub_light", "jump_sub_heavy")
COMMON = ("idle", "walk_f", "walk_b", "run", "backstep", "jump", "crouch", "block_stand", "block_crouch",
          *RENAMED, *NEW_NORMALS, "throw", "throw_toss", "hit_high", "hit_low", "fall", "getup", "exhausted", "win")
STAGE1_NORMALS = ROOT / "tests" / "data" / "ministry_fighter" / "stage1_normals.png"
UNIQUE = ("special_breeze", "special_spin", "special_rise", "super", "intro")
ALL = COMMON + UNIQUE
EFFECTS = ("breeze", "breeze_ex", "gale", "hit_star", "block_puff", "dust", "ex_spark", "coin", "coin_ex",
           "drone", "drone_ex", "sound", "sound_ex", "sound_low", "ribbon", "ribbon_ex", "coin_rain", "heart", "heart_ex",
           "wave", "wave_ex", "super_star")            # super_star: 초필살기 큰 별(2026-11-18 컷인 설계)
ARM_REACH, LEG_REACH = rig.UPPER_ARM + rig.FOREARM, rig.THIGH + rig.SHIN


def test_new_pose_values_default_to_the_reference_stance():
    pose = rig.Pose()
    assert (pose.tilt, pose.face, pose.sit, pose.hx, pose.hy, pose.free) == (0, "open", 0, 0, 0, None)


def test_interpolation_keeps_words_from_the_nearer_key_and_resolves_a_free_hand():
    a, b = rig.Pose(), rig.Pose().but(face="shut", free=(30, 40))
    assert rig.interpolate([(0, a), (4, b)], 1).face == "open"
    assert rig.interpolate([(0, a), (4, b)], 3).face == "shut"
    assert rig.interpolate([(0, a), (4, b)], 4).free == (30, 40)
    halfway = rig.interpolate([(0, a), (4, b)], 2).free         # 손을 떼기 전에는 봉 잡은 자리에서 출발한다
    assert halfway == pytest.approx(((21 + 30) / 2, (50 + 40) / 2))


def test_equipped_stance_has_every_common_move():
    moves = poses.load("equipped")
    assert len(COMMON) == 29 and set(moves) == set(COMMON)
    assert set(COMMON) == set(content.REQUIRED_COMMON)
    assert moves["idle"].frames == 16 and moves["idle"].loop
    assert not moves["stand_main_heavy"].loop
    assert moves["run"].loop and moves["run"].frames == 6
    assert not moves["backstep"].loop and moves["backstep"].frames == 4
    assert all(moves[name].frames == 3 for name in COMMON if name.startswith("jump_"))


def test_normals_are_named_by_posture_and_button():
    assert content.POSTURES == ("stand", "crouch", "jump")
    assert len(content.NORMALS) == 12 and set(RENAMED + NEW_NORMALS) == set(content.NORMALS)
    assert content.NORMALS[0] == "stand_main_light" and content.NORMALS[-1] == "jump_sub_heavy"
    assert content.CROUCH_NORMALS == ("crouch_main_light", "crouch_main_heavy", "crouch_sub_light", "crouch_sub_heavy")


def test_climate_adds_its_five_unique_moves():
    moves = sheet.animations("climate")
    assert set(ALL) <= set(moves)
    assert not any(moves[name].loop for name in UNIQUE)


def test_bare_stance_has_every_common_move_with_the_same_frame_counts():
    """맨몸 자세 한 벌은 장비 자세와 같은 이름의 공통 동작 29개이고, 상태가 장을 고르는 동작은 장 수도 같다."""
    bare, equipped = poses.load("bare", rig.BARE_STANCE), poses.load("equipped")
    assert set(bare) == set(content.REQUIRED_COMMON)
    for name, frames in content.STATE_FRAMES.items():
        assert bare[name].frames == frames, name
    for name in ("run", "backstep"):
        assert (bare[name].frames, bare[name].loop) == (equipped[name].frames, equipped[name].loop), name
    for animation in bare.values():                     # 맨손이라 봉에서 손을 떼는 값을 쓰지 않는다
        assert all(pose.free is None and pose.freeb is None for _at, pose in animation.keys), animation.name


def test_loading_with_a_stance_starts_every_move_from_it():
    bare = poses.load("bare", rig.BARE_STANCE)
    assert bare["idle"].keys[0][1].fh == rig.BARE_STANCE.fh
    assert poses.load("equipped")["idle"].keys[0][1] == rig.Pose()      # 기본값은 그대로 장비 자세


def test_two_hands_on_the_same_spot_do_not_break_the_staff_line():
    skeleton = rig.solve(rig.Pose(bh=(10, 50), fh=(10, 50)), n=36, tick=0, vel=0, angle=0)
    assert all(abs(value) < 1000 for value in skeleton.tail + skeleton.tip)


DEFENSE_UNIQUE = ("special_rush", "special_axe", "special_knee", "super", "intro")
NEW_LOOKS = ("budget", "finance", "foreign", "culture")      # 4단계 첫 묶음
SECOND_LOOKS = {"veterans": ("bare", "보훈부"), "science": ("equipped", "과기정통부"),        # 4단계 2묶음:
                "labor": ("bare", "노동부"), "education": ("equipped", "교육부")}          # (자세 벌, 약칭)
THIRD_LOOKS = {"unification": ("bare", "통일부"), "land": ("equipped", "국토부"),             # 4단계 3묶음:
               "industry": ("equipped", "산업부"), "interior": ("equipped", "행안부")}          # (자세 벌, 약칭)
FOURTH_LOOKS = {"family": ("bare", "성평등부"), "sme": ("equipped", "중기부"),                  # 4단계 4묶음:
                "ocean": ("equipped", "해수부")}                                                # (자세 벌, 약칭)
FIFTH_LOOKS = {"justice": ("equipped", "법무부"), "agriculture": ("equipped", "농식품부"),       # 4단계 5묶음:
               "welfare": ("bare", "복지부")}                                                   # (자세 벌, 약칭)
ALL_LOOKS = ("climate", "defense") + NEW_LOOKS + tuple(SECOND_LOOKS) + tuple(THIRD_LOOKS) + tuple(FOURTH_LOOKS)     + tuple(FIFTH_LOOKS)
BOSS_HEIGHTS = {"boss_finance": 44, "boss_budget": 46}           # 진화 보스(진화 보스 설계 6.2, 명단 밖)
CHARACTER_MOVES = ([("climate", name) for name in ALL] + [("defense", name) for name in COMMON + DEFENSE_UNIQUE]
                   + [(character, name) for character in NEW_LOOKS + tuple(SECOND_LOOKS) + tuple(THIRD_LOOKS)
                      + tuple(FOURTH_LOOKS) + tuple(FIFTH_LOOKS)
                      + tuple(boss for boss in BOSS_HEIGHTS if boss in sheet.CHARACTERS)
                      for name in sorted(sheet.animations(character))])


FOREIGN_UNIQUE = ("special_handshake", "special_handshake_toss", "special_palm", "special_twirl", "super", "intro")
CULTURE_UNIQUE = ("special_kicks", "special_back_kick", "special_whirl", "super", "intro")


@pytest.mark.parametrize("character, unique", [("foreign", FOREIGN_UNIQUE), ("culture", CULTURE_UNIQUE)])
def test_first_batch_bare_two_use_the_bare_stance_and_their_own_moves(character, unique):
    """설계 8절: 맨몸 자세 한 벌 + 겉모습 + 고유 동작으로 완성된다(잡기형은 메치는 동작 하나를 더 가진다)."""
    own = poses.load(character, rig.BARE_STANCE)
    mine = set(own) - {"idle"}                                  # 대기 동작은 캐릭터마다 덮어쓴다(몸 다양화 설계 5.5)
    assert mine == set(unique) and not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS[character].pose_files == ("bare", character)
    assert not any(own[name].loop for name in unique)


BUDGET_UNIQUE = ("special_pen", "special_review", "special_review_hit", "special_leap", "super", "intro")
FINANCE_UNIQUE = ("special_coin", "special_sweep", "special_rebound", "super", "intro")


@pytest.mark.parametrize("character, unique", [("budget", BUDGET_UNIQUE), ("finance", FINANCE_UNIQUE)])
def test_first_batch_equipped_two_use_the_equipped_stance_and_their_own_moves(character, unique):
    """설계 8절: 장비 자세 한 벌 + 겉모습 + 고유 동작으로 완성된다(받아넘기기형은 받은 뒤의 동작 하나를 더 가진다)."""
    own = poses.load(character, rig.Pose())
    mine = set(own) - {"idle"}                                  # 대기 동작은 캐릭터마다 덮어쓴다(몸 다양화 설계 5.5)
    assert mine == set(unique) and not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS[character].pose_files == ("equipped", character)
    assert not any(own[name].loop for name in unique)


SCIENCE_UNIQUE = ("special_drone", "special_wave", "special_innovation", "super", "intro")
EDUCATION_UNIQUE = ("special_point", "special_homework", "special_promotion", "super", "intro")


@pytest.mark.parametrize("character, unique", [("science", SCIENCE_UNIQUE), ("education", EDUCATION_UNIQUE)])
def test_second_batch_equipped_two_use_the_equipped_stance_and_their_own_moves(character, unique):
    """설계 8절: 장비 자세 한 벌 + 겉모습 + 고유 동작으로 완성된다(2묶음 장비형 둘)."""
    own = poses.load(character, rig.Pose())
    mine = set(own) - {"idle"}                                  # 대기 동작은 캐릭터마다 덮어쓴다(몸 다양화 설계 5.5)
    assert mine == set(unique) and not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS[character].pose_files == ("equipped", character)
    assert not any(own[name].loop for name in unique)


VETERANS_UNIQUE = ("special_jab", "special_courtesy", "special_courtesy_toss", "special_active", "super", "intro")
LABOR_UNIQUE = ("special_clockout", "special_elbows", "special_stamp", "super", "intro")


@pytest.mark.parametrize("character, unique", [("veterans", VETERANS_UNIQUE), ("labor", LABOR_UNIQUE)])
def test_second_batch_bare_two_use_the_bare_stance_and_their_own_moves(character, unique):
    """설계 8절: 맨몸 자세 한 벌 + 겉모습 + 고유 동작으로 완성된다(받아넘기기형은 메치는 동작 하나를 더 가진다)."""
    own = poses.load(character, rig.BARE_STANCE)
    mine = set(own) - {"idle"}                                  # 대기 동작은 캐릭터마다 덮어쓴다(몸 다양화 설계 5.5)
    assert mine == set(unique) and not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS[character].pose_files == ("bare", character)
    assert not any(own[name].loop for name in unique)


def test_second_batch_labels_follow_the_official_short_names():
    """설계 5절 약칭 표: 보훈부·과기정통부·노동부·교육부."""
    assert {character: sheet.CHARACTERS[character].label for character in SECOND_LOOKS} == {
        "veterans": "보훈부", "science": "과기정통부", "labor": "노동부", "education": "교육부"}


LAND_UNIQUE = ("special_express", "special_stop", "special_signal", "super", "intro")
INDUSTRY_UNIQUE = ("special_loosen", "special_supply", "special_lift", "super", "intro")
INTERIOR_UNIQUE = ("special_announce", "special_evacuate", "special_alert", "super", "intro")
UNIFICATION_UNIQUE = ("special_hold", "special_hold_toss", "special_trip", "special_shoulder", "super", "intro")


@pytest.mark.parametrize("character, unique", [("land", LAND_UNIQUE), ("industry", INDUSTRY_UNIQUE),
                                               ("interior", INTERIOR_UNIQUE)])
def test_third_batch_equipped_use_the_equipped_stance_and_their_own_moves(character, unique):
    """설계 8절: 장비 자세 한 벌 + 겉모습 + 고유 동작으로 완성된다(3묶음 장비형)."""
    own = poses.load(character, rig.Pose())
    mine = set(own) - {"idle"}                                  # 대기 동작은 캐릭터마다 덮어쓴다(몸 다양화 설계 5.5)
    assert mine == set(unique) and not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS[character].pose_files == ("equipped", character)
    assert not any(own[name].loop for name in unique)


def test_third_batch_bare_uses_the_bare_stance_and_its_own_moves():
    """설계 8절: 맨몸 자세 한 벌 + 겉모습 + 고유 동작으로 완성된다(3묶음 맨몸형 통일부). 맨손이라 봉에서 손을 떼는 값을
    쓰지 않는다."""
    own = poses.load("unification", rig.BARE_STANCE)
    mine = set(own) - {"idle"}
    assert mine == set(UNIFICATION_UNIQUE) and not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS["unification"].pose_files == ("bare", "unification")
    assert not any(own[name].loop for name in UNIFICATION_UNIQUE)
    for name in UNIFICATION_UNIQUE:
        assert all(pose.free is None and pose.freeb is None for _at, pose in own[name].keys), name


def test_third_batch_labels_follow_the_official_short_names():
    """설계 5절 약칭 표: 통일부·국토부·산업부·행안부."""
    assert {character: sheet.CHARACTERS[character].label for character in THIRD_LOOKS} == {
        "unification": "통일부", "land": "국토부", "industry": "산업부", "interior": "행안부"}


def test_land_wears_the_sunglasses():
    """설계 결정: 선글라스는 국토부 한 명. 알은 line과 다른 팔레트 키 lens로 찍는다(3묶음 과제 2)."""
    look = sheet.CHARACTERS["land"].look
    assert look.face.eyewear == "sunglasses"
    assert "lens" in look.palette and look.palette["lens"] != look.palette["line"]


FAMILY_UNIQUE = ("special_regards", "special_fence", "special_balance", "super", "intro")
SME_UNIQUE = ("special_startup", "special_market", "special_invest", "super", "intro")
OCEAN_UNIQUE = ("special_net", "special_net_toss", "special_wave", "special_spin", "super", "super_toss", "intro")


@pytest.mark.parametrize("character, unique", [("family", FAMILY_UNIQUE), ("sme", SME_UNIQUE), ("ocean", OCEAN_UNIQUE)])
def test_family_and_sme_use_their_stance_and_their_own_moves(character, unique):
    """설계 8절: 자세 벌 한 벌 + 겉모습 + 고유 동작으로 완성된다(4묶음 계획 과제 3·4. 잡기형은 넘기는 동작을 더 가진다)."""
    stance = FOURTH_LOOKS[character][0]
    own = poses.load(character, sheet.STANCE_POSES[stance])
    mine = set(own) - {"idle"}
    assert mine == set(unique) and not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS[character].pose_files == (stance, character)
    assert not any(own[name].loop for name in unique)
    if stance == "bare":                                                 # 맨손이라 봉에서 손을 떼는 값을 쓰지 않는다
        for name in unique:
            assert all(pose.free is None and pose.freeb is None for _at, pose in own[name].keys), name


def test_fourth_batch_labels_follow_the_official_short_names():
    """설계 5절 약칭 표: 성평등부·중기부·해수부."""
    assert {character: sheet.CHARACTERS[character].label for character in FOURTH_LOOKS} == {
        "family": "성평등부", "sme": "중기부", "ocean": "해수부"}


def test_ocean_wears_the_eyepatch():
    """설계 결정: 안대는 해수부 한 명(흉터 없음, 4묶음 계획 과제 2)."""
    assert sheet.CHARACTERS["ocean"].look.face.eyewear == "eyepatch"


def _lift(alpha: np.ndarray, feet: int, origin_x: int, box: tuple) -> int:
    """땅 줄에서 몸 상자 폭 안의 가장 아래 불투명 칸까지의 칸 수(뜬 높이)."""
    left, _bottom, right, _top = box
    rows = np.flatnonzero(alpha[:, origin_x + left:origin_x + right + 1].any(axis=1))
    return feet - int(rows.max())


def test_family_floats_on_a_flame_tail(qapp):
    """성평등부는 정령이다(사용자 결정 2026-11-15): 다리 대신 불꽃 꼬리로 떠 있다. 사람은 땅에 서 있다. 대기 16장과 걷기
    8장의 뜬 높이가 다른 캐릭터 대기 첫 장의 뜬 높이 가운데 가장 큰 값보다 1칸 이상 크다(4묶음 계획 과제 2)."""
    edition = content.load_edition(content.data_folder())
    box = edition.characters["climate"].stats.hurt_stand

    def lifts(character, anim, count):
        source = sheet.CHARACTERS[character]
        frames = [raster.render(source.look, skeleton, source.dots, sheet.bounds(source.dots))
                  for skeleton in poses.skeletons(sheet.animations(character)[anim], source.dots)[:count]]
        scale = source.dots / 36
        scaled = tuple(rig.js_round(value * scale) for value in box)
        return [_lift(_rgba(frame.image)[:, :, 3] > 0, frame.feet_y, frame.origin_x, scaled) for frame in frames]

    people = max(lifts(character, "idle", 1)[0] for character in sheet.CHARACTERS if character != "family")
    spirit = lifts("family", "idle", 16) + lifts("family", "walk_f", 8)
    assert min(spirit) >= people + 1, (spirit, people)


def test_family_flame_mixes_blue_and_red(qapp):
    """사용자 결정 2026-11-15("파란색만 있으면 너무 남성 같아, 빨간색도 섞어줘"): 대기 첫 장에 파랑·빨강 불꽃이 함께 있다."""
    source = sheet.CHARACTERS["family"]
    frame = raster.render(source.look, poses.skeletons(sheet.animations("family")["idle"], source.dots)[0],
                          source.dots, sheet.bounds(source.dots))
    pixels = _rgba(frame.image)
    for key in ("flameB", "flameR"):
        color = np.array(_hex(source.look.palette[key]))
        assert int(np.all(pixels[:, :, :3] == color, axis=2).sum()) >= 12, key


def test_boost_draws_flames_only_for_sme(qapp):
    """중기부 로켓 운동화(4묶음 계획 과제 2): 자세 값 boost는 기본 0이고, 중기부는 boost가 크면 뒤꿈치 뒤에 불꽃을
    그린다. 다른 캐릭터 그림은 boost와 무관하다."""
    assert rig.Pose().boost == 0 and rig.BARE_STANCE.boost == 0

    def opaque(character, boost):
        source = sheet.CHARACTERS[character]
        pose = sheet.STANCE_POSES[source.stance].but(boost=boost)
        skeleton = rig.solve(pose, n=source.dots, tick=0, vel=0, angle=0)
        return int((_rgba(raster.render(source.look, skeleton, source.dots, sheet.bounds(source.dots)).image)[:, :, 3]
                    > 0).sum())
    assert opaque("sme", 1.0) > opaque("sme", 0.0) + 6
    for character in ("climate", "interior", "ocean"):
        assert opaque(character, 1.0) == opaque(character, 0.0), character


def test_fifth_batch_labels_follow_the_official_short_names():
    """설계 5절 약칭 표: 법무부·농식품부·복지부."""
    assert {character: sheet.CHARACTERS[character].label for character in FIFTH_LOOKS} == {
        "justice": "법무부", "agriculture": "농식품부", "welfare": "복지부"}


def test_fifth_batch_wears_no_eyewear():
    """설계 결정: 안경·선글라스·안대는 이미 한 명씩이다. 법무부는 대표 일러스트 표에 '안경 없음'(5묶음 계획 과제 1)."""
    assert all(sheet.CHARACTERS[character].look.face.eyewear is None for character in FIFTH_LOOKS)


AGRICULTURE_UNIQUE = ("special_harvest", "special_delivery", "special_vigor", "super", "intro")
WELFARE_UNIQUE = ("special_checkup", "special_visit", "special_hundred", "super", "intro")
JUSTICE_UNIQUE = ("special_evidence", "special_scales", "special_scales_toss", "special_upright", "super", "super_toss",
                  "intro")


@pytest.mark.parametrize("character, unique", [("agriculture", AGRICULTURE_UNIQUE), ("welfare", WELFARE_UNIQUE),
                                               ("justice", JUSTICE_UNIQUE)])
def test_agriculture_and_welfare_use_their_stance_and_their_own_moves(character, unique):
    """설계 8절: 자세 벌 한 벌 + 겉모습 + 고유 동작으로 완성된다(5묶음 계획 과제 2·3. 받아넘기기형은 되받아치는 동작을 더
    가진다)."""
    stance = FIFTH_LOOKS[character][0]
    own = poses.load(character, sheet.STANCE_POSES[stance])
    mine = set(own) - {"idle"}
    assert mine == set(unique) and not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS[character].pose_files == (stance, character)
    assert not any(own[name].loop for name in unique)
    if stance == "bare":                                                 # 맨손이라 봉에서 손을 떼는 값을 쓰지 않는다
        for name in unique:
            assert all(pose.free is None and pose.freeb is None for _at, pose in own[name].keys), name


def test_sack_goes_to_the_hand_only_for_agriculture(qapp):
    """농식품부 쌀 포대(5묶음 계획 과제 2): 자세 값 sack은 기본 0(등에 멤)이고, 농식품부는 sack이 0.5를 넘으면 포대를
    뗀 뒷손(freeb)에 쥔다. 다른 캐릭터 그림은 sack과 무관하다."""
    assert rig.Pose().sack == 0 and rig.BARE_STANCE.sack == 0

    def image(character, sack):
        source = sheet.CHARACTERS[character]
        pose = sheet.STANCE_POSES[source.stance].but(sack=sack, freeb=(30, 40))
        skeleton = rig.solve(pose, n=source.dots, tick=0, vel=0, angle=0)
        return _rgba(raster.render(source.look, skeleton, source.dots, sheet.bounds(source.dots)).image)

    def sack_columns(pixels):
        color = np.array(_hex(sheet.CHARACTERS["agriculture"].look.palette["sack"]))
        return np.flatnonzero(np.all(pixels[:, :, :3] == color, axis=2).any(axis=0))
    on_back, in_hand = sack_columns(image("agriculture", 0.0)), sack_columns(image("agriculture", 1.0))
    assert in_hand.max() > on_back.max() + 10                              # 앞으로 내민 손에 포대가 있다
    for character in ("climate", "sme", "ocean"):
        assert np.array_equal(image(character, 1.0), image(character, 0.0)), character


def _torso_width(qapp, character: str) -> int:
    """대기 첫 장에서 몸통 부위만 그려 몸통 가운데 줄(키 100 단위 y 60)의 불투명 칸 수."""
    source = sheet.CHARACTERS[character]
    look = source.look
    torso = raster.Look(look.palette, tuple(part for part in look.parts if part.draw.__name__ == "_torso"), None)
    skeleton = poses.skeletons(sheet.animations(character)["idle"], source.dots)[0]
    frame = raster.render(torso, skeleton, source.dots, sheet.bounds(source.dots))
    row = frame.feet_y - rig.js_round((99.5 - 60 - skeleton.uy) * source.dots / 100)
    return int((_rgba(frame.image)[row, :, 3] > 0).sum())


def test_welfare_is_the_slimmest(qapp):
    """5묶음 계획 과제 1: 복지부는 작고 가는 몸이다. 같은 33칸의 보훈부보다 몸통이 1칸 이상 좁다."""
    assert sheet.CHARACTERS["welfare"].dots == sheet.CHARACTERS["veterans"].dots == 33
    assert _torso_width(qapp, "welfare") <= _torso_width(qapp, "veterans") - 1


def test_cast_opens_the_net_only_for_ocean(qapp):
    """해수부 그물(4묶음 계획 과제 4): 자세 값 cast는 기본 0이고, 해수부는 cast가 크면 노 끝에 펼친 그물을 그린다.
    다른 캐릭터 그림은 cast와 무관하다."""
    assert rig.Pose().cast == 0 and rig.BARE_STANCE.cast == 0

    def opaque(character, cast):
        source = sheet.CHARACTERS[character]
        pose = sheet.STANCE_POSES[source.stance].but(cast=cast)
        skeleton = rig.solve(pose, n=source.dots, tick=0, vel=0, angle=0)
        return int((_rgba(raster.render(source.look, skeleton, source.dots, sheet.bounds(source.dots)).image)[:, :, 3]
                    > 0).sum())
    assert opaque("ocean", 1.0) > opaque("ocean", 0.0) + 20
    for character in ("climate", "sme", "family"):
        assert opaque(character, 1.0) == opaque(character, 0.0), character


def test_labels_match_the_roster():
    """도구가 쓰는 약칭은 명단에 오르면 그 약칭과 같다(설계 5절 표)."""
    edition = content.load_edition(content.data_folder())
    for identity, character in edition.characters.items():
        assert sheet.CHARACTERS[identity].label == character.short_name, identity


def test_defense_is_built_from_the_bare_stance_and_its_own_five_moves_only():
    """설계 8절 2단계 합격 기준: 캐릭터용 자세를 따로 만들지 않고 맨몸 자세 한 벌 + 겉모습 + 고유 동작 다섯으로 완성된다."""
    own = poses.load("defense", rig.BARE_STANCE)
    mine = set(own) - {"idle"}                                  # 대기 동작은 캐릭터마다 덮어쓴다(몸 다양화 설계 5.5)
    assert mine == set(DEFENSE_UNIQUE)
    assert not mine & set(content.REQUIRED_COMMON)
    assert sheet.CHARACTERS["defense"].pose_files == ("bare", "defense")
    assert sheet.CHARACTERS["defense"].stance == "bare"
    assert not any(own[name].loop for name in DEFENSE_UNIQUE)


@pytest.mark.parametrize("character, name", CHARACTER_MOVES)
def test_hands_and_feet_stay_within_reach_of_the_bones(character, name):
    """손·발을 너무 먼 자리에 두면 팔다리가 늘어나 보인다. 승인된 시안의 찌르기(뒷다리 4% 늘어남)까지 받는다."""
    for index, k in enumerate(poses.skeletons(sheet.animations(character)[name])):
        limbs = {"뒷손": (k.sh_b, k.bh, ARM_REACH), "앞손": (k.sh_f, k.fh, ARM_REACH),
                 "뒷발": (k.hip_b, k.an_b, LEG_REACH), "앞발": (k.hip_f, k.an_f, LEG_REACH)}
        for label, (root, end, reach) in limbs.items():
            distance = float(np.hypot(end[0] - root[0], end[1] - root[1]))
            assert distance <= reach * 1.06, f"{name} {index}번 장 {label}: {distance:.1f} > {reach}"


@pytest.mark.parametrize("character, name", CHARACTER_MOVES)
def test_elbows_and_knees_keep_their_bone_lengths_in_every_move(character, name):
    """손을 어깨에 너무 붙이면 팔꿈치 계산이 터져 팔이 멀리 뻗어 그려진다(4단계 기획예산처 되받아치기에서 찾았다)."""
    bones = (("sh_b", "el_b", rig.UPPER_ARM), ("sh_f", "el_f", rig.UPPER_ARM),
             ("hip_b", "kn_b", rig.THIGH), ("hip_f", "kn_f", rig.THIGH))
    for index, k in enumerate(poses.skeletons(sheet.animations(character)[name])):
        for root, joint, length in bones:
            start, end = getattr(k, root), getattr(k, joint)
            assert float(np.hypot(end[0] - start[0], end[1] - start[1])) <= length + 0.5, f"{name} {index}번 장 {joint}"


@pytest.mark.parametrize("character", ALL_LOOKS)
def test_head_moves_in_whole_dots_in_every_move(character):
    """제 칸 수로 본다(3묶음 계획 과제 2, 몸 다양화 최종 검토가 미룬 사소 2)."""
    s = sheet.CHARACTERS[character].dots / 100
    for name, animation in sheet.animations(character).items():
        for k in poses.skeletons(animation, sheet.CHARACTERS[character].dots):
            for value in (k.ux, k.uy, k.hx, k.hy):
                assert abs(value * s - round(value * s)) < 1e-9, name


@pytest.fixture(scope="module")
def climate_sheet(qapp):
    return sheet.build("climate")


@pytest.fixture(scope="module", params=ALL_LOOKS)
def built(request, qapp):
    """(캐릭터, 구운 시트)"""
    return request.param, sheet.build(request.param)


def test_sheet_lists_every_move_with_one_cell_per_frame(built):
    character, baked = built
    moves = sheet.animations(character)
    animations = baked.manifest["animations"]
    drawn = character in sheet.LAUNCH_DRAWN           # 올려치기 전용 그림: 빌린 장을 끝 칸에 베낀 launch가 더 있다
    assert set(animations) == set(moves) | ({sheet.LAUNCH_ANIM} if drawn else set())
    for name, animation in moves.items():
        assert len(animations[name]) == animation.frames, name
    if drawn:
        assert len(animations[sheet.LAUNCH_ANIM]) == 5
    cells = [cell for name in animations for cell in animations[name]]
    assert sorted(cells) == list(range(len(cells)))            # 칸 번호가 겹치거나 비지 않는다
    width, height = baked.manifest["cell"]
    columns = baked.manifest["columns"]
    assert baked.image.width() == width * columns
    assert baked.image.height() == height * -(-len(cells) // columns)


def test_renamed_normals_keep_their_stage_one_dots(climate_sheet):
    """이름만 바꾼 기본기 4개는 1단계에 구운 그림과 도트 하나까지 같다."""
    saved = _rgba(QImage(str(STAGE1_NORMALS)))
    width = climate_sheet.manifest["cell"][0]
    frames = [frame for name in RENAMED for frame in climate_sheet.frames[name]]
    assert saved.shape[1] == width * len(frames)
    for index, frame in enumerate(frames):
        assert np.array_equal(_rgba(frame.image), saved[:, index * width:(index + 1) * width]), index


def test_no_frame_is_empty_or_cut_at_the_cell_edge(built):
    for name, frames in built[1].frames.items():
        for index, frame in enumerate(frames):
            alpha = _rgba(frame.image)[:, :, 3]
            assert alpha.any(), f"{name} {index}번 장이 비었다"
            edge = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]])
            assert not edge.any(), f"{name} {index}번 장이 칸 밖으로 잘렸다"


def test_sheet_dots_are_palette_colors_only(built):
    character, baked = built
    palette = {_hex(color) for color in sheet.CHARACTERS[character].look.palette.values()}
    art = _rgba(baked.image)
    assert set(np.unique(art[:, :, 3])) <= {0, 255}
    assert {tuple(color) for color in np.unique(art[art[:, :, 3] == 255][:, :3], axis=0)} <= palette


def _measured_face(look):
    """눈 자리를 재는 얼굴. 안대는 앞 눈을 덮으므로 같은 얼굴을 안경류 없이 다시 만든다(4묶음 계획 과제 2)."""
    if look.face.eyewear != "eyepatch":
        return look.face
    from tools.ministry_fighter_art import face as faces
    return faces.make(**{**look.face.options, "eyewear": None})


@pytest.mark.parametrize("character", ALL_LOOKS)
def test_both_eyes_keep_the_same_width_in_every_frame_of_every_move(qapp, character):
    """머리만 그려서 본다(봉이나 손이 얼굴을 가리는 장이 있다). 제 칸 수로 그리고, 선글라스를 쓴 캐릭터는 두 알(lens)의
    폭을 본다(3묶음 계획 과제 2). 안대를 쓴 캐릭터는 안대 없이 그려 두 눈을 본다(4묶음 계획 과제 2)."""
    source = sheet.CHARACTERS[character]
    look = source.look
    head_only = raster.Look(look.palette, tuple(part for part in look.parts if part.face), _measured_face(look))
    eye = np.array(_hex(look.palette["lens" if look.face.eyewear == "sunglasses" else "eye"]))
    for name, animation in sheet.animations(character).items():
        for index, k in enumerate(poses.skeletons(animation, source.dots)):
            art = _rgba(raster.render(head_only, k, source.dots, sheet.bounds(source.dots)).image)
            columns = np.flatnonzero(np.all(art[:, :, :3] == eye, axis=2).any(axis=0))
            groups = np.split(columns, np.flatnonzero(np.diff(columns) > 1) + 1)
            widths = {len(group) for group in groups}
            assert len(groups) == 2 and len(widths) == 1, f"{name} {index}번 장: 눈 칸 {columns.tolist()}"


# ── 과제 4: 효과 ──

@pytest.fixture(scope="module")
def effects_sheet(qapp):
    return sheet.build_effects()


def test_effects_sheet_lists_every_effect(effects_sheet):
    assert set(effects_sheet.manifest["animations"]) == set(EFFECTS)
    assert len(effects_sheet.manifest["animations"]["breeze"]) == 4       # 회오리는 4장 반복


# 3묶음 과제 5에서 소리 탄을 더하기 전의 효과 장 지문(RGBA 바이트의 SHA-256 앞 16자리). 효과 시트에 장을 더해도
# 앞 효과의 그림은 한 칸도 바뀌지 않는다(전체 제약 '승인된 그림을 바꾸지 않는다')
EARLIER_EFFECTS = {
    "breeze": "bed18e5695f36d9d", "breeze_ex": "a01e06096e1a1c2d", "gale": "27b322de47b05b7f",
    "ex_spark": "b0dec45c25908e17", "hit_star": "04ad53ee272d7506", "block_puff": "b0730a8691bc336b",
    "dust": "320feabf60b67ee8", "coin": "60837c22a60f2c58", "coin_ex": "7ede88ded0272948",
    "drone": "3bb36a70e6b4adcd", "drone_ex": "0ea0ced04d5d964e",
    # 진화 보스 과제 6에서 체크 리본·금화 비를 더하기 전에 더 고정한 3묶음 소리 탄
    "sound": "345521d22edc376a", "sound_ex": "c63ed06badacbf5c", "sound_low": "b93fb9654f3551cf",
}


def test_sound_effects_join_the_effect_sheet_without_changing_the_others(effects_sheet):
    """행안부 소리 탄(sound)·큰 소리 탄(sound_ex)·낮은 소리 탄(sound_low)이 효과 시트에 있고, 앞 효과의 장은 칸 대조로
    그대로다."""
    import hashlib
    from PySide6.QtGui import QImage
    assert {"sound", "sound_ex", "sound_low"} <= set(effects_sheet.manifest["animations"])
    for name, expected in EARLIER_EFFECTS.items():
        digest = hashlib.sha256()
        for frame in effects_sheet.frames[name]:
            image = frame.image.convertToFormat(QImage.Format_RGBA8888)
            digest.update(bytes(image.constBits())[: image.sizeInBytes()])
        assert digest.hexdigest()[:16] == expected, name


def test_heart_effects_join_the_effect_sheet_without_changing_the_others(effects_sheet):
    """성평등부 하트 불씨(heart)·강화판(heart_ex)과 해수부 낮은 파도(wave·wave_ex)가 효과 시트에 있고, 앞 효과의 장은 칸
    대조로 그대로다(4묶음 계획 과제 3·4). 체크 리본·금화 비의 지문은 하트를 더하기 전, 하트 지문은 파도를 더하기 전에 잰 값이다."""
    import hashlib
    from PySide6.QtGui import QImage
    assert {"heart", "heart_ex", "wave", "wave_ex"} <= set(effects_sheet.manifest["animations"])
    before = {**EARLIER_EFFECTS, "ribbon": "3ebfb3db96d928aa", "ribbon_ex": "f71dd4be6b6b64d9",
              "coin_rain": "3fa340cdfe0834ae",
              "heart": "33aea832eeee9568", "heart_ex": "92f715635ab8f390"}       # 과제 4에서 파도를 더하기 전에 잰 하트
    for name, expected in before.items():
        digest = hashlib.sha256()
        for frame in effects_sheet.frames[name]:
            image = frame.image.convertToFormat(QImage.Format_RGBA8888)
            digest.update(bytes(image.constBits())[: image.sizeInBytes()])
        assert digest.hexdigest()[:16] == expected, name


def test_no_effect_frame_is_empty_or_cut_at_the_cell_edge(effects_sheet):
    for name, frames in effects_sheet.frames.items():
        for index, frame in enumerate(frames):
            alpha = _rgba(frame.image)[:, :, 3]
            assert alpha.any(), f"{name} {index}번 장이 비었다"
            edge = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]])
            assert not edge.any(), f"{name} {index}번 장이 칸 밖으로 잘렸다"


def test_effect_dots_are_opaque_palette_colors(effects_sheet):
    from tools.ministry_fighter_art import effects
    palette = {_hex(color) for color in effects.PAL.values()}
    art = _rgba(effects_sheet.image)
    assert set(np.unique(art[:, :, 3])) <= {0, 255}
    assert {tuple(color) for color in np.unique(art[art[:, :, 3] == 255][:, :3], axis=0)} <= palette


# ── 몸 다양화 과제 2: 캐릭터마다 그리는 칸 수와 얼굴 기준점(설계 5.1) ──

def _stand_height(built) -> int:
    """서 있기 첫 장의 그림 키: 발 줄 − 맨 위 불투명 줄."""
    alpha = _rgba(built.frames["idle"][0].image)[:, :, 3]
    return built.manifest["origin"][1] - int(np.argmax(alpha.any(axis=1)))


def test_a_character_is_baked_at_its_own_height(monkeypatch, qapp):
    from dataclasses import replace as copied
    monkeypatch.setitem(sheet.CHARACTERS, "tall_climate", copied(sheet.CHARACTERS["climate"], dots=40))
    tall, base = sheet.build("tall_climate"), sheet.build("climate")
    assert tall.manifest["cell"][0] > base.manifest["cell"][0] and tall.manifest["cell"][1] > base.manifest["cell"][1]
    assert _stand_height(tall) > _stand_height(base)
    for name, frames in tall.frames.items():
        for index, frame in enumerate(frames):
            alpha = _rgba(frame.image)[:, :, 3]
            assert alpha.any(), f"{name} {index}번 장이 비었다"
            edge = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]])
            assert not edge.any(), f"{name} {index}번 장이 칸 밖으로 잘렸다"
    assert sheet.CHARACTERS["climate"].dots == 36


def test_the_sheet_listing_names_the_face_point(qapp):
    """얼굴 기준점: 서 있기 첫 장에서 (기준 x + 2, 눈 윗줄). 기후부는 (30, 22)다(칸 77×50, 기준 (28, 49))."""
    built = sheet.build("climate")
    assert built.manifest["face"] == [30, 22]
    assert built.frames["idle"][0].face_y == 22


# ── 몸 다양화 과제 4: 캐릭터마다 대기 동작의 틀(설계 5.5, 몸짓 크기 '중간' 2026-11-14) ──

from tools.ministry_fighter_art import idle  # noqa: E402


def _shifted(stance, dx: float):
    return stance.but(fh=(stance.fh[0] + dx, stance.fh[1]))


def test_idle_reaches_measure_from_the_stance():
    stance = rig.Pose()
    keys = ((0, stance), (4, stance), (5, _shifted(stance, 8)), (6, stance), (16, stance))
    reaches = idle.reaches_of(poses.Animation("idle", 16, True, keys), stance, equipped=False)
    assert [round(reach["hand"], 6) for reach in reaches] == [0] * 5 + [8] + [0] * 10
    assert all(reach["staff"] == 0 and reach["foot"] == 0 and reach["upper"] == 0 for reach in reaches)
    tipped = idle.reaches_of(poses.Animation("idle", 16, True, keys), stance, equipped=True)
    assert tipped[5]["staff"] > 0 and tipped[0]["staff"] == 0           # 장비형은 봉의 두 끝도 잰다


def test_idle_problems_name_each_broken_limit():
    stance = rig.Pose()
    keys = ((0, _shifted(stance, 5)), *((frame, _shifted(stance, 7)) for frame in range(1, 6)),
            (6, _shifted(stance, 11)), (7, stance), (15, stance), (16, _shifted(stance, 5)))
    lines = idle.problems_of(idle.reaches_of(poses.Animation("idle", 16, True, keys), stance, equipped=False))
    assert any(line.startswith("손·장비가 10을 넘는 장") for line in lines), lines
    assert any(line.startswith("6을 넘는 장이 6장") for line in lines), lines
    assert any(line.startswith("첫 장") for line in lines) and not any(line.startswith("끝 장") for line in lines)
    assert idle.problems_of(idle.reaches_of(poses.Animation("idle", 16, True, ((0, stance), (16, stance))), stance,
                                            equipped=True)) == []


def test_idle_limits_measure_from_the_idles_own_standing_pose():
    """대기 몸짓의 상한은 그 캐릭터가 서 있는 자세(대기 첫 장)에서 잰다(사용자 결정 2026-11-15: 서 있는 자세를 캐릭터마다)."""
    low = rig.Pose().but(uy=10, ffx=26, bfx=-26, fh=(24, 58), bh=(-3, 71))
    breathing = poses.Animation("idle", 16, True, ((0, low), (8, low.but(uy=12)), (16, low)))
    assert idle.problems_in(breathing, equipped=False) == []
    assert idle.problems_of(idle.reaches_of(breathing, rig.Pose(), equipped=False)) != []    # 자세 벌에서 재면 넘는다


def _standing(character: str) -> rig.Pose:
    return sheet.animations(character)["idle"].keys[0][1]


def _legs_apart(a: rig.Pose, b: rig.Pose) -> float:
    """두 서 있는 자세의 다리 차이(키 100 단위): 두 발 자리, 엉덩이 높이(무릎 굽힘), 뒤꿈치 들기 가운데 가장 큰 것."""
    return max(abs(a.ffx - b.ffx), abs(a.bfx - b.bfx), abs(a.uy - b.uy), abs(a.ffl - b.ffl), abs(a.bfl - b.bfl))


def _hands_apart(a: rig.Pose, b: rig.Pose, staffs: bool) -> float:
    """두 서 있는 자세에서 그려지는 두 손 자리(둘 다 장비형이면 장비의 두 끝도)의 차이 가운데 큰 것."""
    def spots(pose):
        hands = (pose.bh if pose.freeb is None else pose.freeb), (pose.fh if pose.free is None else pose.free)
        return hands + (rig.staff_of(pose) if staffs else ())
    return max(float(np.hypot(x[0] - y[0], x[1] - y[1])) for x, y in zip(spots(a), spots(b)))


def test_every_character_stands_in_its_own_way():
    """사용자 결정 2026-11-15("서 있는 자세가 너무 다 똑같아", "다리가 다 똑같아", "손도 마찬가지"): 서 있는 자세는
    캐릭터마다 다르다. 어느 둘도 다리가 3(약 1도트) 이상, 손이나 장비 끝이 6(약 2도트) 이상 다르다. 기후부만 기준
    자세 그대로다."""
    standing = {character: _standing(character) for character in sheet.CHARACTERS}
    assert standing["climate"] == rig.Pose()
    names = list(standing)
    for index, first in enumerate(names):
        for second in names[index + 1:]:
            a, b = standing[first], standing[second]
            assert _legs_apart(a, b) >= 3, (first, second, _legs_apart(a, b))
            staffs = all(sheet.CHARACTERS[name].stance == "equipped" for name in (first, second))
            assert _hands_apart(a, b, staffs) >= 6, (first, second, _hands_apart(a, b, staffs))


def test_face_anchor_follows_the_head_of_the_first_idle_frame(qapp):
    """시트 목록의 얼굴 기준점 x는 서 있기 첫 장의 머리를 따라간다(윗몸을 기울여 선 캐릭터도 얼굴 칸 가운데에 얼굴이 온다).
    머리만 그린 첫 장에서 눈(선글라스면 알) 칸의 가운데와 기준점의 거리가 기후부와 1칸 안으로 같다(안대는 안대 없이 잰다)."""
    def offset(character: str) -> float:
        source = sheet.CHARACTERS[character]
        look = source.look
        head_only = raster.Look(look.palette, tuple(part for part in look.parts if part.face), _measured_face(look))
        skeleton = poses.skeletons(sheet.animations(character)["idle"], source.dots)[0]
        frame = raster.render(head_only, skeleton, source.dots, sheet.bounds(source.dots))
        eye = np.array(_hex(look.palette["lens" if look.face.eyewear == "sunglasses" else "eye"]))
        columns = np.flatnonzero(np.all(_rgba(frame.image)[:, :, :3] == eye, axis=2).any(axis=0))
        return (columns.min() + columns.max()) / 2 - frame.face_x
    reference = offset("climate")
    for character in sheet.CHARACTERS:
        assert abs(offset(character) - reference) <= 1, (character, offset(character), reference)
    for character in sheet.CHARACTERS:
        manifest = _baked_atlas(character).sheet
        skeleton = poses.skeletons(sheet.animations(character)["idle"], sheet.CHARACTERS[character].dots)[0]
        assert manifest.face[0] == manifest.origin[0] + 2 + skeleton.hx_px, character


def test_every_character_keeps_its_idle_within_the_limits():
    for character in sheet.CHARACTERS:
        assert idle.problems(character) == [], character


def test_character_pose_files_may_override_idle_only():
    """캐릭터 고유 자세 파일은 고유 동작과 대기(idle)만 갖는다. 다른 공통 동작은 자세 벌 하나를 함께 쓴다."""
    for character, source in sheet.CHARACTERS.items():
        for name in source.pose_files[1:]:
            own = poses.load(name, sheet.STANCE_POSES[source.stance])
            assert set(own) & set(content.REQUIRED_COMMON) <= {"idle"}, character


# ── 몸 다양화 과제 5: 아홉 명의 키·덩치·얼굴·대기 동작(설계 6절) ──

HEIGHTS = {"climate": 36, "defense": 34, "budget": 36, "finance": 34, "foreign": 37, "culture": 38,
           "veterans": 33, "science": 35, "labor": 40, "education": 35,
           "unification": 35, "land": 39, "industry": 36, "interior": 37, "family": 36, "sme": 35, "ocean": 37,
           "justice": 38, "agriculture": 34, "welfare": 33}
BATCHES = (("budget", "finance", "foreign", "culture"), ("veterans", "science", "labor", "education"),
           ("unification", "land", "industry", "interior"), ("family", "sme", "ocean"),
           ("justice", "agriculture", "welfare"))


def test_every_character_has_its_own_height():
    roster = {character: source.dots for character, source in sheet.CHARACTERS.items() if character not in BOSS_HEIGHTS}
    assert roster == HEIGHTS
    assert all(33 <= dots <= 40 for dots in HEIGHTS.values())


# ── 진화 보스 과제 1: 겉모습 둘(진화 보스 설계 6.2) ──

@pytest.mark.parametrize("boss", sorted(BOSS_HEIGHTS))
def test_bosses_are_drawn_at_their_own_heights(boss, qapp):
    """보스만 44·46칸(약 1.2배)이고, 서 있기 첫 장의 몸 그림 키(아우라 점·알갱이는 빼고)가 칸 수의 85~110%다(기획처는
    대표 그림처럼 부풀린 곱슬 파마가 머리 위로 4칸 솟는다)."""
    source = sheet.CHARACTERS[boss]
    assert source.dots == BOSS_HEIGHTS[boss]
    built = sheet.build(boss)
    art = _rgba(built.frames["idle"][0].image)
    body = art[:, :, 3] > 0
    if source.look.aura is not None:
        body &= ~np.all(art[:, :, :3] == _hex(source.look.palette[source.look.aura]), axis=2)
    height = built.manifest["origin"][1] - int(np.argmax(body.any(axis=1)))
    assert 0.85 * source.dots <= height <= 1.1 * source.dots, height


BOSS_UNIQUE = {"boss_finance": ("special_compound", "special_vault", "special_vigor", "super", "intro"),
               "boss_budget": ("special_review", "special_motion", "special_motion_hit", "special_vision", "super",
                               "intro")}


def test_bosses_use_the_equipped_stance_and_their_own_moves():
    """둘 다 장비 자세(금 주판·펜 창) 한 벌 + 겉모습 + 고유 동작(진화 보스 설계 6.3 '모두 새로', 겉모습 승인 2026-11-15)."""
    for boss, label in (("boss_finance", "재경부·진화"), ("boss_budget", "기획처·진화")):
        source = sheet.CHARACTERS[boss]
        assert (source.stance, source.pose_files, source.label) == ("equipped", ("equipped", boss), label)
        own = poses.load(boss, rig.Pose())
        assert set(own) - {"idle"} == set(BOSS_UNIQUE[boss]) and not any(own[name].loop for name in BOSS_UNIQUE[boss])


def test_only_the_last_boss_has_an_aura(qapp):
    """최종 보스만 몸 둘레의 옅은 붉은 점(아우라)을 갖는다. 불꽃 모양이 아니라 실루엣 바깥의 띄엄띄엄한 점이다."""
    for character, source in sheet.CHARACTERS.items():
        assert ("aura" in source.look.palette) == (character == "boss_budget"), character
        assert (source.look.aura is not None) == (character == "boss_budget"), character
    look = sheet.CHARACTERS["boss_budget"].look
    art = _rgba(sheet.build("boss_budget").frames["idle"][0].image)
    aura = np.all(art[:, :, :3] == _hex(look.palette[look.aura]), axis=2) & (art[:, :, 3] == 255)
    assert aura.sum() >= 12, aura.sum()
    line = np.all(art[:, :, :3] == _hex(look.palette["line"]), axis=2)
    padded = np.pad(line, 1)
    beside = padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
    assert (aura & beside).sum() >= 0.8 * aura.sum()        # 거의 모든 점이 몸 윤곽 바로 바깥(테가 없는 점)


def test_faces_differ_within_a_batch_and_across_the_roster():
    faces = {character: source.look.face for character, source in sheet.CHARACTERS.items()}
    for batch in BATCHES:
        eyes = [faces[character].eye for character in batch]
        assert len(set(eyes)) == len(eyes), (batch, eyes)
    combos = [(made.eye, made.brow, made.mouth) for made in faces.values()]
    assert len(set(combos)) == len(combos), combos


def _baked_atlas(character: str):
    """구워 둔 시트(데이터 폴더)를 게임 그리기 쪽 Atlas로(명단에 아직 없는 캐릭터도)."""
    import json as _json
    from ministry_fighter import render
    folder = content.data_folder() / "2026" / "sprites"
    manifest = _json.loads((folder / f"{character}.json").read_text(encoding="utf-8"))
    baked = content.Sheet(folder / f"{character}.png", tuple(manifest["cell"]), tuple(manifest["origin"]),
                          manifest["columns"], {key: tuple(cells) for key, cells in manifest["animations"].items()},
                          tuple(manifest["face"]))
    return render.Atlas(baked)


FACE_KEYS = ("eye", "mouth", "frame", "lens")      # 얼굴 칸에 다 들어야 하는 얼굴 색(안경테·선글라스 알은 있으면)


def _count(pixels: np.ndarray, color: str) -> int:
    rgb = _hex(color)
    return int(((pixels[:, :, 0] == rgb[0]) & (pixels[:, :, 1] == rgb[1]) & (pixels[:, :, 2] == rgb[2])
                & (pixels[:, :, 3] > 0)).sum())


def _face_cell_misses(atlas, palette: dict, eyewear, size: int) -> list:
    """서 있기 첫 장을 size×size 얼굴 칸에 놓았을 때 빠진 얼굴: [(방향, 색 이름, 얼굴 둘레 칸 수, 칸 안 칸 수)].

    얼굴 둘레는 시트 목록 얼굴 기준점의 가로·세로 10칸 안이다. 눈(선글라스면 알)이 4칸, 입이 1칸보다 적어도 넣는다.
    """
    from PySide6.QtGui import QPainter
    from ministry_fighter import render
    from ministry_fighter.hud import Portrait
    keys = [key for key in FACE_KEYS if key in palette]
    eye_key = "lens" if eyewear == "sunglasses" else "eye"
    misses = []
    for facing in (1, -1):
        image = atlas.frame("idle", 0, facing)
        face_x, face_y = atlas.sheet.face
        if facing < 0:
            face_x = atlas.sheet.cell[0] - 1 - face_x
        around = _rgba(image)[max(0, face_y - 10):face_y + 11, max(0, face_x - 10):face_x + 11]
        x, y = render._portrait_at(Portrait(0, 0, size, size, "", facing), atlas)
        canvas = QImage(size, size, QImage.Format_RGBA8888)
        canvas.fill(0)
        painter = QPainter(canvas)
        painter.drawImage(x, y, image)
        painter.end()
        cell = _rgba(canvas)
        for key in keys:
            want, got = _count(around, palette[key]), _count(cell, palette[key])
            if want != got:
                misses.append((facing, key, want, got))
        for key, least in ((eye_key, 4), ("mouth", 1)):
            if _count(cell, palette[key]) < least:
                misses.append((facing, key, least, _count(cell, palette[key])))
    return misses


@pytest.mark.parametrize("size", [21, 18])
def test_every_face_fits_its_face_cells(qapp, size):
    """검토 초점 1: 상태 표시(21×21)·팀 짜기(18×18) 얼굴 칸에 눈·입·안경테·선글라스 알이 다 든다(모든 캐릭터, 두 방향).
    3묶음 계획 과제 2: 눈만 세던 시험은 입이 잘려도 통과했다(몸 다양화 최종 검토가 미룬 사소 1)."""
    for character, source in sheet.CHARACTERS.items():
        look = source.look
        misses = _face_cell_misses(_baked_atlas(character), look.palette, look.face.eyewear, size)
        assert not misses, (character, size, misses)


def test_face_cell_check_catches_a_cut_mouth(qapp):
    """얼굴 기준점을 6줄 올린 시트는 그림이 칸 아래로 밀려 입이 잘린다. 위 시험의 잣대가 그것을 잡는다."""
    from dataclasses import replace
    from ministry_fighter import render
    atlas = _baked_atlas("climate")
    face_x, face_y = atlas.sheet.face
    pushed = render.Atlas(replace(atlas.sheet, face=(face_x, face_y - 6)))
    look = sheet.CHARACTERS["climate"].look
    for size in (21, 18):
        misses = _face_cell_misses(pushed, look.palette, None, size)
        assert any(key == "mouth" for _facing, key, _want, _got in misses), (size, misses)


def _baked_built(character: str):
    """구워 둔 시트를 _figure_box가 읽는 모양(manifest·frames)으로."""
    from types import SimpleNamespace
    atlas = _baked_atlas(character)
    baked = atlas.sheet
    frames = {anim: [SimpleNamespace(image=atlas.frame(anim, index, 1)) for index in range(len(cells))]
              for anim, cells in baked.animations.items()}
    return SimpleNamespace(manifest={"cell": list(baked.cell), "origin": list(baked.origin)}, frames=frames)


def _figure_box(built, anim: str, at_x: int, at_y: int, facing: int) -> tuple:
    """그 동작 모든 장의 불투명 칸을 기준점이 (at_x, at_y)에 오게 놓았을 때의 (왼, 위, 오른, 아래)."""
    cell_w = built.manifest["cell"][0]
    origin_x, origin_y = built.manifest["origin"]
    ys, xs = np.nonzero(np.any([_rgba(frame.image)[:, :, 3] > 0 for frame in built.frames[anim]], axis=0))
    if facing < 0:
        xs, origin_x = cell_w - 1 - xs, cell_w - 1 - origin_x
    return at_x - origin_x + xs.min(), at_y - origin_y + ys.min(), at_x - origin_x + xs.max(), at_y - origin_y + ys.max()


def test_every_fighter_stays_inside_menu_panels(qapp):
    """검토 초점 3·5: 모든 캐릭터가 팀 짜기 소개 판·대진 소개·우승 화면의 판·화면 안이다(3묶음 계획 과제 2: 가장 큰
    캐릭터 이름을 박아 두면 새 캐릭터를 보지 않는다. 미룬 사소 3). 굽기를 다시 하지 않고 구운 시트로 잰다.

    자리는 screens.py 그대로다: 소개 판 몸 그림(일러스트가 없을 때) (판 가운데, 이름 띠 위 − 1), 판 x PANEL_X~223.
    대진 소개 셋째 자리 (56 − 34, 97)·(168 + 34, 97). 우승 화면 (80 + 자리 × 32, 땅).
    """
    from ministry_fighter import screens
    from ministry_fighter.view_math import GROUND_Y, VIEW_H, VIEW_W
    for character in sheet.CHARACTERS:
        built = _baked_built(character)
        left, top, right, bottom = _figure_box(built, "idle", screens.PANEL_MIDDLE, screens.NAME_BAND[1] - 1, 1)
        assert screens.PANEL_X <= left and right < VIEW_W and 0 <= top, (character, left, top, right, bottom)
        for at_x, facing in ((56 - 34, 1), (168 + 34, -1)):
            left, top, right, bottom = _figure_box(built, "idle", at_x, 97, facing)
            assert 0 <= left and right < VIEW_W and 0 <= top and bottom < VIEW_H, (character, at_x)
        for seat in range(3):
            left, top, right, bottom = _figure_box(built, "win", 80 + seat * 32, GROUND_Y, -1 if seat == 2 else 1)
            assert 0 <= left and right < VIEW_W and 0 <= top and bottom < VIEW_H, (character, seat)

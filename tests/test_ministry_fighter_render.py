"""「정부대전」 장면 그리기: 224×126 도트 그림, 체력 줄, 글자 목록, 정수배 확대."""
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QImage, QPainter

from ministry_fighter import content, hud, render
from ministry_fighter import inputs
from ministry_fighter.inputs import InputFrame
from ministry_fighter.match import Effect, Match
from ministry_fighter.view_math import GROUND_Y, SUB, VIEW_H, VIEW_W

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
HUD_ROWS = 29                                      # 위쪽 얼굴 칸·체력 줄·이름판이 차지하는 줄(얼굴 칸에도 캐릭터 색이 있다)


def rgb(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4)[:, :, :3].copy()


def color(text: str) -> tuple:
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16)


def columns_of(image: QImage, name: str, row: int) -> list:
    return np.flatnonzero(np.all(rgb(image)[row] == color(name), axis=1)).tolist()


@pytest.fixture(scope="module")
def edition(qapp):
    return content.load_edition(DATA)


@pytest.fixture(scope="module")
def painter(edition):
    return render.ScenePainter(edition)


@pytest.fixture
def game(edition):
    climate = edition.characters["climate"]
    return Match(climate, climate, intro=False)


def test_scene_is_224_by_126_without_alpha(painter, game):
    image = painter.paint(game)
    assert (image.width(), image.height()) == (VIEW_W, VIEW_H) == (224, 126)
    assert not image.hasAlphaChannel()


def test_health_bars_are_73_wide_and_full_at_the_start(painter, game):
    image = painter.paint(game)
    assert columns_of(image, hud.BAR_LIGHT, hud.BAR_Y) == list(range(30, 103)) + list(range(121, 194))


def test_half_health_fills_37_dots_and_the_right_bar_drains_toward_the_middle(painter, game):
    game.fighters[0].health = game.fighters[1].health = game.fighters[0].stats.health // 2
    image = painter.paint(game)
    assert columns_of(image, hud.BAR_LIGHT, hud.BAR_Y) == list(range(30, 67)) + list(range(157, 194))
    assert columns_of(image, hud.BAR_LOST, hud.BAR_Y) == list(range(67, 103)) + list(range(121, 157))


def test_lost_health_is_painted_red_until_it_drains(painter, game):
    painter.paint(game)
    game.fighters[0].health = game.fighters[0].stats.health * 7 // 10
    assert columns_of(painter.paint(game), hud.TRAIL, hud.BAR_Y + 3) == list(range(81, 103))
    game.tick += hud.TRAIL_DELAY + 100
    assert columns_of(painter.paint(game), hud.TRAIL, hud.BAR_Y + 3) == []


def test_meter_cells_change_color_at_half_and_when_full(painter, game):
    row = VIEW_H - 6
    game.fighters[0].meter = 49
    low = painter.paint(game)
    assert columns_of(low, hud.GAUGE, row) == list(range(20, 42))                 # 23칸의 49/50
    game.fighters[0].meter = 50
    half = painter.paint(game)
    assert columns_of(half, hud.GAUGE_HALF, row) == list(range(20, 43)) and columns_of(half, hud.GAUGE, row) == []
    game.fighters[0].meter = 100
    full = painter.paint(game)
    assert columns_of(full, hud.GAUGE_FULL, row) == list(range(20, 43)) + list(range(44, 67))


def test_meter_cells_are_split_at_half(painter, game):
    for meter in (0, 100):
        game.fighters[0].meter = game.fighters[1].meter = meter
        line = columns_of(painter.paint(game), hud.INK, VIEW_H - 6)
        assert 43 in line and VIEW_W - 1 - 43 in line              # 두 칸 사이(왼쪽, 오른쪽은 거울 자리)
        assert 42 not in line and 44 not in line


def test_face_frames_have_a_light_and_a_dark_edge(painter, game):
    image = painter.paint(game)
    assert 2 in columns_of(image, hud.FRAME_LIGHT, 10) and 26 in columns_of(image, hud.FRAME_DARK, 10)
    assert 197 in columns_of(image, hud.FRAME_LIGHT, 10) and 221 in columns_of(image, hud.FRAME_DARK, 10)   # 빛은 늘 왼쪽 위


def test_portraits_show_each_fighter(edition, painter):
    defense, climate = edition.characters["defense"], edition.characters["climate"]
    image = rgb(painter.paint(Match(defense, climate, intro=False)))
    olive = np.all(image[4:25, 4:25] == color("#6f8a3c"), axis=2).any()           # 국방부 훈련 티
    teal = np.all(image[4:25, VIEW_W - 25:VIEW_W - 4] == color("#25a797"), axis=2).any()   # 기후부 점퍼
    assert olive and teal


def test_the_plain_backdrop_has_its_ground_line_at_104():
    """무대 그림이 없을 때의 임시 무대(무대 그림에는 제 바닥이 있어 땅 줄을 따로 긋지 않는다)."""
    assert len(columns_of(_backdrop(0, None), render.LINE, GROUND_Y)) > 150


def test_fighters_stand_on_the_ground_at_their_places(painter, game):
    image = rgb(painter.paint(game))
    jacket = np.all(image == color("#25a797"), axis=2)
    jacket[:HUD_ROWS] = False
    rows, cols = np.nonzero(jacket)
    assert rows.max() < GROUND_Y and rows.min() > GROUND_Y - 36
    left_x = render.screen_x(game, game.fighters[0].x)
    right_x = render.screen_x(game, game.fighters[1].x)
    assert (left_x, right_x) == (77, 147)                 # 무대 가운데 160에서 35씩, 화면은 48부터
    assert jacket[:, left_x - 8:left_x + 8].any() and jacket[:, right_x - 8:right_x + 8].any()
    assert not jacket[:, 100:124].any()                   # 둘 사이는 비어 있다


def test_camera_follows_the_fighters(game):
    start = render.screen_x(game, game.fighters[0].x)
    for fighter in game.fighters:
        fighter.x += 40 * SUB
    assert render.screen_x(game, game.fighters[0].x) == start     # 둘이 함께 가면 화면도 따라간다
    game.fighters[0].x -= 20 * SUB
    assert render.screen_x(game, game.fighters[0].x) == start - 10


def test_left_facing_frame_is_the_mirror_image(edition, qapp):
    atlas = render.Atlas(edition.characters["climate"].sheet)
    right, left = atlas.frame("stand_main_heavy", 2, 1), atlas.frame("stand_main_heavy", 2, -1)
    assert (right.width(), right.height()) == (77, 50)
    assert np.array_equal(rgb(right)[:, ::-1], rgb(left))
    assert atlas.origin(1) == (28, 49) and atlas.origin(-1) == (77 - 1 - 28, 49)


def test_jumping_fighter_is_drawn_higher(painter, game):
    def top_row() -> int:
        image = rgb(painter.paint(game))
        band = np.all(image[HUD_ROWS:, :112] == color("#ffd84a"), axis=2)                        # 왼쪽 사람의 머리띠
        return int(np.nonzero(band)[0].min())
    standing = top_row()
    game.fighters[0].y = 20 * SUB                         # 같은 그림을 높이만 올려 그린다
    assert top_row() == standing - 20


def test_effects_and_shots_are_drawn(painter, game):
    plain = rgb(painter.paint(game))
    game.effects.append(Effect("hit_star", 160, 20, age=4))
    assert not np.array_equal(rgb(painter.paint(game)), plain)
    game.effects.clear()
    for frame in (InputFrame(2), InputFrame(3), inputs.tap(6, "main_light")):
        game.step(frame, InputFrame())
    while not game.projectiles:
        game.step(InputFrame(), InputFrame())
    shot = game.projectiles[0]
    x, y = render.screen_x(game, shot.x), GROUND_Y - shot.y // SUB
    area = rgb(painter.paint(game))[y - 6:y + 6, x - 6:x + 6]
    assert np.all(area == color("#6fd9c4"), axis=2).any()                # 회오리의 밝은 청록


def test_upscale_makes_every_dot_a_solid_block(painter, game):
    small = painter.paint(game)
    big = render.upscale(small, 4)
    assert (big.width(), big.height()) == (896, 504)
    blocks = rgb(big).reshape(VIEW_H, 4, VIEW_W, 4, 3)
    assert np.all(blocks == rgb(small)[:, None, :, None, :])


def test_texts_show_names_and_seconds(painter, game):
    texts = painter.texts(game)
    words = [text.text for text in texts]
    assert words.count("기후부") == 2 and "60" in words
    names = [text for text in texts if text.text == "기후부"]
    assert {text.align for text in names} == {"center"} and names[0].x + names[1].x == VIEW_W
    assert all(0 <= text.x <= VIEW_W and 0 <= text.y <= VIEW_H for text in texts)


def test_texts_show_the_result_when_the_round_is_over(painter, game):
    game.fighters[1].health = 0
    game.step(InputFrame(), InputFrame())
    assert game.phase == "over"
    words = [text.text for text in painter.texts(game)]
    assert render.TEXT_WIN in words and render.TEXT_AGAIN in words
    game.result = "right"
    assert render.TEXT_LOSE in [text.text for text in painter.texts(game)]
    game.result, game.reason = "draw", "time"
    words = [text.text for text in painter.texts(game)]
    assert render.TEXT_DRAW in words and render.TEXT_TIME in words


# ── 4단계 2묶음 과제 4: 키운 그림은 지금 판·한 배율만 기억한다(3단계 검토가 미룬 지적) ──

def test_scaled_frames_keep_only_the_last_zoom(edition):
    atlas = render.Atlas(edition.characters["climate"].sheet)
    three = QImage(atlas.scaled("idle", 0, 1, 3))
    atlas.scaled("idle", 0, 1, 4)
    atlas.scaled("idle", 1, -1, 4)
    assert {key[3] for key in atlas._scaled} == {4} and len(atlas._scaled) == 2
    again = atlas.scaled("idle", 0, 1, 3)
    assert {key[3] for key in atlas._scaled} == {3}
    assert np.array_equal(rgb(again), rgb(three))                       # 다시 만든 장도 도트가 같다


def test_a_new_match_drops_the_zoomed_frames_of_absent_characters(edition):
    """메뉴 화면이 키운 장(대진 소개·팀 짜기의 몸 그림)은 새 판이 시작되면 그 판에 없는 캐릭터 몫을 버린다."""
    scene = render.ScenePainter(edition)
    for identity in ("climate", "defense", "budget", "foreign"):
        scene.atlases[identity].scaled("idle", 0, 1, 3)
    first = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    scene.paint(first)
    assert not scene.atlases["budget"]._scaled and not scene.atlases["foreign"]._scaled
    assert scene.atlases["climate"]._scaled and scene.atlases["defense"]._scaled     # 지금 판의 두 사람은 그대로
    scene.atlases["budget"].scaled("idle", 0, 1, 3)
    scene.paint(first)                                                  # 같은 판을 다시 그리면 버리지 않는다
    assert scene.atlases["budget"]._scaled
    scene.paint(Match(edition.characters["budget"], edition.characters["foreign"], intro=False))
    assert not scene.atlases["climate"]._scaled and not scene.atlases["defense"]._scaled
    assert scene.atlases["budget"]._scaled


# ── 몸 다양화 과제 2: 얼굴 칸은 시트 목록의 얼굴 기준점으로 자른다(설계 5.1) ──

@pytest.mark.parametrize("face, expected", [
    (hud.Portrait(4, 4, 21, 21, "climate", 1), (-16, -6)), (hud.Portrait(199, 4, 21, 21, "climate", -1), (163, -6)),
    (hud.Portrait(7, 21, 18, 18, "climate", 1), (-14, 11)), (hud.Portrait(28, 42, 18, 18, "climate", -1), (-9, 32)),
])
def test_climate_portrait_lands_where_it_did(edition, face, expected):
    """고치기 전 식(발 기준 37칸 위)과 같은 자리(2026-11-14에 뽑은 값)."""
    assert render._portrait_at(face, render.Atlas(edition.characters["climate"].sheet)) == expected


# ── 몸 다양화 과제 8: 판정이 그린 몸에 맞는다(검토 초점 3·4) ──

from tools.ministry_fighter_art import sheet as art_sheet  # noqa: E402
from tools.ministry_fighter_art.rig import js_round  # noqa: E402

BIG_BUILDS = ("defense", "finance", "culture", "veterans", "labor")    # 설계 6절의 작고 단단·배가 나온·운동선수·단단·크게


def _alpha(atlas, anim: str, index: int, facing: int = 1) -> np.ndarray:
    image = atlas.frame(anim, index, facing).convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4)[:, :, 3].copy() > 0


def test_body_boxes_fit_the_drawn_height(edition):
    """검토 초점 4: 몸 상자 높이는 기후부(36칸) 몸 상자를 그 캐릭터의 칸 수 비율로 다시 적은 값이고(설계 5.1),
    서 있기 첫 장에서 몸 상자 폭 안의 그림 키의 80~100%다(기후부는 머리 위 새싹까지 그려 83%. 기후부는 바꾸지 않는다)."""
    base = edition.characters["climate"].stats
    for ident, character in edition.characters.items():
        dots = art_sheet.CHARACTERS[ident].dots
        for name in ("hurt_stand", "hurt_crouch", "hurt_air"):
            ours, theirs = getattr(character.stats, name), getattr(base, name)
            assert (ours[1], ours[3]) == (js_round(theirs[1] * dots / 36), js_round(theirs[3] * dots / 36)), (ident, name)
        atlas = render.Atlas(character.sheet)
        origin_x, feet = character.sheet.origin
        left, _bottom, right, top = character.stats.hurt_stand
        band = _alpha(atlas, "idle", 0)[:, origin_x + left:origin_x + right + 1]
        drawn = feet - int(np.argmax(band.any(axis=1)))
        assert 0.8 <= top / drawn <= 1.0, (ident, top, drawn)


def test_big_builds_have_wider_bodies_than_their_height_alone_gives(edition):
    """설계 5.2: 덩치가 큰 캐릭터는 칸 수 비율로 다시 적은 몸 상자 폭보다 1~2도트 넓다. 나머지는 비율 그대로다."""
    base = edition.characters["climate"].stats.hurt_stand
    for ident, character in edition.characters.items():
        dots = art_sheet.CHARACTERS[ident].dots
        scaled = js_round(base[2] * dots / 36) - js_round(base[0] * dots / 36)
        left, _bottom, right, _top = character.stats.hurt_stand
        extra = (right - left) - scaled
        assert (1 <= extra <= 2) if ident in BIG_BUILDS else extra == 0, (ident, extra)


@pytest.mark.parametrize("anim", ["idle", "stand_main_heavy"])
def test_a_tall_fighter_at_the_wall_stays_on_screen(edition, anim):
    """검토 초점 3: 가장 큰 노동부(40칸)가 양쪽 벽에 붙어 서거나 서서 X를 해도 몸 그림의 불투명 칸이 화면(224칸) 안이다."""
    from ministry_fighter.match import WALL
    from ministry_fighter.view_math import STAGE_W, camera_x
    labor = edition.characters["labor"]
    atlas = render.Atlas(labor.sheet)
    for x, other, facing in ((WALL, WALL + 70, 1), (STAGE_W - WALL, STAGE_W - WALL - 70, -1)):
        camera = camera_x(x * SUB, other * SUB)
        origin_x, _origin_y = atlas.origin(facing)
        for index in range(len(labor.sheet.animations[anim])):
            columns = np.flatnonzero(_alpha(atlas, anim, index, facing).any(axis=0))
            screen = x - camera - origin_x + columns
            assert screen.min() >= 0 and screen.max() < VIEW_W, (anim, index, facing, screen.min(), screen.max())



# ── 무대 그림(사용자가 만든 배경, 2026-11-14) ──

def _backdrop(camera: int, stage) -> QImage:
    image = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
    painter = QPainter(image)
    try:
        render.paint_backdrop(painter, camera, stage)
    finally:
        painter.end()
    return image


def test_the_stage_scrolls_with_the_camera(qapp, edition):
    """무대 그림은 무대 폭(320)이고 카메라만큼 왼쪽으로 밀려 그려진다(바닥이 발과 함께 움직인다)."""
    stage = QImage(str(edition.stages[0]))
    for camera in (0, 48, 96):
        image = _backdrop(camera, stage)
        expected = stage.copy(camera, 0, VIEW_W, VIEW_H).convertToFormat(QImage.Format_RGB32)
        assert np.array_equal(rgb(image), rgb(expected)), camera


def test_without_a_stage_the_plain_backdrop_is_drawn(qapp):
    assert tuple(rgb(_backdrop(0, None))[0, 0]) == color(render.SKY)


def test_the_scene_and_the_menus_paint_the_stage(qapp, edition, painter):
    stage = rgb(QImage(str(edition.stages[0])))
    game = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    scene = rgb(painter.paint(game))
    camera = render.camera_x(*(fighter.x for fighter in game.fighters))
    assert np.array_equal(scene[60, :8], stage[60, camera:camera + 8])        # 몸·상태 표시가 없는 왼쪽 끝
    menu = _backdrop(render.MENU_CAMERA, painter.stage)
    assert np.array_equal(rgb(menu)[60, :8], stage[60, render.MENU_CAMERA:render.MENU_CAMERA + 8])


def test_an_unreadable_stage_falls_back_to_the_plain_backdrop(qapp, edition, tmp_path):
    """그림 파일이 깨져 Qt가 읽지 못하면(머리만 PNG) 임시 무대를 그린다. 대전은 멈추지 않는다."""
    import dataclasses
    broken = tmp_path / "plaza.png"
    broken.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(40))
    scene = render.ScenePainter(dataclasses.replace(edition, stages=(broken,)))
    assert scene.stage is None
    game = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    assert tuple(rgb(scene.paint(game))[HUD_ROWS + 2, 0]) == color(render.SKY_MID)


def test_shadows_show_on_the_stage_floor(qapp, edition, painter):
    """그림자는 바닥 그림보다 눈에 띄게 어둡다(밝기 차이 24 이상)."""
    game = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    camera = render.camera_x(*(fighter.x for fighter in game.fighters))
    stage = rgb(QImage(str(edition.stages[0]))).astype(int)
    scene = rgb(painter.paint(game)).astype(int)
    x = game.fighters[0].x // SUB - camera
    under, floor = scene[GROUND_Y + 3, x], stage[GROUND_Y + 3, x + camera]
    assert floor.sum() / 3 - under.sum() / 3 >= 24, (under, floor)

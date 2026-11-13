"""「정부대전」 장면 그리기: 224×126 도트 그림, 체력 줄, 글자 목록, 정수배 확대."""
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QImage

from ministry_fighter import content, render
from ministry_fighter import inputs
from ministry_fighter.inputs import InputFrame
from ministry_fighter.match import Effect, Match
from ministry_fighter.view_math import GROUND_Y, SUB, VIEW_H, VIEW_W

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
HUD_ROWS = 26                                      # 위쪽 얼굴 칸·체력 줄이 차지하는 줄(얼굴 칸에도 캐릭터 색이 있다)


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


def test_health_bars_are_72_wide_and_full_at_the_start(painter, game):
    image = painter.paint(game)
    assert columns_of(image, render.BAR_FILL, 7) == list(range(27, 97)) + list(range(127, 197))


def test_half_health_fills_35_dots_and_the_right_bar_drains_toward_the_middle(painter, game):
    game.fighters[0].health = game.fighters[1].health = 50
    image = painter.paint(game)
    assert columns_of(image, render.BAR_FILL, 7) == list(range(27, 62)) + list(range(162, 197))
    assert columns_of(image, render.BAR_LOST, 7) == list(range(62, 97)) + list(range(127, 162))


def test_meter_gauge_changes_color_at_half_and_when_full(painter, game):
    game.fighters[0].meter = 49
    low = painter.paint(game)
    assert columns_of(low, render.GAUGE, VIEW_H - 6) == list(range(5, 28))           # 48칸의 49%
    assert columns_of(low, render.GAUGE_HALF, VIEW_H - 6) == []
    game.fighters[0].meter = 50
    half = painter.paint(game)
    assert columns_of(half, render.GAUGE_HALF, VIEW_H - 6) == list(range(5, 29))     # 48칸의 절반
    assert columns_of(half, render.GAUGE, VIEW_H - 6) == []
    game.fighters[0].meter = 100
    full = painter.paint(game)
    assert columns_of(full, render.GAUGE_FULL, VIEW_H - 6) == list(range(5, 53))
    assert columns_of(full, render.GAUGE, VIEW_H - 6) == []


def test_meter_gauge_has_a_notch_at_half(painter, game):
    for meter in (0, 100):
        game.fighters[0].meter = game.fighters[1].meter = meter
        top = columns_of(painter.paint(game), render.LINE, VIEW_H - 7)
        assert 29 in top and 194 in top                   # 왼쪽 줄은 안쪽 24번째, 오른쪽 줄은 거울 자리
        assert 28 not in top and 30 not in top


def test_ground_line_is_at_104(painter, game):
    assert len(columns_of(painter.paint(game), render.LINE, GROUND_Y)) > 150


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
    assert {text.align for text in names} == {"left", "right"}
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

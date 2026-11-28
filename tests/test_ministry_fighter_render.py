"""「정부대전」 장면 그리기: 224×126 도트 그림, 체력 줄, 글자 목록, 정수배 확대."""
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage, QPainter

from ministry_fighter import content, hud, render
from ministry_fighter import inputs
from ministry_fighter.inputs import InputFrame
from ministry_fighter.match import ROUND_TICKS, TICKS_PER_SECOND, Effect, Match
from ministry_fighter.view_math import GROUND_Y, SUB, VIEW_H, VIEW_W

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
HUD_ROWS = 29                                      # 위쪽 얼굴 칸·체력 줄·이름판이 차지하는 줄(얼굴 칸에도 캐릭터 색이 있다)


def rgb(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4)[:, :, :3].copy()


def rgba_alpha(image: QImage) -> np.ndarray:
    """그림의 알파 채널(높이 × 폭)."""
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4)[:, :, 3].copy()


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
    """얼굴 칸에 각자의 얼굴: 왼쪽 국방부, 오른쪽 기후부(뒤집어). 손질 3묶음부터 일러스트 얼굴을 키운 화면에 그린다."""
    from PySide6.QtCore import Qt
    defense, climate = edition.characters["defense"], edition.characters["climate"]
    pixels = _faces_painted(painter, Match(defense, climate, intro=False))

    def expected(ident, flipped):
        face = painter.face(ident, flipped=flipped)
        return rgb(face.scaled(63, 63, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)).astype(int)

    left, right = _cell(pixels, 4), _cell(pixels, VIEW_W - 4 - 21)
    assert np.abs(left - expected("defense", False)).mean() < 8
    assert np.abs(right - expected("climate", True)).mean() < 8
    assert np.abs(left - expected("climate", False)).mean() > 20                 # 다른 사람 얼굴과는 다르다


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
    assert words.count("기후부") == 2 and str(ROUND_TICKS // TICKS_PER_SECOND) in words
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

# 설계 6절의 작고 단단·배가 나온·운동선수·단단·크게·크게·단단
BIG_BUILDS = ("defense", "finance", "culture", "veterans", "labor", "land", "unification", "ocean")


def _alpha(atlas, anim: str, index: int, facing: int = 1) -> np.ndarray:
    image = atlas.frame(anim, index, facing).convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4)[:, :, 3].copy() > 0


def test_body_boxes_fit_the_drawn_height(edition):
    """검토 초점 4: 몸 상자 높이는 기후부(36칸) 몸 상자를 그 캐릭터의 칸 수 비율로 다시 적은 값이고(설계 5.1),
    자세 벌의 서 있는 모습(걷기 첫 장)에서 몸 상자 폭 안의 그림 키의 80~100%다(기후부는 머리 위 새싹까지 그려 83%.
    기후부는 바꾸지 않는다). 대기 자세는 캐릭터마다 낮거나 높게 선다(사용자 결정 2026-11-15). 판정은 바꾸지 않았으므로
    대기 첫 장의 그림 키는 그 서 있는 모습과 4도트 안이어야 한다(낮은 자세가 몸 상자에서 너무 벗어나지 않게)."""
    base = edition.characters["climate"].stats
    for ident, character in edition.characters.items():
        dots = art_sheet.CHARACTERS[ident].dots
        for name in ("hurt_stand", "hurt_crouch", "hurt_air"):
            ours, theirs = getattr(character.stats, name), getattr(base, name)
            assert (ours[1], ours[3]) == (js_round(theirs[1] * dots / 36), js_round(theirs[3] * dots / 36)), (ident, name)
        atlas = render.Atlas(character.sheet)
        origin_x, feet = character.sheet.origin
        left, _bottom, right, top = character.stats.hurt_stand
        band = _alpha(atlas, "walk_f", 0)[:, origin_x + left:origin_x + right + 1]
        drawn = feet - int(np.argmax(band.any(axis=1)))
        assert 0.8 <= top / drawn <= 1.0, (ident, top, drawn)
        waiting = _alpha(atlas, "idle", 0)[:, origin_x + left:origin_x + right + 1]
        assert abs(feet - int(np.argmax(waiting.any(axis=1))) - drawn) <= 4, (ident, drawn)


def test_family_tail_reaches_its_kicks(edition):
    """검토 초점 1(4묶음): 성평등부는 다리 대신 불꽃 꼬리다. 몸 단추 기본기 여섯(맨몸 공통의 발차기)마다 첫 타격 장에서
    타격 상자 세로 범위 안의 가장 앞 불투명 칸이 타격 상자 앞끝에서 3칸 안이다(꼬리가 판정을 따라간다)."""
    family = edition.characters["family"]
    atlas = render.Atlas(family.sheet)
    origin_x, feet = family.sheet.origin
    for name in (f"{posture}_sub_{strength}" for posture in ("stand", "crouch", "jump") for strength in ("light", "heavy")):
        move = family.moves[name]
        hit = move.hits[0]
        ticks, frame = 0, 0
        for frame, length in enumerate(move.ticks):
            if ticks + length > hit.active[0]:
                break
            ticks += length
        left, bottom, right, top = hit.box
        rows = _alpha(atlas, move.anim, frame)[max(0, feet - top):feet - bottom + 1]
        columns = np.flatnonzero(rows.any(axis=0))
        assert columns.size and columns.max() >= origin_x + right - 3, (name, frame, columns.max(), origin_x + right)


def _drawn_front(character, move, hit) -> tuple[int, int]:
    """첫 타격 장에서 타격 상자 세로 범위 안의 가장 앞 불투명 칸과 상자 앞끝(둘 다 기준 x에서 도트)."""
    atlas = render.Atlas(character.sheet)
    origin_x, feet = character.sheet.origin
    ticks, frame = 0, 0
    for frame, length in enumerate(move.ticks):
        if ticks + length > hit.active[0]:
            break
        ticks += length
    left, bottom, right, top = hit.box
    rows = _alpha(atlas, move.anim, frame)[max(0, feet - top):feet - bottom + 1]
    columns = np.flatnonzero(rows.any(axis=0))
    return (int(columns.max()) - origin_x if columns.size else -99), right


@pytest.mark.parametrize("ident", ["sme", "agriculture", "justice"])
def test_sme_laptop_reaches_its_main_normals(edition, ident):
    """4묶음 최종 검토 I2: 기후부 봉 길이를 환산한 판정을 쓰는 장비형의 손 단추 기본기 여섯은 판정 앞끝이 그려진 소품 끝에서
    3칸 안이다(중기부 노트북이 9~12도트 먼 허공을 쳤다. 5묶음: 삽날이 봉 끝까지인 농식품부, 앞손 저울의 법무부)."""
    character = edition.characters[ident]
    for name in (f"{posture}_main_{strength}" for posture in ("stand", "crouch", "jump") for strength in ("light", "heavy")):
        move = character.moves[name]
        for hit in move.hits:
            front, right = _drawn_front(character, move, hit)
            assert right - front <= 3, (name, front, right)


def test_big_builds_have_wider_bodies_than_their_height_alone_gives(edition):
    """설계 5.2: 덩치가 큰 캐릭터는 칸 수 비율로 다시 적은 몸 상자 폭보다 1~2도트 넓다. 나머지는 비율 그대로다."""
    base = edition.characters["climate"].stats.hurt_stand
    for ident, character in edition.characters.items():
        dots = art_sheet.CHARACTERS[ident].dots
        scaled = js_round(base[2] * dots / 36) - js_round(base[0] * dots / 36)
        left, _bottom, right, _top = character.stats.hurt_stand
        extra = (right - left) - scaled
        assert (1 <= extra <= 2) if ident in BIG_BUILDS else extra == 0, (ident, extra)


# 기후부(1단계 승인 그림)는 봉 뒤끝 윤곽이 벽에 붙으면 화면 끝 밖이다(가장 큰 캐릭터만 보던 시험이 놓쳤다). 왼쪽 벽
# 1도트, 오른쪽 벽 2도트다(벽 자리가 왼쪽은 화면 0부터·오른쪽은 223까지라 거울로 1 어긋난다). WALL·카메라를 바꾸면
# 모든 대전 결과가 바뀌므로 그림·엔진은 그대로 두고 그만큼만 넘긴다(3묶음 계획 과제 2 판단). 새 캐릭터는 0이다
EDGE_ALLOWANCE = {"climate": 2}
# 맞기·넘어지기는 벽에 밀린 뒤의 자리라 따로 정한다(4묶음 계획 과제 1, 3묶음 미룬 사소 6)
WALL_EXEMPT = ("hit_high", "hit_low", "fall", "getup")


def test_every_fighter_at_the_wall_stays_on_screen(edition):
    """검토 초점 3·5: 모든 캐릭터가 양쪽 벽에 붙어 서서 맞기·넘어지기 밖의 어느 동작을 해도 몸 그림의 불투명 칸이
    화면(224칸) 안이다(3묶음 계획 과제 2: 가장 큰 캐릭터 이름을 박아 두면 새 캐릭터를 보지 않는다, 미룬 사소 3.
    4묶음 계획 과제 1: 대기·서서 X 둘에서 모든 동작으로, 노·그물처럼 긴 소품이 들어오기 전에)."""
    from ministry_fighter.match import WALL
    from ministry_fighter.view_math import STAGE_W, camera_x
    for ident, character in edition.fighters.items():                  # 보스 포함(보스전도 벽에 붙는다)
        atlas = render.Atlas(character.sheet)
        allow = EDGE_ALLOWANCE.get(ident, 0)
        for x, other, facing in ((WALL, WALL + 70, 1), (STAGE_W - WALL, STAGE_W - WALL - 70, -1)):
            camera = camera_x(x * SUB, other * SUB)
            origin_x, _origin_y = atlas.origin(facing)
            for anim, cells in character.sheet.animations.items():
                if anim in WALL_EXEMPT:
                    continue
                for index in range(len(cells)):
                    columns = np.flatnonzero(_alpha(atlas, anim, index, facing).any(axis=0))
                    if not len(columns):
                        continue
                    screen = x - camera - origin_x + columns
                    assert screen.min() >= -allow and screen.max() < VIEW_W + allow, (
                        ident, anim, index, facing, screen.min(), screen.max())



# ── 무대 그리기(무대 설계 8절) ──

def _column_png(path: Path, tint: int = 0) -> Path:
    """열마다 색이 다른 320×126 그림: 빨강 = x % 256, 초록 = x // 256 × 100 + tint."""
    from PIL import Image
    image = Image.new("RGBA", (320, 126))
    image.putdata([(x % 256, x // 256 * 100 + tint, 40, 255) for _y in range(126) for x in range(320)])
    image.save(path)
    return path


def _flat_png(path: Path, rgb: tuple, alpha_rows: range | None = None) -> Path:
    """한 색 320×126 그림. alpha_rows가 있으면 그 줄만 불투명이다."""
    from PIL import Image
    image = Image.new("RGBA", (320, 126), (*rgb, 0 if alpha_rows is not None else 255))
    for y in alpha_rows or ():
        for x in range(320):
            image.putpixel((x, y), (*rgb, 255))
    image.save(path)
    return path


def _arena(ident: str, *layers, wade=None):
    from ministry_fighter.content import Arena
    return Arena(ident, ident, tuple(layers), wade)


def _layer(*frames, speed=1000, every=0, drift=0):
    from ministry_fighter.content import ArenaLayer
    return ArenaLayer(tuple(frames), speed, every, drift)


def _paint_backdrop(arena, camera: int, tick: int = 0, motion: bool = True) -> np.ndarray:
    from PySide6.QtGui import QPainter
    backdrop = render.Backdrop(arena)
    image = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
    image.fill(0)
    painter = QPainter(image)
    try:
        backdrop.paint(painter, camera, tick, motion)
    finally:
        painter.end()
    return rgb(image)


def _column_at(pixels: np.ndarray, screen_x: int, row: int = 60) -> int:
    red, green, _blue = pixels[row, screen_x]
    return int(red) + int(green) // 100 * 256


@pytest.mark.parametrize("speed, lefts", [(0, (48, 48, 48)), (500, (24, 48, 72)), (1000, (0, 48, 96))])
def test_layers_follow_the_camera_at_their_speed(qapp, tmp_path, speed, lefts):
    """층 왼쪽 끝 = 48 + (카메라 − 48) × speed // 1000(카메라 0·48·96). 가운데(48)에서는 모든 층이 맞물린다."""
    arena = _arena("cols", _layer(_column_png(tmp_path / "c.png"), speed=speed))
    assert tuple(_column_at(_paint_backdrop(arena, camera), 0) for camera in (0, 48, 96)) == lefts


def test_frames_change_every_n_ticks_and_stop_without_motion(qapp, tmp_path):
    red, blue = _flat_png(tmp_path / "r.png", (200, 0, 0)), _flat_png(tmp_path / "b.png", (0, 0, 200))
    arena = _arena("blink", _layer(red, blue, every=24))
    seen = [tuple(_paint_backdrop(arena, 48, tick)[60, 10]) for tick in (0, 23, 24, 47, 48)]
    assert seen == [(200, 0, 0), (200, 0, 0), (0, 0, 200), (0, 0, 200), (200, 0, 0)]
    assert tuple(_paint_backdrop(arena, 48, 24, motion=False)[60, 10]) == (200, 0, 0)


def test_a_drifting_layer_wraps_around(qapp, tmp_path):
    """every 10틱마다 1도트 왼쪽으로 흐르고 320에서 이어진다. 움직임을 끄면 흐르지 않는다."""
    arena = _arena("drift", _layer(_column_png(tmp_path / "c.png"), speed=0, every=10, drift=1))
    assert _column_at(_paint_backdrop(arena, 48, 30), 0) == 51
    wrapped = _paint_backdrop(arena, 48, 2520)                       # 흐름 252: 왼쪽 끝 300, 화면 20에서 이어진다
    assert [_column_at(wrapped, x) for x in (0, 19, 20, 223)] == [300, 319, 0, 203]
    assert _column_at(_paint_backdrop(arena, 48, 3000, motion=False), 0) == 48


def test_an_unreadable_arena_falls_back_to_the_plain_backdrop(qapp, edition, tmp_path):
    """검토 초점 2: 자료 검사(머리·크기)는 지났지만 Qt가 못 읽는 그림이면 그 무대만 임시 배경이다."""
    import dataclasses
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(16) + bytes(40))
    arena = _arena("broken", _layer(broken))
    assert not render.Backdrop(arena).usable
    scene = render.ScenePainter(dataclasses.replace(edition, arenas={"broken": arena}))
    game = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    assert tuple(rgb(scene.paint(game, arena="broken"))[HUD_ROWS + 2, 0]) == color(render.SKY_MID)


def test_a_picture_that_cannot_be_decoded_is_logged_once(qapp, caplog, tmp_path):
    """2026-11-20 최종 검토 중요 1: EXE에서 WebP를 못 풀면 그림이 조용히 비었고 release는 통과했다. 파일은 있는데
    Qt가 못 푸는 그림은 app_error에 한 번 남겨 EXE 시나리오의 오류 기록 검사가 잡게 한다. 없는 파일은 남기지 않는다."""
    from ministry_fighter.content import Sheet

    def broken(name):
        path = tmp_path / name
        path.write_bytes(b"RIFF" + bytes(4) + b"WEBPVP8 " + bytes(32))       # 머리만 WebP
        return path

    picture, sheet, layer, art = (broken(f"{name}.webp") for name in ("picture", "sheet", "layer", "art"))
    with caplog.at_level("ERROR", logger="app_error"):
        assert render._decoded(picture) is None
        assert render._decoded(picture) is None                               # 같은 그림은 한 번만 남긴다
        assert not render.HdAtlas(Sheet(path=sheet, cell=(12, 6), origin=(6, 5), columns=1,
                                        animations={"idle": (0,)}, dot_scale=3)).load()
        assert not render.Backdrop(_arena("broken", _layer(layer))).usable
        assert render.Atlas(Sheet(path=art, cell=(12, 6), origin=(6, 5), columns=1,
                                  animations={"idle": (0,)}))._image.isNull()
        assert render._decoded(tmp_path / "없는.webp") is None
    assert sorted(record.getMessage() for record in caplog.records) == [
        f"정부대전 그림을 풀지 못했습니다: {name}.webp" for name in ("art", "layer", "picture", "sheet")]


GROUND = (90, 90, 90)
WATER = "#0000ff"
RIPPLE = "#ff00ff"                                   # 캐릭터 그림에 없는 색(흰색은 운동화에 있다)


@pytest.fixture
def wet_and_dry(edition, tmp_path):
    """같은 한 색 바닥의 물 무대(water·dry) 둘을 가진 연도판."""
    import dataclasses
    from ministry_fighter.content import Wade
    flat = _flat_png(tmp_path / "flat.png", GROUND)
    wet = _arena("wet", _layer(flat), wade=Wade(4, WATER, 255, RIPPLE))
    dry = _arena("dry", _layer(flat))
    return dataclasses.replace(edition, arenas={"wet": wet, "dry": dry})


def _pair(wet_and_dry, **placement):
    climate, defense = wet_and_dry.characters["climate"], wet_and_dry.characters["defense"]
    game = Match(climate, defense, intro=False)
    for key, value in placement.items():
        side, attribute = key.split("_", 1)
        setattr(game.fighters[int(side)], attribute, value)
    scene = render.ScenePainter(wet_and_dry)
    return game, rgb(scene.paint(game, arena="wet")), rgb(scene.paint(game, arena="dry"))


def test_wading_tints_only_what_is_below_the_surface(qapp, wet_and_dry):
    surface = GROUND_Y - 4
    game, wet, dry = _pair(wet_and_dry)
    shade = dry[GROUND_Y + 2, render.screen_x(game, game.fighters[0].x)]        # 마른 무대의 그림자 색(발 아래 줄)
    above = slice(HUD_ROWS, GROUND_Y - 1)                                       # 그림자(GROUND_Y − 1부터) 위
    assert np.array_equal(wet[above][:surface - HUD_ROWS], dry[above][:surface - HUD_ROWS])   # 수면 위는 그대로
    rows = dry[surface + 1:GROUND_Y + 1]
    body = np.any(rows != GROUND, axis=2) & ~np.all(rows == shade, axis=2)      # 마른 무대에서 몸이 있는 칸(그림자 빼고)
    under = wet[surface + 1:GROUND_Y + 1][body]
    assert len(under) > 0 and np.all(under == color(WATER))                     # 수면 아래 몸은 물 색
    assert np.any(np.all(wet[surface] == color(RIPPLE), axis=1))                # 수면 줄에 물결선
    assert np.all(wet[GROUND_Y + 1:GROUND_Y + 6] == GROUND)                     # 물 무대는 그림자가 없다


def test_a_jumping_fighter_is_not_tinted_and_has_no_ripple(qapp, wet_and_dry):
    game, wet, _dry = _pair(wet_and_dry, **{"0_y": 30 * SUB})
    x = render.screen_x(game, game.fighters[0].x)
    near = wet[HUD_ROWS:GROUND_Y + 1, x - 14:x + 15]
    assert not np.any(np.all(near == color(WATER), axis=2)) and not np.any(np.all(near == color(RIPPLE), axis=2))


def test_wading_tints_a_lying_body_only_below_the_surface(qapp):
    """누운 몸(넓고 낮은 그림): 수면 아래 줄만 덮이고 위 줄은 그대로다(검토 초점 4)."""
    from PySide6.QtGui import QColor, QPainter
    from ministry_fighter.content import Wade
    frame = QImage(30, 8, QImage.Format_ARGB32_Premultiplied)
    frame.fill(QColor(200, 100, 50))
    canvas = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
    canvas.fill(QColor(*GROUND))
    painter = QPainter(canvas)
    try:
        render.wade_fighter(painter, frame, 100, GROUND_Y - 7, Wade(4, WATER, 255, RIPPLE), tick=0, motion=True)
    finally:
        painter.end()
    pixels = rgb(canvas)
    surface = GROUND_Y - 4
    assert np.all(pixels[GROUND_Y - 7:surface, 100:130] == (200, 100, 50))
    assert np.all(pixels[surface + 1:GROUND_Y + 1, 100:130] == color(WATER))


def test_ripples_widen_and_stop_without_motion(qapp):
    from PySide6.QtGui import QColor, QPainter
    from ministry_fighter.content import Wade

    def ripple_width(tick, motion):
        frame = QImage(10, 20, QImage.Format_ARGB32_Premultiplied)
        frame.fill(QColor(200, 100, 50))
        canvas = QImage(VIEW_W, VIEW_H, QImage.Format_RGB32)
        canvas.fill(QColor(*GROUND))
        painter = QPainter(canvas)
        try:
            render.wade_fighter(painter, frame, 100, GROUND_Y - 19, Wade(4, WATER, 255, RIPPLE), tick=tick, motion=motion)
        finally:
            painter.end()
        return int(np.all(rgb(canvas)[GROUND_Y - 4] == color(RIPPLE), axis=1).sum())

    widths = [ripple_width(tick, True) for tick in (0, 10, 20, 30)]
    assert widths[0] == 10 + 4 and widths[1] == widths[0] + 2 and widths[3] == widths[0]
    assert ripple_width(10, False) == widths[0]


def test_projectiles_and_hit_effects_are_not_tinted(qapp, wet_and_dry):
    game = Match(wet_and_dry.characters["climate"], wet_and_dry.characters["defense"], intro=False)
    scene = render.ScenePainter(wet_and_dry)
    plain = rgb(scene.paint(game, arena="wet"))
    game.effects.append(Effect("dust", render.camera_x(*(f.x for f in game.fighters)) + 112, 0, age=0))
    dusty = rgb(scene.paint(game, arena="wet"))
    changed = np.any(dusty != plain, axis=2)
    changed[:GROUND_Y - 3] = False
    assert changed.any() and not np.any(np.all(dusty[changed] == color(WATER), axis=1))


def test_shadows_are_translucent_on_dry_arenas(qapp, wet_and_dry):
    """그림자는 바닥 그림을 비춰 보이며 바닥보다 20% 이상 어둡다(옛 그림자 색 #a89e90은 밝은 바닥에서 보이지 않았다)."""
    game, _wet, dry = _pair(wet_and_dry)
    x = render.screen_x(game, game.fighters[0].x)
    under = dry[GROUND_Y + 1, x].astype(int)
    assert under.sum() <= 0.8 * sum(GROUND) and tuple(under) != color("#a89e90")


def test_shadows_sit_under_the_feet_as_a_rounded_patch(qapp, wet_and_dry):
    """사용자 "그림자가 붕 떠 있는 것 같고 너무 네모지다"(2026-11-15): 그림자는 발 줄(GROUND_Y) 바로 위아래 네 줄의
    둥근 덩어리다(가운데 줄이 가장 넓고 위·아래 줄은 안으로 들어간다). 발보다 아래로 떨어진 줄은 없다.
    뛰어오른 사람(30도트 위, 그림자 폭 15)으로 재야 몸 그림이 그림자를 가리지 않는다."""
    game, _wet, dry = _pair(wet_and_dry, **{"0_y": 30 * SUB})
    x = render.screen_x(game, game.fighters[0].x)
    band = dry[:, x - 12:x + 13]
    dark = np.any(band != GROUND, axis=2)
    widths = [int(dark[row].sum()) for row in range(GROUND_Y - 2, GROUND_Y + 4)]
    assert widths == [0, 7, 13, 15, 9, 0], widths


def test_menu_screens_paint_the_menu_arena_or_the_plain_backdrop(qapp, wet_and_dry):
    import dataclasses
    from ministry_fighter.flow import Game
    with_menu = dataclasses.replace(wet_and_dry, menu_arena="dry")
    title = render.GamePainter(with_menu).frame(Game(with_menu), 1)
    assert tuple(rgb(title)[60, 0]) == GROUND
    plain = render.GamePainter(wet_and_dry).frame(Game(wet_and_dry), 1)
    assert tuple(rgb(plain)[40, 0]) == color(render.SKY_MID)


# ── 선택 화면 일러스트(2026-11-15 선택 화면 다시 짜기) ──

def test_an_art_is_cut_at_its_clip(edition):
    """일러스트는 clip 상자 밖에는 칠하지 않는다(오른쪽 판 경계에서 잘라 왼쪽 선택판을 덮지 않는다)."""
    from PySide6.QtGui import QColor, QPainter
    k = 2
    image = QImage(VIEW_W * k, VIEW_H * k, QImage.Format_RGB32)
    image.fill(QColor("#000000"))
    layout = hud.Layout((), (), (), (), (hud.Art(0, 0, VIEW_W, VIEW_H, "climate", clip=(112, 0, 112, VIEW_H)),))
    canvas = QPainter(image)
    render.paint_layers(canvas, (layout,), k, {}, render.GamePainter(edition).art)
    canvas.end()
    pixels = rgb(image)
    assert not pixels[:, :112 * k].any()
    assert pixels[:, 112 * k:].any()


def test_the_art_cache_keeps_only_recent_characters(edition):
    """오른쪽 판 일러스트가 커져 캐릭터마다 원본·줄인 그림을 남기면 쌓인다: 최근 세 캐릭터만 남기고, 남은 것은 다시
    읽지 않는다(같은 객체)."""
    import dataclasses
    climate = edition.characters["climate"]
    fakes = {ident: dataclasses.replace(climate, id=ident) for ident in ("a", "b", "c", "d")}
    painter = render.GamePainter(dataclasses.replace(edition, characters={**edition.characters, **fakes}))
    pictures = {ident: painter.art(ident, 200, 200) for ident in "abcd"}
    assert all(picture is not None for picture in pictures.values())
    assert len(painter._arts) <= 3 and len(painter._fitted) <= 3
    assert all(painter.art(ident, 200, 200) is pictures[ident] for ident in "bcd")


# ── 그림 층(오프닝 설계 8절, 2026-11-15) ──

def _solid(width: int, height: int, name: str) -> QImage:
    image = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(name))
    return image


def _halves(width: int = 60, height: int = 30) -> QImage:
    """왼쪽 절반 빨강, 오른쪽 절반 파랑."""
    image = _solid(width, height, "#ff0000")
    painter = QPainter(image)
    painter.fillRect(width // 2, 0, width - width // 2, height, QColor("#0000ff"))
    painter.end()
    return image


def _paint(layers, k: int, pictures: dict) -> np.ndarray:
    image = QImage(VIEW_W * k, VIEW_H * k, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("#ffffff"))
    painter = QPainter(image)
    try:
        render.paint_layers(painter, layers, k, {}, picture=pictures.get)
    finally:
        painter.end()
    return rgb(image)


def _picture_layer(*pictures) -> hud.Layout:
    return hud.Layout((), (), (), pictures=tuple(pictures))


def test_a_picture_is_stretched_into_its_box():
    pixels = _paint([_picture_layer(hud.Picture(10, 20, 30, 15, "red"))], 2, {"red": _solid(60, 30, "#ff0000")})
    assert tuple(pixels[20 * 2 + 2, 10 * 2 + 2]) == (255, 0, 0) and tuple(pixels[34 * 2 + 1, 39 * 2 + 1]) == (255, 0, 0)
    assert tuple(pixels[20 * 2 + 2, 41 * 2]) == (255, 255, 255)                  # 상자 오른쪽 밖
    assert tuple(pixels[36 * 2, 12 * 2]) == (255, 255, 255)                      # 상자 아래 밖


def test_a_picture_can_sit_between_dots():
    """도트보다 잘게 움직인다: x 10.5는 배율 4에서 화면 화소 42부터."""
    pixels = _paint([_picture_layer(hud.Picture(10.5, 20, 10, 10, "red"))], 4, {"red": _solid(10, 10, "#ff0000")})
    assert tuple(pixels[90, 41]) == (255, 255, 255) and tuple(pixels[90, 43]) == (255, 0, 0)


def test_picture_alpha_blends_with_what_is_below():
    pixels = _paint([_picture_layer(hud.Picture(0, 0, 20, 20, "red", alpha=128))], 1, {"red": _solid(20, 20, "#ff0000")})
    red, green, blue = (int(value) for value in pixels[10, 10])
    assert red == 255 and 120 <= green <= 135 and 120 <= blue <= 135


def test_picture_flip_and_source_box():
    flipped = _paint([_picture_layer(hud.Picture(0, 0, 60, 30, "halves", flip=True))], 1, {"halves": _halves()})
    assert tuple(flipped[15, 5]) == (0, 0, 255) and tuple(flipped[15, 55]) == (255, 0, 0)
    cut = _paint([_picture_layer(hud.Picture(0, 0, 40, 40, "halves", source=(30, 0, 30, 30)))], 1,
                 {"halves": _halves()})
    assert tuple(cut[20, 2]) == (0, 0, 255) and tuple(cut[20, 37]) == (0, 0, 255)  # 오른쪽 절반만 늘려 그린다


def test_picture_angle_turns_about_the_box_centre():
    """가로 40×세로 6 막대를 90도 돌리면 가운데(100, 60)를 지나는 세로 막대가 된다."""
    bar = [_picture_layer(hud.Picture(80, 57, 40, 6, "red", angle=90))]
    pixels = _paint(bar, 1, {"red": _solid(40, 6, "#ff0000")})
    assert tuple(pixels[45, 100]) == (255, 0, 0) and tuple(pixels[75, 100]) == (255, 0, 0)
    assert tuple(pixels[60, 85]) == (255, 255, 255)


def test_picture_clip_keeps_outside_untouched():
    pixels = _paint([_picture_layer(hud.Picture(0, 0, 40, 40, "red", clip=(0, 0, 20, 40)))], 1,
                    {"red": _solid(40, 40, "#ff0000")})
    assert tuple(pixels[10, 10]) == (255, 0, 0) and tuple(pixels[10, 30]) == (255, 255, 255)


def test_unknown_pictures_are_skipped():
    pixels = _paint([_picture_layer(hud.Picture(0, 0, 40, 40, "nothing"))], 1, {})
    assert (pixels == 255).all()


@pytest.fixture(scope="module")
def shipped(edition):
    from ministry_fighter import opening
    return opening.load_opening(DATA, edition)


def test_game_painter_finds_opening_pictures_and_all_twenty_illustrations(edition, shipped):
    painter = render.GamePainter(edition, shipped)
    assert painter.picture("hall") is not None and painter.picture("logo_title") is not None
    for entry in shipped.roll_call:                                           # 명단에 없는 열 명도
        found = painter.picture(f"art:{entry.id}")
        assert found is not None and (found.width(), found.height()) == entry.art_size
    assert painter.picture("nothing") is None and painter.picture("art:nobody") is None
    assert render.GamePainter(edition).picture("hall") is None                # 오프닝 자료가 없는 창


def test_forgetting_the_opening_keeps_only_the_logos(edition, shipped):
    from ministry_fighter import opening
    painter = render.GamePainter(edition, shipped)
    for name in opening.PICTURES:
        painter.picture(name)
    for entry in shipped.roll_call:
        painter.picture(f"art:{entry.id}")
    assert painter.picture_cache_size() >= len(opening.PICTURES)
    painter.forget_opening()
    assert painter.picture_cache_size() == 4                                    # 로고 둘·제목 바탕·띠(제목 명단 띠)
    assert all(painter.picture(name) is not None for name in render.KEEP_AFTER_OPENING)


# ── 오프닝 화면 그리기(오프닝 설계 8절) ──

def _opening_game(edition, shipped):
    from ministry_fighter.flow import Game
    game = Game(edition, opening=shipped, play_opening=True)
    game.show(True)
    assert game.mode == "opening"
    return game


def test_opening_frames_paint_at_every_scene(edition, shipped):
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    for tick in (0, 120, 240, 320, 1000, 1060, 1150, 1206, 1400, 1470, 1620, 1799):
        game.clock = tick
        image = painter.frame(game, 3)
        assert (image.width(), image.height()) == (VIEW_W * 3, VIEW_H * 3)
        assert rgb(image).std() > 1, tick                                       # 한 색으로 칠한 빈 화면이 아니다
    game.clock = 320                                                            # 첫 출전 선수(기획처)의 대표색 판
    accent = color(shipped.roll_call[0].accent)
    assert np.all(rgb(painter.frame(game, 1)) == accent, axis=2).sum() > 2000


def test_opening_stage_and_shake_move_the_whole_picture(edition, shipped):
    from ministry_fighter.flow import Game
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    game.clock = 1150                                                           # 연병장 위 도트 돌진
    dots = rgb(painter.frame(game, 1))
    assert not np.array_equal(dots, rgb(render.GamePainter(edition).frame(Game(edition), 1)))   # 메뉴 무대가 아니다
    game.clock = 1206                                                           # 흔들리는 틱(±2도트)
    shaken = rgb(painter.frame(game, 1))
    game.clock = 1213                                                           # 흔들림이 끝난 틱
    still = rgb(painter.frame(game, 1))
    assert shaken.shape == still.shape and not np.array_equal(shaken, still)


def test_picture_cache_does_not_grow_with_scale_changes(edition, shipped):       # Review Focus 2
    from ministry_fighter import opening
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    for k in (3, 6, 3):
        for tick in range(0, 1800, 29):
            game.clock = tick
            painter.frame(game, k)
    assert painter.picture_cache_size() <= len(opening.PICTURES) + len(shipped.roll_call)


def test_leaving_the_opening_forgets_its_pictures(edition, shipped):
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    game.clock = 1620                                                           # 단체 그림·로고 둘·반짝이
    painter.frame(game, 2)
    assert painter.picture_cache_size() > 2
    game.click()
    assert game.mode == "title"
    painter.frame(game, 2)
    assert painter.picture_cache_size() == 4                                    # 제목 화면 로고 둘·바탕·띠만


def test_title_bands_move_in_the_painted_frame(edition, shipped):
    """제목의 얼굴 띠가 앱 그리기에서도 흐르고(위 띠 자리의 화소가 바뀐다), 움직임 끄기면 그대로다."""
    from ministry_fighter.flow import Game
    painter, game = render.GamePainter(edition, shipped), Game(edition, opening=shipped)
    game._go("title")
    frames = {}
    for motion in (True, False):
        game._motion = motion
        for clock in (0, 600):
            game.title_ticks = clock
            frames[motion, clock] = rgb(painter.frame(game, 2))[:24].astype(int)
    assert np.abs(frames[True, 0] - frames[True, 600]).mean() > 3
    assert np.array_equal(frames[False, 0], frames[False, 600])


def test_opening_hands_over_to_the_title_without_a_jump(edition, shipped):
    """오프닝 마지막 틱과 제목 첫 틱의 위 띠 자리(위 20도트)가 거의 같다(단체 그림은 거의 다 옅어졌다)."""
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    game.clock = 1799
    last = rgb(painter.frame(game, 2))[:40].astype(int)
    game._go("title")
    first = rgb(painter.frame(game, 2))[:40].astype(int)
    assert np.abs(last - first).mean() < 8


# ── 번쩍임(오프닝 설계 5절, WCAG 2.3.1) ──

def _relative_luminance(image: QImage) -> float:
    """화면 평균 상대 휘도(sRGB → 선형, 0~1)."""
    values = rgb(image).astype(float) / 255
    linear = np.where(values <= 0.04045, values / 12.92, ((values + 0.055) / 1.055) ** 2.4)
    return float((linear @ np.array([0.2126, 0.7152, 0.0722])).mean())


def _transitions(series: list) -> list:
    """밝기가 0.1 이상 오르내린 틱들(어두운 쪽이 0.8 미만일 때만). 반대 방향 변화 둘이 번쩍 하나다."""
    marks, extreme, direction = [], series[0], 0
    for tick, value in enumerate(series[1:], 1):
        if direction <= 0 and value >= extreme + 0.1 and extreme < 0.8:
            marks.append(tick)
            direction, extreme = 1, value
        elif direction >= 0 and value <= extreme - 0.1 and value < 0.8:
            marks.append(tick)
            direction, extreme = -1, value
        elif (direction >= 0 and value > extreme) or (direction <= 0 and value < extreme):
            extreme = value
    return marks


def test_transitions_count_a_white_flash_as_two():
    dark, white = [0.1] * 30, [0.9] * 3
    assert len(_transitions(dark + white + dark)) == 2
    assert _transitions([0.1, 0.15, 0.12, 0.18, 0.1]) == []                    # 작은 흔들림은 세지 않는다


def test_opening_flashes_at_most_three_times_a_second(edition, shipped):
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    light = []
    for tick in range(shipped.length):
        game.clock = tick
        light.append(_relative_luminance(painter.frame(game, 1)))
    marks = _transitions(light)
    worst = max(sum(1 for mark in marks if start <= mark < start + 60) for start in range(shipped.length - 60))
    assert worst // 2 <= 3, worst


def test_opening_preloads_its_pictures_during_the_dawn(edition, shipped):
    """오프닝 그림과 스무 명 일러스트를 장면 1(대회 날 아침) 동안 한 틱에 한 장씩 미리 읽는다: 장면 2에서 얼굴 조각
    스무 장을 한꺼번에 읽어 한 틱이 16ms를 넘지 않게(배율 6 측정에서 첫 회 36ms)."""
    from ministry_fighter import opening
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    for tick in range(shipped.scenes[1]):
        game.clock = tick
        painter.frame(game, 1)
    assert painter.picture_cache_size() == len(opening.PICTURES) + len(shipped.roll_call)


def test_arts_and_pictures_in_one_layer_both_paint(edition, shipped):                          # 최종 검토 중요 2
    """한 층에 일러스트(Art)와 그림(Picture)이 함께 있어도 둘 다 칠한다(그림 찾는 함수를 일러스트가 가리지 않는다)."""
    painter = render.GamePainter(edition, shipped)
    image = QImage(VIEW_W * 2, VIEW_H * 2, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("#000000"))
    draw = QPainter(image)
    try:
        layer = hud.Layout((), (), (), arts=(hud.Art(0, 0, 100, 120, "climate"),),
                           pictures=(hud.Picture(120, 20, 100, 60, "hall"),))
        render.paint_layers(draw, [layer], 2, painter.atlases, painter.art, painter.picture)
    finally:
        draw.end()
    pixels = rgb(image)
    assert pixels[:, :200].any() and pixels[40:160, 240:440].any()


# ── 진화 보스(진화 보스 계획 과제 6, 검토 초점 4) ──

@pytest.mark.parametrize("anim", ["idle", "stand_main_heavy", "jump"])
def test_bosses_at_the_wall_stay_on_screen(edition, anim):
    """46칸 보스가 양쪽 벽에 붙어 서기·서서 X·점프를 해도 몸 그림의 불투명 칸이 화면(224칸) 안이다(허용 0)."""
    from ministry_fighter.match import WALL
    from ministry_fighter.view_math import STAGE_W, camera_x
    for ident, character in edition.bosses.items():
        atlas = render.Atlas(character.sheet)
        for x, other, facing in ((WALL, WALL + 70, 1), (STAGE_W - WALL, STAGE_W - WALL - 70, -1)):
            camera = camera_x(x * 16, other * 16)
            origin_x, _origin_y = atlas.origin(facing)
            for index in range(len(character.sheet.animations[anim])):
                alpha = _alpha(atlas, anim, index, facing)
                columns = np.flatnonzero(alpha.any(axis=0))
                left = x - camera - origin_x + columns.min()
                right = x - camera - origin_x + columns.max()
                assert 0 <= left and right < VIEW_W, (ident, anim, index, facing, left, right)


def test_boss_figures_fit_the_versus_screens(edition):
    """6·7회전 대진 소개에서 보스 몸 그림이 화면 안이고 위쪽 대진 이름 판(y 3~21)을 덮지 않는다."""
    from ministry_fighter import screens
    from ministry_fighter.flow import Game
    from ministry_fighter.progress import Progress
    from ministry_fighter.tournament import Tournament
    from tools.dev_ministry_fighter_balance import SeededDice
    mine = ("climate", "defense", "climate")
    rivals = (("defense", "climate", "defense"),) * 5 + (("boss_finance",), ("boss_budget",))
    for stage in (5, 6):
        game = Game(edition, Progress(tournament=Tournament(mine, rivals, stage)), dice=SeededDice(1))
        game.key_down("main_light")
        game.key_up("main_light")
        assert game.mode == "versus"
        bosses = [figure for layout in screens.layers(game) for figure in layout.figures
                  if figure.character_id.startswith("boss_")]
        assert len(bosses) == 1
        for figure in bosses:
            atlas = render.Atlas(edition.fighters[figure.character_id].sheet)
            alpha = _alpha(atlas, figure.anim, figure.frame, figure.facing)
            origin_x, origin_y = atlas.origin(figure.facing)
            rows, columns = np.flatnonzero(alpha.any(axis=1)), np.flatnonzero(alpha.any(axis=0))
            assert 21 < figure.y - origin_y + rows.min() and figure.y - origin_y + rows.max() < VIEW_H, stage
            assert 0 <= figure.x - origin_x + columns.min() and figure.x - origin_x + columns.max() < VIEW_W


# ── 진화 장면(계획 과제 7) ──

def _evolution_game(edition, shipped, stage: int = 4):
    from ministry_fighter.flow import RESULT_DELAY, Game
    from ministry_fighter.progress import Progress
    from ministry_fighter.tournament import Tournament
    from tools.dev_ministry_fighter_balance import SeededDice
    teams = (("defense", "climate", "defense"),) * 5 + (("boss_finance",), ("boss_budget",))
    game = Game(edition, Progress(tournament=Tournament(("climate", "defense", "climate"), teams, stage)),
                dice=SeededDice(1), opening=shipped)
    game.key_down("main_light")                                  # 제목: 이어 하기
    game.key_up("main_light")
    for _ in range(5000):
        if game.mode == "fight" and game.match.phase == "fight":
            game.match.fighters[1].health = 0
        if game.mode == "result":
            break
        game.tick()
    for _ in range(RESULT_DELAY):
        game.tick()
    game.key_down("main_light")
    game.key_up("main_light")
    assert game.mode == "evolve"
    return game


def test_evolution_frames_flash_at_most_three_times_a_second(edition, shipped):
    """실제로 그린 화면의 평균 휘도로 센다(번쩍 덮개에 burst 그림의 밝기도 더해진다)."""
    from ministry_fighter import evolution
    from test_ministry_fighter_evolution import _swings
    painter, game = render.GamePainter(edition, shipped), _evolution_game(edition, shipped)
    light = []
    for clock in range(evolution.LENGTH):
        game.clock = clock
        light.append(_relative_luminance(painter.frame(game, 1)))
    marks = _swings(light)
    worst = max(sum(1 for mark in marks if start <= mark < start + 60) for start in range(evolution.LENGTH - 60))
    assert marks and worst // 2 <= 3, marks


def test_evolution_draws_within_a_tick_at_zoom_six(edition, shipped):
    """진화 장면의 그림 넷은 장면 첫 틱들에 한 장씩 미리 읽고(오프닝처럼), 가장 무거운 틱(진화 일러스트·burst·번쩍이
    처음 함께 나오는 틱)을 배율 6에서 16ms 안에 그린다(세 번 중 가장 빠른 값). 장면을 떠나면 그림을 버린다."""
    import time
    from ministry_fighter import evolution
    painter, game = render.GamePainter(edition, shipped), _evolution_game(edition, shipped)
    before = painter.picture_cache_size()
    for clock in range(len(evolution.pictures(edition, "boss_finance"))):
        game.clock = clock
        painter.frame(game, 6)
    assert painter.picture_cache_size() == before + 4
    game.clock = evolution.part_start("boss")
    spent = []
    for _ in range(3):
        start = time.perf_counter()
        painter.frame(game, 6)
        spent.append((time.perf_counter() - start) * 1000)
    assert min(spent) < 16, spent
    while game.mode == "evolve":                                   # 장면 끝까지(시계는 보스 차례에서 시작)
        game.tick()
    assert game.mode == "versus"
    painter.frame(game, 2)
    assert painter.picture_cache_size() <= len(render.KEEP_AFTER_OPENING)   # 제목 로고 둘·바탕·띠만 남긴다


def test_a_boss_bout_draws_every_screen(edition, shipped):
    """3:1 보스전의 대진 소개·겨루기·멈춤·기술표·결과를 앱 그리기로 그린다(보스 쪽 팀 표가 한 칸이라 상태 표시가 멈췄다,
    과제 10 녹화에서 찾음)."""
    from ministry_fighter import evolution
    painter, game = render.GamePainter(edition, shipped), _evolution_game(edition, shipped)
    for _ in range(evolution.LENGTH):
        game.tick()
    seen = []
    for _ in range(400):
        painter.frame(game, 1)
        seen.append(game.mode)
        if game.mode == "fight" and game.match.phase == "fight":
            break
        game.tick()
    game.key_down("menu")
    game.key_up("menu")
    painter.frame(game, 1)
    seen.append(game.mode)
    game.mode = "movelist"
    painter.frame(game, 1)
    game.mode = "paused"
    game.key_down("menu")
    game.key_up("menu")
    for _ in range(5000):
        if game.mode == "result":
            break
        if game.mode == "fight" and game.match.phase == "fight":
            game.match.fighters[1].health = 0
        game.tick()
    painter.frame(game, 1)
    seen.append(game.mode)
    assert {"versus", "fight", "paused", "result"} <= set(seen)



def _boss_result(edition, stage: int, outcome: str):
    """보스 회전(stage 5·6) 겨루기를 outcome(win·loss·draw)으로 끝낸 결과 화면의 게임."""
    from ministry_fighter.flow import Game
    from ministry_fighter.progress import Progress
    from ministry_fighter.tournament import Tournament
    from tools.dev_ministry_fighter_balance import SeededDice
    rivals = (("defense", "climate", "defense"),) * 5 + (("boss_finance",), ("boss_budget",))
    game = Game(edition, Progress(tournament=Tournament(("climate", "defense", "climate"), rivals, stage)),
                dice=SeededDice(1))
    game.key_down("main_light")
    game.key_up("main_light")
    losers = {"win": (1,), "loss": (0,), "draw": (0, 1)}[outcome]
    for _ in range(9000):
        if game.mode in ("result", "champion"):
            break
        if game.mode == "fight" and game.match.phase == "fight":
            for side in losers:
                game.match.fighters[side].health = 0
        game.tick()
    for _ in range(60):
        game.tick()                                              # 결과 화면의 몸 그림이 자리 잡게
    return game


@pytest.mark.parametrize("stage", [5, 6])
@pytest.mark.parametrize("outcome", ["win", "loss", "draw"])
def test_boss_figures_fit_the_result_screens(edition, stage, outcome):
    """검토 초점 4(최종 검토 중요 2): 보스와 겨룬 결과 화면에서 보스 몸 그림이 화면 안이고 결과 판에 가리지 않는다
    (보스에게 진 화면은 거의 모든 사용자가 여러 번 본다). 7회전을 이기면 우승 화면이라 결과 화면이 없다. 판마다 양쪽이
    함께 쓰러지면(draw) 보스는 혼자라 내 둘째가 남아 겨루기를 이긴다."""
    from ministry_fighter import screens
    game = _boss_result(edition, stage, outcome)
    if game.mode == "champion":
        assert stage == 6 and outcome in ("win", "draw")
        return
    assert game.mode == "result"
    scene, panel = screens.layers(game)
    frames = [box for box in panel.boxes if (box.w, box.h) != (VIEW_W, VIEW_H)]
    left, top = min(box.x for box in frames), min(box.y for box in frames)
    right, bottom = max(box.x + box.w for box in frames), max(box.y + box.h for box in frames)
    bosses = [figure for figure in scene.figures if figure.character_id.startswith("boss_")]
    assert len(bosses) == 1
    for figure in bosses:
        atlas = render.Atlas(edition.fighters[figure.character_id].sheet)
        alpha = _alpha(atlas, figure.anim, figure.frame, figure.facing)
        origin_x, origin_y = atlas.origin(figure.facing)
        rows, columns = np.flatnonzero(alpha.any(axis=1)), np.flatnonzero(alpha.any(axis=0))
        y0, y1 = figure.y - origin_y + rows.min(), figure.y - origin_y + rows.max()
        x0, x1 = figure.x - origin_x + columns.min(), figure.x - origin_x + columns.max()
        assert 0 <= y0 and y1 < VIEW_H and 0 <= x0 and x1 < VIEW_W, (figure, x0, x1, y0, y1)
        assert x1 < left or x0 >= right or y0 >= bottom or y1 < top, (figure, (x0, x1, y0, y1), (left, right, top, bottom))


# ── 게임 글꼴 Neo둥근모(엔딩 설계 9절) ──
from tests.test_ministry_fighter_view_math import GLYPH_TABLE  # noqa: E402


def _painted_box(text: hud.Text, k: int) -> tuple | None:
    """검은 바탕에 흰 글자를 그려 칠한 화소의 경계 상자 (x0, y0, x1, y1)(끝 포함). 아무것도 안 칠했으면 None."""
    image = QImage(VIEW_W * k, VIEW_H * k, QImage.Format_RGB32)
    image.fill(QColor("#000000"))
    canvas = QPainter(image)
    try:
        render.draw_text(canvas, text, k)
    finally:
        canvas.end()
    lit = rgb(image).sum(axis=2) > 0
    rows, columns = np.flatnonzero(lit.any(axis=1)), np.flatnonzero(lit.any(axis=0))
    if not len(rows):
        return None
    return columns.min(), rows.min(), columns.max(), rows.max()


def test_game_text_uses_neodgm_at_multiples_of_16(qapp):
    family = render.game_family()
    assert family is not None
    for (px, k), size in GLYPH_TABLE:
        if size is None:
            continue
        font = render.text_font(hud.Text(0, 0, "가", px), k)
        assert font.families()[0] == family and font.pixelSize() % 16 == 0 and not font.bold(), (px, k)
        assert font.pixelSize() == size


def test_pixel_text_has_no_soft_edges(qapp):
    """안티에일리어싱을 끄면 흰 글자를 검은 바탕에 그린 그림의 색이 검정·흰색 둘뿐이다."""
    image = QImage(VIEW_W * 3, VIEW_H * 3, QImage.Format_RGB32)
    image.fill(QColor("#000000"))
    canvas = QPainter(image)
    try:
        render.draw_text(canvas, hud.Text(2, 2, "가나A", 5, color=hud.WHITE, outline=None), 3)
    finally:
        canvas.end()
    colours = {tuple(value) for value in rgb(image).reshape(-1, 3)}
    assert colours == {(0, 0, 0), color(hud.WHITE)}


def test_tiny_scales_fall_back_to_the_system_font(qapp):
    for k in (1, 2):
        assert render.text_font(hud.Text(0, 0, "가", 5), k).families()[0] == "Malgun Gothic"


def test_a_missing_font_falls_back_once(qapp, monkeypatch, caplog, tmp_path):
    monkeypatch.setattr(content, "font_file", lambda: tmp_path / "없는" / "neodgm.ttf")
    render.reset_game_family()
    try:
        with caplog.at_level("ERROR", logger="app_error"):
            assert render.game_family() is None
            assert render.game_family() is None
        assert render.text_font(hud.Text(0, 0, "가", 5), 3).families()[0] == "Malgun Gothic"
        assert [record.getMessage() for record in caplog.records].count("정부대전 글꼴을 읽지 못했습니다") == 1
    finally:
        render.reset_game_family()


@pytest.mark.parametrize("k", [3, 5])
@pytest.mark.parametrize("align", ["left", "center", "right"])
def test_text_rect_matches_where_draw_text_paints(qapp, k, align):
    text = hud.Text(112, 40, "정부대전 2026 기후부", 6, align=align, color=hud.WHITE, outline=hud.INK)
    x, y, w, h = render.text_rect(text, k)
    x0, y0, x1, y1 = _painted_box(text, k)
    assert x <= x0 and y <= y0 and x1 < x + w and y1 < y + h, ((x, y, w, h), (x0, y0, x1, y1))


def _strings(value):
    """값 안의 모든 글(str, 그리고 tuple·list·set·dict 안의 str을 끝까지)."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            yield from _strings(item)


def test_every_game_string_is_in_the_font(qapp):
    """labels·hud의 글과 연도판 자료(json)의 글자가 모두 Neo둥근모에 있다(없으면 FALLBACK_OK에 까닭과 함께)."""
    import json
    from PySide6.QtGui import QRawFont
    from ministry_fighter import labels
    raw = QRawFont(str(content.font_file()), 16)            # QFontMetrics.inFontUcs4는 대신 그리는 글꼴까지 본다
    assert raw.isValid() and raw.familyName() == render.game_family()
    texts = [text for module in (labels, hud) for name, value in vars(module).items()
             if not name.startswith("_") for text in _strings(value)]
    for path in sorted((DATA / "2026").rglob("*.json")):
        with open(path, encoding="utf-8") as handle:
            texts += list(_strings(json.load(handle)))
    missing = sorted({letter for text in texts for letter in text if not raw.supportsCharacter(ord(letter))}
                     - render.FALLBACK_OK)
    assert not missing, " ".join(f"{letter}(U+{ord(letter):04X})" for letter in missing)


# ── 엔딩 장면 그리기(엔딩 계획 과제 8) ──

@pytest.fixture(scope="module")
def shipped_ending(edition, shipped):
    from ministry_fighter import ending
    return ending.load_ending(DATA, edition, shipped.roll_call)


def _ending_game(edition, shipped, shipped_ending, captain="climate"):
    from ministry_fighter.flow import Game
    game = Game(edition, opening=shipped, ending=shipped_ending)
    game.ending_captain = captain
    game._go("ending")
    return game


def test_ending_has_no_white_flash(edition, shipped, shipped_ending):
    painter, game = render.GamePainter(edition, shipped, shipped_ending), _ending_game(edition, shipped, shipped_ending)
    light = []
    for tick in range(shipped_ending.length):
        game.clock = tick
        light.append(_relative_luminance(painter.frame(game, 1)))
    marks = _transitions(light)
    worst = max(sum(1 for mark in marks if start <= mark < start + 60) for start in range(shipped_ending.length - 60))
    assert worst <= 6, worst


def _ending_lines(shipped_ending) -> list:
    """한 줄로 보이는 모든 글: 대사는 말하는 사람 약칭을 앞에, 크레딧은 '역할 · 이름'."""
    lines = []
    for key in shipped_ending.lines:
        for line in shipped_ending.lines[key]:
            who = shipped_ending.names[line.who][0] + " " if line.who else ""
            lines.append(who + line.text)
    for captain in shipped_ending.captains.values():
        lines.extend(captain.lines)
    lines.extend(f"{role} · {name}" for role, name in shipped_ending.credits)
    if shipped_ending.teaser is not None:                                          # 크레딧 중간 2027 예고
        lines.append(f"{shipped_ending.teaser.who} {shipped_ending.teaser.text}")
    return lines + list(shipped_ending.farewell)


def test_every_ending_line_fits_at_scales_3_to_6(edition, shipped, shipped_ending):
    from ministry_fighter import ending_scenes
    for k in (3, 4, 5, 6):
        for words in _ending_lines(shipped_ending):
            _, _, width, _ = render.text_rect(hud.Text(VIEW_W // 2, 100, words, ending_scenes.TEXT_PX, "center"), k)
            assert width <= (VIEW_W - 8) * k, (k, words)
        for captain in ("climate", "labor"):
            for number in range(5):
                for start, end in ending_scenes.slots(shipped_ending, number):
                    shot = ending_scenes.scene(shipped_ending, edition, captain, (start + end) // 2)
                    for text in (t for layout in shot.layers for t in layout.texts):
                        x, _, width, _ = render.text_rect(text, k)
                        assert 0 <= x and x + width <= VIEW_W * k, (k, text.text)


def test_ending_pictures_are_dropped_after_the_ending(edition, shipped, shipped_ending):
    painter, game = render.GamePainter(edition, shipped, shipped_ending), _ending_game(edition, shipped, shipped_ending)
    for tick in range(4):                                                          # 첫 틱들에 장면 그림(넷과 예고)을 미리 읽는다
        game.clock = tick
        painter.frame(game, 1)
    assert painter.picture_cache_size() >= 4
    for tick in list(range(4, shipped_ending.length, 97)) + [shipped_ending.length - 1]:
        game.clock = tick
        painter.frame(game, 2)
    assert painter.picture_cache_size() > 2
    game._go("title")
    painter.frame(game, 2)
    assert painter.picture_cache_size() == 4                                      # 제목 화면 로고 둘·바탕·띠만


def test_ending_frame_paints_the_scene_picture(edition, shipped, shipped_ending):
    painter, game = render.GamePainter(edition, shipped, shipped_ending), _ending_game(edition, shipped, shipped_ending)
    game.clock = 1000                                                              # 장면 ② 노을
    dusk = painter.frame(game, 2)
    game.clock = 1800                                                              # 장면 ③ 겨울밤
    night = painter.frame(game, 2)
    assert (dusk.width(), dusk.height()) == (VIEW_W * 2, VIEW_H * 2)
    assert np.abs(rgb(dusk).astype(int) - rgb(night).astype(int)).mean() > 20       # 장면마다 제 그림이다


def test_ending_decodes_its_pictures_off_the_painting_thread(edition, shipped, shipped_ending):
    """엔딩 첫 틱에 장면 그림(넷과 예고 한 장)을 다른 스레드에서 풀기 시작한다: 1344×756 WebP 한 장을 푸는 데 20ms 남짓이라 그리는
    틱에 풀면 배율 6에서 16ms를 넘었다(2026-11-16 측정 28ms). 처음 쓰는 장면 ②는 9초 뒤다."""
    from ministry_fighter import ending_scenes
    painter, game = render.GamePainter(edition, shipped, shipped_ending), _ending_game(edition, shipped, shipped_ending)
    game.clock = 0
    painter.frame(game, 1)
    assert set(painter.loading()) == set(ending_scenes.pictures("climate"))
    game.clock = shipped_ending.scenes[1] + 100                                    # 장면 ②에서 받아 쓴다
    painter.frame(game, 1)
    assert "ending:dusk" not in painter.loading() and painter.picture("ending:dusk") is not None


def _rows(texts) -> dict:
    """같은 y의 글을 한 줄로 묶는다(대사 줄은 말한 사람 이름과 대사가 한 줄이다)."""
    rows = {}
    for text in texts:
        rows.setdefault(text.y, []).append(text)
    return rows


def _centred(row, k) -> tuple:
    rects = [render.text_rect(text, k) for text in row]
    left, right = min(x for x, _, _, _ in rects), max(x + w for x, _, w, _ in rects)
    return left, VIEW_W * k - right


@pytest.mark.parametrize("k", (3, 4, 5, 6, 7, 8))
def test_ending_lines_sit_in_the_middle_at_every_scale(edition, shipped, shipped_ending, k):
    """글 띠의 줄(말한 사람 + 대사)과 크레딧 줄(역할 + 이름)은 어느 배율에서도 화면 가운데(좌우 여백 차 1.5도트 안)에
    있고 화면 안이다. 판 짜기 어림으로 둘을 나눠 놓으면 배율 4에서 30도트 치우치고 배율 7에서 잘렸다."""
    from ministry_fighter import ending, ending_scenes
    problems = []
    for number in range(len(ending.SCENE_KEYS) - 1):          # 크레딧 앞 장면 모두(내민 손 2026-11-27)
        for start, end in ending_scenes.slots(shipped_ending, number):
            shot = ending_scenes.scene(shipped_ending, edition, "climate", (start + end) // 2, sizes=shipped.sizes)
            band = [t for layout in shot.layers for t in layout.texts if t.y >= ending_scenes.BAND_Y]
            for y, row in _rows(band).items():
                left, right = _centred(row, k)
                if left < 0 or right < 0 or abs(left - right) > 1.5 * k:
                    problems.append((number, y, [t.text for t in row], left, right))
    credits = shipped_ending.scenes[-1]
    shot = ending_scenes.scene(shipped_ending, edition, "climate", credits + 60, motion=False, sizes=shipped.sizes)
    for y, row in _rows(t for layout in shot.layers for t in layout.texts).items():
        left, right = _centred(row, k)
        if left < 0 or right < 0 or abs(left - right) > 1.5 * k:
            problems.append(("credits", y, [t.text for t in row], left, right))
    teaser = ending_scenes.scene(shipped_ending, edition, "climate", shipped_ending.teaser_span()[0] + 300,
                                 sizes=shipped.sizes)                              # 예고 글 띠(떨림 없는 틱)
    band = [t for layout in teaser.layers for t in layout.texts if t.y >= ending_scenes.BAND_Y]
    assert band, "예고 글 띠가 없습니다"
    for y, row in _rows(band).items():
        left, right = _centred(row, k)
        if left < 0 or right < 0 or abs(left - right) > 1.5 * k:
            problems.append(("teaser", y, [t.text for t in row], left, right))
    card = ending_scenes.scene(shipped_ending, edition, "climate", shipped_ending.teaser_span()[0] + 1110,
                               sizes=shipped.sizes)                                # 예고 끝 '돌아온다' 두 줄
    lines = [t for layout in card.layers for t in layout.texts]
    assert len(lines) == 2, "예고 끝 두 줄이 없습니다"
    for y, row in _rows(lines).items():
        left, right = _centred(row, k)
        if left < 0 or right < 0 or abs(left - right) > 1.5 * k:
            problems.append(("card", y, [t.text for t in row], left, right))
    assert not problems, "\n".join(map(str, problems))


def test_teaser_frames_are_dark_then_show_the_picture(edition, shipped, shipped_ending):
    """크레딧 중간 2027 예고(계획 2026-11-19 과제 2): 암전 장은 검고, 그림 장에는 예고 그림이 실제로 칠해진다."""
    painter, game = render.GamePainter(edition, shipped, shipped_ending), _ending_game(edition, shipped, shipped_ending)
    start, _ = shipped_ending.teaser_span()
    game.clock = start + 165                                                       # 아직 풀고 있으면 picture()가 기다린다
    assert rgb(painter.frame(game, 1)).mean() < 3
    game.clock = start + 520
    assert rgb(painter.frame(game, 1)).mean() > 10
    game.clock = start + 1110                                                      # 검은 화면에 '돌아온다' 두 줄만
    frame = rgb(painter.frame(game, 1))
    assert frame.mean() < 10 and frame.max() > 150


def test_gallery_replays_keep_one_captain_picture(edition, shipped, shipped_ending):
    """엔딩 모음에서 주장을 바꿔 다시 볼 때 앞 주장의 그림을 버린다(엔딩 설계 8절: 공통 셋과 주장 한 장)."""
    painter, game = render.GamePainter(edition, shipped, shipped_ending), _ending_game(edition, shipped, shipped_ending)
    sizes = []
    for captain in ("climate", "defense", "budget"):
        game._go("endings")
        painter.frame(game, 1)
        game.ending_captain = captain
        game._go("ending", clock=2200)                                             # 장면 ④ 주장 장면
        painter.frame(game, 1)
        sizes.append(painter.picture_cache_size())
    assert sizes[0] == sizes[1] == sizes[2], sizes


# ── 시작·결과 그림을 보간 없이 그린다(손질 1묶음 과제 4) ──
def _won(edition, ticks: int = 0) -> Match:
    """왼쪽이 KO로 이긴 1대1 판, 끝난 뒤 ticks틱."""
    climate = edition.characters["climate"]
    match = Match(climate, climate, intro=False)
    match.fighters[1].health = 0
    for _ in range(1 + ticks):
        match.step(InputFrame(), InputFrame())
    assert match.phase == "over"
    return match


def _banner_pixels(name: str) -> np.ndarray:
    from PIL import Image
    return np.array(Image.open(DATA / "banners" / f"{name}.png").convert("RGBA"))


@pytest.mark.parametrize("k", [2, 3, 5, 6])
def test_overlay_banner_is_crisp_at_every_scale(painter, edition, k):
    match = _won(edition, hud.STAMP_DELAY + hud.STAMP_LAND)
    image = render.upscale(painter.paint(match), k)
    canvas = QPainter(image)
    try:
        painter.overlay(canvas, match, k)
    finally:
        canvas.end()
    pictures = hud.Hud().layout(match).pictures
    assert [picture.name for picture in pictures] == ["banner:victory", "banner:stamp_approve"]
    for picture in pictures:
        assert 0 <= picture.x * k and picture.y * k >= 0, picture
        assert (picture.x + picture.w) * k <= VIEW_W * k and (picture.y + picture.h) * k <= VIEW_H * k, picture
    banner, seal, drawn = pictures[0], pictures[1], rgb(image)
    source = _banner_pixels("victory")
    left, top = round(banner.x * k), round(banner.y * k)
    solid = np.argwhere(source[:, :, 3] == 255)
    # 도장이 큰 글자 오른쪽 끝에 겹쳐 찍힌다(2026-11-18): 도장 상자 밖의 글자 화소만 본다
    solid = [(sy, sx) for sy, sx in solid if not (seal.x <= banner.x + sx < seal.x + seal.w
                                                  and seal.y <= banner.y + sy < seal.y + seal.h)]
    assert len(solid) > 100
    for sy, sx in solid:                                 # 불투명한 화소마다 k×k 칸 전체가 그 색(보간한 중간색 없음)
        block = drawn[top + sy * k: top + (sy + 1) * k, left + sx * k: left + (sx + 1) * k]
        assert (block == source[sy, sx, :3]).all(), (k, sy, sx)


def test_hud_boxes_keep_their_alpha(painter, edition):
    match = _won(edition)
    dimmed = rgb(painter.paint(match))[100, 112]          # 띠 밖 바닥(y 100): 결과 때 가라앉힌다
    plain = rgb(painter.paint(match, final=False))[100, 112]
    assert tuple(dimmed) != tuple(plain) and tuple(dimmed) != color(hud.INK)
    assert dimmed.astype(int).sum() < plain.astype(int).sum()     # uint8 그대로 더하면 256에서 넘친다


def test_pause_menu_is_painted_over_banners(edition):
    from ministry_fighter.flow import Game
    from ministry_fighter.progress import Progress
    game = Game(edition, Progress(home="none"))
    game.free_match("climate", "defense")
    while game.match.tick < hud.READY_FROM:
        game.tick()
    assert [picture.name for picture in hud.Hud().layout(game.match).pictures] == ["banner:ready"]
    painter = render.GamePainter(edition)
    fighting = rgb(painter.frame(game, 3))
    game.key_down("menu")
    game.key_up("menu")
    assert game.mode == "paused"
    paused = rgb(painter.frame(game, 3))
    source = _banner_pixels("ready")
    sy, sx = np.unravel_index(np.argmax(np.where(source[:, :, 3] == 255, source[:, :, :3].astype(int).sum(axis=2), -1)),
                              source.shape[:2])          # 가장 밝은 불투명 화소
    y, x = round(hud.BANNER_Y * 3) + sy * 3 + 1, round((VIEW_W / 2 - hud.BANNER_SIZES["ready"][0] / 2) * 3) + sx * 3 + 1
    assert tuple(fighting[y, x]) == tuple(source[sy, sx, :3])          # 겨루는 화면: READY가 그대로
    assert paused[y, x].astype(int).sum() < fighting[y, x].astype(int).sum()   # 멈춤: 멈춤 층의 가라앉힘이 READY 위에


def test_missing_banner_file_leaves_the_picture_empty(edition, monkeypatch, tmp_path):
    monkeypatch.setattr(render.content, "data_folder", lambda: tmp_path)
    scene = render.ScenePainter(edition)
    assert scene.banner("banner:victory") is None
    match = _won(edition, hud.STAMP_DELAY + hud.STAMP_LAND)
    base = render.upscale(scene.paint(match), 3)
    image = base.copy()
    canvas = QPainter(image)
    try:
        scene.overlay(canvas, match, 3)
    finally:
        canvas.end()
    banner = hud.Hud().layout(match).pictures[0]
    rows = slice(round(banner.y * 3), round((banner.y + banner.h) * 3))
    columns = slice(round(banner.x * 3), round((banner.x + banner.w) * 3))
    assert (rgb(image)[rows, columns] == rgb(base)[rows, columns]).all()   # 그림 자리는 비어 있다(글자는 그 아래)


# ── 대전 얼굴 칸을 일러스트 얼굴로(손질 3묶음, 사용자 2026-11-18 A '얼굴 꽉') ──
FACE_BOX = (4, 4, 21, 21)                                # 왼쪽 얼굴 칸(도트), 오른쪽은 VIEW_W - 4 - 21


def _faces_painted(scene, match, k: int = 3) -> np.ndarray:
    image = render.upscale(scene.paint(match), k)
    canvas = QPainter(image)
    try:
        scene.overlay(canvas, match, k)
    finally:
        canvas.end()
    return rgb(image)


def _cell(pixels: np.ndarray, left: int, k: int = 3) -> np.ndarray:
    x, y, w, h = FACE_BOX
    return pixels[y * k:(y + h) * k, left * k:(left + w) * k].astype(int)


def test_fight_screen_face_cells_show_the_illustrated_face(edition, monkeypatch, tmp_path):
    climate = edition.characters["climate"]
    match = Match(climate, climate, intro=False)
    with_faces = _faces_painted(render.ScenePainter(edition), match)
    monkeypatch.setattr(render.content, "data_folder", lambda: tmp_path)          # 얼굴 그림이 없으면
    dots = _faces_painted(render.ScenePainter(edition), match)
    left, right = _cell(with_faces, 4), _cell(with_faces, VIEW_W - 4 - 21)
    assert np.abs(left - _cell(dots, 4)).mean() > 20                               # 도트 얼굴과 다른 그림
    assert np.abs(left - right[:, ::-1]).mean() < 3                                # 오른쪽은 왼쪽의 거울(마주 본다)


def test_missing_face_keeps_the_dot_face(edition, monkeypatch, tmp_path):
    climate = edition.characters["climate"]
    match = Match(climate, climate, intro=False)
    real = render.ScenePainter(edition)
    assert real.face("climate") is not None
    bare = rgb(render.upscale(real.paint(match), 1))[4:25, 4:25]
    assert {tuple(pixel) for row in bare for pixel in row} <= {color(hud.FACE_BG), color(hud.FACE_BG_TOP)}   # 도트는 안 그린다
    monkeypatch.setattr(render.content, "data_folder", lambda: tmp_path)
    plain = render.ScenePainter(edition)
    assert plain.face("climate") is None
    dotted = rgb(plain.paint(match))[4:25, 4:25]
    assert len({tuple(pixel) for row in dotted for pixel in row}) > 4               # 도트 얼굴이 그대로


# ── 128픽셀 새 시트(HdAtlas, 기후부 시험 교체 2026-11-18) ──
@pytest.mark.parametrize("k", [3, 4, 5, 6])
def test_hd_feet_land_on_the_ground_line(edition, k):
    atlas = render.HdAtlas(edition.characters["climate"].sheet_hd)
    alpha = rgba_alpha(atlas.frame("idle", 0, 1, k))
    _left, top = atlas.place(100, GROUND_Y, 1, k)
    lowest = int(np.flatnonzero(alpha.any(axis=1))[-1])
    assert abs(top + lowest - (GROUND_Y * k - 1)) <= 1


def test_hd_frame_is_one_to_one_at_three_and_two_by_two_at_six(edition):
    atlas = render.HdAtlas(edition.characters["climate"].sheet_hd)
    small, big = rgb(atlas.frame("idle", 0, 1, 3)), rgb(atlas.frame("idle", 0, 1, 6))
    assert small.shape[:2] == (208, 256) and big.shape[:2] == (416, 512)
    assert np.array_equal(big[::2, ::2], small) and np.array_equal(big[1::2, 1::2], small)


def test_hd_left_facing_is_the_mirror(edition):
    atlas = render.HdAtlas(edition.characters["climate"].sheet_hd)
    assert np.array_equal(rgb(atlas.frame("idle", 0, -1, 3)), rgb(atlas.frame("idle", 0, 1, 3))[:, ::-1])
    assert atlas.place(100, GROUND_Y, -1, 3) == (100 * 3 - (256 - 3 - 128), GROUND_Y * 3 - 184)   # 0.67칸 고침


def test_hd_sheet_is_read_on_first_use(edition):
    atlas = render.HdAtlas(edition.characters["climate"].sheet_hd)
    assert not atlas.loaded
    atlas.frame("idle", 0, 1, 3)
    assert atlas.loaded


# ── 키운 화면에서 그리는 대전 장면(paint_scaled, 기후부 시험 교체 2026-11-18) ──
def _ground(width: int, height: int) -> QImage:
    image = QImage(width, height, QImage.Format_RGB32)
    image.fill(QColor(*GROUND))
    return image


def _with_painter(image: QImage, draw) -> None:
    brush = QPainter(image)
    try:
        draw(brush)
    finally:
        brush.end()


def only_climate_hd(edition):
    """기후부만 새 시트가 있는 판(2026-11-18부터 다른 캐릭터도 새 시트를 받으므로 옛 도트 상대를 직접 만든다)."""
    from dataclasses import replace

    def strip(group: dict) -> dict:
        return {ident: c if ident == "climate" else replace(c, sheet_hd=None) for ident, c in group.items()}

    return replace(edition, characters=strip(edition.characters), bosses=strip(edition.bosses))


def _climate_and_defense(edition) -> Match:
    return Match(edition.characters["climate"], edition.characters["defense"], intro=False)


def test_only_climate_hd_leaves_defense_on_dots(edition):
    trimmed = only_climate_hd(edition)
    assert [ident for ident, c in trimmed.fighters.items() if c.sheet_hd is not None] == ["climate"]


@pytest.mark.parametrize("k", [3, 6])
def test_paint_scaled_is_the_upscaled_scene_without_hd(painter, game, k):
    assert np.array_equal(rgb(painter.paint_scaled(game, k)), rgb(render.upscale(painter.paint(game), k)))


def test_hd_painter_leaves_matches_without_fine_sheets_alone(edition):
    edition = only_climate_hd(edition)
    game = Match(edition.characters["defense"], edition.characters["culture"], intro=False)
    hd = render.ScenePainter(edition, hd=True)
    assert np.array_equal(rgb(hd.paint_scaled(game, 4)), rgb(render.ScenePainter(edition).paint_scaled(game, 4)))
    assert not hd.hd_atlas("climate").loaded                         # 기후부가 없는 판은 새 시트를 펼치지 않는다
    assert render.ScenePainter(edition).hd_atlas("climate") is None   # hd를 켜지 않으면 없다
    assert hd.hd_atlas("defense") is None                             # 새 시트가 없는 캐릭터


def test_hd_climate_is_drawn_from_the_fine_sheet_and_defense_is_unchanged(edition):
    edition = only_climate_hd(edition)
    game = _climate_and_defense(edition)
    hd, old = render.ScenePainter(edition, hd=True), render.ScenePainter(edition)
    new, before = rgb(hd.paint_scaled(game, 3)), rgb(old.paint_scaled(game, 3))
    fighter = game.fighters[0]
    atlas = hd.hd_atlas("climate")
    frame = atlas.frame(fighter.anim, fighter.anim_frame, fighter.facing, 3)
    left, top = atlas.place(render.screen_x(game, fighter.x), GROUND_Y - fighter.y // SUB, fighter.facing, 3)
    solid = rgba_alpha(frame) == 255
    drawn = new[top:top + frame.height(), left:left + frame.width()]
    assert np.array_equal(drawn[solid], rgb(frame)[solid])
    assert not np.array_equal(new, before)
    mid = (render.screen_x(game, game.fighters[0].x) + render.screen_x(game, game.fighters[1].x)) * 3 // 2
    assert np.array_equal(new[HUD_ROWS * 3:, mid:], before[HUD_ROWS * 3:, mid:])   # 국방부 쪽 절반(상태 표시 아래)


def test_health_bar_stays_above_a_jumping_hd_fighter(edition):
    game = _climate_and_defense(edition)
    fighter = game.fighters[0]
    fighter.y = 70 * SUB                                             # 머리가 체력 줄 위로 올라간다
    scene = render.ScenePainter(edition, hd=True)
    image = rgb(scene.paint_scaled(game, 3))
    atlas = scene.hd_atlas("climate")
    left, top = atlas.place(render.screen_x(game, fighter.x), GROUND_Y - fighter.y // SUB, fighter.facing, 3)
    row = hud.BAR_Y * 3 + 1
    body = np.flatnonzero(rgba_alpha(atlas.frame(fighter.anim, fighter.anim_frame, fighter.facing, 3))[row - top]) + left
    under_bar = body[(body >= hud.BAR_X * 3) & (body < (hud.BAR_X + hud.BAR_W) * 3)]
    assert under_bar.size > 20                                       # 몸이 정말 체력 줄 자리에 있다
    assert np.all(image[row, under_bar] == color(hud.BAR_LIGHT))


def test_hd_climate_wades_like_the_dot_climate(qapp, wet_and_dry):
    game = _climate_and_defense(wet_and_dry)
    scene = render.ScenePainter(wet_and_dry, hd=True)
    wet, dry = rgb(scene.paint_scaled(game, 6, arena="wet")), rgb(scene.paint_scaled(game, 6, arena="dry"))
    surface = (GROUND_Y - 4) * 6
    x = render.screen_x(game, game.fighters[0].x) * 6
    assert np.array_equal(wet[HUD_ROWS * 6:surface - 6, x - 90:x + 90], dry[HUD_ROWS * 6:surface - 6, x - 90:x + 90])
    assert np.any(np.all(wet[surface + 6:GROUND_Y * 6, x - 90:x + 90] == color(WATER), axis=2))
    assert np.any(np.all(wet[surface:surface + 6, x - 120:x + 120] == color(RIPPLE), axis=2))


def test_a_jumping_hd_climate_is_not_tinted(qapp, wet_and_dry):
    game = _climate_and_defense(wet_and_dry)
    game.fighters[0].y = 30 * SUB
    scene = render.ScenePainter(wet_and_dry, hd=True)
    x = render.screen_x(game, game.fighters[0].x) * 6
    wet = rgb(scene.paint_scaled(game, 6, arena="wet"))[:, x - 90:x + 90]
    assert not np.any(np.all(wet == color(WATER), axis=2)) and not np.any(np.all(wet == color(RIPPLE), axis=2))


@pytest.mark.parametrize("k", [3, 6])
def test_wade_in_screen_pixels_matches_the_upscaled_dot_wade(qapp, wet_and_dry, k):
    """unit=k로 키운 화면에 그린 옛 도트 잠기기 = 도트 판에 그린 잠기기를 k배 한 것."""
    wade = wet_and_dry.arenas["wet"].wade
    atlas = render.Atlas(wet_and_dry.characters["defense"].sheet)
    left, top = 100, GROUND_Y - atlas.sheet.origin[1]
    small = _ground(VIEW_W, VIEW_H)
    big = _ground(VIEW_W * k, VIEW_H * k)
    _with_painter(small, lambda p: render.wade_fighter(p, atlas.frame("idle", 0), left, top, wade, tick=10, motion=True))
    _with_painter(big, lambda p: render.wade_fighter(p, atlas.scaled("idle", 0, 1, k), left * k, top * k, wade,
                                                     tick=10, motion=True, unit=k))
    assert np.array_equal(rgb(big), rgb(render.upscale(small, k)))


def test_hd_match_does_not_keep_scaled_frames_of_the_dot_opponent(edition):
    """최종 검토 Important 1: 새 그림 판에서 옛 도트 상대를 그릴 때 키운 장을 쌓지 않는다(k=6 한 판에 국방부 50MB)."""
    edition = only_climate_hd(edition)
    game = _climate_and_defense(edition)
    scene = render.ScenePainter(edition, hd=True)
    for _tick in range(40):
        game.step(InputFrame(), InputFrame())
        scene.paint_scaled(game, 6)
    assert scene.atlases["defense"]._scaled == {}


# ── 기본값을 새 그림으로(2026-11-18 사용자 승인): 읽지 못하면 옛 도트, 판에 없는 시트 놓기, 왼쪽 볼 때 ──
def test_hd_falls_back_to_dots_when_the_fine_sheet_cannot_be_read(edition, tmp_path):
    from dataclasses import replace
    broken = tmp_path / "climate.png"
    broken.write_bytes(b"not a png")
    climate = edition.characters["climate"]
    damaged = replace(edition, characters={**edition.characters,
                                           "climate": replace(climate, sheet_hd=replace(climate.sheet_hd, path=broken))})
    game = Match(damaged.characters["climate"], damaged.characters["defense"], intro=False)
    hd = render.ScenePainter(only_climate_hd(damaged), hd=True)
    drawn = rgb(hd.paint_scaled(game, 3))
    assert np.array_equal(drawn, rgb(render.ScenePainter(damaged).paint_scaled(game, 3)))   # 못 읽으면 옛 도트
    assert hd.hd_atlas("climate") is None                                           # 다음 판부터 다시 읽지 않는다


def test_a_new_match_lets_go_of_the_fine_sheets_of_absent_fighters(edition):
    scene = render.ScenePainter(edition, hd=True)
    scene.paint_scaled(Match(edition.characters["climate"], edition.characters["defense"], intro=False), 3)
    assert scene.hd_atlas("climate").loaded and scene.hd_atlas("defense").loaded
    scene.paint_scaled(Match(edition.characters["budget"], edition.characters["defense"], intro=False), 3)
    assert not scene.hd_atlas("climate").loaded                                    # 판에 없는 캐릭터는 놓는다
    assert scene.hd_atlas("defense").loaded and scene.hd_atlas("budget").loaded


def test_hd_left_facing_puts_the_origin_dot_on_the_same_screen_dot(tmp_path):
    """기준점 칸(새 그림 dot_scale 화소)이 오른쪽·왼쪽을 볼 때 같은 화면 도트를 덮는다(0.67칸 어긋남 고침)."""
    from ministry_fighter.content import Sheet
    pixels = np.zeros((6, 12, 4), np.uint8)
    pixels[:, 6:9] = (200, 40, 40, 255)                                             # 기준점 x 6의 도트(6~8 화소)
    path = tmp_path / "one.png"
    image = QImage(pixels.data, 12, 6, 48, QImage.Format_RGBA8888).copy()
    assert image.save(str(path))
    atlas = render.HdAtlas(Sheet(path=path, cell=(12, 6), origin=(6, 5), columns=1, animations={"idle": (0,)},
                                 dot_scale=3))
    columns = {}
    for facing in (1, -1):
        alpha = rgba_alpha(atlas.frame("idle", 0, facing, 3))
        left, _top = atlas.place(100, 50, facing, 3)
        columns[facing] = (np.flatnonzero(alpha.any(axis=0)) + left).tolist()
    assert columns[1] == columns[-1] == [300, 301, 302]


# ── 메뉴·오프닝·엔딩 층의 새 그림(MenuSprites, 2026-11-18 오프닝·선택 화면이 옛 도트였던 것) ──
def _layers_image(edition, layouts, k: int, sprites) -> QImage:
    image = _ground(VIEW_W * k, VIEW_H * k)
    atlases = {ident: render.Atlas(character.sheet) for ident, character in edition.fighters.items()}
    _with_painter(image, lambda brush: render.paint_layers(brush, layouts, k, atlases, sprites=sprites))
    return image


@pytest.mark.parametrize("k", [3, 6])
@pytest.mark.parametrize("facing", [1, -1])
def test_menu_figure_is_the_fine_sheet_frame_on_the_same_feet(edition, k, facing):
    """메뉴 층의 몸 그림은 메뉴 시트에서 꺼내지만 대전 새 시트의 같은 장을 같은 발 자리에 그린 것과 화소까지 같다."""
    figure = hud.Figure(112, GROUND_Y, "climate", "win", 3, facing)
    drawn = rgb(_layers_image(edition, (hud.Layout((), (), (), (figure,)),), k, render.MenuSprites(edition)))
    full = render.HdAtlas(edition.characters["climate"].sheet_hd)
    expected = _ground(VIEW_W * k, VIEW_H * k)
    _with_painter(expected, lambda brush: brush.drawImage(*full.place(112, GROUND_Y, facing, k),
                                                          full.frame("win", 3, facing, k)))
    assert np.array_equal(drawn, rgb(expected))
    dots = rgb(_layers_image(edition, (hud.Layout((), (), (), (figure,)),), k, None))
    assert not np.array_equal(drawn, dots)                                          # 옛 도트가 아니다


def test_menu_figure_without_a_menu_animation_stays_on_dots(edition):
    figure = hud.Figure(112, GROUND_Y, "climate", "walk_f", 0, 1)                   # 메뉴 시트에 없는 동작
    layouts = (hud.Layout((), (), (), (figure,)),)
    assert np.array_equal(rgb(_layers_image(edition, layouts, 3, render.MenuSprites(edition))),
                          rgb(_layers_image(edition, layouts, 3, None)))


def test_menu_sprites_keep_only_the_recent_menu_sheets(edition):
    sprites = render.MenuSprites(edition)
    idents = list(edition.fighters)[:render.RECENT_MENU + 3]
    for ident in idents:
        assert sprites.figure(ident, "idle").loaded
    assert sprites.menu_count() == render.RECENT_MENU
    assert sprites.figure(idents[-1], "idle").loaded                               # 최근 것은 그대로
    sprites.release()
    assert sprites.menu_count() == 0


def test_portrait_puts_the_face_centre_in_the_cell(edition):
    sprites = render.MenuSprites(edition)
    face = hud.Portrait(10, 20, 18, 18, "climate", 1)
    left, top, image = sprites.portrait(face, 3)
    origin_x, origin_y = edition.portraits.origin
    assert (left, top) == (round(19 * 3 - origin_x), round((20 + 18 * render.PORTRAIT_FACE_Y) * 3 - origin_y))
    assert (image.width(), image.height()) == edition.portraits.cell                 # 배율 3은 새 그림 화소 하나 = 화면 화소 하나
    flipped = sprites.portrait(hud.Portrait(10, 20, 18, 18, "climate", -1), 3)
    assert np.array_equal(rgb(flipped[2]), rgb(image)[:, ::-1])
    assert flipped[:2] == (left, top)                                               # 얼굴 가운데가 같은 자리


def test_portrait_cells_are_drawn_from_the_face_atlas_and_clipped(edition):
    face = hud.Portrait(40, 30, 18, 18, "defense", 1)
    layouts = (hud.Layout((), (face,), ()),)
    fine = rgb(_layers_image(edition, layouts, 3, render.MenuSprites(edition)))
    dots = rgb(_layers_image(edition, layouts, 3, None))
    inside = (slice(30 * 3, 48 * 3), slice(40 * 3, 58 * 3))
    assert not np.array_equal(fine[inside], dots[inside])
    outside = np.ones(fine.shape[:2], bool)
    outside[inside] = False
    assert np.all(fine[outside] == GROUND)                                          # 칸 밖은 칠하지 않는다


def test_missing_portraits_fall_back_to_dots(edition):
    from dataclasses import replace
    sprites = render.MenuSprites(replace(edition, portraits=None))
    assert sprites.portrait(hud.Portrait(10, 20, 18, 18, "climate", 1), 3) is None


def test_game_painter_uses_menu_sprites_only_with_hd(edition):
    assert render.GamePainter(edition).sprites is None
    assert isinstance(render.GamePainter(edition, hd=True).sprites, render.MenuSprites)


def test_menu_screen_draws_fine_figures_and_a_match_lets_the_menu_sheets_go(edition):
    """메뉴 화면(대진 소개, 제목에는 2026-11-27부터 캐릭터가 없다)은 세밀 그림 시트로 그리고, 판 화면이 되면 놓는다."""
    from ministry_fighter.flow import Game
    from ministry_fighter.progress import Progress
    from ministry_fighter.tournament import Tournament
    from tools.dev_ministry_fighter_balance import SeededDice

    team = ("climate", "defense", "climate")
    game = Game(edition, Progress(tournament=Tournament(team, (("defense", "climate", "defense"),) * 4, 0)),
                dice=SeededDice(0))
    game.show(True)
    game._versus()
    assert game.mode == "versus"
    fine, dots = render.GamePainter(edition, hd=True), render.GamePainter(edition)
    assert not np.array_equal(rgb(fine.frame(game, 3)), rgb(dots.frame(game, 3)))
    assert fine.sprites.menu_count() == 2                                           # 대진 소개의 두 사람
    game.free_match("climate", "defense", "cpu", "normal")
    fine.frame(game, 3)
    assert fine.sprites.menu_count() == 0                                           # 판 화면에서는 놓는다


# ── 초필살기 컷인·마무리(2026-11-18 컷인 설계) ──
def _super_frames(edition, k: int = 1, ticks: int = 220, motion: bool = True):
    """국방부가 문체부에게 초필살기를 넣는 판을 틱마다 그린다(세종청사 무대, 상태 표시·그림·글자까지)."""
    scene = render.ScenePainter(edition, hd=True)
    match = Match(edition.fighters["defense"], edition.fighters["culture"], intro=False)
    match.fighters[0].x, match.fighters[1].x = 150 * SUB, 190 * SUB
    match.fighters[0].meter = 100
    for direction in (2, 3, 6, 2, 3):
        match.step(inputs.hold(direction), InputFrame())
    match.step(inputs.tap(6, "main_heavy"), InputFrame())
    frames = []
    for _ in range(ticks):
        image = scene.paint_scaled(match, k, arena="sejong", motion=motion)
        brush = QPainter(image)
        try:
            scene.overlay(brush, match, k, motion=motion)
        finally:
            brush.end()
        frames.append((match.tick, image))
        match.step(InputFrame(), InputFrame())
    return match, frames


def test_a_super_never_flashes_more_than_three_times_a_second(edition):
    """컷인의 어둡게 켬·끔, 큰 별, 마무리 터짐·고리를 모두 그려도 겨루는 화면 1초(48틱)에 큰 밝기 변화가 3번을 넘지 않는다
    (오프닝·진화 장면과 같은 잣대, WCAG 2.3.1)."""
    match, frames = _super_frames(edition)
    assert match.super_finish is not None
    light = [_relative_luminance(image) for _tick, image in frames]
    marks = _transitions(light)
    worst = max(sum(1 for mark in marks if start <= mark < start + 48) for start in range(len(light) - 48))
    assert worst // 2 <= 3, worst


def test_the_cutin_paints_the_illustration_and_the_finish_shakes_the_stage(edition):
    match, frames = _super_frames(edition, k=2, ticks=200)
    start = match.super_from[1]
    shown = dict(frames)
    plain = rgb(shown[start + 50])                     # 멈춤이 끝난 뒤
    cut = rgb(shown[start + 20])                       # 띠가 자리 잡은 컷인
    band = slice(hud.CUTIN_Y * 2 + 4, (hud.CUTIN_Y + hud.CUTIN_H) * 2 - 4)
    assert np.abs(cut[band].astype(int) - plain[band].astype(int)).mean() > 30
    finish = match.super_finish[0]
    assert hud.super_shake(match) == 0                 # 다 그린 뒤에는 흔들림이 끝났다
    still, _ = _super_frames(edition, k=2, ticks=200, motion=False)
    assert still.super_finish == match.super_finish     # 움직임 끄기도 판은 같다(그리기만 다르다)
    assert finish > start


# ── 받아넘기기 표시: 받는 창 동안 몸 둘레 금빛(2026-11-19 설계 4절) ──

def _budget_in_window(edition, *, flip: bool = False) -> Match:
    """기획처가 ↓↙← + 약(한 번 더 검토)으로 받는 자세를 잡고 받는 창 첫 틱(빛 켬)에 선 판. flip이면 기획처가 오른쪽."""
    budget, climate = edition.characters["budget"], edition.characters["climate"]
    game = Match(climate, budget, intro=False) if flip else Match(budget, climate, intro=False)
    me = game.fighters[1 if flip else 0]
    for frame in (inputs.hold(2), inputs.hold(1), inputs.tap(4, "main_light")):
        game.step(*((InputFrame(), frame) if flip else (frame, InputFrame())))
    while me.move_tick < me.move.counter.window[0]:
        game.step(InputFrame(), InputFrame())
    assert hud.counter_glow(me)
    return game


def glow_pixels(image) -> np.ndarray:
    """빛 색과 같은 화소(높이 × 폭 참거짓)."""
    return np.all(rgb(image) == color(hud.GLOW), axis=2)


def _no_glow(monkeypatch) -> None:
    monkeypatch.setattr(hud, "counter_glow", lambda fighter, motion=True: False)


@pytest.mark.parametrize("hd", [True, False])
def test_counter_window_paints_a_gold_outline(edition, hd, monkeypatch):
    game = _budget_in_window(edition)
    scene = render.ScenePainter(edition, hd=hd)
    lit = scene.paint_scaled(game, 3)
    _no_glow(monkeypatch)
    plain = scene.paint_scaled(game, 3)
    assert glow_pixels(lit).sum() > 50 and glow_pixels(plain).sum() == 0


def test_glow_leaves_frames_outside_the_window_alone(edition, monkeypatch):
    game = Match(edition.characters["budget"], edition.characters["climate"], intro=False)   # 서 있기
    scene = render.ScenePainter(edition, hd=True)
    before = rgb(scene.paint_scaled(game, 3))
    _no_glow(monkeypatch)
    assert np.array_equal(before, rgb(scene.paint_scaled(game, 3)))


def test_glow_hugs_a_fighter_facing_left(edition):
    """검토 초점 4: 오른쪽(왼쪽을 보는) 사람의 빛도 뒤집힌 그림 둘레 1도트 안에 붙는다."""
    game = _budget_in_window(edition, flip=True)
    scene = render.ScenePainter(edition, hd=True)
    image = scene.paint_scaled(game, 3)
    fighter, atlas = game.fighters[1], scene.hd_atlas("budget")
    frame = atlas.frame(fighter.anim, fighter.anim_frame, fighter.facing, 3)
    left, _top = atlas.place(render.screen_x(game, fighter.x), GROUND_Y - fighter.y // SUB, fighter.facing, 3)
    xs = np.flatnonzero(glow_pixels(image).any(axis=0))
    assert xs.size and left - 3 <= xs.min() and xs.max() < left + frame.width() + 3


def test_glow_is_not_drawn_under_the_water(edition, monkeypatch):
    """검토 초점 5: 강가(물) 무대에서는 수면 위 몸 둘레에만 빛을 그린다."""
    game = _budget_in_window(edition)
    scene = render.ScenePainter(edition, hd=True)
    lit = rgb(scene.paint_scaled(game, 3, arena="river"))
    _no_glow(monkeypatch)
    plain = rgb(scene.paint_scaled(game, 3, arena="river"))
    changed = np.any(lit != plain, axis=2)
    surface = (GROUND_Y - edition.arenas["river"].wade.depth) * 3
    assert changed[:surface].sum() > 50 and changed[surface:].sum() == 0


# ── 팀 얼굴 칸(2026-11-20 설계 A안): 진 사람은 흑백으로 가라앉히고 빨간 X ──
TEAM_LINEUP = ((("climate", "out"), ("climate", "now"), ("climate", "wait")),
               (("climate", "now"), ("climate", "wait"), ("climate", "wait")))


def _team_painted(scene, match, k: int = 3) -> np.ndarray:
    image = render.upscale(scene.paint(match, marks=TEAM_LINEUP), k)
    canvas = QPainter(image)
    try:
        scene.overlay(canvas, match, k, marks=TEAM_LINEUP)
    finally:
        canvas.end()
    return rgb(image)


def _team_cell(pixels: np.ndarray, slot: int, k: int = 3) -> np.ndarray:
    """왼쪽 팀 얼굴 칸(테 안 9×9 도트)의 화면 화소."""
    x, y, size = hud.TEAM_X + slot * (hud.TEAM_SIZE + hud.TEAM_GAP) + 1, hud.TEAM_Y + 1, hud.TEAM_SIZE - 2
    return pixels[y * k:(y + size) * k, x * k:(x + size) * k].astype(int)


def _red(cell: np.ndarray) -> np.ndarray:
    return np.abs(cell - np.array(color(render.OUT_CROSS))).sum(axis=2) < 40


def test_an_out_team_face_is_grey_with_a_red_cross(edition):
    climate = edition.characters["climate"]
    pixels = _team_painted(render.ScenePainter(edition), Match(climate, climate, intro=False))
    out, waiting = _team_cell(pixels, 0), _team_cell(pixels, 2)
    red = _red(out)
    size = out.shape[0]
    assert red[size // 2, size // 2]                                                  # X가 가운데에서 만난다
    assert red[2:size // 3, 2:size // 3].any() and red[-size // 3:-2, -size // 3:-2].any()   # 대각선 양 끝
    grey = out[~red]
    assert np.abs(grey[:, 0] - grey[:, 1]).max() <= 2 and np.abs(grey[:, 1] - grey[:, 2]).max() <= 2   # 흑백
    assert np.abs(waiting[:, :, 0] - waiting[:, :, 2]).mean() > 10 and not _red(waiting)[size // 2, size // 2]


def test_an_out_team_face_without_an_illustration_still_gets_the_cross(edition, monkeypatch, tmp_path):
    """일러스트 얼굴이 없으면 도트 머리를 그리는 길에서도 진 사람은 흑백 + X다."""
    monkeypatch.setattr(render.content, "data_folder", lambda: tmp_path)
    scene = render.ScenePainter(edition)
    assert scene.face("climate") is None
    climate = edition.characters["climate"]
    pixels = _team_painted(scene, Match(climate, climate, intro=False))
    out = _team_cell(pixels, 0)
    red = _red(out)
    assert red.sum() > out.shape[0]
    grey = out[~red]
    assert np.abs(grey[:, 0] - grey[:, 2]).max() <= 2


def test_an_out_team_face_cross_stays_inside_its_frame_at_any_scale(edition):
    """최종 검토: X 굵기(k=6이면 4화소)의 절반이 칸 밖 테를 덮지 않는다."""
    climate = edition.characters["climate"]
    k = 6
    pixels = _team_painted(render.ScenePainter(edition), Match(climate, climate, intro=False), k)
    x, y, size = hud.TEAM_X, hud.TEAM_Y, hud.TEAM_SIZE
    frame = pixels[y * k:(y + size) * k, x * k:(x + size) * k].astype(int)
    ring = np.ones(frame.shape[:2], bool)
    ring[k:-k, k:-k] = False                                                          # 테 1도트 고리만
    assert not _red(frame)[ring].any()


def test_an_out_team_face_is_drawn_once_and_reused(edition, monkeypatch):
    """최종 검토: 진 얼굴 칸(흑백·가라앉힘·X)을 프레임마다 다시 그리지 않고 한 장으로 둔다(느린 PC의 200% 배율)."""
    calls = []
    real = render.paint_out_mark
    monkeypatch.setattr(render, "paint_out_mark", lambda *args: calls.append(args) or real(*args))
    climate = edition.characters["climate"]
    scene, match = render.ScenePainter(edition), Match(climate, climate, intro=False)
    _team_painted(scene, match)
    _team_painted(scene, match)
    assert len(calls) == 1


# ── 기술표 C안(2026-11-20): 시범 칸은 대전 새 그림·빛·자르기 ──

def _movelist_of(edition, ident: str, row: int):
    """대회에서 ident로 겨루다 멈추고 기술표의 row째 줄을 고른 게임(0 = 기본 조작)."""
    from ministry_fighter import labels
    from ministry_fighter.flow import VERSUS_TICKS, Game
    from ministry_fighter.progress import Progress
    from ministry_fighter.tournament import Tournament
    from tools.dev_ministry_fighter_balance import SeededDice
    game = Game(edition, Progress(tournament=Tournament((ident, "defense", "climate"),
                                                        (("defense", "climate", "defense"),) * 5, 0)),
                dice=SeededDice(0))

    def press(*actions):
        for action in actions:
            game.key_down(action)
            game.key_up(action)

    def choose(prefix):
        lines = game.menu_labels()
        index = next(i for i, line in enumerate(lines) if line.startswith(prefix))
        while game.menu_index != index:
            press("down")
        press("main_light")

    choose(labels.TITLE_CONTINUE)
    for _ in range(VERSUS_TICKS + 200):
        game.tick()
    press("menu")
    choose(labels.MENU_MOVES)
    while game.movelist_cursor != row:
        press("down")
    return game


def test_movelist_demo_uses_the_battle_sheet(edition, monkeypatch):
    """시범의 기술 동작은 메뉴 시트(기술 동작이 없다)로 새지 않고 대전 새 그림으로 그린다."""
    from ministry_fighter import movelist
    game = _movelist_of(edition, "budget", 2)
    game.movelist_clock = movelist.LEAD_TICKS + 3
    menu_asked, battle_drawn = [], []
    real_menu, real_frame = render.MenuSprites.figure, render.HdAtlas.frame
    monkeypatch.setattr(render.MenuSprites, "figure",
                        lambda self, ident, anim: menu_asked.append(anim) or real_menu(self, ident, anim))
    monkeypatch.setattr(render.HdAtlas, "frame",
                        lambda self, anim, *rest: battle_drawn.append(anim) or real_frame(self, anim, *rest))
    render.GamePainter(edition, hd=True).frame(game, 3)
    move = edition.characters["budget"].moves[game.move_list()[1].move]
    assert move.anim in battle_drawn and move.anim not in menu_asked


def test_counter_demo_paints_the_glow(edition):
    """받는 창 켜진 틱에는 시범 칸에 빛 색 화소가 있고, 꺼진 틱에는 없다(앱 render._paint_glow와 같은 빛)."""
    from ministry_fighter import movelist, screens
    game = _movelist_of(edition, "budget", 2)
    move = edition.characters["budget"].moves[game.move_list()[1].move]
    painter, k = render.GamePainter(edition, hd=True), 3
    left, top, _, height = screens.DEMO_BOX

    def glow_pixels(clock: int) -> int:
        game.movelist_clock = clock
        found = rgb(painter.frame(game, k))[top * k:(top + height) * k, left * k:170 * k]
        return int(np.all(found == color(hud.GLOW), axis=2).sum())

    first = movelist.LEAD_TICKS + move.counter.window[0]
    assert glow_pixels(first) > 50
    assert glow_pixels(first + hud.GLOW_ON) == 0


def test_paint_layers_clips_battle_figures(edition):
    """검토 초점 4(앱 쪽): 대전 그림·탄은 clip 밖을 칠하지 않는다."""
    from ministry_fighter.hud import EffectCell, Figure, Layout
    scene = render.ScenePainter(edition, hd=True)
    clip, k = (10, 10, 20, 20), 2
    layout = Layout((), (), (), (Figure(20, 40, "climate", "idle", 0, 1, glow=True, clip=clip, battle=True),),
                    effects=(EffectCell(28, 22, "breeze", 0, 1, clip),))
    image = QImage(VIEW_W * k, VIEW_H * k, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    try:
        render.paint_layers(painter, (layout,), k, scene.atlases, battle=scene)
    finally:
        painter.end()
    alpha = rgba_alpha(image)
    inside = np.zeros_like(alpha, dtype=bool)
    inside[clip[1] * k:(clip[1] + clip[3]) * k, clip[0] * k:(clip[0] + clip[2]) * k] = True
    assert alpha[inside].any() and not alpha[~inside].any()


# ── 겨루기 앞 연출: 몸은 Fighter.shown·pose를 따른다(손질 다섯 설계 5절, 2026-11-25) ──
@pytest.mark.parametrize("hd", [False, True])
def test_battle_paints_the_shown_character_and_pose(edition, hd):
    """look·pose를 준 판은 그 캐릭터가 그 장으로 선 판과 화소까지 같다(옛 도트·새 시트 두 경로, 얼굴 칸·이름까지)."""
    acted = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    acted.fighters[1].look, acted.fighters[1].pose = edition.characters["budget"], ("win", 2)
    real = Match(edition.characters["climate"], edition.characters["budget"], intro=False)
    real.fighters[1].pose = ("win", 2)
    assert acted.fighters[1].anim == "win" and acted.fighters[1].anim_frame == 2
    one, other = render.ScenePainter(edition, hd=hd), render.ScenePainter(edition, hd=hd)
    assert np.array_equal(rgb(one.paint_scaled(acted, 3)), rgb(other.paint_scaled(real, 3)))


def test_new_looks_preload_and_release_sheets(edition):
    """판 중간에 그릴 캐릭터가 생기면 그 새 시트를 미리 펼치고, 사라지면 놓는다(무대 변신 105틱에 풀지 않게, 설계 7.1)."""
    match = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    scene = render.ScenePainter(edition, hd=True)
    scene.paint_scaled(match, 3)
    assert scene.hd_atlas("climate").loaded and scene.hd_atlas("defense").loaded
    match.fighters[1].look = edition.characters["budget"]
    scene.paint_scaled(match, 3)
    assert all(scene.hd_atlas(ident).loaded for ident in ("climate", "defense", "budget"))
    match.fighters[1].look = None
    scene.paint_scaled(match, 3)
    assert scene.hd_atlas("defense").loaded and not scene.hd_atlas("budget").loaded


def _prelude_paint_ms(edition, match, ticks) -> float:
    """앞 연출 판을 배율 6으로(새 시트·상태 표시 위층까지) 그리는 틱마다 세 번 중 가장 빠른 값의 최댓값(ms)."""
    import time
    scene = render.ScenePainter(edition, hd=True)
    scene.paint_scaled(match, 6)                                      # 시트 펼치기는 판 시작 때(재지 않는다)
    worst = 0.0
    for tick in ticks:
        while match.prelude_tick < tick and match.phase == "prelude":
            match.step(InputFrame(), InputFrame())
        spent = []
        for _ in range(3):
            start = time.perf_counter()
            image = scene.paint_scaled(match, 6)
            painter = QPainter(image)
            try:
                scene.overlay(painter, match, 6)
            finally:
                painter.end()
            spent.append((time.perf_counter() - start) * 1000)
        worst = max(worst, min(spent))
    return worst


def test_rival_prelude_draws_within_a_tick_at_zoom_six(edition):
    from ministry_fighter import prelude
    rival = edition.rivals[0]
    show = prelude.rival(((0, rival.lines[rival.first]), (1, rival.lines[rival.second])))
    match = Match(edition.characters[rival.first], edition.characters[rival.second], prelude=show)
    assert _prelude_paint_ms(edition, match, range(0, prelude.RIVAL_TICKS, 10)) < 16


def _evolve_prelude_match(edition):
    from ministry_fighter import prelude
    return Match(edition.characters["climate"], edition.bosses["boss_budget"],
                 prelude=prelude.evolve(1, edition.characters["budget"]))


def test_stage_evolve_keeps_three_sheets_then_two(edition):
    """무대 변신 동안은 시트 셋(내 캐릭터·바탕·보스)을 펼쳐 두고, 몸이 바뀐 뒤 바탕 시트를 놓는다(설계 7.1)."""
    from ministry_fighter import prelude
    match = _evolve_prelude_match(edition)
    scene = render.ScenePainter(edition, hd=True)
    scene.paint_scaled(match, 3)
    assert all(scene.hd_atlas(ident).loaded for ident in ("climate", "budget", "boss_budget"))
    while match.prelude_tick < prelude.EVOLVE_SWAP:
        match.step(InputFrame(), InputFrame())
    scene.paint_scaled(match, 3)
    assert scene.hd_atlas("boss_budget").loaded and not scene.hd_atlas("budget").loaded


def test_stage_evolve_flashes_at_most_three_times_a_second(edition):
    from test_ministry_fighter_evolution import _swings
    match = _evolve_prelude_match(edition)
    scene = render.ScenePainter(edition)
    light = []
    while match.phase == "prelude":
        image = scene.paint_scaled(match, 1)
        light.append(_relative_luminance(image))
        match.step(InputFrame(), InputFrame())
    marks = _swings(light)
    worst = max(sum(1 for mark in marks if start <= mark < start + 60) for start in range(len(light) - 60))
    assert worst // 2 <= 3, marks


def test_stage_evolve_draws_within_a_tick_at_zoom_six(edition):
    from ministry_fighter import prelude
    match = _evolve_prelude_match(edition)
    assert _prelude_paint_ms(edition, match, range(0, prelude.EVOLVE_TICKS, 10)) < 16


def test_shaded_picture_is_one_colour_and_cached(edition, shipped):
    """Picture.shade(진화 장면 그림자, 손질 다섯 7.2): 칠한 화소가 모두 그 한 색이고, (이름, 색)마다 한 번 만들어 둔다."""
    painter = render.GamePainter(edition, shipped)
    image = painter.picture("art:budget", "#14121C")
    again = painter.picture("art:budget", "#14121C")
    assert image is not None and image is again
    solid = rgba_alpha(image) == 255
    assert solid.any() and (rgb(image)[solid] == color("#14121C")).all()
    assert painter.picture("art:budget") is not image


# ── 첫판 이야기 그리기(4판 대회·첫판 이야기 계획 과제 6) ──

@pytest.fixture(scope="module")
def shipped_prologue(shipped):
    from ministry_fighter import prologue
    return prologue.load_prologue(DATA, shipped.roll_call)


def _prologue_game(edition, shipped, story, captain="climate"):
    from ministry_fighter.flow import Game
    game = Game(edition, opening=shipped, prologue=story)
    game.prologue_captain = captain
    game._go("prologue")
    return game


def test_prologue_frame_paints_with_and_without_the_picture(edition, shipped, shipped_prologue):
    """그림이 있어도 없어도(경로가 빠진 자료) 첫판 이야기 화면을 오류 없이 그리고, 그림이 있으면 그 그림이 보인다."""
    from dataclasses import replace
    from ministry_fighter import prologue
    frames = {}
    for label, story in (("with", shipped_prologue), ("without", replace(shipped_prologue, pictures={}))):
        painter, game = render.GamePainter(edition, shipped, prologue=story), _prologue_game(edition, shipped, story)
        for motion in (True, False):
            for tick in (0, 100, 300, prologue.LENGTH - 1):
                game.clock = tick
                image = painter.frame(game, 2, motion=motion)
                assert (image.width(), image.height()) == (VIEW_W * 2, VIEW_H * 2)
        game.clock = 100
        frames[label] = painter.frame(game, 2)
        game.clock = 450
        frames[label + "_cut2"] = painter.frame(game, 2)
    assert np.abs(rgb(frames["with"]).astype(int) - rgb(frames["without"]).astype(int)).mean() > 5
    assert np.abs(rgb(frames["with_cut2"]).astype(int) - rgb(frames["with"]).astype(int)).mean() > 5     # 셋째 대사 틱엔 2컷(설계 6.7)


def test_prologue_preloads_both_cuts(edition, shipped, shipped_prologue):
    """두 컷(설계 6.7): 이야기 첫 틱에 1컷을 그리면서 2컷도 다른 스레드에서 미리 푼다(둘째 대사 틱에 풀면 16ms를 넘는다)."""
    painter = render.GamePainter(edition, shipped, prologue=shipped_prologue)
    game = _prologue_game(edition, shipped, shipped_prologue)
    game.clock = 0
    painter.frame(game, 1)
    held = set(painter.loading()) | set(painter._pictures)
    assert {"prologue:climate", "prologue:climate_2"} <= held


def test_every_prologue_line_fits_at_scales_3_to_6(shipped_prologue):
    """설계 6.2 '엔딩과 같은 시험': 스무 명 × 세 줄이 실제 글꼴(render.text_rect)로 배율 3~6에서 화면 안에 든다."""
    from ministry_fighter import prologue, prologue_scenes
    for k in (3, 4, 5, 6):
        for captain in shipped_prologue.lines:
            for index in range(prologue.LINES):
                tick = (prologue.line_start(index) + prologue.line_start(index + 1)) // 2
                shot = prologue_scenes.scene(shipped_prologue, captain, tick)
                for text in (t for layout in shot.layers for t in layout.texts):
                    x, _, width, _ = render.text_rect(text, k)
                    assert 0 <= x and x + width <= VIEW_W * k, (k, captain, text.text)


def test_leaving_the_prologue_forgets_its_picture(edition, shipped, shipped_prologue):
    painter = render.GamePainter(edition, shipped, prologue=shipped_prologue)
    game = _prologue_game(edition, shipped, shipped_prologue)
    from ministry_fighter import prologue
    for tick in (0, 1, 2, prologue.CUT_AT + 6):                                   # 끝 틱은 두 컷이 겹쳐 보이는 때
        game.clock = tick
        painter.frame(game, 1)
    assert painter.picture_cache_size() == 2                                      # 주장 그림 두 컷만 둔다(설계 6.7)
    game._go("title")
    painter.frame(game, 2)
    assert painter.picture_cache_size() == 4                                      # 제목 화면 로고 둘·바탕·띠만(이야기 그림은 버림)
    assert not [name for name in painter.loading() if name.startswith("prologue:")]


# ── 달리기 점프 잔상(2026-11-28 설계): 몸 뒤 대표색, 물 무대는 수면 위만 ──

def _run_jump_match(edition, air_ticks: int) -> Match:
    climate = edition.characters["climate"]
    game = Match(climate, climate, intro=False)
    for direction in (6, 5, 6, 9, 9, 9, 9, 9) + (5,) * (air_ticks - 1):
        game.step(inputs.hold(direction), InputFrame())
    assert game.fighters[0].run_jumping() and len(game.fighters[0].trail) == min(air_ticks, 10)
    return game


def _no_ghosts(monkeypatch) -> None:
    monkeypatch.setattr(hud, "run_jump_ghosts", lambda fighter, motion=True: ())


@pytest.mark.parametrize("hd, k", [(True, 3), (False, 3), (False, 1)])
def test_run_jump_paints_accent_ghosts_behind_the_body(edition, hd, k, monkeypatch):
    game = _run_jump_match(edition, 15)
    me = game.fighters[0]
    scene = render.ScenePainter(edition, hd=hd)
    paint = (lambda: scene.paint(game)) if k == 1 else (lambda: scene.paint_scaled(game, k))
    lit = rgb(paint()).astype(int)
    _no_ghosts(monkeypatch)
    plain = rgb(paint()).astype(int)
    changed = np.any(lit != plain, axis=2)
    assert changed.sum() > 20 * k * k
    accent = np.array(color(me.character.accent))
    nearer = np.abs(lit[changed] - accent).sum(axis=1) < np.abs(plain[changed] - accent).sum(axis=1)
    assert nearer.mean() > 0.9                            # 바뀐 화소는 대표색 쪽으로 물든다
    body_x = render.screen_x(game, me.x) * k
    assert np.flatnonzero(changed.any(axis=0)).mean() < body_x      # 오른쪽을 보고 뛰니 잔상은 몸 뒤(왼쪽)


@pytest.mark.parametrize("hd, k", [(True, 3), (False, 1)])
def test_run_jump_ghost_is_clipped_at_the_water_line(edition, hd, k, monkeypatch):
    game = _run_jump_match(edition, 4)                    # 3틱 전 잔상은 첫 공중 틱(발이 수면 아래 1도트)
    scene = render.ScenePainter(edition, hd=hd)
    paint = (lambda: scene.paint(game, arena="river")) if k == 1 else (lambda: scene.paint_scaled(game, k, arena="river"))
    lit = rgb(paint())
    _no_ghosts(monkeypatch)
    plain = rgb(paint())
    changed = np.any(lit != plain, axis=2)
    surface = (GROUND_Y - edition.arenas["river"].wade.depth) * k
    assert changed[:surface].sum() > 0 and changed[surface:].sum() == 0


@pytest.mark.parametrize("hd", [True, False])
def test_run_jump_ghost_tints_are_reused_on_the_scaled_screen(edition, hd, monkeypatch):
    """최종 검토 I1: 키운 화면의 장은 부를 때마다 새로 만들어지므로 잔상 실루엣은 장 이름(캐릭터·동작·장·방향·배율·색)으로
    담아 둔다. 같은 틱을 다시 그리면 실루엣을 새로 칠하지 않는다."""
    game = _run_jump_match(edition, 15)
    scene = render.ScenePainter(edition, hd=hd)
    scene.paint_scaled(game, 3)
    calls = []
    real = render.silhouette
    monkeypatch.setattr(render, "silhouette", lambda frame, color: calls.append(color) or real(frame, color))
    scene.paint_scaled(game, 3)
    accent = game.fighters[0].character.accent
    assert accent not in calls

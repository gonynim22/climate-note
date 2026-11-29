"""「정부대전」 상태 표시(A안, 2026-11-13 사용자 결정): 층진 틀의 얼굴 칸·체력 줄·시간·이름판·팀 표·기력 두 칸.

hud.py는 Qt 없이 '무엇을 어디에 어떤 색으로'만 낸다. 앱 창과 브라우저 확인판이 같은 목록을 칠한다.
"""
import ast
from dataclasses import replace
from pathlib import Path

import pytest

from ministry_fighter import content, hud
from ministry_fighter import match as match_module
from ministry_fighter.fighter import Fighter
from ministry_fighter.inputs import InputFrame, hold, tap
from ministry_fighter.match import Match
from ministry_fighter.view_math import GROUND_Y, STAGE_W, SUB, VIEW_H, VIEW_W

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


@pytest.fixture
def game(edition):
    climate = edition.characters["climate"]
    return Match(climate, climate, intro=False)


def boxes_of(layout, color):
    return [box for box in layout.boxes if box.color == color]


def span(boxes, row):
    """그 줄을 덮는 상자들의 x 칸(정렬)."""
    return sorted({x for box in boxes if box.y <= row < box.y + box.h for x in range(box.x, box.x + box.w)})


def test_hud_module_does_not_use_qt():
    tree = ast.parse(Path(hud.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert not names & {"PySide6", "random", "time"}


def test_every_box_stays_on_screen(game):
    layout = hud.Hud().layout(game)
    assert layout.boxes and all(0 <= box.x and box.x + box.w <= VIEW_W and 0 <= box.y and box.y + box.h <= VIEW_H
                                for box in layout.boxes)


def test_right_side_is_the_mirror_of_the_left(game):
    """같은 체력·기력이면 오른쪽 상자는 왼쪽 상자의 거울 자리다(가운데 시간 판은 제 거울)."""
    layout = hud.Hud().layout(game)
    bevel = (hud.FRAME_LIGHT, hud.FRAME_DARK)                         # 틀의 밝은·어두운 테두리는 빛이 늘 왼쪽 위에서 온다
    sides = [box for box in layout.boxes if box.color not in bevel]
    left = {(box.x, box.y, box.w, box.h, box.color) for box in sides if box.x + box.w <= VIEW_W // 2}
    right = {(VIEW_W - box.x - box.w, box.y, box.w, box.h, box.color) for box in sides if box.x >= VIEW_W // 2}
    assert left and left == right
    faces = layout.portraits
    assert [face.facing for face in faces] == [1, -1] and faces[1].x == VIEW_W - faces[0].x - faces[0].w


def test_frames_are_lit_from_the_top_left_on_both_sides(game):
    """승인 시안대로 양쪽 틀 모두 밝은 테두리가 위·왼쪽, 어두운 테두리가 아래·오른쪽이다(거울로 뒤집지 않는다)."""
    layout = hud.Hud().layout(game)
    for outer in [box for box in layout.boxes if box.color == hud.INK and box.w >= 18 and box.h >= 10]:
        inside = [box for box in layout.boxes if box.color in (hud.FRAME_LIGHT, hud.FRAME_DARK)
                  and outer.x < box.x < outer.x + outer.w and outer.y < box.y < outer.y + outer.h]
        if inside:
            lights = [box for box in inside if box.color == hud.FRAME_LIGHT]
            assert min(box.x for box in lights) == outer.x + 1 and min(box.y for box in lights) == outer.y + 1


def test_health_bar_is_73_wide_and_drains_toward_the_middle(game):
    left, right = list(range(30, 103)), list(range(121, 194))
    full = hud.Hud().layout(game)
    assert span(boxes_of(full, hud.BAR_FILL), hud.BAR_Y + 3) == left + right
    game.fighters[0].health = game.fighters[1].health = game.fighters[0].stats.health // 2
    half = hud.Hud().layout(game)
    assert span(boxes_of(half, hud.BAR_LIGHT), hud.BAR_Y) == list(range(30, 67)) + list(range(157, 194))
    assert span(boxes_of(half, hud.BAR_LOST), hud.BAR_Y) == left + right


def test_the_clock_does_not_cover_the_health_bars(game):
    layout = hud.Hud().layout(game)
    clock = [box for box in layout.boxes if box.x <= VIEW_W // 2 < box.x + box.w and box.y < hud.BAR_Y]
    assert clock and min(box.x for box in clock) >= hud.BAR_X + hud.BAR_W
    assert max(box.x + box.w for box in clock) <= VIEW_W - hud.BAR_X - hud.BAR_W


def test_health_bar_has_a_highlight_and_a_shadow_row_and_ten_percent_ticks(game):
    layout = hud.Hud().layout(game)
    assert span(boxes_of(layout, hud.BAR_LIGHT), hud.BAR_Y) == list(range(30, 103)) + list(range(121, 194))
    assert span(boxes_of(layout, hud.BAR_DARK), hud.BAR_Y + hud.BAR_H - 1)[:73] == list(range(30, 103))
    ticks = span(boxes_of(layout, hud.BAR_DARK), hud.BAR_Y + 3)
    assert [x for x in ticks if x < VIEW_W // 2] == [30 + 73 * n // 10 for n in range(1, 10)]


def test_lost_health_stays_red_then_drains(game):
    """맞은 자리는 붉게 남았다가 TRAIL_DELAY틱 뒤부터 틱마다 최대 체력의 1%씩 줄어든다(표시 전용)."""
    board = hud.Hud()
    board.layout(game)
    full = game.fighters[1].stats.health
    game.fighters[1].health = full * 6 // 10
    first = board.layout(game)
    red = span(boxes_of(first, hud.TRAIL), hud.BAR_Y + 3)
    filled = (73 * game.fighters[1].health + full // 2) // full    # 오른쪽 사람: 가운데 쪽이 깎인 자리
    assert red == list(range(VIEW_W - hud.BAR_X - hud.BAR_W, VIEW_W - hud.BAR_X - filled))
    game.tick += hud.TRAIL_DELAY
    assert span(boxes_of(board.layout(game), hud.TRAIL), hud.BAR_Y + 3) == red      # 아직 그대로
    game.tick += 20
    shorter = span(boxes_of(board.layout(game), hud.TRAIL), hud.BAR_Y + 3)
    assert 0 < len(shorter) < len(red)
    game.tick += 200
    assert boxes_of(board.layout(game), hud.TRAIL) == []        # 다 줄면 사라진다


def test_a_new_round_starts_without_a_red_trail(edition, game):
    board = hud.Hud()
    board.layout(game)
    game.fighters[0].health = 30
    board.layout(game)
    climate = edition.characters["climate"]
    fresh = Match(climate, climate, intro=False)
    assert boxes_of(board.layout(fresh), hud.TRAIL) == []


@pytest.mark.parametrize("meter, cell0, cell1", [(0, None, None), (49, (hud.GAUGE, 22), None),
                                                  (50, (hud.GAUGE_HALF, 23), None),
                                                  (75, (hud.GAUGE_HALF, 23), (hud.GAUGE, 11)),
                                                  (100, (hud.GAUGE_FULL, 23), (hud.GAUGE_FULL, 23))])
def test_meter_has_two_cells_for_the_enhanced_move_and_the_super(game, meter, cell0, cell1):
    game.fighters[0].meter = meter
    layout = hud.Hud().layout(game)
    row = VIEW_H - 6
    for (first, last), expected in (((20, 43), cell0), ((44, 67), cell1)):
        colors = [box for box in layout.boxes if box.color in (hud.GAUGE, hud.GAUGE_HALF, hud.GAUGE_FULL)
                  and box.y <= row < box.y + box.h and first <= box.x < last]
        if expected is None:
            assert colors == []
        else:
            assert [(box.color, box.w, box.x) for box in colors] == [(expected[0], expected[1], first)]


def test_full_meter_says_the_super_is_ready(game):
    game.fighters[1].meter = 100
    texts = hud.Hud().layout(game).texts
    ready = [text for text in texts if text.text == hud.TEXT_READY]
    assert len(ready) == 1 and ready[0].x > VIEW_W // 2 and ready[0].color == hud.GOLD


# ── 팀 얼굴 칸(2026-11-20 설계 A안): 순서대로 셋, 지금 사람 금테, 진 사람 out(흑백+X는 render) ──
LINEUP = ((("climate", "out"), ("science", "now"), ("budget", "wait")),
          (("defense", "now"), ("justice", "wait"), ("finance", "wait")))


def _team_faces(layout):
    return [face for face in layout.portraits if face.w == hud.TEAM_SIZE - 2]


def _team_frames(layout):
    return [box for box in layout.boxes if box.w == box.h == hud.TEAM_SIZE]


def test_team_faces_follow_the_lineup_on_both_sides(game):
    faces = _team_faces(hud.Hud().layout(game, marks=LINEUP))
    left = sorted((face for face in faces if face.x < VIEW_W // 2), key=lambda face: face.x)
    right = sorted((face for face in faces if face.x > VIEW_W // 2), key=lambda face: -face.x)
    assert [(f.x, f.y, f.w, f.h, f.character_id, f.facing, f.out) for f in left] == [
        (67, 15, 9, 9, "climate", 1, True), (79, 15, 9, 9, "science", 1, False), (91, 15, 9, 9, "budget", 1, False)]
    assert [(f.x, f.y, f.character_id, f.facing, f.out) for f in right] == [         # 거울: 1번이 이름판 옆
        (VIEW_W - 67 - 9, 15, "defense", -1, False), (VIEW_W - 79 - 9, 15, "justice", -1, False),
        (VIEW_W - 91 - 9, 15, "finance", -1, False)]


def test_team_frames_are_gold_only_for_the_fighter_now(game):
    frames = _team_frames(hud.Hud().layout(game, marks=LINEUP))
    assert sorted((box.x, box.y, box.color) for box in frames) == sorted([
        (66, 14, hud.INK), (78, 14, hud.GOLD), (90, 14, hud.INK),
        (VIEW_W - 77, 14, hud.GOLD), (VIEW_W - 89, 14, hud.INK), (VIEW_W - 101, 14, hud.INK)])


def test_team_faces_stay_clear_of_the_clock(game):
    frames = _team_frames(hud.Hud().layout(game, marks=LINEUP))
    middle = VIEW_W // 2
    assert frames and all(box.x + box.w <= middle - 9 or box.x >= middle + 9 for box in frames)


def test_a_single_bout_has_no_team_row(game):
    """1대1(연습·자유 겨루기)은 팀이 없다: 팀 칸을 그리지 않는다(큰 얼굴 칸 둘만)."""
    layout = hud.Hud().layout(game)
    assert _team_faces(layout) == [] and _team_frames(layout) == [] and len(layout.portraits) == 2


def test_texts_show_names_on_plates_and_the_seconds(game):
    texts = hud.Hud().layout(game).texts
    names = [text for text in texts if text.text == "기후부"]
    assert len(names) == 2 and {text.align for text in names} == {"center"}
    assert names[0].x + names[1].x == VIEW_W and all(text.outline for text in names)
    seconds = [text for text in texts if text.text == str(match_module.ROUND_TICKS // match_module.TICKS_PER_SECOND)]
    assert len(seconds) == 1 and seconds[0].x == VIEW_W // 2 and seconds[0].color == hud.GOLD


def test_texts_show_the_result_when_the_round_is_over(game):
    from ministry_fighter.inputs import InputFrame
    game.fighters[1].health = 0
    game.step(InputFrame(), InputFrame())
    words = [text.text for text in hud.Hud().layout(game).texts]
    assert hud.TEXT_WIN in words and hud.TEXT_AGAIN in words
    game.result = "right"
    assert hud.TEXT_LOSE in [text.text for text in hud.Hud().layout(game).texts]
    game.result, game.reason = "draw", "time"
    words = [text.text for text in hud.Hud().layout(game).texts]
    assert hud.TEXT_DRAW in words and hud.TEXT_TIME in words


def test_trail_shrinks_one_percent_of_the_full_bar_each_tick(edition):
    """체력 300이면 TRAIL_DELAY틱 뒤부터 틱마다 3씩 준다(줄이 같은 빠르기로 줄어든다)."""
    climate = edition.characters["climate"]
    sized = replace(climate, stats=replace(climate.stats, health=300))
    game = Match(sized, sized, intro=False)
    board = hud.Hud()
    board.layout(game)
    game.fighters[0].health = 150
    board.layout(game)
    game.tick += hud.TRAIL_DELAY + 10
    red = span(boxes_of(board.layout(game), hud.TRAIL), hud.BAR_Y + 3)

    def dots(value):
        return (hud.BAR_W * value + 150) // 300

    assert len(red) == dots(300 - 10 * 3) - dots(150)


def test_practice_clock_shows_infinity(edition):
    climate = edition.characters["climate"]
    texts = [text.text for text in hud.Hud().layout(Match(climate, climate, practice=True, intro=False)).texts]
    assert "∞" in texts and "60" not in texts


# ── 진화 보스(진화 보스 설계 7절) ──

def test_health_bar_shows_the_share_for_a_bigger_pool(edition):
    """최대 체력이 두 배인 보스가 절반 남은 체력 줄 채움은 보통 캐릭터가 절반 남은 것과 같다(줄 길이·모양은 그대로)."""
    climate = edition.characters["climate"]
    boss = replace(climate, stats=replace(climate.stats, health=climate.stats.health * 2))
    plain, big = Match(climate, climate, intro=False), Match(climate, boss, intro=False)
    plain.fighters[1].health, big.fighters[1].health = climate.stats.health // 2, climate.stats.health
    assert (span(boxes_of(hud.Hud().layout(plain), hud.BAR_FILL), hud.BAR_Y + 3)
            == span(boxes_of(hud.Hud().layout(big), hud.BAR_FILL), hud.BAR_Y + 3))


def test_a_boss_health_plate_shows_its_short_name_in_gold(edition):
    """이름판(34도트)에 `재경부 · 진화`(48도트)가 들지 않아 보스는 약칭을 금색으로 쓴다(보통 모습과 갈린다)."""
    climate = edition.characters["climate"]
    boss = replace(climate, id="boss_climate", tag="진화")
    texts = hud.Hud().layout(Match(climate, boss, intro=False)).texts
    names = [text for text in texts if text.text == climate.short_name]
    assert sorted(text.color for text in names) == sorted([hud.WHITE, hud.GOLD])


def test_a_boss_side_shows_one_team_face(edition):
    """3:1 보스전(진화 보스 설계 5절): 보스 쪽 팀은 한 명이라 얼굴 칸 하나다(셋으로 그리면 모자라 멈췄다, 과제 10)."""
    finance, boss = edition.characters["finance"], edition.bosses["boss_finance"]
    lineup = ((("finance", "now"), ("culture", "wait"), ("land", "out")), (("boss_finance", "now"),))
    faces = _team_faces(hud.Hud().layout(Match(finance, boss, intro=False), marks=lineup))
    assert sorted((face.x < VIEW_W // 2, face.character_id, face.out) for face in faces) == [
        (False, "boss_finance", False), (True, "culture", False), (True, "finance", False), (True, "land", True)]


# ── 시작 글·결과 그림(손질 1묶음 과제 3) ──
from ministry_fighter.inputs import InputFrame  # noqa: E402

NEUTRAL = InputFrame()
RESULT_WORDS = {hud.TEXT_WIN, hud.TEXT_LOSE, hud.TEXT_DRAW, hud.TEXT_TIME, hud.TEXT_AGAIN}


def names(layout) -> list:
    return [picture.name for picture in layout.pictures]


def run(match, ticks: int):
    for _ in range(ticks):
        match.step(NEUTRAL, NEUTRAL)
    return match


def ended(match, loser):
    """loser 쪽(0·1·"both") 체력을 0으로 두고 한 틱: KO로 끝난 판."""
    for side in ((0, 1) if loser == "both" else (loser,)):
        match.fighters[side].health = 0
    run(match, 1)
    assert match.phase == "over" and match.reason == "ko"
    return match


def timed_out(match):
    run(match, 3)
    assert match.phase == "over" and match.reason == "time"
    return match


def test_result_words_are_the_office_jokes():
    assert (hud.TEXT_WIN, hud.TEXT_LOSE, hud.TEXT_DRAW, hud.TEXT_TIME) == (
        "승인되었습니다", "반려당하셨습니다", "재검토 바랍니다", "기한 만료")


def test_banner_sizes_match_the_baked_pictures():
    from PIL import Image
    folder = DATA / "banners"
    assert set(hud.BANNER_SIZES) == {path.stem for path in folder.glob("*.png")}
    for name, size in hud.BANNER_SIZES.items():
        assert Image.open(folder / f"{name}.png").size == size, name


def test_ready_shows_during_intro_and_fight_for_one_second(edition):
    match = Match(edition.characters["climate"], edition.characters["defense"])
    assert names(hud.Hud().layout(match)) == []                      # 등장 첫 틱
    seen_ready = False
    while match.phase == "intro":
        run(match, 1)
        if match.phase == "intro":
            expected = ["banner:ready"] if match.tick >= hud.READY_FROM else []
            assert names(hud.Hud().layout(match)) == expected, match.tick
            seen_ready = seen_ready or bool(expected)
    assert seen_ready
    layout = hud.Hud().layout(match)
    assert names(layout) == ["banner:fight"] and all(picture.crisp for picture in layout.pictures)
    run(match, hud.FIGHT_TICKS - 1)
    assert names(hud.Hud().layout(match)) == ["banner:fight"]
    run(match, 1)
    assert names(hud.Hud().layout(match)) == []


def test_no_ready_or_fight_without_intro(game):
    for _ in range(hud.FIGHT_TICKS + 1):
        assert names(hud.Hud().layout(game)) == []
        run(game, 1)


@pytest.mark.parametrize("loser, banner, stamp, line", [
    (1, "victory", "stamp_approve", hud.TEXT_WIN),
    (0, "defeat", "stamp_reject", hud.TEXT_LOSE),
    ("both", "draw", "stamp_hold", hud.TEXT_DRAW),
])
def test_final_round_shows_banner_line_and_stamp_after_delay(game, loser, banner, stamp, line):
    ended(game, loser)
    first = hud.Hud().layout(game, again=False)
    assert names(first) == [f"banner:{banner}"]
    words = [text.text for text in first.texts]
    assert line in words and hud.TEXT_TIME not in words
    assert first.boxes[0] == hud.Box(0, 0, VIEW_W, VIEW_H, hud.INK, hud.RESULT_DIM)   # 상태 표시보다 먼저 칠한다
    assert [box.alpha for box in first.boxes].count(hud.RESULT_BAND) >= 1
    run(game, hud.STAMP_DELAY - 1)
    assert names(hud.Hud().layout(game)) == [f"banner:{banner}"]
    run(game, 1)
    landing = hud.Hud().layout(game).pictures[1]
    width, height = hud.BANNER_SIZES[stamp]
    assert landing.name == f"banner:{stamp}" and landing.w > width and landing.h > height
    run(game, hud.STAMP_LAND)
    layout = hud.Hud().layout(game)
    landed = layout.pictures[1]
    assert (landed.w, landed.h) == (width, height)
    for picture in layout.pictures:                               # 제 크기 도트 그림은 정수 도트 자리
        assert float(picture.x).is_integer() and float(picture.y).is_integer(), picture
    assert (landing.x + landing.w / 2, landing.y + landing.h / 2) == pytest.approx(
        (landed.x + landed.w / 2, landed.y + landed.h / 2))
    assert all(picture.crisp for picture in layout.pictures)


def test_result_stays_between_the_status_rows(edition):
    """결과 그림·글은 상태 표시(위 이름판 y 25 위, 아래 '필살기 준비!' y 107 아래)를 가리지 않는다: y 24~92."""
    climate = edition.characters["climate"]
    match = Match(climate, climate, intro=False, round_ticks=2)
    match.fighters[1].health -= 1
    timed_out(match)
    assert match.result == "left"
    for _ in range(hud.STAMP_DELAY + hud.STAMP_LAND + 2):
        layout = hud.Hud().layout(match, again=True)
        assert hud.TEXT_TIME in [text.text for text in layout.texts]
        for picture in layout.pictures:
            assert 24 <= picture.y and picture.y + picture.h <= 92, picture
        for text in layout.texts:
            if text.text in RESULT_WORDS:
                assert 24 <= text.y and text.y + text.px <= 92, text
        run(match, 1)


def test_stamp_does_not_move_when_motion_is_off(game):
    ended(game, 1)
    layout = hud.Hud().layout(game, motion=False)
    assert names(layout) == ["banner:victory", "banner:stamp_approve"]
    assert (layout.pictures[1].w, layout.pictures[1].h) == hud.BANNER_SIZES["stamp_approve"]
    assert all(float(p.x).is_integer() and float(p.y).is_integer() for p in layout.pictures)


def test_mid_bout_round_shows_only_ko_or_time(edition, game):
    ended(game, 0)
    for _ in range(2):
        layout = hud.Hud().layout(game, final=False)
        assert names(layout) == ["banner:ko"]
        assert not RESULT_WORDS & {text.text for text in layout.texts}
        assert all(box.alpha == 255 for box in layout.boxes)          # 가라앉힘·띠 없음
        run(game, hud.STAMP_DELAY + hud.STAMP_LAND)
    climate = edition.characters["climate"]
    drawn = timed_out(Match(climate, climate, intro=False, round_ticks=2))
    layout = hud.Hud().layout(drawn, final=False)
    assert names(layout) == []
    assert RESULT_WORDS & {text.text for text in layout.texts} == {hud.TEXT_TIME}


def test_new_match_starts_clean(edition, game):
    shared = hud.Hud()
    ended(game, 1)
    run(game, hud.STAMP_DELAY + 2)
    assert len(shared.layout(game).pictures) == 2
    climate = edition.characters["climate"]
    assert shared.layout(Match(climate, climate)).pictures == ()


@pytest.mark.parametrize("outcome, banner, stamp, line", [
    ("right", "defeat", "stamp_reject", hud.TEXT_LOSE),
    ("left", "victory", "stamp_approve", hud.TEXT_WIN),
])
def test_bout_outcome_wins_over_a_drawn_last_round(game, outcome, banner, stamp, line):
    """최종 검토 중요 1: 겨루기를 끝내는 판이 무승부여도(같이 쓰러짐·시간 끝 동률) 결과 그림은 겨루기 결과를 따른다
    (내 마지막 사람과 상대가 같이 쓰러지면 DRAW가 아니라 DEFEAT, 보스와 같이 쓰러지면 VICTORY)."""
    ended(game, "both")
    assert game.result == "draw"
    layout = hud.Hud().layout(game, final=True, outcome=outcome, motion=False)
    assert names(layout) == [f"banner:{banner}", f"banner:{stamp}"]
    words = [text.text for text in layout.texts]
    assert line in words and hud.TEXT_DRAW not in words


def test_heavy_hit_takes_visibly_more_of_the_bar(edition):
    """손질 2묶음 Review Focus 5('약, 강 데미지 차이가 거의 없음'): 체력 줄 73칸에서 기후부 약 한 대는 1칸 넘게, 강 한 대는
    4칸 넘게 줄어든다(체력 240·강 9일 때는 3칸이라 차이가 안 보였다)."""
    climate = edition.characters["climate"]
    full = climate.stats.health
    light = climate.moves["stand_main_light"].hits[0].damage
    heavy = climate.moves["stand_main_heavy"].hits[0].damage

    def bar(health):
        return hud._dots(health, full, hud.BAR_W)

    assert bar(full) - bar(full - light) >= 1
    assert bar(full) - bar(full - heavy) >= 4
    assert hud._dots(240, 240, hud.BAR_W) - hud._dots(240 - 9, 240, hud.BAR_W) < 4      # 바꾸기 전 값은 이 시험에 걸린다




def test_final_stamp_is_big_tilted_and_slapped_on_the_banner(game):
    """사용자 2026-11-18 '도장은 크게, 기울여': 끝내는 판의 도장은 화면 폭의 40% 이상이고 큰 글자 오른쪽 끝에 겹쳐 찍힌다."""
    game.fighters[1].health = 0
    for _ in range(1 + hud.STAMP_DELAY + hud.STAMP_LAND):
        game.step(InputFrame(), InputFrame())
    banner, seal = hud.Hud().layout(game).pictures
    assert seal.name == "banner:stamp_approve" and seal.w >= 0.4 * hud.VIEW_W
    assert seal.x < banner.x + banner.w < seal.x + seal.w                  # 큰 글자 끝에 걸친다
    assert seal.x + seal.w <= hud.VIEW_W and seal.y >= 24 and seal.y + seal.h <= 92


# ── 초필살기 컷인·마무리(2026-11-18 컷인 설계 A안) ──
def _cutin_match(edition, left="defense", right="culture", *, start=1000, length=45):
    game = Match(edition.fighters[left], edition.fighters[right], intro=False)
    game.super_from = (0, start, length)
    return game


def _at(game, age, motion=True):
    game.tick = game.super_from[1] + age
    return hud.Hud().layout(game, motion=motion)


def _cut_pictures(layout):
    return [picture for picture in layout.pictures if picture.name.startswith("art:")]


def test_the_cutin_shows_only_while_the_super_freezes(edition):
    game = _cutin_match(edition)
    name = edition.fighters["defense"].command_names["super"]
    for age in (3, 10, 40):                                       # 0틱은 띠가 아직 화면 밖에서 들어오는 중
        layout = _at(game, age)
        assert _cut_pictures(layout) and any(text.text == name for text in layout.texts), age
    for age in (-1, 45, 60):
        layout = _at(game, age)
        assert not _cut_pictures(layout) and not any(text.text == hud.TEXT_SUPER for text in layout.texts), age


def test_the_cutin_band_slides_in_and_settles(edition):
    game = _cutin_match(edition)
    band = lambda layout: span([box for box in layout.boxes if hud.CUTIN_Y <= box.y < hud.CUTIN_Y + hud.CUTIN_H
                                and box.alpha == 255], hud.CUTIN_Y + 1)
    early, settled = band(_at(game, 1)), band(_at(game, 20))
    assert len(early) < len(settled) == VIEW_W                    # 들어오는 중에는 화면 일부, 자리 잡으면 화면 폭 전부
    still = band(_at(game, 1, motion=False))
    assert still == settled                                       # 움직임 끄기: 처음부터 제자리


def test_the_cutin_is_mirrored_for_the_right_side(edition):
    left = _cutin_match(edition)
    right = Match(edition.fighters["culture"], edition.fighters["defense"], intro=False)
    right.super_from = (1, 1000, 45)
    a, b = _at(left, 20), _at(right, 20)
    art_a, art_b = _cut_pictures(a)[0], _cut_pictures(b)[0]
    assert not art_a.flip and art_b.flip and art_a.x + art_a.w / 2 < VIEW_W / 2 < art_b.x + art_b.w / 2
    name_a = next(text for text in a.texts if text.text == hud.TEXT_SUPER)
    name_b = next(text for text in b.texts if text.text == hud.TEXT_SUPER)
    assert (name_a.align, name_b.align) == ("left", "right") and name_a.x == VIEW_W - name_b.x


def test_the_longest_super_name_fits_in_the_band(edition):
    from ministry_fighter.screens import text_width
    longest = max(edition.fighters.values(), key=lambda character: len(character.command_names["super"]))
    game = Match(longest, edition.fighters["culture"], intro=False)
    game.super_from = (0, 1000, 45)
    layout = _at(game, 20)
    for text in layout.texts:
        if text.text in (longest.command_names["super"], hud.TEXT_SUPER, longest.short_name):
            assert text.x + text_width(text.text, text.px) <= VIEW_W, text.text


def test_a_character_without_illustration_gets_band_and_words_only(edition):
    game = _cutin_match(edition)
    bare = replace(game.fighters[0].character, face_box=None)
    game.fighters[0].character = bare
    layout = _at(game, 20)
    assert not _cut_pictures(layout) and any(text.text == hud.TEXT_SUPER for text in layout.texts)


def test_the_finish_bursts_and_shakes_unless_motion_is_off(edition):
    game = _cutin_match(edition)
    game.super_from = None
    game.super_finish = (1000, 180, 20)
    game.tick = 1000
    names = [picture.name for picture in hud.Hud().layout(game).pictures]
    assert names == [hud.BANNER + "super_ring", hud.BANNER + "super_burst"]
    assert hud.super_shake(game) != 0 and hud.super_shake(game, motion=False) == 0
    game.tick = 1000 + hud.FINISH_RING
    assert not hud.Hud().layout(game).pictures and hud.super_shake(game) == 0
    for tick in range(1000, 1000 + hud.SHAKE_TICKS):
        game.tick = tick
        assert 0 <= hud.stage_camera(game) <= STAGE_W - VIEW_W


def test_fight_banner_and_results_never_overlap_the_cutin(edition):
    game = Match(edition.fighters["defense"], edition.fighters["culture"])   # 등장이 있는 판
    game.phase, game.clock = "fight", 10                                       # 겨루기 첫 1초(FIGHT!)
    game.super_from = (0, 1000, 36)
    game.tick = 1010
    names = [picture.name for picture in hud.Hud().layout(game).pictures]
    assert hud.BANNER + "fight" not in names and any(name.startswith("art:") for name in names)
    game.phase = "over"
    layout = hud.Hud().layout(game)
    assert not _cut_pictures(layout) and not any(text.text == hud.TEXT_SUPER for text in layout.texts)


# ── 받아넘기기 표시: 받으면 받은 쪽 머리 위에 '회수!'(2026-11-19 설계 4절) ──

def caught_texts(game, motion=True):
    return [text for text in hud.Hud().layout(game, motion=motion).texts if text.text == hud.TEXT_CAUGHT]


def middle(game):
    """두 사람 가운데(무대 x 도트): 화면 안쪽 자리."""
    a, b = game.fighters
    return (a.x + b.x) // (2 * SUB)


def test_caught_text_floats_over_the_catcher_for_one_second(game):
    at = middle(game)
    game.caught = (game.tick, 1, at)
    first, = caught_texts(game)
    assert (first.x, first.y, first.px, first.color, first.outline, first.align) == (
        at - hud.stage_camera(game), GROUND_Y - hud.CAUGHT_Y, 9, hud.GOLD, hud.INK, "center")
    game.caught = (game.tick - 6, 1, at)
    assert caught_texts(game)[0].y == GROUND_Y - hud.CAUGHT_Y - 3
    game.caught = (game.tick - 59, 1, at)
    assert caught_texts(game)[0].alpha < 255
    game.caught = (game.tick - 60, 1, at)
    assert caught_texts(game) == []


def test_caught_text_stays_still_without_motion(game):
    seen = set()
    for age in (0, 6, 30, 59):
        game.caught = (game.tick - age, 1, middle(game))
        text, = caught_texts(game, motion=False)
        seen.add((text.y, text.alpha))
    assert seen == {(GROUND_Y - hud.CAUGHT_Y, 255)}


def test_caught_text_hides_for_results_and_the_cutin(game):
    game.caught = (game.tick, 1, middle(game))
    game.super_from = (0, game.tick, 36)                       # 컷인이 보이는 틱
    assert caught_texts(game) == []
    game.super_from = None
    game.phase, game.result, game.reason, game.over_tick = "over", "right", "ko", game.tick   # 받아서 판이 끝났다
    assert caught_texts(game) == []


def test_caught_text_stays_inside_the_screen(game):
    """검토 초점 2: 벽 앞에서 받아도 글이 화면 밖으로 잘리지 않는다."""
    for x in (0, STAGE_W):
        game.caught = (game.tick, 0, x)
        text, = caught_texts(game)
        assert hud.CAUGHT_MARGIN <= text.x <= VIEW_W - hud.CAUGHT_MARGIN


def test_a_new_catch_restarts_the_caught_text(game):
    """검토 초점 3: 연습 판에서 연달아 받으면 '회수!'가 처음부터 다시 뜬다."""
    game.caught = (game.tick - 59, 1, middle(game))
    fading, = caught_texts(game)
    game.caught = (game.tick, 1, middle(game))
    fresh, = caught_texts(game)
    assert fading.alpha < 255 == fresh.alpha


def test_caught_text_takes_the_place_of_the_fight_banner(edition):
    """최종 검토 사소 1(중요로 올림): 겨루기 첫 1초에 받으면 FIGHT! 대신 '회수!'만 보인다(컷인 선례처럼 겹치지 않게)."""
    climate = edition.characters["climate"]
    game = Match(climate, climate)
    while game.phase != "fight":
        game.step(InputFrame(), InputFrame())

    def names():
        return [picture.name for picture in hud.Hud().layout(game).pictures]

    assert hud.BANNER + "fight" in names()
    game.caught = (game.tick, 1, middle(game))
    assert hud.BANNER + "fight" not in names() and caught_texts(game)


# ── 받아넘기기 표시: 받는 창 동안 몸 테두리 빛(2026-11-19 설계 4절) ──

def test_counter_glow_follows_the_window_and_blinks(edition):
    """빛은 받는 창(catching) 안에서만, 창 첫 틱부터 4틱 켬·2틱 끔. 움직임 끄기면 창 동안 늘 켠다."""
    game = Match(edition.characters["budget"], edition.characters["climate"], intro=False)
    me = game.fighters[0]
    for frame in (hold(2), hold(1), tap(4, "main_light")):              # ↓↙← + 약(한 번 더 검토)
        game.step(frame, InputFrame())
    first, last = me.move.counter.window
    seen, still = {}, {}
    while me.move is not None and me.move.counter is not None:
        seen[me.move_tick] = hud.counter_glow(me)
        still[me.move_tick] = hud.counter_glow(me, motion=False)
        game.step(InputFrame(), InputFrame())
    assert first - 1 in seen and last + 1 in seen                       # 창 앞뒤 틱도 보았다
    assert not seen[first - 1] and not seen[last + 1]
    assert [seen[tick] for tick in range(first, first + 6)] == [True] * 4 + [False] * 2
    assert all(still[tick] for tick in range(first, last + 1))
    assert not any(lit for tick, lit in still.items() if not first <= tick <= last)


def test_fighters_without_a_counter_never_glow(game):
    for _ in range(30):
        game.step(tap(5, "main_heavy"), InputFrame())
        assert not any(hud.counter_glow(fighter, motion=False) for fighter in game.fighters)


# ── 콤보 수 'N HIT'(콤보 설계 6.1절, 2026-11-20) ──

def _combo_texts(game, motion=True):
    return [text for text in hud.Hud().layout(game, motion=motion).texts if text.text.endswith(hud.TEXT_HIT)]


def test_combo_text_shows_from_two_hits_on_the_attacker_side(game):
    game.combo_marks[0] = (3, game.tick)
    (text,) = _combo_texts(game, motion=False)
    assert (text.text, text.align, text.x, text.y) == ("3 HIT", "left", hud.COMBO_X, hud.COMBO_Y)
    assert (text.color, text.outline, text.px) == (hud.GOLD, hud.INK, hud.COMBO_PX)
    game.combo_marks[0], game.combo_marks[1] = None, (2, game.tick)
    (text,) = _combo_texts(game, motion=False)
    assert (text.text, text.align, text.x) == ("2 HIT", "right", VIEW_W - hud.COMBO_X)


def test_both_sides_can_show_a_combo_at_once(game):
    game.combo_marks[0], game.combo_marks[1] = (2, game.tick), (5, game.tick)
    assert sorted(text.text for text in _combo_texts(game)) == ["2 HIT", "5 HIT"]


def test_single_hit_shows_nothing(game):
    game.combo_marks[0] = (1, game.tick)
    assert _combo_texts(game) == []


def test_combo_text_goes_away_after_a_second(game):
    game.combo_marks[0] = (4, game.tick)
    game.tick += hud.COMBO_TICKS - 1
    assert len(_combo_texts(game)) == 1
    game.tick += 1
    assert _combo_texts(game) == []


def test_combo_text_bumps_and_fades_only_with_motion(game):
    """수가 오르면 잠깐 2도트 튀어 오른다. 글자 크기는 그대로다(게임 글꼴은 16화소 배수에서만 또렷해 크기를 바꾸면
    화면 배율마다 달라진다)."""
    game.combo_marks[0] = (4, game.tick)
    assert _combo_texts(game, motion=True)[0].y == hud.COMBO_Y - hud.COMBO_BUMP
    assert _combo_texts(game, motion=False)[0].y == hud.COMBO_Y
    assert {_combo_texts(game, motion=flag)[0].px for flag in (True, False)} == {hud.COMBO_PX}
    game.tick += hud.COMBO_BUMP_TICKS
    assert _combo_texts(game, motion=True)[0].y == hud.COMBO_Y
    game.tick = game.combo_marks[0][1] + hud.COMBO_TICKS - 3
    assert _combo_texts(game, motion=True)[0].alpha < 255
    assert _combo_texts(game, motion=False)[0].alpha == 255


def test_combo_text_sits_below_the_name_plate_and_clear_of_the_meter(game):
    game.combo_marks[0] = (12, game.tick)
    (text,) = _combo_texts(game)
    assert text.y >= 26 and text.y + hud.COMBO_PX <= VIEW_H - 20 and text.px in (5, 6, 8)      # 판 짜기가 쓰는 글자 크기


def test_combo_text_is_hidden_after_the_match(game):
    game.combo_marks[0] = (4, game.tick)
    game.phase = "over"
    assert _combo_texts(game) == []


def test_combo_text_is_hidden_during_the_cutin(edition):
    game = _cutin_match(edition)
    game.tick = game.super_from[1] + 5
    game.combo_marks[0] = (4, game.tick)
    assert _combo_texts(game) == []


def test_a_real_combo_reaches_the_screen(game):
    game.fighters[0].x, game.fighters[1].x = 150 * SUB, 170 * SUB
    game.step(tap(5, "main_light"), InputFrame())
    for _ in range(40):
        game.step(tap(5, "main_heavy"), InputFrame())
        if game.combos[0] == 2:
            break
    assert [text.text for text in _combo_texts(game)] == ["2 HIT"]


# ── 겨루기 앞 연출(손질 다섯 설계 5절, 2026-11-25) ──
from ministry_fighter import prelude as prelude_module  # noqa: E402


def _rival_match(edition, **options):
    show = prelude_module.rival(((0, "굴뚝 연기부터 줄이시죠!"), (1, "공장은 돌아가야죠!")))
    return Match(edition.characters["climate"], edition.characters["industry"], prelude=show, **options)


def test_ready_counts_from_the_end_of_the_prelude(edition):
    """앞 연출 동안에는 READY가 없고, 등장 차례가 시작된 뒤 READY_FROM틱부터 READY(앞 연출 길이를 세지 않는다)."""
    match = _rival_match(edition)
    while match.phase == "prelude":
        assert "banner:ready" not in names(hud.Hud().layout(match)), match.tick
        run(match, 1)
    start = match.tick
    while match.phase == "intro":
        expected = match.tick - start >= hud.READY_FROM
        assert ("banner:ready" in names(hud.Hud().layout(match))) is expected, match.tick
        run(match, 1)


def test_face_and_name_follow_shown(edition):
    """그릴 캐릭터(look)가 있으면 얼굴 칸·이름이 그 캐릭터다(무대 변신 앞의 원래 모습, 설계 7.1)."""
    match = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    match.fighters[1].look = edition.characters["budget"]
    layout = hud.Hud().layout(match)
    assert [face.character_id for face in layout.portraits[:2]] == ["climate", "budget"]
    assert edition.characters["budget"].short_name in [text.text for text in layout.texts]
    assert edition.characters["defense"].short_name not in [text.text for text in layout.texts]


def test_prelude_length_is_the_same_without_motion(edition):
    """움직임 끄기여도 앞 연출의 길이는 같다(규칙은 설정과 무관): 차례가 바뀌는 틱이 같다."""
    one, other = _rival_match(edition), _rival_match(edition)
    while one.phase == "prelude":
        hud.Hud().layout(one, motion=True)
        hud.Hud().layout(other, motion=False)
        run(one, 1)
        run(other, 1)
        assert one.phase == other.phase


def _rival_between(edition, rival, swap: bool):
    """맞수 한 쌍이 swap이면 자리를 바꿔 선 판(먼저 말하는 쪽은 늘 rival.first)."""
    left, right = (rival.second, rival.first) if swap else (rival.first, rival.second)
    first_side = 1 if swap else 0
    show = prelude_module.rival(((first_side, rival.lines[rival.first]), (1 - first_side, rival.lines[rival.second])))
    return Match(edition.characters[left], edition.characters[right], prelude=show)


@pytest.mark.parametrize("swap", [False, True])
def test_rival_bubble_stays_on_screen_below_the_bars(edition, swap):
    """말풍선(흰 바탕·먹 테두리)이 체력 줄·이름 아래(y ≥ 28)에서 화면 안에 있고, 대사 전체가 풍선 안에 든다(여섯 쌍)."""
    from ministry_fighter.screens import text_width
    for rival in edition.rivals:
        match = _rival_between(edition, rival, swap)
        for until in (prelude_module.FIRST_FROM, 40, 79, prelude_module.SECOND_FROM, 120, 144):
            run(match, until - match.prelude_tick)
            boxes, texts = hud.prelude_layers(match, True)
            assert boxes and len(texts) == 1, (rival.first, until)
            for box in boxes:
                assert 0 <= box.x and box.x + box.w <= VIEW_W and hud.BUBBLE_TOP - 1 <= box.y < GROUND_Y, box
                assert box.y >= 28, box
            bubble = max((box for box in boxes if box.color == hud.WHITE), key=lambda box: box.w * box.h)
            side, line = (rival.first, rival.lines[rival.first]) if until < prelude_module.SECOND_FROM \
                else (rival.second, rival.lines[rival.second])
            text = texts[0]
            assert bubble.x <= text.x and text.x + text_width(line, text.px) <= bubble.x + bubble.w, (line, until)
            assert line.startswith(text.text)


def test_rival_bubble_sits_over_the_speaker(edition):
    rival = edition.rivals[0]
    match = _rival_between(edition, rival, swap=False)
    run(match, 30)
    boxes, _ = hud.prelude_layers(match, True)
    bubble = max((box for box in boxes if box.color == hud.WHITE), key=lambda box: box.w * box.h)
    speaker_x = match.fighters[0].x // SUB - hud.stage_camera(match, True)
    assert bubble.x <= speaker_x <= bubble.x + bubble.w
    assert any(box.color == edition.characters[rival.first].accent for box in boxes)     # 아랫줄은 말하는 부처 대표색


# ── 맞수 가운데 번개(손질 다섯 설계 6.4, 2026-11-25 영상 의견) ──
BOLT_ZONE = hud.BUBBLE_TOP + hud.BUBBLE_H + 4          # 말풍선 꼬리 끝 아래 첫 줄: 번개·섬광·불티는 이 줄부터


def _ends(match, motion: bool = True) -> tuple:
    """번개 양 끝(화면 x): 왼쪽 사람 + BOLT_GAP, 오른쪽 사람 − BOLT_GAP."""
    left, right = sorted(fighter.x // SUB - hud.stage_camera(match, motion) for fighter in match.fighters)
    return left + hud.BOLT_GAP, right - hud.BOLT_GAP


def _bolt(boxes) -> list:
    return [box for box in boxes if box.y >= BOLT_ZONE]


def _white_columns(boxes) -> set:
    return {x for box in _bolt(boxes) if box.color == hud.WHITE for x in range(box.x, box.x + box.w)}


def _flash(boxes) -> list:
    """가운데 섬광: 폭 15 이상인 흰 상자(번개 줄기·잔가지는 폭 1, 가운데 반짝은 7 이하)."""
    return [box for box in _bolt(boxes) if box.color == hud.WHITE and box.w >= 15]


def _lit(start: int, stop: int, step: int = 1) -> int:
    """깜빡여 꺼진 박이 아닌 첫 틱."""
    return next(tick for tick in range(start, stop, step) if not hud.bolt_dark(tick, True))


@pytest.mark.parametrize("swap", [False, True])
def test_rival_bolt_links_the_two_fighters(edition, swap):
    """여섯 쌍 모두: 두 사람 앞(BOLT_GAP)부터 가운데까지 모든 열에 흰 심이 있고, 말풍선 띠(꼬리 끝까지)에는
    말풍선 상자만 있다(번개가 말풍선을 덮지 않는다)."""
    for rival in edition.rivals:
        match = _rival_between(edition, rival, swap)
        run(match, _lit(30, 70))
        boxes, _ = hud.prelude_layers(match, True)
        x0, x1 = _ends(match)
        assert x1 - x0 > 20, rival.first
        assert set(range(x0, x1 + 1)) <= _white_columns(boxes), rival.first
        frame = max((box for box in boxes if box.color == hud.INK and box.y < BOLT_ZONE), key=lambda box: box.w * box.h)
        for box in boxes:
            assert box.y >= BOLT_ZONE or (frame.x <= box.x and box.x + box.w <= frame.x + frame.w), box
            assert 0 <= box.x and box.x + box.w <= VIEW_W and box.y + box.h <= GROUND_Y, box


def test_rival_bolt_halves_take_each_sides_accent(edition):
    """왼쪽 반의 빛 테는 왼쪽 사람 대표색, 오른쪽 반은 오른쪽 사람 대표색. 밝은 바탕에서도 보이게 옅은 먹 그림자."""
    rival = edition.rivals[0]
    match = _rival_between(edition, rival, swap=False)
    run(match, _lit(40, 70))
    bolt = _bolt(hud.prelude_layers(match, True)[0])
    left, right = sorted(match.fighters, key=lambda fighter: fighter.x)
    x0, x1 = _ends(match)
    middle = (x0 + x1) // 2
    on_left = {box.color for box in bolt if box.x + box.w <= middle - 3}
    on_right = {box.color for box in bolt if box.x >= middle + 3}
    assert left.character.accent in on_left and right.character.accent not in on_left
    assert right.character.accent in on_right and left.character.accent not in on_right
    assert any(box.color == hud.INK and box.alpha < 255 for box in bolt)


def test_rival_bolt_changes_shape_every_two_ticks(edition):
    """모양은 BOLT_TICKS(2)틱마다 새로 갈라진다. 같은 틱은 언제나 같다(난수 없음)."""
    tick = next(tick for tick in range(30, 70, 2) if not hud.bolt_dark(tick, True) and not hud.bolt_dark(tick + 2, True))
    match = _rival_between(edition, edition.rivals[0], swap=False)
    run(match, tick)
    first = hud.prelude_layers(match, True)[0]
    assert hud.prelude_layers(match, True)[0] == first
    run(match, 1)
    assert _bolt(hud.prelude_layers(match, True)[0]) == _bolt(first)
    run(match, 1)
    assert _bolt(hud.prelude_layers(match, True)[0]) != _bolt(first)


def test_rival_bolt_flickers_now_and_then_but_not_in_a_burst(edition):
    """말이 시작된 뒤 가끔 한 박 꺼진다(가운데 반짝만 남는다). 자라는 동안·터지는 동안은 꺼지지 않는다."""
    dark = [tick for tick in range(prelude_module.RIVAL_TICKS) if hud.bolt_dark(tick, True)]
    assert 3 <= len(dark) <= 20
    for start in (prelude_module.FIRST_FROM, prelude_module.SECOND_FROM):
        assert not any(start <= tick < start + hud.BURST_TICKS for tick in dark)
    assert all(tick >= prelude_module.FIRST_FROM for tick in dark)
    assert not any(hud.bolt_dark(tick, False) for tick in range(prelude_module.RIVAL_TICKS))
    match = _rival_between(edition, edition.rivals[0], swap=False)
    run(match, dark[0])
    x0, x1 = _ends(match)
    assert len(_white_columns(hud.prelude_layers(match, True)[0]) & set(range(x0, x1 + 1))) <= 7


def test_rival_bolt_grows_from_both_ends(edition):
    """0~15틱에 두 사람 쪽에서 뻗어 나와 15틱에 가운데에서 만난다."""
    match = _rival_between(edition, edition.rivals[0], swap=False)
    run(match, 5)
    x0, x1 = _ends(match)
    middle = (x0 + x1) // 2
    columns = _white_columns(hud.prelude_layers(match, True)[0])
    assert {x0, x1} <= columns and not columns & set(range(middle - 3, middle + 4))
    run(match, prelude_module.FIRST_FROM - 5)
    x0, x1 = _ends(match)                                                         # 15틱은 흔들려 카메라가 옮겨 있다
    assert set(range(x0, x1 + 1)) <= _white_columns(hud.prelude_layers(match, True)[0])


def test_rival_clash_bursts_when_a_bubble_opens(edition):
    """말풍선이 뜰 때(15·80틱) 가운데에 큰 흰 섬광이 터지고 불티가 퍼진다. 그 사이에는 섬광이 없다."""
    match = _rival_between(edition, edition.rivals[0], swap=False)
    for start in (prelude_module.FIRST_FROM, prelude_module.SECOND_FROM):
        run(match, start + 1 - match.prelude_tick)
        x0, x1 = _ends(match)
        middle = (x0 + x1) // 2
        flash = _flash(hud.prelude_layers(match, True)[0])
        assert flash and all(abs(box.x + box.w // 2 - middle) <= 2 for box in flash), start
        run(match, 4)
        embers = [box for box in _bolt(hud.prelude_layers(match, True)[0])
                  if box.color == hud.GOLD and box.w == box.h == 1 and abs(box.x - middle) >= 6]
        assert len(embers) >= hud.EMBERS // 2, start
        run(match, 30)
        assert not _flash(hud.prelude_layers(match, True)[0]), start


def test_rival_shake_only_at_bubble_open_with_motion(edition):
    """말풍선이 뜰 때 짧게 가로로 흔들린다(움직임일 때만). 카메라에 더해져 몸·번개가 함께 흔들린다."""
    match = _rival_between(edition, edition.rivals[0], swap=False)
    run(match, prelude_module.FIRST_FROM)
    assert hud.prelude_shake(match, True) != 0 and hud.prelude_shake(match, False) == 0
    assert hud.stage_camera(match, True) - hud.stage_camera(match, False) == hud.prelude_shake(match, True)
    run(match, 40 - match.prelude_tick)
    assert hud.prelude_shake(match, True) == 0
    run(match, prelude_module.SECOND_FROM + 1 - match.prelude_tick)
    assert hud.prelude_shake(match, True) != 0
    evolve = _evolve_match(edition)
    while evolve.phase == "prelude":
        assert hud.prelude_shake(evolve, True) == 0, evolve.prelude_tick
        run(evolve, 1)


def test_rival_bolt_stands_still_without_motion(edition):
    """움직임 끄기: 처음부터 끝까지 같은 번개 한 줄기(자라기·깜빡임·섬광·불티·흔들림 없음), 145틱부터 없다."""
    rival = edition.rivals[0]
    match = _rival_between(edition, rival, swap=False)
    seen = []
    for tick in (2, 20, 60, 120):
        run(match, tick - match.prelude_tick)
        boxes, texts = hud.prelude_layers(match, False)
        seen.append(_bolt(boxes))
        assert not _flash(boxes) and hud.prelude_shake(match, False) == 0
        if tick == 20:
            assert texts[0].text == rival.lines[rival.first]                     # 움직임 끄기면 글이 한 번에
    assert seen[0] and all(bolt == seen[0] for bolt in seen)
    x0, x1 = _ends(match, False)
    assert set(range(x0, x1 + 1)) <= {x for box in seen[0] if box.color == hud.WHITE for x in range(box.x, box.x + box.w)}
    run(match, prelude_module.BUBBLE_TO - match.prelude_tick)
    assert match.phase == "prelude" and not _bolt(hud.prelude_layers(match, False)[0])
    assert not _bolt(hud.prelude_layers(match, True)[0])


@pytest.mark.parametrize("where", ["together", "wall"])
def test_rival_bolt_when_fighters_stand_close(edition, where):
    """두 사람이 겹쳐 서도(번개 길이 0 이하) 오류 없이 가운데 반짝·섬광만, 벽에 붙어도 상자가 화면 안."""
    match = _rival_between(edition, edition.rivals[0], swap=False)
    if where == "together":
        match.fighters[1].x = match.fighters[0].x
    else:
        match.fighters[0].x, match.fighters[1].x = 4 * SUB, 30 * SUB
    for tick in (5, prelude_module.FIRST_FROM, 40, prelude_module.SECOND_FROM + 2):
        run(match, tick - match.prelude_tick)
        boxes, _ = hud.prelude_layers(match, True)
        assert all(0 <= box.x and box.x + box.w <= VIEW_W and box.y + box.h <= GROUND_Y for box in boxes), tick
        if where == "together":
            assert len(_white_columns(boxes)) <= 2 * hud.FLASH_R + 1, tick


def test_rival_bolt_never_covers_the_bubble(edition):
    """설계 6.4 '실패로 보는 것': 여섯 쌍·양쪽 자리·움직임 켬·끔으로 앞 연출 내내 번개·섬광·불티 상자는 말풍선 꼬리
    아래(BOLT_ZONE)·땅 위·화면 안이고 말풍선 상자와 겹치지 않는다(최종 검토: 자르기를 없애면 91틱 불티가 꼬리에 겹친다)."""
    def overlaps(a, b) -> bool:
        return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h
    for rival in edition.rivals:
        for swap in (False, True):
            for motion in (True, False):
                match = _rival_between(edition, rival, swap)
                while match.phase == "prelude":
                    bolt, bubble, words = [], [], []
                    hud._bolt(match, match.prelude, motion, bolt)
                    hud._bubble(match, match.prelude, motion, bubble, words)
                    where = (rival.first, swap, motion, match.prelude_tick)
                    for box in bolt:
                        assert box.y >= BOLT_ZONE and box.y + box.h <= GROUND_Y, (where, box)
                        assert 0 <= box.x and box.x + box.w <= VIEW_W, (where, box)
                        assert not any(overlaps(box, other) for other in bubble), (where, box)
                    run(match, 1)


def test_rival_bolt_box_count_stays_small(edition):
    """체험판(브라우저 Python)도 같은 상자를 칠하니 한 틱 상자 수를 500 아래로."""
    most = 0
    for rival in edition.rivals:
        match = _rival_between(edition, rival, swap=False)
        while match.phase == "prelude":
            most = max(most, len(hud.prelude_layers(match, True)[0]))
            run(match, 1)
    assert 0 < most < 500


def test_prelude_layers_join_the_layout_only_during_the_prelude(edition):
    match = _rival_between(edition, edition.rivals[0], swap=False)
    run(match, 30)
    boxes, texts = hud.prelude_layers(match, True)
    layout = hud.Hud().layout(match)
    assert set(boxes) <= set(layout.boxes) and set(texts) <= set(layout.texts)
    run(match, prelude_module.RIVAL_TICKS)
    assert hud.prelude_layers(match, True) == ([], [])


def _evolve_match(edition):
    show = prelude_module.evolve(1, edition.characters["budget"])
    return Match(edition.characters["climate"], edition.bosses["boss_budget"], prelude=show)


def test_stage_evolve_faces_and_name_swap_with_the_body(edition):
    match = _evolve_match(edition)
    run(match, prelude_module.EVOLVE_SWAP - 1)
    layout = hud.Hud().layout(match)
    names_ = {text.text: text for text in layout.texts}
    assert layout.portraits[1].character_id == "budget" and names_["기획처"].color == hud.WHITE
    run(match, 1)
    layout = hud.Hud().layout(match)
    names_ = {text.text: text for text in layout.texts}
    assert layout.portraits[1].character_id == "boss_budget" and names_["기획처"].color == hud.GOLD


def test_stage_evolve_glow_hugs_the_body(edition):
    """기운(보스 대표색)이 발밑에서 차오르고 90~149틱에 흰 빛이 몸 둘레(GLOW_SHAPE)만 덮는다. 화면 전체 상자는 없다."""
    match = _evolve_match(edition)
    boss = edition.bosses["boss_budget"]
    run(match, 40)
    aura, _ = hud.prelude_layers(match, True)
    assert any(box.color == boss.accent for box in aura)
    seen_white = False
    while match.phase == "prelude":
        boxes, texts = hud.prelude_layers(match, True)
        assert not texts and all(box.w < VIEW_W // 2 for box in boxes), match.prelude_tick
        feet = match.fighters[1].x // SUB - hud.stage_camera(match, True)
        for box in boxes:
            if box.color == hud.WHITE and box.w > 2:
                seen_white = True
                assert prelude_module.GLOW_FROM <= match.prelude_tick < prelude_module.GLOW_TO
                assert feet - 20 <= box.x and box.x + box.w <= feet + 20 and GROUND_Y - 58 <= box.y, box
        run(match, 1)
    assert seen_white


def test_stage_evolve_without_motion_cuts_at_the_swap(edition):
    match = _evolve_match(edition)
    while match.phase == "prelude":
        assert hud.prelude_layers(match, False) == ([], []), match.prelude_tick
        expected = "budget" if match.prelude_tick < prelude_module.EVOLVE_SWAP else "boss_budget"
        assert match.fighters[1].shown.id == expected
        run(match, 1)


def test_stage_evolve_team_face_follows_the_body_too(edition):
    """최종 검토: 팀 얼굴 칸의 지금 칸(now)도 몸이 바뀌기 전에는 바탕 캐릭터다(설계 7.1 '얼굴 칸은 몸과 함께')."""
    match = _evolve_match(edition)
    marks = ((("climate", "now"), ("defense", "wait"), ("budget", "wait")), (("boss_budget", "now"),))
    run(match, prelude_module.EVOLVE_SWAP - 1)
    faces = [face.character_id for face in hud.Hud().layout(match, marks=marks).portraits]
    assert "boss_budget" not in faces and faces.count("budget") >= 2           # 큰 칸과 팀 칸 모두 바탕
    run(match, 1)
    faces = [face.character_id for face in hud.Hud().layout(match, marks=marks).portraits]
    assert faces.count("boss_budget") == 2


# ── 보스 말풍선(보스 말풍선 설계 5.3절, 2026-11-27) ──
BOSS_LINES = {"boss_finance": "여기까지 오셨군요. 이제 제대로 셈해 봅시다.", "boss_budget": "이 대회의 마지막 결재는 제가 합니다."}


def _talk_match(edition, boss: str = "boss_finance", mine: str = "climate", *, evolve: bool = False, swap: bool = False):
    talk = ((1, edition.boss_lines[boss]), (0, edition.boss_replies[boss][mine]))
    show = prelude_module.evolve(1, edition.characters[edition.boss_bases[boss]], talk) if evolve \
        else prelude_module.talk(talk)
    match = Match(edition.characters[mine], edition.bosses[boss], prelude=show)
    if swap:                                             # 보스가 화면 왼쪽에 서도 자리는 그대로
        match.fighters[0].x, match.fighters[1].x = match.fighters[1].x, match.fighters[0].x
    return match


def _bubble_box(boxes):
    return max((box for box in boxes if box.color == hud.WHITE), key=lambda box: box.w * box.h)


def test_shipped_boss_lines_are_the_evolution_lines(edition):
    assert {boss: edition.boss_lines[boss] for boss in BOSS_LINES} == BOSS_LINES


@pytest.mark.parametrize("evolve", [False, True])
def test_boss_talk_has_no_bolt(edition, evolve):
    """보스 말풍선에는 번개·섬광·불티가 없다: 말풍선이 보이는 모든 틱에 상자는 말풍선 띠 안에만(무대 변신의 기운은
    변신 시간 150틱 안에서만)."""
    match = _talk_match(edition, evolve=evolve)
    first = prelude_module.EVOLVE_TALK_FIRST if evolve else prelude_module.TALK_FIRST
    run(match, first)
    while match.phase == "prelude":
        boxes, texts = hud.prelude_layers(match, True)
        if texts and match.prelude_tick >= prelude_module.EVOLVE_TICKS * evolve:
            assert all(box.y < BOLT_ZONE for box in boxes), (match.prelude_tick, [b for b in boxes if b.y >= BOLT_ZONE])
        run(match, 1)


@pytest.mark.parametrize("boss", sorted(BOSS_LINES))
@pytest.mark.parametrize("swap", [False, True])
def test_boss_bubble_is_two_lines_and_stays_on_screen(edition, boss, swap):
    from ministry_fighter.screens import text_width
    match = _talk_match(edition, boss, swap=swap)
    run(match, prelude_module.TALK_SECOND - 1)
    boxes, texts = hud.prelude_layers(match, True)
    lines = prelude_module.split_line(BOSS_LINES[boss])
    assert len(lines) == 2 and tuple(text.text for text in texts) == lines
    for box in boxes:
        assert 0 <= box.x and box.x + box.w <= VIEW_W, box
        assert box.y >= hud.TEAM_Y + hud.TEAM_SIZE, box                  # 팀 얼굴 칸 아래
    bubble = _bubble_box(boxes)
    assert bubble.y + bubble.h == hud.BUBBLE_TOP + hud.BUBBLE_H            # 아래 끝은 한 줄 말풍선과 같다
    assert bubble.h == hud.BUBBLE_H + hud.BUBBLE_LINE
    assert all(bubble.x <= text.x and text.x + text_width(text.text, text.px) <= bubble.x + bubble.w for text in texts)
    assert texts[1].y - texts[0].y == hud.BUBBLE_LINE


def test_boss_bubble_width_stays_while_the_words_come(edition):
    match = _talk_match(edition)
    widths, counts = set(), set()
    for until in (prelude_module.TALK_FIRST, 30, 50, 70, prelude_module.TALK_SECOND - 1):
        run(match, until - match.prelude_tick)
        boxes, texts = hud.prelude_layers(match, True)
        bubble = _bubble_box(boxes)
        widths.add((bubble.w, bubble.h, bubble.y))
        counts.add(len(texts))
    assert len(widths) == 1 and counts == {1, 2}


def test_reply_bubble_is_one_line_over_my_fighter(edition):
    match = _talk_match(edition)
    run(match, prelude_module.TALK_SECOND + 30)
    boxes, texts = hud.prelude_layers(match, True)
    assert [text.text for text in texts] == ["탄소 값도 셈하시죠!"[:len(texts[0].text)]] and len(texts) == 1
    bubble = _bubble_box(boxes)
    assert bubble.h == hud.BUBBLE_H
    mine_x = match.fighters[0].x // SUB - hud.stage_camera(match, True)
    assert bubble.x <= mine_x <= bubble.x + bubble.w
    assert any(box.color == edition.characters["climate"].accent for box in boxes)


def test_boss_bubble_without_motion_shows_both_lines_at_once(edition):
    match = _talk_match(edition)
    run(match, prelude_module.TALK_FIRST)
    _, texts = hud.prelude_layers(match, False)
    assert tuple(text.text for text in texts) == prelude_module.split_line(BOSS_LINES["boss_finance"])


def test_evolve_talk_keeps_the_aura_and_adds_the_bubble(edition):
    match = _talk_match(edition, evolve=True)
    run(match, 60)
    boxes, texts = hud.prelude_layers(match, True)
    assert boxes and not texts                                           # 변신 중: 기운만
    run(match, 130 - match.prelude_tick)
    boxes, texts = hud.prelude_layers(match, True)
    assert boxes and texts and texts[0].text.startswith("여")


# ── 달리기 점프 잔상(2026-11-28 설계): 3·6·9틱 전 자리, 움직임 끄기면 없다 ──

def _run_jumper(edition, air_ticks: int):
    me = Fighter(edition.characters["climate"], 100 * SUB, 1)
    for direction in (6, 5, 6, 9, 9, 9, 9, 9) + (5,) * (air_ticks - 1):
        me.step(hold(direction))
    assert me.run_jumping() and len(me.trail) == min(air_ticks, 10)
    return me


def test_run_jump_ghosts_follow_ages_and_vanish_without_motion(edition):
    me = _run_jumper(edition, 15)
    ghosts = hud.run_jump_ghosts(me)
    assert [g.alpha for g in ghosts] == list(hud.GHOST_ALPHA)
    assert [(g.x, g.y, g.anim, g.frame, g.facing) for g in ghosts] == [me.trail[-1 - age] for age in hud.GHOST_AGES]
    assert hud.run_jump_ghosts(me, motion=False) == ()


def test_early_run_jump_shows_only_the_ghosts_it_has(edition):
    me = _run_jumper(edition, 5)                          # 지난 자리 다섯 → 3틱 전 하나만
    assert [g.alpha for g in hud.run_jump_ghosts(me)] == [hud.GHOST_ALPHA[-1]]


def test_plain_jump_and_standing_have_no_ghosts(edition):
    me = Fighter(edition.characters["climate"], 100 * SUB, 1)
    for direction in (9,) * 5 + (5,) * 12:
        me.step(hold(direction))
    assert me.state == "air" and hud.run_jump_ghosts(me) == ()

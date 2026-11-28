"""「정부대전」 화면 배치(3단계, A안 '층진 금속 틀', 2026-11-13 사용자 결정): 제목·팀 짜기·대진 소개·결과·우승·안내와
멈춤 메뉴·기술표.

screens.py는 Qt 없이 화면마다 칠할 층(hud.Layout)을 낸다. 앱 창(render.GamePainter)과 브라우저 확인판이 같은 층을
칠한다. 한 층은 상자 → 몸 그림 → 얼굴 칸 → 글자 순서로 칠한다.
"""
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter

from ministry_fighter import content, flow, hud, labels, movelist, render, screens
from ministry_fighter.flow import RESULT_DELAY, VERSUS_TICKS, Game
from ministry_fighter.hud import Box, Figure, Layout, Portrait
from ministry_fighter.inputs import InputFrame
from ministry_fighter.match import Match
from ministry_fighter.progress import Progress
from ministry_fighter.tournament import Tournament
from ministry_fighter.view_math import VIEW_H, VIEW_W
from tools.dev_ministry_fighter_balance import SeededDice

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
MINE = ("climate", "defense", "climate")
THEIRS = (("defense", "climate", "defense"), ("climate", "defense", "defense"), ("defense", "defense", "climate"),
          ("climate", "climate", "defense"), ("defense", "climate", "climate"))



def _k(text: str) -> str:
    """키 이름 문구 틀을 기본 배치로 채운 글(조작키 바꾸기 2026-11-27: 화면은 Game.key_text로 채운다)."""
    from ministry_fighter import keymap
    return keymap.fill(text, keymap.DEFAULT)

@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


from ministry_fighter import keymap  # noqa: E402

# 바꾼 배치(조작키 바꾸기 시험): WASD 이동, J·K 장비 약·강, U·I 몸 약·강
REBOUND = keymap.DEFAULT
for _action, _vk in (("up", 0x57), ("left", 0x41), ("down", 0x53), ("right", 0x44), ("main_light", 0x4A),
                     ("main_heavy", 0x4B), ("sub_light", 0x55), ("sub_heavy", 0x49)):
    REBOUND = keymap.assign(REBOUND, _action, _vk)
ANSWERED = None      # 우리 기관(2026-11-18부터 새 대회에서 묻지 않는다)


def saved(stage: int = 0) -> Progress:
    return Progress(home=ANSWERED, tournament=Tournament(MINE, THEIRS, stage))


def game_at(edition, start: Progress | None = None, **options) -> Game:
    start = start if start is not None else Progress(home=ANSWERED)
    return Game(edition, start, dice=SeededDice(1), **options)


def press(game: Game, *actions: str) -> None:
    for action in actions:
        game.key_down(action)
        game.key_up(action)


def run(game: Game, ticks: int) -> None:
    for _ in range(ticks):
        game.tick()


def choose(game: Game, prefix: str) -> None:
    if game.mode == "title":                                     # 막 온 제목은 확인 키를 잠깐 버린다(과제 4)
        run(game, max(0, flow.TITLE_GUARD_TICKS - game.clock))
    lines = game.menu_labels()
    index = next(i for i, line in enumerate(lines) if line.startswith(prefix))
    while game.menu_index != index:
        press(game, "down")
    press(game, "main_light")


def to_fight(game: Game) -> Game:
    choose(game, labels.TITLE_CONTINUE)
    run(game, VERSUS_TICKS)
    return game


def end_bout(game: Game, loser: tuple = (1,)) -> Game:
    for _ in range(5000):
        if game.mode != "fight":
            return game
        if game.match.phase == "fight":
            for side in loser:
                game.match.fighters[side].health = 0
        game.tick()
    raise AssertionError("겨루기가 끝나지 않았다")


def finish_round(game: Game, loser: int) -> None:
    start = game.bout.round
    for _ in range(3000):
        if game.bout.round != start:
            return
        if game.match.phase == "fight":
            game.match.fighters[loser].health = 0
        game.tick()
    raise AssertionError("판이 끝나지 않았다")


def words(layers) -> list:
    return [text.text for layout in layers for text in layout.texts]


def figures(layers) -> list:
    return [figure for layout in layers for figure in layout.figures]


@pytest.fixture(scope="module")
def states(edition) -> dict:
    """화면마다 하나 이상의 상태."""
    found = {"title": game_at(edition), "title_continue": game_at(edition, saved(4))}
    confirm = game_at(edition, saved())
    choose(confirm, labels.TITLE_NEW)
    found["confirm_new"] = confirm
    empty = game_at(edition)
    press(empty, "main_light")
    found["pick_empty"] = empty
    full = game_at(edition)
    press(full, "main_light", "main_light", "right", "main_light", "main_light")
    found["pick_full"] = full
    practice_pick = game_at(edition)
    choose(practice_pick, labels.TITLE_PRACTICE)
    found["pick_practice"] = practice_pick
    versus = game_at(edition, saved())
    choose(versus, labels.TITLE_CONTINUE)
    found["versus"] = versus
    final = game_at(edition, saved(4))
    choose(final, labels.TITLE_CONTINUE)
    found["versus_final"] = final
    found["fight"] = to_fight(game_at(edition, saved()))
    paused = to_fight(game_at(edition, saved()))
    press(paused, "menu")
    found["paused"] = paused
    moves = to_fight(game_at(edition, saved()))
    press(moves, "menu")
    choose(moves, labels.MENU_MOVES)
    found["movelist"] = moves
    title_settings = game_at(edition, saved(4))                # 설정(효과음 설계 4.2절): 제목·멈춤 메뉴 위
    choose(title_settings, labels.MENU_SETTINGS)
    found["title_settings"] = title_settings
    paused_settings = to_fight(game_at(edition, saved()))
    press(paused_settings, "menu")
    choose(paused_settings, labels.MENU_SETTINGS)
    found["paused_settings"] = paused_settings
    keys_title = game_at(edition, saved(4))                    # 조작키 화면(조작키 바꾸기 설계 2026-11-27)
    choose(keys_title, labels.MENU_SETTINGS)
    choose(keys_title, labels.MENU_KEYS)
    found["keys_title"] = keys_title
    keys_waiting = game_at(edition, saved(4))
    choose(keys_waiting, labels.MENU_SETTINGS)
    choose(keys_waiting, labels.MENU_KEYS)
    press(keys_waiting, "main_light")
    found["keys_waiting"] = keys_waiting
    keys_paused = to_fight(game_at(edition, saved()))
    press(keys_paused, "menu")
    choose(keys_paused, labels.MENU_SETTINGS)
    choose(keys_paused, labels.MENU_KEYS)
    found["keys_paused"] = keys_paused
    found["keys_rebound"] = game_at(edition, Progress(home=ANSWERED, tournament=saved(4).tournament, keys=REBOUND))
    moves_rebound = to_fight(game_at(edition, Progress(home=ANSWERED, tournament=saved().tournament, keys=REBOUND)))
    press(moves_rebound, "menu")
    choose(moves_rebound, labels.MENU_MOVES)
    found["movelist_rebound"] = moves_rebound
    practice = game_at(edition)
    choose(practice, labels.TITLE_PRACTICE)
    press(practice, "main_light", "main_light")
    found["practice"] = practice
    practice_paused = game_at(edition)
    choose(practice_paused, labels.TITLE_PRACTICE)
    press(practice_paused, "main_light", "main_light", "menu")
    found["practice_paused"] = practice_paused
    free = game_at(edition)
    free.free_match("climate", "defense", "cpu")
    found["free"] = free
    found["result_win"] = end_bout(to_fight(game_at(edition, saved())))
    found["result_loss"] = end_bout(to_fight(game_at(edition, saved())), (0,))
    found["result_draw"] = end_bout(to_fight(game_at(edition, saved())), (0, 1))
    retry = game_at(edition, Progress(tournament=Tournament(MINE, THEIRS, 0, 2)))
    choose(retry, labels.TITLE_CONTINUE)
    found["versus_retry"] = retry                                # 진 겨루기 이어 하기: 상대 팀 마지막 사람만 남음
    left = to_fight(game_at(edition, saved()))
    finish_round(left, 1)
    found["result_loss_left"] = end_bout(left, (0,))              # 상대 첫 사람을 이기고 진 결과
    order = end_bout(to_fight(game_at(edition, saved())), (0,))
    run(order, RESULT_DELAY)
    choose(order, labels.RESULT_REORDER)
    press(order, "right", "main_light")
    found["pick_order"] = order
    found["champion"] = end_bout(to_fight(game_at(edition, saved(4))))
    hint = end_bout(to_fight(game_at(edition, Progress(tournament=Tournament(MINE, THEIRS + BOSS_ROUNDS, 5)))), (0,))
    run(hint, RESULT_DELAY)
    choose(hint, labels.RESULT_RETRY)
    run(hint, VERSUS_TICKS)
    found["result_boss_hint"] = end_bout(hint, (0,))              # 같은 보스에게 두 번 짐: 난이도 낮추기 안내
    for key, stage, clock in (("evolve", 4, 300), ("evolve_final", 5, 300), ("evolve_flash", 4, 135)):
        evolve = end_bout(to_fight(game_at(edition, Progress(tournament=Tournament(MINE, THEIRS + BOSS_ROUNDS, stage)))))
        run(evolve, RESULT_DELAY)
        press(evolve, "main_light")
        run(evolve, clock)
        found[key] = evolve
    finale = ending.load_ending(DATA, edition, opening.load_opening(DATA, edition).roll_call)
    found["title_full"] = game_at(edition, Progress(home="welfare", tournament=saved(1).tournament), ending=finale)
    picking = game_at(edition, Progress(home="welfare"))         # 옛 저장의 우리 기관(2026-11-18부터 쓰지 않는다)
    choose(picking, labels.TITLE_NEW)
    found["pick_team_old_home"] = picking
    for key, notice in (("notice_unreadable", _k(labels.NOTICE_UNREADABLE)), ("notice_newer", labels.NOTICE_NEWER),
                        ("notice_keep_failed", labels.NOTICE_KEEP_FAILED), ("notice_locked", _k(labels.NOTICE_LOCKED))):
        found[key] = game_at(edition, notice=notice)
    found["notice_content"] = Game(None, notice=labels.NOTICE_CONTENT)
    expected = {"title": "title", "title_continue": "title", "confirm_new": "confirm_new", "pick_empty": "pick",
                "pick_full": "pick", "pick_practice": "pick", "pick_order": "pick", "versus": "versus",
                "versus_final": "versus", "fight": "fight", "paused": "paused", "movelist": "movelist",
                "practice": "fight", "practice_paused": "paused", "free": "fight", "result_win": "result",
                "result_loss": "result", "result_draw": "result", "champion": "champion",
                "versus_retry": "versus", "result_loss_left": "result", "result_boss_hint": "result", "evolve": "evolve", "evolve_final": "evolve",
                "evolve_flash": "evolve", "title_full": "title", "pick_team_old_home": "pick",
                "keys_title": "title", "keys_waiting": "title", "keys_paused": "paused", "keys_rebound": "title",
                "movelist_rebound": "movelist"}
    for key, mode in expected.items():
        assert found[key].mode == mode, key
    return found


# ── 배치(Qt 없음) ──
def test_every_screen_has_layers_inside_the_view(states):
    for name, game in states.items():
        layers = screens.layers(game)
        assert isinstance(layers, tuple), name
        if game.mode == "fight":
            assert layers == (), name                          # 겨루는 화면은 장면과 상태 표시뿐이다
            continue
        assert layers, name
        for layout in layers:
            for box in layout.boxes:
                assert box.w > 0 and box.h > 0 and 0 < box.alpha <= 255, (name, box)
                assert 0 <= box.x and box.x + box.w <= VIEW_W and 0 <= box.y and box.y + box.h <= VIEW_H, (name, box)
            for face in layout.portraits:
                assert 0 <= face.x and face.x + face.w <= VIEW_W and 0 <= face.y and face.y + face.h <= VIEW_H, name
            for figure in layout.figures:
                frames = game.edition.fighters[figure.character_id].sheet.animations[figure.anim]   # 보스 포함
                assert 0 <= figure.frame < len(frames) and figure.facing in (1, -1), (name, figure)
                assert 0 <= figure.x <= VIEW_W and 0 <= figure.y <= VIEW_H, (name, figure)
            for text in layout.texts:
                assert 0 <= text.x <= VIEW_W and 0 <= text.y and text.y + text.px <= VIEW_H, (name, text)


def test_title_shows_the_name_year_and_menu(states):
    """제목 명단 띠(2026-11-27): 이름·연도·회전식 메뉴·안내. 부제와 양옆 캐릭터는 없다. 고른 줄은 `▶ 줄 ◀`(px 9, 금색)이고
    그 아래가 차례대로 이웃 줄(맨 위 줄을 골랐으니 위쪽 줄은 없다)."""
    layers = screens.layers(states["title_continue"])
    found = words(layers)
    assert {labels.GAME_NAME, "2026", _k(labels.HINT_TITLE)} <= set(found) and labels.SUBTITLE not in found
    assert _k(labels.HINT_MENU) not in found and not any(word.lstrip("▶ ").startswith(labels.MENU_MUSIC) for word in found)
    assert ["▶ 이어 하기 · 5회전 ◀", labels.TITLE_NEW, labels.TITLE_PRACTICE] == [
        word for word in found if word.lstrip("▶ ").startswith((labels.TITLE_CONTINUE, labels.TITLE_NEW,
                                                                labels.TITLE_PRACTICE, labels.MENU_LEVEL))]
    picked = next(text for layout in layers for text in layout.texts if text.text.startswith("▶ "))
    assert (picked.y, picked.px, picked.color) == (screens.WHEEL_Y[0], 9, hud.GOLD)
    assert not figures(layers)


def test_title_draws_backdrop_bands_logo_and_wheel(edition):
    from ministry_fighter import opening
    shipped = opening.load_opening(DATA, edition)
    layers = screens.layers(Game(edition, opening=shipped))
    names = [picture.name for layout in layers for picture in layout.pictures]
    assert names[:3] == ["title_backdrop", "title_band", "title_band"] and names[3:] == ["logo_title", "logo_year"]
    backdrop = next(p for layout in layers for p in layout.pictures if p.name == "title_backdrop")
    assert (backdrop.x, backdrop.y, backdrop.w, backdrop.h) == (0, 0, VIEW_W, VIEW_H)
    bands = [p for layout in layers for p in layout.pictures if p.name == "title_band"]
    assert [(p.angle, p.y + p.h / 2, p.x + p.w / 2) for p in bands] == [(-8.0, 8, VIEW_W / 2), (-8.0, 112, VIEW_W / 2)]


def _bands(game) -> list:
    return [p for layout in screens.layers(game) for p in layout.pictures if p.name == "title_band"]


def test_title_bands_scroll_and_stop_without_motion(states):
    """위 띠는 왼쪽(source 창이 오른쪽으로), 아래 띠는 오른쪽으로 흐른다. 2400틱에 스무 명 한 바퀴(1920px). 오래 머물러도
    창이 그림(5760px) 밖으로 나가지 않는다. 움직임 끄기면 멈춘다."""
    game = states["title"]
    starts = []
    for clock in (0, 600, 10 ** 6):
        game.title_ticks = clock
        starts.append([p.source[0] for p in _bands(game)])
    assert starts[1][0] - starts[0][0] == pytest.approx(480)
    assert (starts[0][1] - starts[1][1]) % 1920 == pytest.approx(480)
    for top, bottom in starts:
        for x in (top, bottom):
            assert 0 <= x < 1920 and x + 260 * 6 <= 5760
    assert all(p.source[1:] == (0, 260 * 6, 108) for p in _bands(game))
    game._motion = False
    for clock in (0, 600, 12345):
        game.title_ticks = clock
        assert [p.source[0] for p in _bands(game)] == [0, 0]
    game._motion, game.title_ticks = True, 0


def _keeps_clear(game) -> None:
    """실제 글꼴 상자(render.text_rect, 배율 3~8, 테두리 포함)의 양 끝 x에서 띠 가장자리를 본다. 글자 이름·연도는 오프닝
    자료가 없을 때만 쓰는 대신 표시이고, 그때는 띠 그림(오프닝 그림)도 없어서 보지 않는다."""
    hints = (_k(labels.HINT_TITLE), _k(labels.HINT_SETTINGS))
    stand_ins = (labels.GAME_NAME, str(game.edition.year))
    for text in (t for layout in screens.layers(game) for t in layout.texts if t.text not in stand_ins):
        for k in range(3, 9):
            x, y, w, h = (value / k for value in render.text_rect(text, k))
            for edge in (x, x + w):
                top_band_bottom, bottom_band_top, bottom_band_bottom = screens.band_edges(edge)
                if text.text in hints:
                    assert bottom_band_bottom <= y and y + h <= VIEW_H, (text.text, k, edge)
                else:
                    assert top_band_bottom <= y and y + h <= bottom_band_top, (text.text, k, edge)


def test_title_text_keeps_clear_of_the_bands(qapp, states):
    """메뉴 여섯 줄(이어 하기 있음)의 어느 줄을 골라도, 설정 세 줄에서도 글자가 띠에 가리지 않는다(안내는 아래 띠 밑)."""
    game = states["title_full"]
    for index in range(len(game.title_lines())):
        game.menu_index = index
        _keeps_clear(game)
    game.menu_index = 0
    _keeps_clear(states["title_settings"])


def test_title_wheel_notes(states):
    """고른 줄 바로 밑(y 82)에 그 줄의 설명 한 줄. 설정 화면은 설명이 없다."""
    game = states["title_full"]
    for index, line in enumerate(game.title_lines()):
        game.menu_index = index
        notes = [t.text for layout in screens.layers(game) for t in layout.texts if t.y == screens.NOTE_Y]
        assert notes == [screens.title_note(line)] and notes[0] in labels.TITLE_NOTES.values(), line
    game.menu_index = 0
    assert not [t for layout in screens.layers(states["title_settings"]) for t in layout.texts if t.y == screens.NOTE_Y]


def test_title_wheel_slides_after_a_move(states):
    """줄을 옮긴 뒤 WHEEL_SLIDE틱 동안 고른 줄이 이전 자리에서 가운데로 옮겨 온다. 움직임 끄기면 바로 가운데."""
    game = states["title_full"]

    def picked_y():
        return next(t.y for layout in screens.layers(game) for t in layout.texts if t.text.startswith("▶ "))

    game.menu_index, game.clock = 1, 500
    game.menu_turn = (499, 1, 1, False)
    assert picked_y() != screens.WHEEL_Y[0]
    game.clock = 499 + screens.WHEEL_SLIDE
    assert picked_y() == screens.WHEEL_Y[0]
    game.clock = 500
    game._motion = False
    assert picked_y() == screens.WHEEL_Y[0]
    game._motion = True
    game.menu_index, game.menu_turn = 0, (0, 0, 0, False)


def test_pick_numbers_follow_the_slots(edition):
    game = game_at(edition)
    press(game, "main_light", "main_light", "right", "main_light")   # 팀 짜기 → 첫째·둘째 칸(명단이 셋 이상이면 겹치지 않는다)
    layers = screens.layers(game)
    texts = [text for layout in layers for text in layout.texts]
    slots = [face for layout in layers for face in layout.portraits if face.y == screens.TEAM_SLOT_Y]
    first, second = list(edition.characters)[:2]
    assert [(face.x, face.character_id) for face in slots] == [(screens.TEAM_SLOT_X[0], first),
                                                               (screens.TEAM_SLOT_X[1], second)]
    numbers = {text.text: text.x for text in texts if text.y == screens.TEAM_SLOT_Y + 5 and text.text.isdigit()}
    assert numbers == {str(slot + 1): screens.TEAM_SLOT_X[slot] - 6 for slot in range(3)}
    captain = [text for text in texts if text.text == labels.CAPTAIN]
    assert len(captain) == 1 and captain[0].x == screens.TEAM_SLOT_X[0] + screens.CELL // 2
    assert labels.EMPTY_SEAT in [text.text for text in texts]       # 아직 비어 있는 셋째 자리
    badges = sorted((text.x, text.text) for text in texts
                    if text.text.isdigit() and text.y < screens.GRID_Y + screens.CELL)
    assert [number for _x, number in badges] == ["1", "2"] and badges[0][0] != badges[1][0]   # 한 칸에 따로 붙는다
    found = words(layers)
    assert labels.PICK_HEADINGS["team"] in found and not [word for word in found if labels.PICK_TEAM in word]
    assert _k(labels.PICK_HINT) in found
    press(game, "right", "main_light")                          # 셋째 칸
    assert _k(labels.PICK_HINT_FULL) in words(screens.layers(game))  # 다 차면 Z로 확정


def test_the_pick_board_has_twenty_seats_and_the_cursor_shows_its_character(states, edition):
    """명단의 얼굴 칸(지금 열 명)과 아직 없는 자리 `?`, 오른쪽 판의 정식 이름·형 줄(기술 이름은 쓰지 않는다)."""
    layers = screens.layers(states["pick_empty"])
    seats = [face for layout in layers for face in layout.portraits if face.y < screens.TEAM_SLOT_Y - 2]
    roster = list(edition.characters)
    assert [face.character_id for face in seats] == roster and all(face.shade is None for face in seats)
    found = words(layers)
    assert found.count(labels.EMPTY_SEAT) == screens.GRID_CELLS - len(roster) + 3      # 빈 칸 + 빈 자리 셋
    assert "기획예산처" in found and "장비형 · 빨간 펜·계산기 방패" in found      # 첫 칸(정부조직법 순서)
    assert not set(edition.characters["budget"].command_names.values()) & set(found)
    game = game_at(edition)
    press(game, "main_light")                                     # 팀 짜기
    press(game, *["right"] * tuple(edition.characters).index("defense"))   # 커서를 국방부 칸으로
    assert "맨몸형 · 특공무술" in words(screens.layers(game))
    practice = words(screens.layers(states["pick_practice"]))
    assert labels.PICK_HEADINGS["practice"] in practice and not [word for word in practice
                                                                 if labels.PICK_PRACTICE in word]
    assert labels.CAPTAIN not in practice and "1" not in practice                # 한 명만 고른다
    order = screens.layers(states["pick_order"])
    assert labels.PICK_HEADINGS["order"] in words(order)
    assert len([face for layout in order for face in layout.portraits if face.y < screens.TEAM_SLOT_Y - 2]) == 3


def test_versus_shows_both_teams_and_the_stage_name(states, edition):
    layers = screens.layers(states["versus"])
    found = words(layers)
    assert {"1회전", labels.VERSUS, labels.OUR_TEAM, labels.THEIR_TEAM} <= set(found)
    assert "기후부 · 국방부 · 기후부" in found and "국방부 · 기후부 · 국방부" in found
    assert sorted((figure.character_id, figure.facing) for figure in figures(layers)) == sorted(
        [(ident, 1) for ident in MINE] + [(ident, -1) for ident in THEIRS[0]])
    final = words(screens.layers(states["versus_final"]))
    assert "5회전" in final and not [word for word in final if "보스" in word]   # 5회전은 보통 팀전


def pictures_of(layers) -> set:
    return {picture.name for layout in layers for picture in layout.pictures}


def test_result_shows_the_outcome_and_the_menu(states):
    win = screens.layers(states["result_win"])
    assert {"1회전 통과", "다음 상대: 기후부 · 국방부 · 국방부", _k(labels.RESULT_NEXT)} <= set(words(win))
    assert pictures_of(win) == {"banner:victory_small", "banner:stamp_approve_small"}   # 제목은 결과 그림과 도장
    assert hud.TEXT_WIN not in words(win)
    assert [(figure.anim, figure.facing) for figure in figures(win)] == [("win", 1), ("exhausted", -1)]
    loss = screens.layers(states["result_loss"])
    lost = words(loss)
    assert "1회전 · 국방부 팀에게" in lost and _k(labels.HINT_MENU) in lost and hud.TEXT_LOSE not in lost
    assert pictures_of(loss) == {"banner:defeat_small", "banner:stamp_reject_small"}
    assert [word for word in lost if word.endswith((labels.RESULT_RETRY, labels.RESULT_REORDER, labels.RESULT_QUIT))
            ] == ["▶ 다시 겨루기", "순서 바꾸기", "그만두기"]
    assert [(figure.character_id, figure.anim) for figure in figures(loss)] == [("climate", "exhausted"),
                                                                                ("defense", "win")]
    drawn = screens.layers(states["result_draw"])
    assert "1회전 · 국방부 팀과" in words(drawn) and hud.TEXT_DRAW not in words(drawn)
    assert pictures_of(drawn) == {"banner:draw_small", "banner:stamp_hold_small"}
    assert [figure.anim for figure in figures(drawn)] == ["exhausted", "exhausted"]


@pytest.mark.parametrize("key, banner, stamp", [
    ("result_win", "victory_small", "stamp_approve_small"), ("result_loss", "defeat_small", "stamp_reject_small"),
    ("result_draw", "draw_small", "stamp_hold_small"), ("result_boss_hint", "defeat_small", "stamp_reject_small"),
])
def test_result_banner_sits_inside_the_panel(states, key, banner, stamp):
    """손질 1묶음 과제 5: 결과 판 제목 자리의 작은 결과 그림은 판 안, 도장은 판 오른쪽 위에 걸치고 화면 안이며 글 줄과
    겹치지 않는다. 둘 다 구운 크기 그대로(움직이지 않는다), 보간 없이. 도장은 2026-11-18 1.25배로 키워 기울였다(사용자 '크게, 기울여')."""
    layer = next(layout for layout in screens.layers(states[key]) if layout.pictures)
    found = {picture.name: picture for picture in layer.pictures}
    assert set(found) == {f"banner:{banner}", f"banner:{stamp}"} and all(p.crisp for p in layer.pictures)
    plate = max((box for box in layer.boxes if box.color == hud.PLATE), key=lambda box: box.w * box.h)
    x, y, w, h = plate.x - 2, plate.y - 2, plate.w + 4, plate.h + 4
    big, seal = found[f"banner:{banner}"], found[f"banner:{stamp}"]
    assert (big.w, big.h) == hud.BANNER_SIZES[banner] and (seal.w, seal.h) == hud.BANNER_SIZES[stamp]
    assert x < big.x and big.x + big.w < x + w and y < big.y and big.y + big.h < y + h
    centre_x, centre_y = seal.x + seal.w / 2, seal.y + seal.h / 2
    assert abs(centre_x - (x + w)) <= 8 and 8 <= centre_y - y <= 22           # 판 오른쪽 위 모서리에 걸침
    assert seal.w >= 52 and seal.h >= 34                                       # 예전(43×23)보다 크게
    assert 0 <= seal.y and seal.x + seal.w <= VIEW_W
    for picture in (big, seal):                                   # 도트 그림은 정수 도트 자리(0.5에 걸리면 화소가 고르지 않다)
        assert float(picture.x).is_integer() and float(picture.y).is_integer(), picture
    for text in layer.texts:
        half = screens.text_width(text.text, text.px) / 2
        apart = (text.x + half <= seal.x or seal.x + seal.w <= text.x - half
                 or text.y + text.px <= seal.y or seal.y + seal.h <= text.y)
        assert apart, text


def test_result_screen_fits_the_easier_hint(states):
    """보스에게 두 번 진 결과 화면: 안내 글과 메뉴 네 줄이 있고, 글 줄끼리 위아래로 겹치지 않는다."""
    layers = screens.layers(states["result_boss_hint"])
    said = words(layers)
    assert labels.HINT_EASIER in said and f"{labels.RESULT_EASIER} · {labels.LEVEL_NAMES['easy']}" in said
    assert "▶ 다시 겨루기" in said
    texts = sorted((text for layout in layers for text in layout.texts), key=lambda text: text.y)
    for upper, lower in zip(texts, texts[1:]):
        assert upper.y + upper.px <= lower.y, (upper.text, lower.text)
    assert labels.HINT_EASIER not in words(screens.layers(states["result_loss"]))


def test_title_full_lines_fit(states):
    """이어 하기·새 대회·연습·엔딩 모음·난이도·설정 여섯 줄(우리 기관 줄은 2026-11-18에 없앴다, 설정 줄은 2026-11-20):
    어느 줄을 골라도 글 줄끼리 겹치지 않는다(회전식 메뉴는 고른 줄에서 두 칸까지만 그린다)."""
    game = states["title_full"]
    assert len(game.title_lines()) == 6 and not any(line.startswith("우리 기관") for line in game.title_lines())
    for index in range(6):
        game.menu_index = index
        texts = sorted((text for layout in screens.layers(game) for text in layout.texts if text.align == "center"),
                       key=lambda text: text.y)
        assert len([text for text in texts if text.y >= screens.WHEEL_TOP]) <= 6
        for upper, lower in zip(texts, texts[1:]):
            assert upper.y + upper.px <= lower.y, (upper.text, lower.text)
    game.menu_index = 0


def test_an_old_saved_home_shows_no_badge_or_mark(states, edition):
    """우리 기관 고르기를 없앤 뒤(2026-11-18) 옛 저장에 우리 기관이 있어도 팀 짜기에 `우리 기관` 딱지·칸 금색 표시가 없다.
    커서는 첫 칸이라 우리 기관 칸에는 금색이 하나도 없어야 한다."""
    game = states["pick_team_old_home"]
    layers = screens.layers(game)
    assert game.pick.cursor == 0 and "우리 기관" not in words(layers)
    seat_x, seat_y = screens._seat(tuple(edition.characters).index("welfare"))
    marks = [box for layout in layers for box in layout.boxes if box.color == hud.GOLD
             and seat_x <= box.x and box.x + box.w <= seat_x + screens.CELL
             and seat_y <= box.y and box.y + box.h <= seat_y + screens.CELL]
    assert not marks, "우리 기관 칸 금색 표시가 남았다"


def test_boss_rounds_never_say_team(states, edition):
    """보스 회전(3:1)의 대진 소개 상대 칸·결과 문구에 '팀'이 없다. 우리 쪽 '우리 팀'은 그대로다."""
    versus = game_at(edition, Progress(home=ANSWERED, tournament=Tournament(MINE, THEIRS + BOSS_ROUNDS, 5)))
    choose(versus, labels.TITLE_CONTINUE)
    said = words(screens.layers(versus))
    assert labels.BOSS_CAPTION in said and labels.THEIR_TEAM not in said and labels.OUR_TEAM in said
    lost = words(screens.layers(states["result_boss_hint"]))
    assert "중간 보스 · 재경부 · 진화에게" in lost and not [word for word in lost if "팀" in word]
    assert "1회전 · 국방부 팀에게" in words(screens.layers(states["result_loss"]))


def test_practice_name_strip_names_evolved_bosses(edition):
    """보스가 열린 연습 고르기에서 보스 칸에 커서면 이름 띠가 바탕 부처 이름이 아니라 `재정경제부 · 진화`다."""
    game = game_at(edition, Progress(home=ANSWERED, bosses_open=True))
    choose(game, labels.TITLE_PRACTICE)
    game.pick.cursor = game.pick.entries.index("boss_finance")
    said = words(screens.layers(game))
    assert "재정경제부 · 진화" in said and "재정경제부" not in said
    game.pick.cursor = game.pick.entries.index("finance")
    assert "재정경제부" in words(screens.layers(game))


def test_versus_after_a_loss_shows_only_the_rivals_left(states):
    """진 겨루기 이어 하기: 이미 이긴 상대는 지쳐 앉아 있고, 판에는 남은 사람만 적는다."""
    layers = screens.layers(states["versus_retry"])
    found = words(layers)
    assert labels.RIVALS_LEFT in found and labels.THEIR_TEAM not in found
    assert "국방부" in found and "국방부 · 기후부 · 국방부" not in found      # 남은 셋째(국방부)만
    theirs = sorted((figure.character_id, figure.anim) for figure in figures(layers) if figure.facing == -1)
    assert theirs == [("climate", "exhausted"), ("defense", "exhausted"), ("defense", "idle")]
    assert labels.OUR_TEAM in found and "기후부 · 국방부 · 기후부" in found   # 내 팀은 세 명 그대로


def test_result_after_a_loss_names_the_rivals_left(states):
    assert f"{labels.RIVALS_LEFT}: 기후부 · 국방부" in words(screens.layers(states["result_loss_left"]))
    assert not [word for word in words(screens.layers(states["result_loss"])) if word.startswith(labels.RIVALS_LEFT)]


def test_champion_shows_the_winning_team(states):
    layers = screens.layers(states["champion"])
    assert {labels.CHAMPION, f"{labels.SUBTITLE} 2026", _k(labels.TO_TITLE)} <= set(words(layers))
    assert [(figure.character_id, figure.anim) for figure in figures(layers)] == [(ident, "win") for ident in MINE]


def test_pause_and_move_list_dim_the_scene(states, edition):
    paused = screens.layers(states["paused"])
    assert paused[0].boxes[0] == Box(0, 0, VIEW_W, VIEW_H, screens.DIM, screens.PAUSE_ALPHA)
    found = words(paused)
    assert found[0] == labels.MENU_TITLE and found[-1] == _k(labels.MENU_HINT)
    assert found[1:-1] == ["▶ 계속하기", labels.MENU_MOVES, "난이도 보통", labels.MENU_SETTINGS, labels.MENU_QUIT]
    assert words(screens.layers(states["practice_paused"]))[3] == "상대 가만히"
    moves = screens.layers(states["movelist"])
    assert moves[0].boxes[0] == Box(0, 0, VIEW_W, VIEW_H, screens.DIM, screens.PAUSE_ALPHA)
    found = words(moves)
    assert found[0] == labels.MENU_MOVES and labels.MOVES_FACING in found and _k(labels.MOVES_HINT) in found


def test_title_settings_draws_settings_lines_and_hint(states):
    found = words(screens.layers(states["title_settings"]))
    assert _k(labels.HINT_SETTINGS) in found and _k(labels.HINT_TITLE) not in found and labels.TITLE_NEW not in found
    assert ["▶ 음악 켬 ◀", "효과음 켬", labels.MENU_KEYS] == [                   # 회전식이라 두 칸까지(돌아가기는 셋째)
        word for word in found if word.lstrip("▶ ").startswith((labels.MENU_MUSIC, labels.MENU_SFX, labels.MENU_BACK,
                                                                labels.MENU_KEYS))]


def test_pause_settings_header_and_hint(states):
    found = words(screens.layers(states["paused_settings"]))
    assert found[0] == labels.MENU_SETTINGS and found[-1] == _k(labels.HINT_SETTINGS)
    assert found[1:-1] == ["▶ 음악 켬", "효과음 켬", labels.MENU_KEYS, labels.MENU_BACK]


def test_settings_hint_fits_the_screen():
    assert screens.text_width(_k(labels.HINT_SETTINGS), 6) <= VIEW_W - 8


def test_every_pause_menu_ends_above_its_hint(states):
    """연습 방 멈춤 메뉴는 무대·설정 줄이 더해져 여섯 줄, 대회는 설정 줄이 더해져 다섯 줄이다(무대 설계 9절, 음악 설계
    8절): 마지막 줄이 아래 안내 줄과 겹치지 않는다. 다섯 줄 넘는 메뉴는 42부터 안내 줄 위에 들게 좁힌다."""
    for name in ("paused", "practice_paused"):
        texts = [text for layout in screens.layers(states[name]) for text in layout.texts]
        hint = next(text for text in texts if text.text == _k(labels.MENU_HINT))
        lines = [text for text in texts if text.text not in (labels.MENU_TITLE, _k(labels.MENU_HINT))]
        assert lines[-1].y + lines[-1].px + 2 <= hint.y, (name, [(line.text, line.y) for line in lines], hint.y)
    five = [text.y for layout in screens.layers(states["paused"]) for text in layout.texts
            if text.text not in (labels.MENU_TITLE, _k(labels.MENU_HINT))]
    assert five == [42, 54, 66, 78, 90]
    six = [text.y for layout in screens.layers(states["practice_paused"]) for text in layout.texts
           if text.text not in (labels.MENU_TITLE, _k(labels.MENU_HINT))]
    assert six == [42, 52, 62, 72, 82, 92]


def test_confirm_and_notice_screens(states):
    found = words(screens.layers(states["confirm_new"]))
    assert {labels.CONFIRM_NEW, "▶ 아니오", labels.ASK_YES} <= set(found)
    assert labels.GAME_NAME in found                              # 제목 화면 위에 묻는다
    assert " ".join(words(screens.layers(states["notice_unreadable"]))) == _k(labels.NOTICE_UNREADABLE)   # 줄만 나눈다
    assert words(screens.layers(states["notice_content"])) == [labels.NOTICE_CONTENT]


def test_hud_team_faces_follow_the_bout(edition):
    """팀 얼굴 칸(2026-11-20): 내 첫 사람이 지면 그 칸이 나감(흑백+X), 다음 사람이 지금. 1대1은 팀 칸이 없다."""
    game = to_fight(game_at(edition, saved()))
    finish_round(game, 0)                                         # 내 첫 사람이 졌다
    marks = game.hud_marks()
    assert [state for _, state in marks[0]] == ["out", "now", "wait"]
    assert [state for _, state in marks[1]] == ["now", "wait", "wait"]

    def team(layout, left: bool) -> list:
        faces = [face for face in layout.portraits if face.w == hud.TEAM_SIZE - 2 and (face.x < VIEW_W // 2) == left]
        return [face.out for face in sorted(faces, key=lambda face: face.x if left else -face.x)]

    marked = hud.Hud().layout(game.match, marks=marks)
    assert team(marked, True) == [True, False, False] and team(marked, False) == [False, False, False]
    plain = hud.Hud().layout(game.match)
    assert team(plain, True) == [] and team(plain, False) == []


def test_free_match_alone_says_press_z_again(states, edition):
    assert screens.scene_options(states["free"]) == {"marks": None, "again": hud.TEXT_AGAIN, "final": True, "outcome": None}
    tour = screens.scene_options(states["fight"])
    lineups = tuple(tuple(zip(team, ("now", "wait", "wait"))) for team in states["fight"].bout.teams)   # 팀 얼굴 칸
    assert tour == {"marks": lineups, "again": False, "final": False, "outcome": None}
    assert screens.scene_options(states["practice"]) == {"marks": None, "again": False, "final": True, "outcome": None}
    climate = edition.characters["climate"]
    match = Match(climate, climate, intro=False)
    match.fighters[1].health = 0
    match.step(InputFrame(), InputFrame())
    assert hud.TEXT_AGAIN in [text.text for text in hud.Hud().layout(match).texts]
    assert hud.TEXT_AGAIN not in [text.text for text in hud.Hud().layout(match, again=False).texts]
    assert hud.TEXT_WIN in [text.text for text in hud.Hud().layout(match, again=False).texts]



def over_now(game: Game, loser: int) -> Game:
    """loser 쪽이 지는 틱까지 돌린다(판이 끝난 바로 그 틱에 멈춘다)."""
    for _ in range(3000):
        if game.match.phase == "fight":
            game.match.fighters[loser].health = 0
        game.tick()
        if game.match.phase == "over":
            return game
    raise AssertionError("판이 끝나지 않았다")


def test_scene_options_final_follows_bout_decided(edition):
    """손질 1묶음 과제 3: 결과 그림(VICTORY·DEFEAT·도장)은 겨루기를 끝내는 판에서만, 중간 판은 K.O.만."""
    game = to_fight(game_at(edition, saved()))
    assert screens.scene_options(game)["final"] is False
    over_now(game, 0)                                         # 내 첫 사람만 짐: 겨루기는 이어진다
    assert game.mode == "fight" and screens.scene_options(game)["final"] is False
    last = to_fight(game_at(edition, saved()))
    finish_round(last, 1)
    finish_round(last, 1)
    over_now(last, 1)                                         # 상대 셋째까지 짐: 겨루기 끝
    assert last.mode == "fight" and screens.scene_options(last)["final"] is True
    boss = to_fight(game_at(variants.with_bosses(edition),
                            Progress(home=ANSWERED, tournament=Tournament(MINE, THEIRS + BOSS_ROUNDS, 5))))
    over_now(boss, 1)                                         # 3대1 보스가 짐: 겨루기 끝
    assert boss.mode == "fight" and screens.scene_options(boss)["final"] is True



def test_drawn_last_round_shows_the_bout_outcome(edition):
    """최종 검토 중요 1: 내 마지막 사람과 상대 첫 사람이 같이 쓰러지면 겨루기는 짐(decided "right")이고 판은 무승부다.
    상태 표시의 결과 그림은 겨루기 결과(DEFEAT·반려)를 따른다."""
    game = to_fight(game_at(edition, saved()))
    finish_round(game, 0)
    finish_round(game, 0)                                     # 내 앞 두 사람이 졌다
    for _ in range(3000):
        if game.match.phase == "fight":
            for fighter in game.match.fighters:
                fighter.health = 0
        game.tick()
        if game.match.phase == "over":
            break
    assert game.match.result == "draw" and game.bout.decided == "right"
    options = screens.scene_options(game)
    assert options["final"] is True and options["outcome"] == "right"
    layout = hud.Hud().layout(game.match, **options)
    assert [picture.name for picture in layout.pictures] == ["banner:defeat"]
    assert hud.TEXT_LOSE in [text.text for text in layout.texts]


# ── 칠하기(Qt) ──
def rgb(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4)[:, :, :3].copy()


def blank(k: int) -> QImage:
    image = QImage(VIEW_W * k, VIEW_H * k, QImage.Format_RGB32)
    image.fill(QColor("#000000"))
    return image


@pytest.fixture(scope="module")
def painter(qapp, edition):
    return render.GamePainter(edition)


def test_every_screen_paints_and_its_text_fits(states, painter, edition):
    k = 3
    for name, game in states.items():
        image = (painter if game.edition is not None else render.GamePainter(None)).frame(game, k)
        assert (image.width(), image.height()) == (VIEW_W * k, VIEW_H * k), name
        texts = [text for layout in screens.layers(game) for text in layout.texts]
        if game.mode in ("fight", "paused", "movelist"):
            texts += render.ScenePainter(edition).texts(game.match, **screens.scene_options(game))
        for text in texts:
            metrics = QFontMetrics(render.text_font(text, k))
            width = metrics.horizontalAdvance(text.text)
            left = text.x * k - {"left": 0, "center": width // 2, "right": width}[text.align]
            assert 0 <= left and left + width <= VIEW_W * k, (name, text.text)
            assert text.y * k + metrics.ascent() + metrics.descent() <= VIEW_H * k, (name, text.text)


def test_layers_paint_whole_dots(qapp):
    k = 3
    image = blank(k)
    canvas = QPainter(image)
    render.paint_layers(canvas, (Layout((Box(10, 20, 5, 3, "#ff0000"), Box(0, 0, 2, 2, "#00ff00", 128)), (), ()),), k, {})
    canvas.end()
    pixels = rgb(image)
    red = np.argwhere(np.all(pixels == (255, 0, 0), axis=2))
    assert red.min(axis=0).tolist() == [60, 30] and red.max(axis=0).tolist() == [68, 44]
    assert pixels[0, 0, 0] == 0 and 120 <= pixels[0, 0, 1] <= 136                # 반투명 상자
    assert np.all(pixels[:6, :6, 1] == pixels[0, 0, 1]) and pixels[6, 6, 1] == 0


def test_figures_and_portraits_match_the_dot_drawing(painter):
    """키워서 칠한 몸 그림·얼굴 칸이 도트로 칠한 뒤 키운 그림과 같다(뭉개지거나 한 칸 어긋나지 않는다)."""
    k = 3
    layout = Layout((), (Portrait(4, 4, 21, 21, "defense", 1), Portrait(60, 4, 18, 18, "climate", -1, "#5b6489")), (),
                    (Figure(112, 104, "climate", "win", 3, -1), Figure(40, 90, "defense", "exhausted", 7, 1)))
    big, small = blank(k), blank(1)
    for image, scale in ((big, k), (small, 1)):
        canvas = QPainter(image)
        render.paint_layers(canvas, (layout,), scale, painter.atlases)
        canvas.end()
    assert np.array_equal(rgb(big), rgb(render.upscale(small, k)))
    seat = {tuple(pixel) for pixel in rgb(small)[4:22, 60:78].reshape(-1, 3)}
    assert seat == {(0, 0, 0), (0x5b, 0x64, 0x89)}                               # 빈 자리는 한 색 그림자
    assert len({tuple(pixel) for pixel in rgb(small)[4:25, 4:25].reshape(-1, 3)}) > 3


def test_fight_frame_is_unchanged_by_the_new_painter(painter, edition):
    game = game_at(edition)
    game.free_match("climate", "defense")
    run(game, 200)
    k = 3
    old = render.ScenePainter(edition)
    expected = render.upscale(old.paint(game.match, arena=game.arena), k)        # 자유 대전도 무대가 있다(메뉴 무대)
    assert game.arena == "sejong"
    canvas = QPainter(expected)
    old.overlay(canvas, game.match, k)            # 얼굴 칸 일러스트(손질 3묶음)·시작·결과 그림과 글자
    canvas.end()
    assert np.array_equal(rgb(render.GamePainter(edition).frame(game, k)), rgb(expected))


# ── 4단계: 명단이 늘어도 글자가 판 안에 든다(검토 초점 5) ──

def _width(text: str, px: int, bold: bool = True, k: int = 3) -> float:
    """기본 배율 k에서 그린 글자 폭을 도트로(배율 1은 최소 글꼴 크기 8px에 걸려 실제보다 넓다)."""
    font = render.text_font(render.Text(0, 0, text, px, "left", "#ffffff", bold=bold), k)
    return QFontMetrics(font).horizontalAdvance(text) / k


def test_every_short_name_fits_the_health_plate(qapp, edition):
    """상태 표시 이름판(폭 34도트, 글자 6px·테두리 1도트): 약칭이 판 안에 든다."""
    for k in (3, 4, 5, 6):                                       # 게임 글꼴은 배율마다 16화소 배수라 따로 잰다
        for character in edition.fighters.values():
            assert _width(character.short_name, 6, k=k) + 2 <= 34, (k, character.short_name)



# ── 선택 화면(2026-11-15 다시 짜기: 왼쪽 선택판·세 자리, 오른쪽 일러스트) ──

OFFICIAL_NAMES = ("재정경제부", "과학기술정보통신부", "교육부", "외교부", "통일부", "법무부", "국방부", "행정안전부",
                  "국가보훈부", "문화체육관광부", "농림축산식품부", "산업통상부", "보건복지부", "기후에너지환경부",
                  "고용노동부", "성평등가족부", "국토교통부", "해양수산부", "중소벤처기업부", "기획예산처")


def _pick_layers(edition, ident, *presses):
    """팀 짜기에서 커서를 ident에 둔 화면의 층. presses는 커서를 옮기기 전에 누를 단추들."""
    game = game_at(edition)
    press(game, "main_light", *presses)
    for _ in range(len(game.pick.entries)):
        if game.pick.entries[game.pick.cursor] == ident:
            break
        press(game, "right")
    assert game.pick.entries[game.pick.cursor] == ident
    return screens.layers(game)


def _arts(layers) -> list:
    return [item for layout in layers for item in layout.arts]


def test_every_official_name_fits_the_name_band(qapp, edition):
    """오른쪽 판 이름 띠(폭 PANEL_W): 스무 정식 이름(11도트)과 열 명의 형 줄(6도트)이 좌우 3도트 안쪽에 든다."""
    assert len(OFFICIAL_NAMES) == 20
    for k in (3, 4, 5, 6):
        for name in OFFICIAL_NAMES:
            assert _width(name, screens.NAME_PX, k=k) <= screens.PANEL_W - 6, (k, name)
        for character in edition.characters.values():
            style = labels.STANCE_NAMES[character.stance] + (f" · {character.gear}" if character.gear else "")
            assert _width(style, screens.STYLE_PX, k=k) <= screens.PANEL_W - 6, (k, character.id, style)


@pytest.mark.parametrize("state", ["pick_empty", "pick_full", "pick_practice", "pick_order"])
def test_the_pick_layout_keeps_left_and_right_apart(qapp, states, state):
    """왼쪽 열(선택판·세 자리·제목·안내)은 x 104 왼쪽, 오른쪽 판(바탕 빛·이름 띠·글자)은 104부터다. 일러스트는 판에서
    잘린다. 화면 전체를 가라앉히는 상자만 예외."""
    layers = screens.layers(states[state])
    for layout in layers:
        for box in layout.boxes:
            if box.w == VIEW_W:
                continue
            if box.x < screens.PANEL_X - 2:
                assert box.x + box.w <= screens.PANEL_X - 2, (state, box)
            else:
                assert box.x + box.w <= VIEW_W, (state, box)
        for face in layout.portraits:
            assert face.x + face.w <= screens.PANEL_X - 2, (state, face)
        for text in layout.texts:
            width = _width(text.text, text.px, text.bold)
            left = {"left": text.x, "center": text.x - width / 2, "right": text.x - width}[text.align]
            if text.x < screens.PANEL_X:
                assert 0 <= left and left + width <= screens.PANEL_X - 2, (state, text.text, left, width)
            else:
                assert screens.PANEL_X <= left and left + width <= VIEW_W, (state, text.text, left, width)
        for item in layout.arts:
            assert item.clip == (screens.PANEL_X, 0, screens.PANEL_W, VIEW_H), (state, item)


def test_the_backdrop_takes_the_cursor_characters_accent(edition):
    climate, defense = edition.characters["climate"].accent, edition.characters["defense"].accent
    colors = {box.color for layout in _pick_layers(edition, "climate") for box in layout.boxes}
    assert climate in colors and defense not in colors
    colors = {box.color for layout in _pick_layers(edition, "defense") for box in layout.boxes}
    assert defense in colors and climate not in colors


def test_the_art_stands_on_the_feet_line_at_one_scale(edition):
    """일러스트는 열 명이 같은 배율(ART_ZOOM / ART_PX_PER_DOT)이고, 발바닥이 ART_FEET_Y, 그림 가운데가 판 가운데다.
    일러스트를 그리면 서 있는 도트는 그리지 않는다."""
    drawn = [ident for ident, character in edition.characters.items() if character.art is not None]
    assert drawn
    for ident in drawn:
        layers = _pick_layers(edition, ident)
        arts = _arts(layers)
        assert [item.character_id for item in arts] == [ident]
        item, (_width_px, height_px) = arts[0], edition.characters[ident].art_size
        assert item.y + item.h == screens.ART_FEET_Y, ident
        assert abs(item.x + item.w / 2 - screens.PANEL_MIDDLE) <= 1, ident
        assert abs(item.h - height_px * screens.ART_ZOOM / screens.ART_PX_PER_DOT) <= 1, ident
        assert not [figure for figure in figures(layers) if figure.character_id == ident]


def test_a_character_without_art_stands_as_a_dot(edition):
    """일러스트가 없는 캐릭터(3묶음 새 캐릭터가 그림보다 먼저 올 때)는 대표색 빛 위에 서 있는 도트로 선다."""
    plain = {**edition.characters, "climate": replace(edition.characters["climate"], art=None, art_size=None)}
    layers = _pick_layers(replace(edition, characters=plain), "climate")
    assert not _arts(layers)
    assert [(figure.character_id, figure.x) for figure in figures(layers)] == [("climate", screens.PANEL_MIDDLE)]
    assert edition.characters["climate"].accent in {box.color for layout in layers for box in layout.boxes}


def test_repeated_picks_show_twice(edition):
    """같은 캐릭터를 두 번 고르면(명단이 셋보다 적어 겹쳐 고를 수 있을 때) 세 자리 첫·둘째가 모두 그 얼굴이고 얼굴 칸에는
    번호 딱지 둘이 옆으로 붙는다."""
    two = {ident: edition.characters[ident] for ident in ("climate", "defense")}
    game = game_at(replace(edition, characters=two))
    press(game, "main_light", "main_light", "main_light")
    assert not game.pick.consume
    layers = screens.layers(game)
    slots = [face for layout in layers for face in layout.portraits if face.y == screens.TEAM_SLOT_Y]
    assert [(face.x, face.character_id) for face in slots] == [(screens.TEAM_SLOT_X[0], "climate"),
                                                               (screens.TEAM_SLOT_X[1], "climate")]
    badges = [(text.x, text.text) for layout in layers for text in layout.texts
              if text.text.isdigit() and text.y < screens.GRID_Y + screens.CELL]
    assert sorted(number for _x, number in badges) == ["1", "2"] and badges[0][0] != badges[1][0]


def test_the_panel_follows_the_cursor_even_when_full(edition):
    game = game_at(edition)
    press(game, "main_light", "main_light", "right", "main_light", "right", "main_light")    # 첫째~셋째 칸
    assert game.pick.full
    press(game, "right")
    layers = screens.layers(game)
    fourth = edition.characters[list(edition.characters)[3]]
    assert fourth.name in words(layers)
    shown = [item.character_id for item in _arts(layers)] + [figure.character_id for figure in figures(layers)]
    assert shown == [fourth.id]


def test_the_art_is_painted_smoothly_inside_its_box(qapp, edition):
    """일러스트는 화면 배율로 부드럽게 줄여 그린다: 상자 안에 색이 많고(도트를 키운 그림보다 훨씬), 상자 밖은 그대로다."""
    import numpy as np
    from ministry_fighter.hud import Art
    game = game_at(edition)
    press(game, "main_light")
    painter = render.GamePainter(edition)
    k = 4
    image = rgb(painter.frame(game, k))
    box = next(item for layout in screens.layers(game) for item in layout.arts)
    left, top = max(box.x, box.clip[0]), max(box.y, box.clip[1])                  # 판에서 잘린 일러스트 상자
    right, bottom = min(box.x + box.w, box.clip[0] + box.clip[2]), min(box.y + box.h, box.clip[1] + box.clip[3])
    inside = image[top * k:bottom * k, left * k:right * k].reshape(-1, 3)
    assert len(np.unique(inside, axis=0)) > 300
    assert isinstance(box, Art)


def test_the_captain_tag_leaves_the_captain_face_whole(edition):
    """주장 딱지는 1번 자리 칸 아래 테두리부터 걸친다: 얼굴 18줄(TEAM_SLOT_Y부터 CELL줄)을 덮지 않는다(노동부는 입이
    마지막 줄이다, 최종 검토 중요 1)."""
    game = game_at(edition)
    press(game, "main_light", "main_light")
    layers = screens.layers(game)
    tags = [box for layout in layers for box in layout.boxes
            if box.color == hud.GOLD and (box.x, box.w) == (screens.TEAM_SLOT_X[0], screens.CELL)]
    words_ = [text for layout in layers for text in layout.texts if text.text == labels.CAPTAIN]
    assert tags and words_
    assert all(item.y >= screens.TEAM_SLOT_Y + screens.CELL for item in tags + words_)


# ── 제목 로고(오프닝 설계 7.3) ──

def test_title_uses_the_logo_pictures_when_the_opening_is_there(edition):
    from ministry_fighter import opening
    shipped = opening.load_opening(DATA, edition)
    layers = screens.layers(Game(edition, opening=shipped))
    pictures = {p.name: (p.x, p.y, p.w, p.h) for layout in layers for p in layout.pictures}
    assert pictures["logo_title"] == pytest.approx(screens.fit_box(screens.LOGO_BOX, shipped.sizes["logo_title"]))
    assert pictures["logo_year"] == pytest.approx(screens.fit_box(screens.YEAR_BOX, shipped.sizes["logo_year"]))
    found = words(layers)
    assert labels.GAME_NAME not in found and "2026" not in found and labels.SUBTITLE not in found
    assert screens.LOGO_BOX == (62, 18, 100, 25) and screens.YEAR_BOX == (95, 41, 34, 10)


def test_title_without_opening_data_keeps_the_text_name(edition):
    """오프닝 자료가 없으면 로고 그림 대신 글자 이름·연도. 바탕·띠 그림 이름은 그대로 낸다(그림이 없으면 render가 빈칸)."""
    layers = screens.layers(Game(edition))
    assert [p.name for layout in layers for p in layout.pictures] == ["title_backdrop", "title_band", "title_band"]
    assert {labels.GAME_NAME, "2026"} <= set(words(layers))


# ── 진화 보스(진화 보스 설계 5·7절) ──

import ministry_fighter_variants as variants  # noqa: E402  (시험용 합성 보스)

BOSS_ROUNDS = (("boss_finance",), ("boss_budget",))


def test_the_round_before_a_boss_hides_the_next_rival(edition):
    """정체 숨기기: 5회전을 이긴 결과 화면의 다음 상대는 `???`이고 보스 이름이 없다(진화 장면 전)."""
    game = game_at(variants.with_bosses(edition), Progress(tournament=Tournament(MINE, THEIRS + BOSS_ROUNDS, 4)))
    found = words(screens.layers(end_bout(to_fight(game))))
    assert f"{labels.NEXT_OPPONENT}: {labels.HIDDEN_RIVAL}" in found and "5회전 통과" in found
    assert not [word for word in found if "진화" in word]


def test_boss_versus_shows_my_three_against_the_boss(edition):
    game = game_at(variants.with_bosses(edition), Progress(tournament=Tournament(MINE, THEIRS + BOSS_ROUNDS, 5)))
    choose(game, labels.TITLE_CONTINUE)
    layers = screens.layers(game)
    found = words(layers)
    assert {"중간 보스", "재경부 · 진화", "기후부 · 국방부 · 기후부"} <= set(found)
    assert sorted((figure.character_id, figure.facing) for figure in figures(layers)) == sorted(
        [(ident, 1) for ident in MINE] + [("boss_finance", -1)])



def test_practice_boss_cells_follow_the_roster(edition):
    """보스가 열린 연습 고르기: 보스 두 칸은 명단 바로 뒤 자리(스무 명이면 얼굴 칸 아래 다섯째 줄 20·21, 지금 열네 명이면
    14·15)이고 왼쪽 열·안내 줄 위에 든다. 칸이 스물을 넘으면 세 자리 판을 그리지 않는다(다섯째 줄과 겹친다). 커서를 보스에
    두면 오른쪽 판에 보스 이름이 나온다."""
    bossed = variants.with_bosses(edition)
    game = game_at(bossed, Progress(bosses_open=True))
    choose(game, labels.TITLE_PRACTICE)
    game.pick.cursor = len(game.pick.entries) - 1
    layers = screens.layers(game)
    faces = {face.character_id: face for layout in layers for face in layout.portraits
             if face.character_id.startswith("boss_") and face.w == screens.CELL}
    roster = len(bossed.characters)
    for offset, ident in enumerate(("boss_finance", "boss_budget")):
        face = faces[ident]
        assert (face.x, face.y) == screens._seat(roster + offset), ident
        assert face.x + face.w <= screens.PANEL_X - 2 and face.y + face.h <= screens.HINT_Y
    bar = [box for layout in layers for box in layout.boxes if (box.x, box.y) == screens.TEAM_BAR[:2]]
    assert bool(bar) == (len(game.pick.entries) <= screens.GRID_CELLS)
    assert "기획예산처 · 진화" in words(layers)                     # 보스는 바탕 이름이 아니라 진화 딱지까지(과제 4)
    assert screens._seat(20)[1] == screens.GRID_Y + 4 * (screens.CELL + screens.GAP) < screens.HINT_Y


# ── 진화 장면(진화 보스 설계 8절, 계획 과제 7) ──

from ministry_fighter import evolution  # noqa: E402


def _evolving(edition, stage: int = 4) -> Game:
    game = end_bout(to_fight(game_at(edition, Progress(tournament=Tournament(MINE, THEIRS + BOSS_ROUNDS, stage)))))
    run(game, RESULT_DELAY)
    press(game, "main_light")
    assert game.mode == "evolve"
    return game


def pictures(layers) -> list:
    return [item.name for layout in layers for item in layout.pictures]


def test_evolution_screen_keeps_the_boss_hidden_until_the_flash(edition):
    """정체 숨기기: 번쩍이 가장 밝아지기 전에는 보스 일러스트·이름이 없고 보통 모습(art:finance)이 서 있다. 그 뒤 진화
    일러스트, 이름 띠 `중간 보스 · 재경부 · 진화`, 끝에 한마디."""
    game = _evolving(edition)
    for clock in range(0, evolution.LENGTH, 3):
        game.clock = clock
        layers = screens.layers(game)
        found, names = words(layers), pictures(layers)
        if evolution.part(clock) in ("normal", "aura", "shadow", "morph", "flash"):
            colored = [item.name for layout in layers for item in layout.pictures if item.shade is None]
            assert not [name for name in colored if name.startswith("art:boss_")], clock     # 보스는 그림자로만
            if evolution.part(clock) in ("normal", "aura", "shadow"):
                assert "art:finance" in names, clock                                          # 그때까지는 보통 모습
            assert not [word for word in found if "진화" in word or "재경부" in word], clock
        else:
            assert "art:boss_finance" in names and "art:finance" not in names, clock
        assert ("중간 보스 · 재경부 · 진화" in found) == (evolution.part(clock) in ("band", "line")), clock
    game.clock = evolution.LENGTH - 1
    assert edition.boss_lines["boss_finance"] in words(screens.layers(game))
    last = _evolving(edition, 5)
    last.clock = evolution.LENGTH - 1
    assert {"최종 보스 · 기획처 · 진화", edition.boss_lines["boss_budget"]} <= set(words(screens.layers(last)))


def _evolve_arts(game):
    return [item for layout in screens.layers(game) for item in layout.pictures if item.name.startswith("art:")]


def test_evolution_goes_aura_shadow_morph_then_boss(edition):
    """서서히 진화(손질 다섯 설계 7.2절): 기운 동안 원래 일러스트가 떨리고 빛기둥 색이 보스 대표색으로 넘어가며, 그림자
    단계에서 같은 그림이 한 색 그림자로 겹쳐 바뀌고, 변함 단계에서 원래 그림자가 보스 그림자로 겹쳐 넘어가며 커진다."""
    game = _evolving(edition)
    base, boss = edition.characters["finance"], edition.bosses["boss_finance"]
    game.clock = 120
    calm = [item for item in _evolve_arts(game) if item.name == "art:finance"]
    game.clock = 150
    shaking = [item for item in _evolve_arts(game) if item.name == "art:finance"]
    assert len(calm) == len(shaking) == 1 and calm[0].shade is None and shaking[0].shade is None
    assert {calm[0].x, shaking[0].x} != {calm[0].x}                  # 1도트 떨림이 있다(두 틱 가운데 하나는 밀림)
    glow = [box.color for layout in screens.layers(game) for box in layout.boxes if box.w >= 62 and box.y == 0]
    assert glow and all(color not in (base.accent, boss.accent) for color in glow)    # 두 대표색 사이
    game.clock = 210
    arts = _evolve_arts(game)
    assert {(item.name, item.shade is not None) for item in arts} == {("art:finance", False), ("art:finance", True)}
    assert next(item for item in arts if item.shade is None).alpha < 255
    game.clock = 270
    arts = _evolve_arts(game)
    assert {(item.name, item.shade is not None) for item in arts} == {("art:finance", True), ("art:boss_finance", True)}
    shadow = next(item for item in arts if item.name == "art:boss_finance")
    full = screens._evolve_art(boss)
    assert full[3] < shadow.h <= full[3] * 1.12 + 0.01                # 1.0 → 1.12배로 커지는 중
    game.clock = 320
    arts = _evolve_arts(game)
    assert [(item.name, item.shade) for item in arts] == [("art:boss_finance", None)]


def test_evolution_band_and_line_fit_the_screen(edition):
    for ident in edition.bosses:
        for words_, px in ((screens.evolve_band(edition, ident), screens.EVOLVE_BAND_PX),
                           (edition.boss_lines[ident], screens.EVOLVE_LINE_PX)):
            assert screens.text_width(words_, px) <= VIEW_W - 8, words_


def test_evolution_stands_on_the_boss_arena(edition):
    """진화 장면의 바닥은 보스전 무대(흐리게), 다른 메뉴 화면은 메뉴 무대."""
    game = _evolving(edition)
    assert screens.backdrop_arena(game) == edition.final_arena
    run(game, evolution.LENGTH)
    assert screens.backdrop_arena(game) == edition.menu_arena


def test_evolution_illustrations_grow_and_stay_inside(edition):
    """보통 모습과 진화 모습은 같은 배율(대전 도트 기준)이라 진화하면 커 보이고, 둘 다 화면 위·옆에서 잘리지 않는다."""
    for stage, base, boss in ((4, "finance", "boss_finance"), (5, "budget", "boss_budget")):
        game = _evolving(edition, stage)
        sizes = {}
        for clock in (60, 300):
            game.clock = clock
            for layout in screens.layers(game):
                for item in layout.pictures:
                    if item.name.startswith("art:"):
                        assert 0 <= item.x and item.x + item.w <= VIEW_W and 0 <= item.y, (clock, item)
                        sizes[item.name] = item.h
        assert sizes[f"art:{boss}"] > sizes[f"art:{base}"]



def test_practice_panel_art_stays_on_screen_for_the_real_bosses(edition):
    """최종 검토 중요 1: 연습 고르기 오른쪽 판의 일러스트는 명단 모두 같은 배율(ART_ZOOM)이고, 그 배율로 화면 위를
    넘는 진화 보스(44·46칸)만 위 끝이 화면 안에 들 만큼 줄인다(그래도 바탕 캐릭터보다 크다)."""
    game = game_at(edition, Progress(bosses_open=True))
    choose(game, labels.TITLE_PRACTICE)
    heights = {}
    for cursor, ident in enumerate(game.pick.entries):
        game.pick.cursor = cursor
        arts = [art for layout in screens.layers(game) for art in layout.arts if art.character_id == ident]
        assert len(arts) == 1, ident
        art = arts[0]
        assert art.y >= 0 and art.y + art.h == screens.ART_FEET_Y, (ident, art)
        character = edition.fighters[ident]
        if ident in edition.characters:
            assert art.h == round(character.art_size[1] * screens.ART_ZOOM / screens.ART_PX_PER_DOT), ident
        heights[ident] = art.h
    assert heights["boss_finance"] > heights["finance"] and heights["boss_budget"] > heights["budget"]


# ── 게임 글꼴 Neo둥근모에 맞춘 배치(엔딩 계획 과제 3): 배율 3~6에서 글자가 화면과 판 안에 든다 ──
from types import SimpleNamespace  # noqa: E402

from ministry_fighter import ending, evolution, opening  # noqa: E402
from ministry_fighter.view_math import LAYOUT_SCALES  # noqa: E402

BACKINGS = (hud.PLATE, hud.GOLD)          # 글자의 바탕 판: 남색 판과 금색 딱지


def test_text_width_follows_the_pixel_font():
    """한글·전각은 glyph_dots(px), 나머지는 그 절반(배율 5의 6.4도트가 가장 크다)."""
    assert screens.text_width("가나", 5) == 13
    assert screens.text_width("ab", 5) == 7
    assert screens.text_width("가a", 5) == 10


def _movelist_game(edition, ident: str) -> Game:
    """연습 방에서 ident로 겨루다 멈추고 기술표를 연 게임(보스도 열어 둔다)."""
    game = game_at(edition, Progress(bosses_open=True))
    choose(game, labels.TITLE_PRACTICE)
    while game.pick.entries[game.pick.cursor] != ident:
        press(game, "right")
    press(game, "main_light", "main_light", "menu")
    choose(game, labels.MENU_MOVES)
    assert game.mode == "movelist" and game.match.fighters[0].character.id == ident
    return game


@pytest.fixture(scope="module")
def more_states(edition) -> dict:
    """states에 더해: 보스 열림 알림, 모든 캐릭터의 기술표, 진화 장면 마지막 틱."""
    found = {}
    unlocked = game_at(edition)
    unlocked._go("unlocked")
    found["unlocked"] = unlocked
    for ident in edition.fighters:
        found[f"movelist_{ident}"] = _movelist_game(edition, ident)
    shipped = opening.load_opening(DATA, edition)
    finale = ending.load_ending(DATA, edition, shipped.roll_call)
    seats = tuple(edition.characters)                                # 명단 순서(정부조직법) 칸 번호
    for name, cursor in (("endings_seen", seats.index("defense")), ("endings_unseen", seats.index("budget")),
                         ("endings_empty", 19)):
        gallery = game_at(edition, Progress(endings=("defense", "science")), ending=finale)
        choose(gallery, labels.TITLE_ENDINGS)
        while gallery.gallery_cursor != cursor:
            press(gallery, "right")
        found[name] = gallery
    hinted = game_at(edition, Progress(endings=("science",)), ending=finale)
    choose(hinted, labels.TITLE_ENDINGS)
    while hinted.gallery_cursor != tuple(edition.characters).index("science"):
        press(hinted, "right")
    press(hinted, "main_light")
    assert hinted.mode == "ending" and hinted.ending_captain == "science"
    run(hinted, 70)
    press(hinted, "main_light")
    found["ending_hint"] = hinted
    for name, cursor in (("ending_ask", ()), ("ending_ask_leave", ("right",))):    # 엔딩 Esc 확인(손질 다섯 10절)
        asking = game_at(edition, Progress(endings=("science",)), ending=finale)
        asking.preview_ending("science")
        run(asking, 200)
        press(asking, "menu", *cursor)
        assert asking.ending_asking
        found[name] = asking
    for stage in (4, 5):
        evolve = end_bout(to_fight(game_at(edition, Progress(tournament=Tournament(MINE, THEIRS + BOSS_ROUNDS, stage)))))
        run(evolve, RESULT_DELAY)
        press(evolve, "main_light")
        assert evolve.mode == "evolve"
        evolve.clock = evolution.LENGTH - 1
        found[f"evolve_last_{stage}"] = evolve
    return found


def _all_layers(game) -> tuple:
    """화면에 칠하는 차례의 층: 겨루는 화면이면 상태 표시(기력이 가득한 '필살기 준비!'와 시간 끝 결과 글까지)를 먼저,
    그 위에 screens 층."""
    layers = ()
    if game.mode in ("fight", "paused", "movelist"):
        for fighter in game.match.fighters:
            fighter.meter = 100
        over = SimpleNamespace(phase="over", result="left", reason="time")
        layers = (hud.Hud().layout(game.match, **screens.scene_options(game)),
                  Layout((), (), tuple(hud._result_texts(over, True))))
    return layers + screens.layers(game)


def _misfits(name: str, layers: tuple, k: int) -> list:
    """글자마다 text_rect가 화면 안인가. 글자 기준점 아래 가장 위에 칠한 상자(1도트 줄은 빼고)가 바탕 판(BACKINGS 색
    불투명 상자)이면 그 판 안에 드는가(1도트 여유)."""
    problems = []
    painted = []                                                 # 칠한 차례의 상자
    for layout in layers:
        painted += [box for box in layout.boxes if box.w > 1 and box.h > 1]
        for text in layout.texts:
            x, y, w, h = render.text_rect(text, k)
            if x < 0 or y < 0 or x + w > VIEW_W * k or y + h > VIEW_H * k:
                problems.append((name, "화면", text.text, text.px))
            under = [box for box in painted if box.x <= text.x <= box.x + box.w and box.y <= text.y < box.y + box.h]
            if not under or under[-1].color not in BACKINGS or under[-1].alpha != 255:
                continue
            box = under[-1]
            if (x < (box.x - 1) * k or y < (box.y - 1) * k or x + w > (box.x + box.w + 1) * k
                    or y + h > (box.y + box.h + 1) * k):
                problems.append((name, "판", text.text, text.px, (box.x, box.y, box.w, box.h)))
    return problems


@pytest.mark.parametrize("k", LAYOUT_SCALES)
def test_every_screen_text_fits_its_panel_at_scales_3_to_6(qapp, states, more_states, k):
    problems = []
    for name, game in {**states, **more_states}.items():
        problems += _misfits(name, _all_layers(game), k)
    assert not problems, "\n".join(map(str, problems))


# ── 엔딩 모음과 건너뛰기 안내(엔딩 계획 과제 9) ──

def test_gallery_layers_fit_on_screen(more_states):
    """본 칸·못 본 칸·빈 칸 화면: 제목 판(엔딩 모음, 본 엔딩 n/20), 얼굴 칸 스물, 아래 띠의 글. 배율별 맞춤은 판 시험이 잰다."""
    seen = words(screens.layers(more_states["endings_seen"]))
    assert labels.TITLE_ENDINGS in seen and f"{labels.ENDINGS_SEEN} 2/20" in seen
    assert f"국방부 · {labels.ENDING_PARTNER}: 행안부" in seen
    assert labels.ENDING_UNSEEN in words(screens.layers(more_states["endings_unseen"]))
    assert labels.ENDING_UNSEEN in words(screens.layers(more_states["endings_empty"]))
    faces = [face.character_id for layout in screens.layers(more_states["endings_seen"]) for face in layout.portraits]
    assert sorted(faces) == ["defense", "science"]                # 못 본 칸은 얼굴 대신 `?`


def test_ending_ask_panel_is_centred_and_marks_the_choice(more_states):
    """엔딩 Esc 확인 창(손질 다섯 설계 10절): 가운데 판에 묻는 글과 두 선택지, 고른 쪽만 ▶·금색. 묻는 동안 안내는 없다."""
    for name, chosen, other in (("ending_ask", labels.ENDING_KEEP, labels.ENDING_LEAVE),
                                ("ending_ask_leave", labels.ENDING_LEAVE, labels.ENDING_KEEP)):
        layers = screens.layers(more_states[name])
        texts = {text.text: text for layout in layers for text in layout.texts}
        assert labels.ENDING_ASK in texts and f"▶ {chosen}" in texts and other in texts
        assert texts[f"▶ {chosen}"].color == screens.GOLD and texts[other].color == screens.WHITE
        assert labels.ENDING_SKIP_TEXT not in texts
        panels = [box for layout in layers for box in layout.boxes if box.alpha == 255 and box.w > 40]
        assert panels and all(abs(box.x + box.w / 2 - VIEW_W / 2) <= 1 for box in panels)


def test_the_skip_hint_shows_after_a_wrong_key(more_states):
    game = more_states["ending_hint"]
    assert game.skip_hint and labels.ENDING_SKIP_TEXT in words(screens.layers(game))
    run(game, 200)
    assert not game.skip_hint and labels.ENDING_SKIP_TEXT not in words(screens.layers(game))


@pytest.mark.parametrize("k", (7, 8))
def test_every_screen_text_fits_its_panel_at_scales_7_and_8(qapp, states, more_states, k):
    """225%·250% 화면(배율 7·8)에서도 게임 글꼴 글이 판을 넘지 않는다(검토 초점 3). 배율 2는 글꼴 바꾸기 전처럼 맑은
    고딕이다(view_math 시험의 (6, 2) → None)."""
    problems = []
    for name, game in {**states, **more_states}.items():
        problems += _misfits(name, _all_layers(game), k)
    assert not problems, "\n".join(map(str, problems))


def test_title_hint_mentions_music_and_fits():
    """제목 아래 안내 글에 M 음악(음악 설계 8절). 게임 화면 폭 안에 들어간다."""
    assert _k(labels.HINT_TITLE) == "↑↓ 고르기 · Z 확인 · M 음악"
    assert screens.text_width(_k(labels.HINT_TITLE), 5) <= VIEW_W - 8


# ── 기술표 C안(2026-11-20): 왼쪽 목록 + 고른 기술 시범 ──

def _texts(layers) -> list:
    return [text for layout in layers for text in layout.texts]


def test_movelist_shows_the_list_and_the_picked_detail(more_states, edition):
    game = more_states["movelist_climate"]
    assert game.movelist_cursor == 1
    found = _texts(screens.layers(game))
    shown = [text.text for text in found]
    climate = edition.characters["climate"]
    for motion in ("qcf", "qcb", "charge_up", "super"):
        assert climate.command_names[motion] in shown
    for word in (labels.MENU_MOVES, labels.MOVES_BASICS, labels.MOVES_FACING, labels.KIND_NAMES["shot"],
                 labels.KIND_TEXT["shot"], _k(labels.MOVES_HINT), labels.MOVES_PICK):
        assert word in shown, word
    picked = [text for text in found if text.text == climate.command_names["qcf"]]
    assert {text.color for text in picked} == {hud.GOLD, hud.WHITE}        # 목록의 고른 줄(금색)과 오른쪽 이름(흰색)


def test_movelist_basics_page(edition):
    game = _movelist_game(edition, "defense")
    press(game, "up")
    assert game.movelist_cursor == 0
    layers = screens.layers(game)
    found = _texts(layers)
    title = [text for text in found if text.text == labels.MOVES_BASICS and text.px == 8]
    assert len(title) == 1 and title[0].color == hud.GOLD
    shown = [text.text for text in found]
    for word in (labels.BASIC_EX_TEXT, labels.BASIC_LINK_TEXT, labels.BASIC_POSTURES, "손 약", "손 강", "발 약", "발 강"):
        assert word in shown, word
    assert not [figure for layout in layers for figure in layout.figures]


def test_no_arrow_letters_are_drawn_in_the_movelist(edition):
    game = _movelist_game(edition, "budget")
    for _ in range(len(game.move_list()) + 1):
        letters = {letter for text in _texts(screens.layers(game)) for letter in text.text}
        assert not letters & set("←↑→↓↘↙↖↗"), game.movelist_cursor
        press(game, "down")


def test_demo_figure_is_a_clipped_battle_figure(more_states):
    found = [figure for layout in screens.layers(more_states["movelist_budget"]) for figure in layout.figures]
    assert len(found) == 1
    figure = found[0]
    assert (figure.character_id, figure.battle, figure.clip, figure.facing, figure.y) == (
        "budget", True, screens.DEMO_BOX, 1, screens.DEMO_FEET_Y)


def test_demo_items_are_clipped_to_the_demo_box(edition):
    """검토 초점 4: 포물선 탄이 시범 칸을 벗어나도 칸 밖은 칠하지 않는다(층마다 자를 상자를 싣는다)."""
    game = _movelist_game(edition, "finance")
    entry = game.move_list()[0]
    assert entry.kind == "shot"
    seen = 0
    for _ in range(movelist.demo_length(game.match.fighters[0].character, entry)):
        effects = [cell for layout in screens.layers(game) for cell in layout.effects]
        assert all(cell.clip == screens.DEMO_BOX for cell in effects)
        seen += len(effects)
        game.tick()
    assert seen > 0


@pytest.mark.parametrize("k", LAYOUT_SCALES)
def test_every_movelist_row_fits_at_scales_3_to_6(qapp, edition, more_states, k):
    """검토 초점 3: 22명의 모든 줄(기본 조작 포함)이 배율 3~6에서 판 안에 든다. 시범은 받은 뒤 동작('회수!') 틱."""
    problems = []
    for ident in edition.fighters:
        game = more_states[f"movelist_{ident}"]
        character = game.match.fighters[0].character
        rows = game.move_list()
        for cursor in range(len(rows) + 1):
            game.movelist_cursor, game.movelist_clock = cursor, 0
            if cursor:
                game.movelist_clock = movelist.LEAD_TICKS + character.moves[rows[cursor - 1].move].total + 1
            problems += _misfits(f"movelist_{ident}_{cursor}", _all_layers(game), k)
        game.movelist_cursor, game.movelist_clock = 1, 0
    assert not problems, "\n".join(map(str, problems))


def test_demo_feet_stay_inside_the_demo_box(edition, more_states):
    """최종 검토 중요 1: 22명의 모든 줄·모든 틱에서 시범 발 자리가 칸 양쪽 여유 안(중기부 초필살기는 97도트를 달린다)."""
    left, _, width, _ = screens.DEMO_BOX
    low, high = left + screens.DEMO_MARGIN, left + width - screens.DEMO_MARGIN
    problems = []
    for ident in edition.fighters:
        game = more_states[f"movelist_{ident}"]
        character = game.match.fighters[0].character
        for cursor, entry in enumerate(game.move_list(), 1):
            game.movelist_cursor = cursor
            for clock in range(movelist.demo_length(character, entry)):
                game.movelist_clock = clock
                (figure,) = [f for layout in screens.layers(game) for f in layout.figures]
                if not low <= figure.x <= high:
                    problems.append((ident, entry.motion, clock, figure.x))
                    break
        game.movelist_cursor, game.movelist_clock = 1, 0
    assert not problems, problems


@pytest.mark.parametrize("k", LAYOUT_SCALES)
def test_caught_text_and_demo_note_do_not_touch(qapp, edition, more_states, k):
    """최종 검토 사소 1(배율 5에서 '회수!'와 '닿으면 되받아침'이 붙어 보임): 받은 뒤 동작 동안 두 글 상자가 떨어져 있다."""
    from PySide6.QtCore import QRect
    checked = 0
    for ident in edition.fighters:
        game = more_states[f"movelist_{ident}"]
        character = game.match.fighters[0].character
        for cursor, entry in enumerate(game.move_list(), 1):
            if entry.kind != "counter":
                continue
            game.movelist_cursor = cursor
            game.movelist_clock = movelist.LEAD_TICKS + character.moves[entry.move].total + 1
            texts = {text.text: text for layout in screens.layers(game) for text in layout.texts}
            caught, note = (QRect(*render.text_rect(texts[word], k)) for word in (hud.TEXT_CAUGHT, labels.DEMO_CAUGHT))
            assert not caught.adjusted(-k, -k, k, k).intersects(note), (ident, entry.motion)
            checked += 1
        game.movelist_cursor, game.movelist_clock = 1, 0
    assert checked == 4          # 법 앞에 평등은 2026-11-22부터 돌진(시범에 두 글을 쓰지 않는다)


# ── →↓→ 묶음의 기술표(콤보 설계 11.5절) ──

def test_rising_family_is_drawn_as_forward_down_forward():
    assert screens._MOTION_KEYS["charge_up"] == screens._MOTION_KEYS["launch"] == ("r", "d", "r")


def test_movelist_with_the_launcher_row_keeps_every_row_inside_the_list_panel(edition):
    """줄이 하나 늘어도(기본 조작 + 다섯 줄) 목록이 아래 키 안내(↑↓ 고르기)와 겹치지 않는다."""
    game = _movelist_game(edition, "climate")
    assert len(game.move_list()) == 5
    for _ in range(4):
        press(game, "down")                                    # 마지막 줄(초필살기)을 고른다
    assert game.movelist_cursor == 5
    layout = screens.layers(game)[-1]
    names = [climate_name for climate_name in (edition.characters["climate"].command_names[m]
                                               for m in ("qcf", "qcb", "charge_up", "launch", "super"))]
    rows = sorted(text.y for text in layout.texts if text.text in names and text.x == 21)
    assert len(rows) == 5 and rows == sorted(set(rows))
    assert rows[-1] + 8 <= 102                                 # 키 안내(↑↓, y 103) 위에서 끝난다
    highlight = [box for box in layout.boxes if box.x == 6 and box.w == 86 and box.h == 13]
    assert highlight and all(box.y + box.h <= 103 for box in highlight)
    shown = [text.text for text in layout.texts]
    assert "올려치기" in shown


def test_launcher_detail_shows_the_heavy_button_and_the_launch_tag(edition):
    game = _movelist_game(edition, "climate")
    for _ in range(3):
        press(game, "down")                                    # 올려치기 줄
    assert game.move_list()[game.movelist_cursor - 1].motion == "launch"
    shown = [text.text for text in _texts(screens.layers(game))]
    for word in (labels.TAG_LAUNCH, labels.LAUNCH_TEXT, labels.STRENGTHS["heavy"]):
        assert word in shown, word
    assert labels.BUTTON_STRENGTHS not in shown


def test_prologue_hint_text_fits_and_shows_only_when_asked():
    """첫판 이야기 안내(`Z: 다음 · Esc: 건너뛰기`)는 화면 폭 안이고, 안내가 참일 때만 오른쪽 아래에 나온다."""
    from types import SimpleNamespace
    assert screens.text_width(_k(labels.PROLOGUE_SKIP_TEXT), 5) <= VIEW_W - 8
    shown_ = screens.layers(SimpleNamespace(mode="prologue", skip_hint=True))
    texts = [text for layout in shown_ for text in layout.texts]
    assert [(text.text, text.align) for text in texts] == [(_k(labels.PROLOGUE_SKIP_TEXT), "right")]
    assert screens.layers(SimpleNamespace(mode="prologue", skip_hint=False)) == ()


def test_moving_in_the_title_menu_records_the_turn(edition):
    """위아래로 줄을 옮기면 (틱, 방향, 옮긴 뒤 줄, 설정 중)을 적는다. 끝에서 반대쪽으로 넘어가면 방향 0(옮겨 가지 않는다)."""
    game = game_at(edition, saved(4))
    assert game.mode == "title"
    run(game, 3)
    press(game, "down")
    assert game.menu_turn == (game.clock, 1, 1, False)
    press(game, "up", "up")
    assert game.menu_index == len(game.title_lines()) - 1 and game.menu_turn[1:] == (0, game.menu_index, False)


# ── 제목 명단 띠 최종 검토 고침(2026-11-27) ──

def _band_x(game) -> float:
    return _bands(game)[0].source[0]


def test_title_bands_keep_flowing_through_the_new_tournament_question(edition):
    """'새 대회 확인' 창을 열고 닫아도 띠가 처음 자리로 튀지 않는다(띠는 제목 시계 title_ticks로 흐른다)."""
    game = game_at(edition, saved(4))
    run(game, 600)
    before = _band_x(game)
    assert before == pytest.approx(480, abs=6)
    choose(game, labels.TITLE_NEW)
    assert game.mode == "confirm_new"
    assert abs(_band_x(game) - before) <= 18                      # 확인 창에서도 이어서(몇 틱 차이)
    run(game, 30)
    press(game, "menu")
    assert game.mode == "title"
    assert abs(_band_x(game) - before) <= 60


def test_returning_to_the_title_does_not_replay_a_menu_slide(edition):
    """줄을 옮긴 뒤 다른 화면에 갔다 오면, 제목 시계가 같은 틱이 돼도 메뉴가 저절로 돌지 않는다."""
    game = game_at(edition, saved(4))
    run(game, 20)
    press(game, "down")
    tick = game.menu_turn[0]
    game._go("pick")
    game._go("title", menu_index=1)
    game.clock = tick + 1
    picked = next(t for layout in screens.layers(game) for t in layout.texts if t.text.startswith("▶ "))
    assert picked.y == screens.WHEEL_Y[0]


def test_only_one_big_gold_line_while_the_menu_slides(states):
    game = states["title_full"]
    game.menu_index, game.clock = 2, 600
    game.menu_turn = (600, 1, 2, False)
    for clock in range(600, 600 + screens.WHEEL_SLIDE + 1):
        game.clock = clock
        big = [t for layout in screens.layers(game) for t in layout.texts
               if t.px == screens.WHEEL_PX[0] and t.y >= screens.WHEEL_TOP]
        assert len(big) == 1 and big[0].text.startswith("▶ "), clock
    game.menu_index, game.menu_turn = 0, (0, 0, 0, False)


def test_new_tournament_question_hides_the_menu_note(states):
    """확인 창 밑으로 '새 대회' 설명이 삐져나오지 않는다(설명은 제목 화면에서만)."""
    found = words(screens.layers(states["confirm_new"]))
    assert labels.TITLE_NOTES["new"] not in found


# ── 조작키 화면과 바꾼 키 이름(조작키 바꾸기 설계 2026-11-27) ──

def test_keys_screen_shows_every_action_and_its_key(states):
    found = words(screens.layers(states["keys_title"]))
    assert labels.KEYS_TITLE in found and labels.KEY_DEFAULTS in found and labels.MENU_BACK in found
    assert set(labels.KEY_ACTION_NAMES.values()) <= set(found)
    assert {"↑", "↓", "←", "→", "Z", "X", "A", "S"} <= set(found)
    assert labels.KEYS_HINT_SCREEN in found and labels.KEYS_WAITING not in found
    paused = words(screens.layers(states["keys_paused"]))
    assert labels.KEYS_TITLE in paused and labels.KEYS_HINT_SCREEN in paused


def test_waiting_for_a_key_blinks_a_question_mark(states):
    game = states["keys_waiting"]
    assert game.binding == "up"
    shown = []
    for clock in range(0, 60, 5):
        game.clock = clock
        found = words(screens.layers(game))
        assert labels.KEYS_WAITING in found and labels.KEYS_HINT_SCREEN not in found
        shown.append("?" in found and "↑" not in found)
    assert any(shown) and not all(shown)                          # 깜빡인다
    game.key_refused_until = game.clock + 10
    assert labels.KEYS_REFUSED in words(screens.layers(game))
    game.key_refused_until = 0


def test_rebound_keys_name_the_hints_and_the_movelist(states):
    title = words(screens.layers(states["keys_rebound"]))
    assert "WS 고르기 · J 확인 · M 음악" in title
    states["movelist_rebound"].movelist_cursor = 0                 # 기본 조작
    moves = words(screens.layers(states["movelist_rebound"]))
    assert {"J", "K", "U", "I"} <= set(moves) and not {"Z", "X"} & set(moves)
    assert "J · K · Esc 돌아가기" in moves


def test_free_match_again_hint_names_the_bound_key(states):
    """자유 대전 끝 '다시 겨루기' 안내도 바꾼 장비 약 키를 말한다(조작키 최종 검토 중요 3). 기본 배치면 hud.TEXT_AGAIN 그대로."""
    from dataclasses import replace
    game = states["free"]
    assert screens.scene_options(game)["again"] == hud.TEXT_AGAIN
    keep = game.progress
    game.progress = replace(keep, keys=REBOUND)
    assert screens.scene_options(game)["again"] == "J: 다시 겨루기"
    game.progress = keep


# ── 기본 조작의 달리기 점프 줄(2026-11-28 설계) ──

BASIC_NAMES = (labels.BASIC_BLOCK, labels.BASIC_RUN, labels.BASIC_RUN_JUMP, labels.BASIC_BACK, labels.BASIC_THROW)


def _basic_lines(edition) -> tuple:
    game = _movelist_game(edition, "climate")
    press(game, "up")
    layers = screens.layers(game)
    texts = [text for text in _texts(layers) if text.px == 6 and text.x == screens.DETAIL_X]
    keys = [box for layout in layers for box in layout.boxes if (box.w, box.h, box.color) == (9, 9, hud.INK)]
    return {text.text: text.y - 1 for text in texts}, keys


def test_basics_show_the_run_jump_line(edition):
    rows, keys = _basic_lines(edition)
    assert labels.BASIC_RUN_JUMP == "달려 점프" and labels.BASIC_RUN_JUMP in rows
    assert len([key for key in keys if key.y == rows[labels.BASIC_RUN_JUMP]]) == 3     # → → ↗
    assert screens._ARROWS["ur"] == tuple(reversed(screens._ARROWS["dr"]))


def test_basics_five_lines_do_not_overlap(edition):
    rows, _keys = _basic_lines(edition)
    ys = [rows[name] for name in BASIC_NAMES]
    assert ys == sorted(ys) and all(b - a >= 10 for a, b in zip(ys, ys[1:]))
    assert ys[-1] + 9 < 97                                # 강화판 줄 위
    assert all(screens.text_width(name, 6) < 132 - screens.DETAIL_X for name in BASIC_NAMES)

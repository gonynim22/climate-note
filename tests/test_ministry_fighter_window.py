"""「정부대전」 창: 키 입력, 시간, 멈춤 메뉴, 화면 배율, 선택형 미니앱 수명."""
import contextlib
from dataclasses import replace
import hashlib
import json
import logging
from pathlib import Path
import shutil
import sqlite3

import pytest
from PySide6.QtCore import QEvent, QRect, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from ministry_fighter import flow, labels, savefile
from ministry_fighter import window as w

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
BIG = QRect(0, 0, 1920, 1040)


@pytest.fixture
def make(qapp, app_dir):
    made = []

    def build(**options):
        win = w.MinistryFighterWindow(**{"start": "match", **options})   # 1대1(개발 미리보기) 동작은 그대로
        win.setAttribute(Qt.WA_DontShowOnScreen)
        made.append(win)
        return win

    yield build
    for win in made:
        win.shutdown()
        win.deleteLater()


def shown(win):
    win.show()
    QApplication.sendEvent(win, QEvent(QEvent.WindowActivate))
    return win


def fighting(win):
    """등장 장면을 지나 겨루는 상태까지 간다."""
    shown(win)
    win.advance(95)
    assert win.match.phase == "fight"
    return win


def key(code, native=0, auto=False, kind=QEvent.KeyPress, scan=0):
    return QKeyEvent(kind, code, Qt.NoModifier, scan, native, 0, "", auto)


# ── 키 ──

@pytest.mark.parametrize("codes, action", [
    ((Qt.Key_Up,), "up"), ((Qt.Key_Down,), "down"), ((Qt.Key_Left,), "left"), ((Qt.Key_Right,), "right"),
    ((Qt.Key_Z,), "main_light"), ((Qt.Key_X,), "main_heavy"),
    ((Qt.Key_A,), "sub_light"), ((Qt.Key_S,), "sub_heavy"),
    ((Qt.Key_Escape,), "menu"), ((Qt.Key_Return, Qt.Key_Enter), "confirm"),
])
def test_keys_map_to_actions(codes, action):
    """방향키로 움직이고 윗줄 A·S가 몸 약·강, 아랫줄 Z·X가 장비 약·강이다(2026-11-13 사용자 결정)."""
    assert {w.key_action(key(code)) for code in codes} == {action}


@pytest.mark.parametrize("native, action", [
    (0x5A, "main_light"), (0x58, "main_heavy"), (0x41, "sub_light"), (0x53, "sub_heavy"),
])
def test_hangul_input_state_still_reads_the_letter_keys(native, action):
    """한글 입력 상태에서는 글자 키가 다른 키 값으로 온다. Windows 가상 키 코드로 본다."""
    assert w.key_action(key(0, native)) == action
    assert w.key_action(key(0x3147, native)) == action


@pytest.mark.parametrize("code, native", [
    (Qt.Key_Q, 0x51), (Qt.Key_W, 0x57), (Qt.Key_D, 0x44), (Qt.Key_C, 0x43), (Qt.Key_V, 0x56),
    (Qt.Key_J, 0x4A), (Qt.Key_K, 0x4B), (Qt.Key_U, 0x55), (Qt.Key_I, 0x49),
])
def test_other_keys_are_not_game_keys(code, native):
    """예전 키(둘째 배치 WASD + J·K·U·I, 몸 줄 C·V)는 2026-11-13에 없앴다. 한글 입력 상태에서도 아니다."""
    assert w.key_action(key(code, native)) is None
    assert w.key_action(key(0x3147, native)) is None


def test_arrow_key_walks_and_releasing_stops(make):
    win = fighting(make())
    me = win.match.fighters[0]
    start = me.x
    win.keyPressEvent(key(Qt.Key_Right))
    win.advance(10)
    assert me.x == start + 200
    win.keyReleaseEvent(key(Qt.Key_Right, kind=QEvent.KeyRelease))
    win.advance(10)
    assert me.x == start + 200


def test_auto_repeat_is_not_a_new_press(make):
    win = fighting(make())
    me = win.match.fighters[0]
    win.keyPressEvent(key(Qt.Key_Z))
    win.advance(20)                                       # 가볍게 한 번이 끝났다
    assert me.state == "idle"
    win.keyPressEvent(key(Qt.Key_Z, auto=True))
    win.advance(2)
    assert me.state == "idle"


@pytest.mark.parametrize("code, move", [(Qt.Key_A, "stand_sub_light"), (Qt.Key_S, "stand_sub_heavy")])
def test_a_and_s_are_the_body_row_not_left_and_down(make, code, move):
    """A·S는 예전 둘째 배치의 왼쪽·아래였다. 이제 서서 몸 약·강이 나가고 움직이거나 앉지 않는다."""
    win = fighting(make())
    me = win.match.fighters[0]
    start = me.x
    win.keyPressEvent(key(code))
    win.advance(1)
    assert (me.move.name, me.x) == (move, start)


# ── 창이 비활성·숨김이면 멈춘다 ──

def test_deactivating_forgets_held_keys_and_pauses(make):
    win = fighting(make())
    me = win.match.fighters[0]
    win.press("right")
    win.advance(5)
    assert win.timer.isActive()
    QApplication.sendEvent(win, QEvent(QEvent.WindowDeactivate))
    assert (win.mode, win.timer.isActive()) == ("paused", False)
    spot, tick = me.x, win.match.tick
    QApplication.sendEvent(win, QEvent(QEvent.WindowActivate))
    assert (win.mode, win.timer.isActive()) == ("paused", False)      # 계속하기를 고르기 전에는 흐르지 않는다
    win.advance(10)
    assert (me.x, win.match.tick) == (spot, tick)
    win.press("confirm")                                  # 계속하기
    assert (win.mode, win.timer.isActive()) == ("fight", True)
    win.advance(10)
    assert me.x == spot                                   # 떼기 이벤트를 못 받은 키는 잊었다


def test_hiding_pauses_and_stops_the_timer(make):
    win = fighting(make())
    win.hide()
    assert (win.mode, win.timer.isActive()) == ("paused", False)


def test_cancel_work_pauses(make):
    win = fighting(make())
    win.press("right")
    win.cancel_work()
    assert (win.mode, win.timer.isActive()) == ("paused", False)
    assert win.keys.frame(1).direction == 5


def test_shutdown_stops_everything_for_good(make):
    win = fighting(make())
    win.shutdown()
    tick = win.match.tick
    win.press("confirm")
    win.press("right")
    win.advance(10)
    QApplication.sendEvent(win, QEvent(QEvent.WindowActivate))
    assert (win.match.tick, win.timer.isActive()) == (tick, False)


# ── 시간 ──

def test_a_long_stall_runs_at_most_five_ticks(make):
    win = fighting(make())
    tick = win.match.tick
    assert win.catch_up(2.0) == 5
    assert win.match.tick == tick + 5


def test_elapsed_time_in_a_fight_becomes_forty_eight_ticks_a_second(make):
    """겨루는 화면은 0.8배(초당 48틱, 사용자 2026-11-18 '조작이 너무 빠르다')."""
    win = fighting(make())
    tick = win.match.tick
    total = sum(win.catch_up(0.016) for _ in range(125))  # 2초
    assert total == 96 and win.match.tick == tick + 96


def test_elapsed_time_on_menus_stays_sixty_ticks_a_second(make):
    """오프닝·메뉴·엔딩은 그대로 초당 60틱(연출 시각표·음악을 바꾸지 않는다)."""
    win = shown(make(start="title"))
    clock = win.game.clock
    total = sum(win.catch_up(0.016) for _ in range(125))  # 2초
    assert win.game.mode == "title" and total == 120 and win.game.clock == clock + 120


def test_timer_runs_only_while_visible_active_and_fighting(make):
    win = make()
    assert not win.timer.isActive()
    shown(win)
    assert win.timer.isActive()
    win.press("menu")
    assert (win.mode, win.timer.isActive()) == ("paused", False)


# ── 멈춤 메뉴와 기술표 ──

def test_escape_opens_the_menu_and_escape_again_resumes(make):
    win = fighting(make())
    win.press("menu")
    assert (win.mode, win.menu_labels()) == ("paused", [w.MENU_RESUME, w.MENU_MOVES, labels.MENU_SETTINGS, w.MENU_RESTART])
    win.press("menu")
    assert win.mode == "fight"


def test_move_list_shows_every_command_of_the_character(make):
    win = fighting(make())
    win.press("menu")
    win.press("down")
    win.press("main_light")                                    # Z로 고른다
    assert win.mode == "movelist"
    from ministry_fighter import screens
    text = "\n".join(text.text for layout in screens.layers(win.game) for text in layout.texts)
    for name in ("바람도 출근한다", "자원 순환", "새싹 쑥쑥", "탄소중립 2050"):
        assert name in text
    win.press("main_heavy")                                    # X로 돌아간다
    assert win.mode == "paused"


def test_restart_begins_a_fresh_match(make):
    win = fighting(make())
    win.match.fighters[1].health = 30
    win.press("menu")
    win.press("up")                                       # 맨 아래로 돈다
    assert win.menu_label() == w.MENU_RESTART
    win.press("confirm")
    assert (win.mode, win.match.phase, win.match.fighters[1].health) == ("fight", "intro",
                                                                     win.match.fighters[1].stats.health)


def test_light_button_starts_again_after_the_round_ends(make):
    win = fighting(make())
    win.match.fighters[1].health = 0
    win.advance(1)
    assert win.match.phase == "over"
    win.advance(w.AGAIN_DELAY)
    win.press("main_light")
    assert win.match.phase == "intro"


def test_buttons_right_after_the_finish_do_not_restart(make):
    win = fighting(make())
    win.match.fighters[1].health = 0
    win.advance(1)
    win.press("main_light")                                    # 마지막 타격에 이어 누른 단추
    assert win.match.phase == "over"


# ── 그림과 배율 ──

@pytest.mark.parametrize("dpr, size", [(1.0, (672, 378)), (1.25, (896, 504)), (1.5, (1120, 630))])
def test_dots_are_whole_device_pixels_at_every_display_scale(make, dpr, size):
    win = make()
    win.fit(QRect(0, 0, 2560, 1400), dpr)
    image = win.frame_image()
    assert (image.width(), image.height()) == size
    assert win.view.width() * dpr >= size[0] and win.view.height() * dpr >= size[1]


def test_small_screen_shrinks_the_dots_and_keeps_the_window_inside(make):
    win = make()
    area = QRect(0, 0, 853, 480)                          # 1280×720의 150%
    win.fit(area, 1.5)
    assert win.dot_scale == 4
    assert win.width() <= area.width() and win.height() <= area.height()
    assert area.contains(win.geometry())


def test_moving_to_a_screen_with_another_scale_refits(make, qtbot):
    win = shown(make())
    win.fit(BIG, 1.5)
    assert win.dot_scale == 5
    win.schedule_refit()                                  # 그릴 때 화면 배율이 달라진 것을 보면 부른다
    qtbot.waitUntil(lambda: win.dot_scale == 3 or win.fit_dpr == win.devicePixelRatioF(), timeout=2000)
    assert win.fit_dpr == pytest.approx(win.screen().devicePixelRatio())


def test_paused_and_move_list_screens_paint_without_error(make):
    win = fighting(make())
    win.press("menu")
    assert not win.frame_image().isNull()
    win.press("down")
    win.press("confirm")
    assert not win.frame_image().isNull()


def test_show_input_reports_recent_keys_and_the_recognised_move(make):
    win = fighting(make(show_input=True))
    for direction in ("down", "right"):
        win.press(direction)
        win.advance(1)
    win.release("down")
    win.press("main_light")
    win.advance(1)
    assert win.match.fighters[0].move.name == "special_breeze_light"
    assert "↓" in win.status_label.text() and "바람도 출근한다(약)" in win.status_label.text()
    assert "장약" in win.status_label.text()


def test_show_input_names_all_four_buttons(make):
    win = fighting(make(show_input=True))
    for action in ("sub_light", "sub_heavy", "main_heavy"):
        win.press(action)
        win.advance(1)
        win.release(action)
        win.advance(40)
    assert all(name in win.status_label.text() for name in ("몸약", "몸강", "장강"))
    assert win.status_label.text().endswith("서서 장비 강")


def test_keys_hint_and_move_list_come_from_the_labels(make):
    from PySide6.QtWidgets import QLabel

    from ministry_fighter import labels
    win = fighting(make())
    assert win.findChild(QLabel, "ministryFighterKeys").text() == "방향키 이동 · A S Z X 공격 · Esc 멈춤"


def test_status_stays_empty_without_show_input(make):
    win = fighting(make())
    win.press("main_light")
    win.advance(3)
    assert win.status_label.text() == ""


# ── 연습 상대 ──

def test_opponent_option_picks_the_dummy(make):
    win = fighting(make(opponent="crouch"))
    win.advance(5)
    assert win.match.fighters[1].state == "crouch"


# ── 자료가 깨졌을 때 ──

def test_broken_content_shows_a_notice_instead_of_crashing(make, tmp_path):
    folder = tmp_path / "data"
    shutil.copytree(DATA, folder)
    (folder / "2026" / "edition.json").write_text("{", encoding="utf-8")
    win = shown(make(content_folder=folder))
    assert (win.mode, win.match) == ("notice", None)
    win.press("main_light")
    win.press("menu")
    win.advance(5)
    assert not win.frame_image().isNull()
    assert not win.timer.isActive()


# ── 일정 데이터에 손대지 않는다 ──

def _snapshot(app_dir):
    files = {}
    for path in sorted(app_dir.rglob("*")):
        relative = path.relative_to(app_dir).as_posix()
        if path.is_file() and not relative.endswith(("-wal", "-shm", ".log")):
            files[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    settings = []
    if (app_dir / "calendar.db").is_file():
        with contextlib.closing(sqlite3.connect(f"file:{(app_dir / 'calendar.db').as_posix()}?mode=ro", uri=True)) as conn:
            settings = conn.execute("SELECT key, value FROM app_settings ORDER BY key").fetchall()
    return files, settings


def tap(win, *actions):
    for action in actions:
        win.press(action)
        win.release(action)


def start_tournament(win):
    """제목에서 새 대회: 명단 앞의 셋으로 팀을 짜고(명단이 셋 이상이면 겹치지 않는다) 주장의 첫판 이야기를 Esc로 건너뛰어
    (4판 대회·첫판 이야기 설계 6.3) 첫 겨루기까지."""
    assert win.mode == "title"
    win.advance(max(0, flow.TITLE_GUARD_TICKS - win.game.clock))   # 막 온 제목은 확인 키를 잠깐 버린다(과제 4)
    tap(win, "main_light")                                # 새 대회(대회가 없으면 맨 위 줄) → 바로 팀 짜기(2026-11-18)
    assert win.game.pick.purpose == "team"
    tap(win, "main_light", "right", "main_light", "right", "main_light", "main_light")
    assert win.mode == "prologue"                         # 실제 자료에는 스무 명 모두의 첫판 이야기가 있다
    win.advance(flow.PROLOGUE_GUARD)
    tap(win, "menu")
    assert win.mode == "versus"
    win.advance(flow.VERSUS_TICKS)
    assert win.mode == "fight"


def win_round(win):
    start = win.game.bout.round
    for _ in range(2000):
        if win.mode != "fight" or win.game.bout.round != start:
            return
        if win.match.phase == "fight":
            win.match.fighters[1].health = 0
        win.advance(1)
    raise AssertionError("판이 끝나지 않았다")


def win_bout(win):
    for _ in range(5):
        if win.mode != "fight":
            return
        win_round(win)
    assert win.mode != "fight"


def test_window_starts_at_the_title(make, tmp_path):
    win = shown(make(start="title", save_folder=tmp_path / "save"))
    assert (win.mode, win.game.kind, win.match) == ("title", None, None)
    assert win.menu_labels()[0] == labels.TITLE_NEW
    assert win.timer.isActive() and not win.frame_image().isNull()      # 제목도 움직이는 화면이다
    assert not (tmp_path / "save").exists()                             # 바뀐 것이 없으면 쓰지 않는다


def test_a_decided_bout_is_saved_and_a_new_window_continues_from_the_next_opponent(make, tmp_path):
    folder = tmp_path / "save"
    first = shown(make(start="title", save_folder=folder))
    start_tournament(first)
    assert savefile.read(folder).data["tournament"]["stage"] == 0       # 팀을 정하면 바로 쓴다
    win_bout(first)
    assert first.mode == "result" and savefile.read(folder).data["tournament"]["stage"] == 1
    first.close()
    first.shutdown()
    second = shown(make(start="title", save_folder=folder))
    assert second.menu_labels()[0] == "이어 하기 · 2회전"
    tap(second, "main_light")
    second.advance(flow.VERSUS_TICKS)
    assert second.game.bout.teams[1] == tuple(savefile.read(folder).data["tournament"]["opponents"][1])


def test_closing_mid_bout_resumes_that_opponent_from_its_first_round(make, tmp_path):
    folder = tmp_path / "save"
    first = shown(make(start="title", save_folder=folder))
    start_tournament(first)
    opponent = first.game.bout.teams[1]
    win_round(first)
    assert first.game.bout.round == 1
    first.close()
    first.shutdown()
    second = shown(make(start="title", save_folder=folder))
    assert second.menu_labels()[0] == "이어 하기 · 1회전"
    tap(second, "main_light")
    second.advance(flow.VERSUS_TICKS)
    assert (second.game.bout.round, second.game.bout.teams[1]) == (0, opponent)
    assert [f.health for f in second.match.fighters] == [f.stats.health for f in second.match.fighters]


def test_closing_right_after_the_deciding_knockout_keeps_the_win(make, tmp_path):
    """'이겼다!'가 뜬 2초 안에 닫고 앱을 끝내도 이긴 겨루기는 남는다(최종 검토 #1)."""
    folder = tmp_path / "save"
    first = shown(make(start="title", save_folder=folder))
    start_tournament(first)
    win_round(first)
    win_round(first)
    for _ in range(2000):
        if first.game.bout.decided is not None:
            break
        if first.match.phase == "fight":
            first.match.fighters[1].health = 0
        first.advance(1)
    assert (first.mode, first.game.bout.decided, first.game.bout.finished) == ("fight", "left", False)
    first.close()
    first.shutdown()
    second = shown(make(start="title", save_folder=folder))
    assert second.menu_labels()[0] == "이어 하기 · 2회전"


def test_newer_save_shows_a_notice_and_the_file_stays_byte_for_byte(make, tmp_path):
    folder = tmp_path / "save"
    folder.mkdir()
    newer = json.dumps({"version": savefile.SAVE_VERSION + 1, "sha256": "x", "payload": {}}).encode("utf-8")
    (folder / savefile.MAIN_NAME).write_bytes(newer)
    win = shown(make(start="title", save_folder=folder))
    assert (win.mode, win.game.notice) == ("notice", labels.NOTICE_NEWER)
    tap(win, "main_light", "menu")
    win.advance(30)
    win.cancel_work()
    win.close()
    win.shutdown()
    assert sorted(path.name for path in folder.iterdir()) == [savefile.MAIN_NAME]
    assert (folder / savefile.MAIN_NAME).read_bytes() == newer


def test_unreadable_save_is_kept_and_z_starts_fresh(make, tmp_path, caplog):
    folder = tmp_path / "save"
    folder.mkdir()
    (folder / savefile.MAIN_NAME).write_bytes(b"{broken")
    win = shown(make(start="title", save_folder=folder))
    assert (win.mode, win.game.notice) == ("notice", labels.NOTICE_UNREADABLE)
    assert (folder / savefile.MAIN_NAME).read_bytes() == b"{broken"     # 읽기만 했다
    tap(win, "main_light")
    assert win.mode == "title" and win.menu_labels()[0] == labels.TITLE_NEW
    assert (folder / "save.corrupt-1.json").read_bytes() == b"{broken"   # 지우지 않고 이름만 바꿔 남겼다
    assert not (folder / savefile.MAIN_NAME).exists()


def test_a_saved_tournament_with_unknown_characters_is_dropped_but_the_level_stays(make, tmp_path, caplog):
    folder = tmp_path / "save"
    team, others = ["nobody", "climate", "climate"], [["climate"] * 3] * 5
    savefile.write(folder, {"edition": 2026, "level": "hard", "home": None, "endings": [],
                            "tournament": {"team": team, "opponents": others, "stage": 1}})
    with caplog.at_level(logging.ERROR, logger="app_error"):
        win = shown(make(start="title", save_folder=folder))
    assert win.menu_labels() == [labels.TITLE_NEW, labels.TITLE_PRACTICE, labels.TITLE_ENDINGS, "난이도 어려움",
                                 labels.MENU_SETTINGS]
    assert "정부대전 저장한 대회를 이 판에서 이어 갈 수 없어 버렸습니다" in caplog.text


def test_a_failed_save_shows_in_the_status_bar_and_the_game_goes_on(make, tmp_path, caplog):
    blocked = tmp_path / "save"
    blocked.write_text("파일이라 폴더를 만들 수 없다", encoding="utf-8")
    win = shown(make(start="title", save_folder=blocked))
    assert win.mode == "title"
    with caplog.at_level(logging.ERROR, logger="app_error"):
        start_tournament(win)
    assert win.status_label.text() == labels.STATUS_SAVE_FAILED and win.mode == "fight"
    assert "정부대전 저장 실패:" in caplog.text and str(blocked) not in caplog.text
    win_round(win)
    assert win.game.bout.round == 1                       # 게임은 이어진다


def test_a_shut_down_window_never_writes_again(make, tmp_path):
    folder = tmp_path / "save"
    win = shown(make(start="title", save_folder=folder))
    start_tournament(win)
    before = (folder / savefile.MAIN_NAME).read_bytes()
    names = sorted(path.name for path in folder.iterdir())     # 우리 기관을 정할 때 한 번 더 써서 직전 세대도 있다
    win.shutdown()
    win.game.progress = replace(win.game.progress, level="hard")
    assert win.game.save_now() is False
    win.cancel_work()
    assert (folder / savefile.MAIN_NAME).read_bytes() == before
    assert sorted(path.name for path in folder.iterdir()) == names


def test_the_game_writes_only_its_own_folder(qapp, app_dir, monkeypatch):
    import database as db
    db.migrate()
    monkeypatch.setattr(w, "motion_allowed", lambda: True)
    before_files, before_settings = _snapshot(app_dir)
    win = w.MinistryFighterWindow()
    win.setAttribute(Qt.WA_DontShowOnScreen)
    shown(win)
    past_opening(win)
    start_tournament(win)
    win_bout(win)
    tap(win, "menu")
    win.close()
    win.shutdown()
    win.deleteLater()
    after_files, after_settings = _snapshot(app_dir)
    assert after_settings == before_settings                                     # 일정 DB·설정 그대로
    assert {name: digest for name, digest in after_files.items() if not name.startswith("ministry_fighter/")} == \
        before_files
    assert sorted(name for name in after_files if name not in before_files) == [
        "ministry_fighter/save.bak.json", "ministry_fighter/save.json"]


def test_timer_runs_on_animated_screens_only_while_visible_and_active(make, tmp_path):
    win = make(start="title", save_folder=tmp_path / "save")
    assert not win.timer.isActive()                       # 아직 보이지 않는다
    shown(win)
    assert win.timer.isActive()
    QApplication.sendEvent(win, QEvent(QEvent.WindowDeactivate))
    assert not win.timer.isActive() and win.mode == "title"
    QApplication.sendEvent(win, QEvent(QEvent.WindowActivate))
    assert win.timer.isActive()
    start_tournament(win)
    tap(win, "menu")
    assert (win.mode, win.timer.isActive()) == ("paused", False)
    tap(win, "menu")
    assert win.timer.isActive()
    win.hide()
    assert (win.mode, win.timer.isActive()) == ("paused", False)
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / savefile.MAIN_NAME).write_bytes(b"{")
    notice = shown(make(start="title", save_folder=broken))
    assert notice.mode == "notice" and not notice.timer.isActive()          # 안내는 움직이지 않는다


# ── 메인 창의 선택형 미니앱 공용 연결 ──

@pytest.fixture
def isolated_main(app_dir, qapp, qtbot, monkeypatch):
    import database as db
    import optional_mini_apps
    import ui_main
    from app_fonts import apply_app_font
    from PySide6.QtTest import QTest
    from qfluentwidgets.common.font import fontFamilies, setFontFamilies

    previous_font, previous_families = qapp.font(), fontFamilies()
    apply_app_font(db.DEFAULT_APP_FONT, qapp)
    db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")
    db.save_setting(db.SETTING_SHOW_SIDEBAR, "1")
    db.save_setting(db.SETTING_CALENDAR_SCALE, "compact")
    monkeypatch.setattr(ui_main.InfoBar, "error", lambda **kw: None)

    def build(spec):
        monkeypatch.setattr(optional_mini_apps, "OPTIONAL_MINI_APPS", (spec,))
        main = ui_main.MainCalendarWindow()
        qtbot.addWidget(main)
        main.show()
        main.activateWindow()
        assert QTest.qWaitForWindowExposed(main)
        return main

    yield build
    qapp.setFont(previous_font)
    setFontFamilies(previous_families, save=False)


def test_real_window_follows_the_main_window(isolated_main, monkeypatch):
    from app_paths import resource_root
    from ui_mini_apps import MiniAppSpec

    spec = MiniAppSpec(
        app_id="ministry_fighter", title="정부대전\n2026", accessible_name="정부대전 2026 실행",
        description="부처 대항 친선 대전",
        icon_path=resource_root() / "resources" / "icons" / "mini_apps" / "upcoming.svg",
        create_window=lambda parent: w.MinistryFighterWindow(parent))
    monkeypatch.setattr(w, "motion_allowed", lambda: True)
    main = isolated_main(spec)
    main._open_optional_mini_app("ministry_fighter")
    game = main._optional_windows["ministry_fighter"]
    assert game.isVisible() and game.mode == "opening"         # 배포 창은 오프닝부터 시작한다
    past_opening(game)
    assert game.mode == "title"
    game.advance(flow.TITLE_GUARD_TICKS)                  # 오프닝 뒤 제목은 확인 키를 잠깐 버린다(과제 4)
    for action in ("down", "main_light", "main_light", "main_light"):   # 연습 → 기후부 → 확정
        game.press(action)
        game.release(action)
    assert game.mode == "fight"
    game.advance(95)
    main._hide_optional_mini_apps()                       # 트레이·사이드바 숨김·잠금이 쓰는 경로
    assert not game.isVisible() and not game.timer.isActive() and game.mode == "paused"
    main._disable_optional_mini_apps()                    # 잠금
    assert not game.isEnabled()
    main._open_optional_mini_app("ministry_fighter")
    assert game.isVisible() and game.isEnabled() and game.mode == "paused"      # 숨겼다 보이면 멈춤 메뉴에서 이어진다
    main._fit_optional_mini_apps()                        # 화면 변경
    assert game.isVisible()
    main._discard_optional_mini_apps()                    # 초기화 성공·종료
    assert main._optional_windows == {}
    tick = game.match.tick
    game.advance(5)
    assert game.match.tick == tick and not game.timer.isActive()

# ── 같은 동작의 두 키, 멈춤 뒤 방향키 ──

def test_two_keys_of_the_same_action_keep_it_held_until_both_are_released(make):
    """방향키 →와 숫자판 6(NumLock 꺼짐)은 같은 Key_Right로 오고 물리 키(스캔 코드)만 다르다."""
    win = fighting(make())
    me = win.match.fighters[0]
    start = me.x
    win.keyPressEvent(key(Qt.Key_Right, scan=0x14D))
    win.keyPressEvent(key(Qt.Key_Right, scan=0x4D))
    win.advance(5)
    win.keyReleaseEvent(key(Qt.Key_Right, scan=0x4D, kind=QEvent.KeyRelease))
    win.advance(5)
    assert me.x == start + 200                             # 하나를 떼도 계속 걷는다
    win.keyReleaseEvent(key(Qt.Key_Right, scan=0x14D, kind=QEvent.KeyRelease))
    win.advance(5)
    assert (me.x, me.state) == (start + 200, "idle")


def test_direction_held_through_the_pause_menu_keeps_working_after_resume(make):
    """Esc로 멈췄다 돌아오면 계속 누르고 있던 방향키가 다시 누르지 않아도 먹는다(멈춘 동안에도 뗌은 들어온다)."""
    win = fighting(make())
    me = win.match.fighters[0]
    win.keyPressEvent(key(Qt.Key_Right))
    win.advance(20)
    win.keyPressEvent(key(Qt.Key_Escape))
    start = me.x
    win.advance(5)
    assert me.x == start                                   # 멈춘 동안은 흐르지 않는다
    win.keyPressEvent(key(Qt.Key_Escape))                  # 계속하기
    assert win.mode == "fight"
    win.advance(5)
    assert me.x == start + 100
    win.keyReleaseEvent(key(Qt.Key_Right, kind=QEvent.KeyRelease))
    win.advance(3)
    assert me.x == start + 100


def test_direction_released_during_the_pause_menu_stays_released(make):
    win = fighting(make())
    me = win.match.fighters[0]
    win.keyPressEvent(key(Qt.Key_Right))
    win.keyPressEvent(key(Qt.Key_Z))                       # 단추는 멈춤을 넘어 이어지지 않는다
    win.advance(20)
    win.keyPressEvent(key(Qt.Key_Escape))
    win.keyReleaseEvent(key(Qt.Key_Right, kind=QEvent.KeyRelease))
    win.keyPressEvent(key(Qt.Key_Escape))
    start = me.x
    win.advance(30)
    assert (me.x, me.state) == (start, "idle")


def test_direction_held_when_the_window_lost_focus_must_be_pressed_again(make):
    """창이 비활성이 되면 뗌이 오지 않으므로 누른 키를 모두 잊는다. 자동 반복도 새 누름이 아니다."""
    win = fighting(make())
    me = win.match.fighters[0]
    win.keyPressEvent(key(Qt.Key_Right))
    win.advance(20)
    QApplication.sendEvent(win, QEvent(QEvent.WindowDeactivate))
    QApplication.sendEvent(win, QEvent(QEvent.WindowActivate))
    win.press("confirm")                                   # 계속하기
    assert win.mode == "fight"
    start = me.x
    win.keyPressEvent(key(Qt.Key_Right, auto=True))
    win.advance(5)
    assert me.x == start


def test_walking_under_a_jumping_opponent_goes_through_without_turning_back(make):
    """→를 누른 채 뛰는 상대 밑을 지나면 돌아선 뒤에도 같은 쪽으로 계속 간다(한 틱도 되돌아가지 않는다)."""
    win = fighting(make(opponent="jump"))
    me, other = win.match.fighters
    win.keyPressEvent(key(Qt.Key_Right))
    places = [me.x]
    for _ in range(150):
        win.advance(1)
        places.append(me.x)
    assert all(later >= earlier for earlier, later in zip(places, places[1:]))
    assert me.x > other.x and me.facing == -1


def test_auto_repeat_in_the_menu_does_not_move_the_cursor(make):
    win = fighting(make())
    win.keyPressEvent(key(Qt.Key_Escape))
    win.keyPressEvent(key(Qt.Key_Down, auto=True))
    assert win.menu_label() == w.MENU_RESUME


def test_a_counter_fighters_move_list_explains_the_counter(make):
    """받아넘기기 줄을 고르면 오른쪽 판에 종류·설명·'탄은 못 받음'이 보인다(기술표 C안, 2026-11-20)."""
    from ministry_fighter import labels, screens
    win = fighting(make(player="budget"))
    win.press("menu")
    win.press("down")
    win.press("main_light")
    win.press("down")                                          # 첫 특수기(빨간 펜 첨삭) 다음 줄: 한 번 더 검토
    shown = [text.text for layout in screens.layers(win.game) for text in layout.texts]
    for word in (labels.KIND_NAMES["counter"], labels.KIND_TEXT["counter"], labels.TAG_COUNTER, "한 번 더 검토"):
        assert word in shown, word


# ── 캐릭터 고르기 ──

def test_player_and_rival_choose_the_two_characters(make):
    win = fighting(make(player="defense", rival="climate"))
    left, right = win.match.fighters
    assert (left.character.id, right.character.id) == ("defense", "climate")
    assert win.game.move_list()[0].title == "5분 대기"
    win.restart()
    assert [f.character.id for f in win.match.fighters] == ["defense", "climate"]


def test_default_is_climate_against_climate(make):
    win = make()
    assert [f.character.id for f in win.match.fighters] == ["climate", "climate"]


@pytest.mark.parametrize("options", [{"player": "nobody"}, {"rival": "nobody"}])
def test_unknown_character_shows_the_notice_instead_of_crashing(make, options):
    win = make(**options)
    assert (win.mode, win.match) == ("notice", None)
    win.restart()
    assert win.match is None


# ── 컴퓨터 상대와 난이도 ──

def test_cpu_opponent_menu_has_a_level_line_that_cycles(make):
    win = fighting(make(opponent="cpu", level="normal"))
    win.press("menu")
    assert win.menu_labels() == [w.MENU_RESUME, w.MENU_MOVES, "난이도 보통", labels.MENU_SETTINGS, w.MENU_RESTART]
    win.press("down")
    win.press("down")
    for name, level in (("어려움", "hard"), ("쉬움", "easy"), ("보통", "normal")):
        win.press("main_light")                               # 고르면 다음 난이도로 바뀌고 메뉴에 남는다
        assert (win.mode, win.menu_label(), win.game.opponent.level) == ("paused", f"난이도 {name}", level)


def test_practice_dummy_has_no_level_line(make):
    win = fighting(make(opponent="attack"))
    win.press("menu")
    assert win.menu_labels() == [w.MENU_RESUME, w.MENU_MOVES, labels.MENU_SETTINGS, w.MENU_RESTART]


def test_restart_gives_the_cpu_a_fresh_start_at_the_chosen_level(make):
    win = fighting(make(opponent="cpu", level="easy"))
    first = win.game.opponent
    win.press("menu")
    win.press("down")
    win.press("down")
    win.press("main_light")                                   # 쉬움 → 보통
    win.advance(10)
    win.restart()
    opponent = win.game.opponent
    assert opponent is not first and not opponent.busy and opponent.level == "normal"


def test_cpu_opponent_fights_in_the_window(make):
    win = fighting(make(player="defense", rival="climate", opponent="cpu", level="hard"))
    seen = set()
    for _ in range(90):
        win.advance(10)
        seen.add(win.match.fighters[1].state)
    assert "attack" in seen


# ── 무대: Windows '애니메이션 효과' 설정(무대 설계 8절) ──

@pytest.mark.parametrize("allowed", [True, False])
def test_window_passes_the_motion_setting_to_the_painter(make, monkeypatch, allowed):
    """검토 초점 3: 애니메이션 효과를 끈 PC면 그리기에 motion=False를 넘긴다(창을 다시 보일 때 다시 읽는다)."""
    monkeypatch.setattr(w, "motion_allowed", lambda: allowed)
    win = shown(make())
    seen = []
    original = win._painter.frame

    def spy(game, k, **options):
        seen.append(options.get("motion"))
        return original(game, k, **options)

    monkeypatch.setattr(win._painter, "frame", spy)
    win.frame_image()
    assert seen == [allowed]


def test_motion_allowed_reads_windows_or_says_yes():
    assert w.motion_allowed() in (True, False)


def test_the_window_starts_a_free_match_on_the_given_arena(make):
    win = make(arena="river")
    assert win.game.arena == "river"


# ── 오프닝(오프닝 설계 7절) ──

def past_opening(win):
    """오프닝을 건너뛰어 제목으로(건너뛰기를 받는 틱까지 간 뒤 Enter)."""
    win.advance(flow.SKIP_GUARD)
    tap(win, "confirm")
    assert win.mode != "opening"


@pytest.fixture
def moving(monkeypatch):
    monkeypatch.setattr(w, "motion_allowed", lambda: True)


def test_the_shipped_window_opens_with_the_opening(make, tmp_path, moving):
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    assert win.mode == "opening" and win.timer.isActive() and not win.frame_image().isNull()
    assert win.game.opening is not None
    past_opening(win)
    assert win.mode == "title" and win.menu_labels()[0] == labels.TITLE_NEW


def test_showing_a_visible_window_again_keeps_the_opening_going(make, tmp_path, moving):      # Review Focus 1
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    win.advance(100)
    win.show_near(QRect(0, 0, 10, 10), BIG)
    assert win.mode == "opening" and win.game.clock == 100


def test_hiding_and_reopening_replays_the_opening_but_keeps_a_bout(make, tmp_path, moving):
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    past_opening(win)
    win.hide()
    shown(win)
    assert win.mode == "opening" and win.game.clock == 0              # 제목에서 닫았다 열면 오프닝부터
    past_opening(win)
    start_tournament(win)
    win.hide()
    shown(win)
    assert win.mode == "paused"                                      # 겨루던 창은 멈춤 메뉴에서 이어진다


def test_activation_click_does_not_skip_but_a_later_click_does(make, tmp_path, moving, monkeypatch):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QMouseEvent
    clock = [1000.0]
    monkeypatch.setattr(w.time, "perf_counter", lambda: clock[0])
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    win.advance(flow.SKIP_GUARD)

    def click():
        event = QMouseEvent(QEvent.MouseButtonPress, QPointF(5, 5), QPointF(5, 5), Qt.LeftButton, Qt.LeftButton,
                            Qt.NoModifier)
        QApplication.sendEvent(win.view, event)

    click()                                                          # 활성화 바로 뒤의 누름
    assert win.mode == "opening"
    clock[0] += w.ACTIVATE_GRACE + 0.05
    click()
    assert win.mode == "title"


def test_a_broken_opening_opens_at_the_text_title(make, tmp_path, caplog, moving):       # Review Focus 3
    from ministry_fighter import screens
    copy = tmp_path / "data"
    shutil.copytree(DATA, copy)
    (copy / "2026" / "opening" / "bosses.png").write_bytes(b"not a png")
    with caplog.at_level(logging.ERROR, logger="app_error"):
        win = shown(make(start="opening", content_folder=copy, save_folder=tmp_path / "save"))
    assert win.mode == "title" and "정부대전 오프닝 자료 오류" in caplog.text
    words = [text.text for layout in screens.layers(win.game) for text in layout.texts]
    assert labels.GAME_NAME in words and not win.frame_image().isNull()


def test_motion_off_window_starts_at_the_title(make, tmp_path, monkeypatch):
    monkeypatch.setattr(w, "motion_allowed", lambda: False)
    assert shown(make(start="opening", save_folder=tmp_path / "save")).mode == "title"


def test_title_start_never_plays_the_opening(make, tmp_path, moving):
    win = shown(make(start="title", save_folder=tmp_path / "save"))
    assert win.mode == "title" and win.game.opening is not None           # 로고는 그린다
    win.hide()
    shown(win)
    assert win.mode == "title"


def test_hiding_mid_opening_drops_the_opening_pictures(make, tmp_path, moving):                 # 최종 검토 중요 3
    """오프닝 도중에 숨기면 오프닝 그림(약 57MB)을 다시 열 때까지 들고 있지 않는다(제목 로고 둘과 제목 바탕·띠만 남긴다,
    제목 명단 띠 2026-11-27)."""
    from ministry_fighter import render
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    for tick in (0, 320, 1620):
        win.game.clock = tick
        win.frame_image()
    assert win._painter.picture_cache_size() > len(render.KEEP_AFTER_OPENING)
    win.hide()
    assert win._painter.picture_cache_size() <= len(render.KEEP_AFTER_OPENING)


# ── 엔딩 자료(엔딩 계획 과제 7) ──

def test_window_reads_the_ending_with_the_opening(make, tmp_path, moving):
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    assert win.game.ending is not None and set(win.game.ending.captains) == {e.id for e in win.game.opening.roll_call}
    assert win._painter.ending is win.game.ending


def test_a_broken_ending_still_opens_the_game(make, tmp_path, caplog, moving):
    copy = tmp_path / "data"
    shutil.copytree(DATA, copy)
    (copy / "2026" / "ending" / "ending.json").write_text("{", encoding="utf-8")
    with caplog.at_level(logging.ERROR, logger="app_error"):
        win = shown(make(start="opening", content_folder=copy, save_folder=tmp_path / "save"))
    assert win.mode == "opening" and win.game.opening is not None and win.game.ending is None
    assert caplog.text.count("정부대전 엔딩 자료 오류") == 1

def test_window_reads_the_prologue(make, tmp_path, moving):
    """첫판 이야기 자료(4판 대회·첫판 이야기 계획 과제 6)도 오프닝 출전 순서로 읽어 게임과 그리기에 넘긴다."""
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    assert win.game.prologue is not None and set(win.game.prologue.lines) == {e.id for e in win.game.opening.roll_call}
    assert win._painter.prologue is win.game.prologue


def test_a_broken_prologue_still_opens_the_game(make, tmp_path, caplog, moving):
    copy = tmp_path / "data"
    shutil.copytree(DATA, copy)
    (copy / "2026" / "prologue" / "prologue.json").write_text("{", encoding="utf-8")
    with caplog.at_level(logging.ERROR, logger="app_error"):
        win = shown(make(start="opening", content_folder=copy, save_folder=tmp_path / "save"))
    assert win.mode == "opening" and win.game.prologue is None and win.game.ending is not None
    assert caplog.text.count("정부대전 첫판 이야기 자료 오류") == 1


def test_window_can_start_at_the_ending(make, tmp_path):
    """개발 미리보기 전용 start=\"ending\": 그 주장의 엔딩을 다시 보기로 틀고(끝나면 엔딩 모음), 저장은 쓰지 않는다."""
    win = shown(make(start="ending", captain="defense", save_folder=tmp_path / "save"))
    assert (win.mode, win.game.ending_captain) == ("ending", "defense")
    assert not win.frame_image().isNull()
    win.game.clock = win.game.ending.length
    win.game.tick()
    assert win.mode == "endings"
    assert not (tmp_path / "save").exists()


# ── 5단계 ② 과제 5: 다른 프로그램이 저장 파일을 잡고 있을 때(3단계 검토가 미룬 지적) ──
def test_window_plays_without_saving_when_save_is_locked(make, tmp_path, monkeypatch):
    folder = tmp_path / "save"
    savefile.write(folder, {"edition": 2026, "level": "hard", "home": "none", "endings": [], "tournament": None})
    savefile.write(folder, {"edition": 2026, "level": "easy", "home": "none", "endings": [], "tournament": None})
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    real, main = open, folder / savefile.MAIN_NAME

    def guarded(file, *args, **kwargs):
        if Path(file) == main:
            raise PermissionError(32, "다른 프로세스가 파일을 사용 중")
        return real(file, *args, **kwargs)

    monkeypatch.setattr(savefile, "open", guarded, raising=False)
    win = shown(make(start="title", save_folder=folder))
    assert win.mode == "notice" and win.game.notice == labels.NOTICE_LOCKED
    tap(win, "main_light")
    assert win.mode == "title"
    start_tournament(win)
    win.cancel_work()
    win.shutdown()
    monkeypatch.undo()
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == before   # 아무것도 옮기거나 쓰지 않았다


def test_window_paints_fighters_from_the_fine_sheets_by_default(make):
    """2026-11-18 사용자 승인: 기본은 새 그림 시트. 옛 도트는 미리보기 --dots(hd=False)로만."""
    assert make()._painter.scene.hd
    assert not make(hd=False)._painter.scene.hd


# ── 음악(음악 설계 7·8절): tests/conftest.py가 실제 장치 대신 SilentPlayer를 넣는다 ──
from ministry_fighter import sound  # noqa: E402


def _plays(win):
    return [call for call in win.music.player.calls if call[0] == "play"]


def playing(win, qtbot, track):
    qtbot.waitUntil(lambda: win.music.playing == track, timeout=5000)     # 작업 스레드에서 굽고 짧은 타이머가 튼다
    return win.music.player


def test_title_plays_the_title_track(make, qtbot):
    win = shown(make(start="title"))
    player = playing(win, qtbot, "title")
    assert _plays(win) == [("play",)]
    win.advance(30)
    assert win.music.player is player and len(_plays(win)) == 1        # 같은 곡은 다시 시작하지 않는다


def test_a_fight_plays_its_arena_track(make, qtbot):
    win = fighting(make())
    assert win.game.arena == "sejong"
    playing(win, qtbot, "stage_sejong")


def test_deactivate_pauses_and_activate_resumes_the_music(make, qtbot):
    win = shown(make(start="title"))
    player = playing(win, qtbot, "title")
    QApplication.sendEvent(win, QEvent(QEvent.WindowDeactivate))
    assert player.calls[-1] == ("pause",)
    QApplication.sendEvent(win, QEvent(QEvent.WindowActivate))
    assert player.calls[-1] == ("resume",) and win.music.player is player


def test_hide_stops_and_show_restarts_from_the_start(make, qtbot):
    win = shown(make(start="title"))
    first = playing(win, qtbot, "title")
    win.hide()
    assert first.calls[-1] == ("stop",) and win.music.player is None and win.music.playing is None
    second = playing(shown(win), qtbot, "title")
    assert second is not first and second.calls == [("play",)]


def test_the_teaser_covers_the_paused_ending_track(make, qtbot):
    """엔딩 2027 예고: 엔딩 곡을 멈추고 작은 예고 곡을 두 번째 재생기로 튼다. 크레딧이 다시 굴러가면 엔딩 곡을 이어 간다."""
    win = shown(make(start="ending", captain="climate"))
    main = playing(win, qtbot, "ending")
    start, back = win.game.ending.teaser_span()
    win.game.clock = start
    win.advance(1)
    qtbot.waitUntil(lambda: win.music.covering == "teaser", timeout=5000)
    assert main.calls[-1] == ("pause",) and win.music.player is main
    win.game.clock = back
    win.advance(1)
    assert win.music.covering is None and main.calls[-1] == ("resume",)


def test_asking_pauses_ending_and_teaser_tracks(make, qtbot):
    """엔딩 Esc 확인 창이 떠 있는 동안 엔딩 곡·예고 곡을 다 멈추고, 계속 보기면 둘 다 이어 간다(손질 다섯 설계 10절)."""
    win = shown(make(start="ending", captain="climate"))
    main = playing(win, qtbot, "ending")
    start, _ = win.game.ending.teaser_span()
    win.game.clock = start + 100
    win.advance(1)
    qtbot.waitUntil(lambda: win.music.covering == "teaser", timeout=5000)
    cover = win.music._cover_player
    win.press("menu")
    win.advance(1)
    assert win.game.ending_asking
    assert main.calls[-1] == ("pause",) and cover.calls[-1] == ("pause",)
    win.press("main_light")                                      # 계속 보기
    win.advance(1)
    assert not win.game.ending_asking and cover.calls[-1] == ("resume",) and win.music.covering == "teaser"


@pytest.mark.parametrize("end", ["close", "shutdown", "discard"])
def test_close_shutdown_and_discard_end_the_music(make, qtbot, end):
    win = shown(make(start="title"))
    player = playing(win, qtbot, "title")
    getattr(win, end)()
    assert player.calls[-1] == ("stop",) and win.music.player is None
    win.keyPressEvent(key(Qt.Key_M))
    win.keyPressEvent(key(Qt.Key_M))
    QApplication.sendEvent(win, QEvent(QEvent.WindowActivate))
    win.music.update()
    assert win.music.player is None and win.music.playing is None


@pytest.mark.parametrize("event", [key(Qt.Key_M), key(0, 0x4D), key(0x3147, 0x4D)])   # 한글 입력 상태에서도
def test_m_key_turns_music_off_and_on_and_saves(make, qtbot, event):
    assert w.key_action(event) == "music"
    win = shown(make(start="title"))
    player = playing(win, qtbot, "title")
    win.keyPressEvent(event)
    assert win.game.progress.music is False and player.calls[-1] == ("stop",) and win.music.player is None
    assert savefile.read(win.save_folder).data["music"] is False
    win.keyPressEvent(event)
    playing(win, qtbot, "title")
    assert savefile.read(win.save_folder).data["music"] is True


def test_paused_menu_pauses_the_arena_track(make, qtbot):
    win = fighting(make())
    player = playing(win, qtbot, "stage_sejong")
    win.press("menu")
    assert player.calls[-1] == ("pause",)
    win.press("menu")
    assert player.calls[-1] == ("resume",) and len(_plays(win)) == 1


def test_music_off_in_the_save_stays_silent(make, qtbot, app_dir):
    from ministry_fighter import progress as progress_store
    from ministry_fighter.progress import Progress
    folder = app_dir / savefile.SUBFOLDER
    folder.mkdir(parents=True, exist_ok=True)
    savefile.write(folder, progress_store.to_dict(Progress(music=False), 2026))
    win = shown(make(start="title"))
    win.advance(30)
    win.music.update()
    assert win.game.progress.music is False and win.music.player is None


def test_m_and_hide_on_an_unreadable_save_keep_the_files(make, qtbot, app_dir):
    """최종 검토 C1: 읽지 못한 저장 안내에서 M·숨김(cancel_work의 저장)을 해도 저장 파일을 덮지 않는다."""
    folder = app_dir / savefile.SUBFOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "save.json").write_bytes(b"{broken")
    (folder / "save.bak.json").write_bytes(b"{also broken")
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    win = shown(make(start="title"))
    assert win.mode == "notice"
    win.keyPressEvent(key(Qt.Key_M))
    win.keyPressEvent(key(Qt.Key_M))
    win.keyPressEvent(key(Qt.Key_M))
    win.hide()
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == before


# ── 근무시간 잠금(설계 docs/superpowers/specs/2026-11-20-ministry-fighter-work-hours-design.md 3절) ──
from datetime import datetime  # noqa: E402

from ministry_fighter import playtime  # noqa: E402


class WorkClock:
    """가짜 시계: 2026-11-20(금, 일하는 날)의 시각을 PlayStatus로 돌려준다."""

    def __init__(self, hour, minute=0, second=0):
        self.set(hour, minute, second)

    def set(self, hour, minute=0, second=0):
        self.state = playtime.status(datetime(2026, 11, 20, hour, minute, second), lambda day: False)

    def __call__(self):
        return self.state


def test_without_work_hours_the_window_never_checks(make, qtbot):
    """개발 도구·시험이 직접 만든 창(work_hours 없음)은 막지 않는다."""
    win = fighting(make())
    qtbot.wait(20)
    assert win.isVisible() and not win._work_timer.isActive() and not win.work_banner.isVisible()


def test_lunch_window_checks_again_before_the_warning(make, qtbot):
    clock = WorkClock(12, 50)
    win = shown(make(work_hours=clock))
    qtbot.waitUntil(lambda: win._work_timer.interval() == w.WORK_POLL_MS == 30_000)
    assert win.isVisible() and not win.work_banner.isVisible() and win.status_label.text() == ""
    assert win._work_timer.isActive()
    clock.set(12, 54, 50)                         # 알림까지 10초: 30초를 기다리지 않는다
    win._check_work_hours()
    assert win._work_timer.interval() == 10_000 and not win.work_banner.isVisible()


def test_five_minutes_before_closing_warns_once(make, qtbot):
    clock = WorkClock(12, 57)                     # 닫히기 3분 전에 처음 열었다: 열자마자 알린다
    win = shown(make(work_hours=clock))
    qtbot.waitUntil(lambda: win.work_banner.isVisible())
    assert win.work_banner.text() == "13:00부터 근무시간입니다 · 그때 저장하고 닫습니다"
    assert win.status_label.text() == "13:00에 닫힘(근무시간)"
    assert win._banner_timer.isActive() and win._banner_timer.interval() == w.BANNER_MS == 5000
    assert win.view.rect().contains(win.work_banner.geometry())
    assert win.work_banner.y() >= win.view.height() * 0.2           # 위 HUD(체력 줄·시간·이름)를 가리지 않는다
    win._banner_timer.timeout.emit()
    assert not win.work_banner.isVisible()
    clock.set(12, 58)
    win._check_work_hours()
    assert not win.work_banner.isVisible()                  # 같은 닫힘에 두 번 띄우지 않는다
    assert win.status_label.text() == "13:00에 닫힘(근무시간)"
    clock.set(12, 59, 50)
    win._check_work_hours()
    assert win._work_timer.interval() == 10_000              # 닫힐 시각에 맞춰 본다


def test_closing_time_pauses_saves_and_hides_mid_bout(make, qtbot, app_dir):
    clock = WorkClock(12, 59, 50)
    win = fighting(make(work_hours=clock))
    win.game.progress = replace(win.game.progress, level="hard")    # 저장할 것이 생겼다
    clock.set(13, 0)
    win._work_timer.timeout.emit()
    assert not win.isVisible() and not win.timer.isActive() and not win._work_timer.isActive()
    assert win.mode == "paused"                                   # 다시 열면(점심·퇴근 뒤) 멈춤 메뉴에서 잇는다
    assert (app_dir / savefile.SUBFOLDER / "save.json").is_file()


def test_shown_during_work_hours_hides_at_once(make, qtbot):
    win = shown(make(work_hours=WorkClock(10, 0)))
    qtbot.waitUntil(lambda: not win.isVisible())
    assert not win._work_timer.isActive() and not win.timer.isActive()


def test_hide_stops_the_work_check(make, qtbot):
    win = shown(make(work_hours=WorkClock(12, 30)))
    qtbot.waitUntil(lambda: win._work_timer.interval() == w.WORK_POLL_MS)
    win.hide()
    assert not win._work_timer.isActive()
    win.show()
    assert win._work_timer.isActive()                             # 다시 보이면 곧바로 다시 본다


def test_reopened_inside_the_last_five_minutes_warns_again(make, qtbot):
    """최종 검토 4: 12:57에 띠를 본 뒤 숨겼다가 12:59에 다시 열어도 열자마자 띠가 뜬다(설계 3절)."""
    clock = WorkClock(12, 57)
    win = shown(make(work_hours=clock))
    qtbot.waitUntil(lambda: win.work_banner.isVisible())
    win.hide()
    clock.set(12, 59)
    shown(win)
    qtbot.waitUntil(lambda: win.work_banner.isVisible())
    assert win.work_banner.text() == "13:00부터 근무시간입니다 · 그때 저장하고 닫습니다"


# ── 효과음(효과음 설계 4.5절): 판의 소리를 화면 갱신마다 넘긴다, 설정의 끔·숨김·닫기 ──
def _noisy(monkeypatch, name="crash"):
    from ministry_fighter import match as match_module
    original = match_module.Match.step

    def noisy(self, left, right):
        original(self, left, right)
        self.sounds.append(name)
    monkeypatch.setattr(match_module.Match, "step", noisy)


def _effects_ready(win, qtbot):
    qtbot.waitUntil(lambda: win.effects.ready, timeout=5000)        # 창을 만들 때 작업 스레드에서 굽는다


def test_window_plays_effects_from_the_fight(make, qtbot, monkeypatch):
    _noisy(monkeypatch)
    win = fighting(make())
    _effects_ready(win, qtbot)
    win.advance(1)
    assert win.effects.playing == "crash" and win.effects.player.calls[-1] == ("play",)


def test_window_effects_follow_the_sfx_setting(make, qtbot, monkeypatch):
    _noisy(monkeypatch)
    win = fighting(make())
    _effects_ready(win, qtbot)
    win.game.toggle_sfx()
    win.advance(1)
    assert win.effects.playing is None and win.effects.player is None
    assert savefile.read(win.save_folder).data["sfx"] is False


@pytest.mark.parametrize("end", ["hide", "close", "shutdown", "discard"])
def test_window_hide_close_and_end_stop_effects(make, qtbot, monkeypatch, end):
    _noisy(monkeypatch)
    win = fighting(make())
    _effects_ready(win, qtbot)
    win.advance(1)
    player = win.effects.player
    getattr(win, end)()
    assert player.calls[-1] == ("stop",) and win.effects.player is None and win.effects.playing is None


# ── 조작키 바꾸기(조작키 설계 2026-11-27) ──

from ministry_fighter import keymap  # noqa: E402

REBOUND = keymap.DEFAULT
for _action, _vk in (("up", 0x57), ("left", 0x41), ("down", 0x53), ("right", 0x44), ("main_light", 0x4A),
                     ("main_heavy", 0x4B), ("sub_light", 0x55), ("sub_heavy", 0x49)):
    REBOUND = keymap.assign(REBOUND, _action, _vk)


@pytest.mark.parametrize("event, action", [
    (key(Qt.Key_J), "main_light"), (key(0, 0x4A), "main_light"), (key(0x3147, 0x4A), "main_light"),   # 한글 입력 상태
    (key(Qt.Key_W), "up"), (key(Qt.Key_Up), None), (key(Qt.Key_Z), None),
    (key(Qt.Key_Escape), "menu"), (key(Qt.Key_Return), "confirm"), (key(Qt.Key_M), "music"),
])
def test_rebound_keys_map_to_actions(event, action):
    assert w.key_action(event, REBOUND) == action


def test_arrow_keys_always_work_on_the_keys_screen():
    assert w.key_action(key(Qt.Key_Up), REBOUND, keys_screen=True) == "up"
    assert w.key_action(key(Qt.Key_Left), REBOUND, keys_screen=True) == "left"
    assert w.key_action(key(Qt.Key_W), REBOUND, keys_screen=True) == "up"


def _keys_window(make):
    from ministry_fighter import labels
    win = shown(make(start="title"))
    win.advance(20)
    win.game.key_down("down")
    lines = win.game.menu_labels()
    win.game.menu_index = lines.index(labels.MENU_SETTINGS)
    win.game.key_down("main_light")
    win.game.menu_index = win.game.menu_labels().index(labels.MENU_KEYS)
    win.game.key_down("main_light")
    assert win.game.keys_open
    return win


def test_waiting_for_a_key_takes_the_next_key_press(make):
    win = _keys_window(make)
    win.keyPressEvent(key(Qt.Key_Return))                           # 위 칸에서 Enter → 새 키를 기다린다
    assert win.game.binding == "up"
    win.keyPressEvent(key(Qt.Key_W))
    assert win.game.binding is None and win.game.key_name("up") == "W"
    assert win.game.keys_open                                       # W는 동작으로 가지 않았다(화면 그대로)
    from PySide6.QtWidgets import QLabel
    label = win.findChild(QLabel, "ministryFighterKeys")
    win.advance(1)
    assert label.text() == "W ← ↓ → 이동 · A S Z X 공격 · Esc 멈춤"


def test_release_after_capture_is_harmless(make):
    win = _keys_window(make)
    win.keyPressEvent(key(Qt.Key_Return))
    win.keyPressEvent(key(Qt.Key_J))
    win.keyReleaseEvent(key(Qt.Key_J, kind=QEvent.KeyRelease))      # 누름 없는 뗌이 새 동작(up)으로 와도 아무 일 없다
    win.advance(2)
    assert win.game.keys_open and win.game.binding is None and win.game.key_name("up") == "J"


def test_fixed_keys_cannot_be_taken(make):
    win = _keys_window(make)
    win.keyPressEvent(key(Qt.Key_Return))
    for event in (key(Qt.Key_Return), key(Qt.Key_M)):
        win.keyPressEvent(event)
        assert win.game.binding == "up"
    assert win.game.progress.music is True                          # M이 음악을 끄지 않았다(기다리는 중)
    win.keyPressEvent(key(Qt.Key_Escape))
    assert win.game.binding is None and win.game.progress.keys == keymap.DEFAULT


def test_a_key_releases_the_action_it_pressed_even_after_the_layout_changes(make):
    """누를 때의 동작으로 뗀다(조작키 최종 검토 중요 1): J로 장비 약을 누른 사이 배치가 기본으로 돌아가도 J를 떼면 장비 약이
    떼어져, 그 뒤 Z가 다시 먹는다."""
    from dataclasses import replace
    win = shown(make(start="title"))
    win.game.progress = replace(win.game.progress, keys=keymap.assign(keymap.DEFAULT, "main_light", 0x4A))
    win.keyPressEvent(key(Qt.Key_J))
    assert "main_light" in win.game._held
    win.game.progress = replace(win.game.progress, keys=keymap.DEFAULT)
    win.keyReleaseEvent(key(Qt.Key_J, kind=QEvent.KeyRelease))
    assert "main_light" not in win.game._held and not win._down.get("main_light")


def test_capturing_a_key_redraws_at_once(make, monkeypatch):
    """멈춤 화면은 타이머가 서 있어서, 새 키를 받으면 바로 다시 그린다(조작키 최종 검토 중요 2)."""
    win = _keys_window(make)
    win.keyPressEvent(key(Qt.Key_Return))
    drawn = []
    monkeypatch.setattr(win, "_refresh", lambda: drawn.append(1))
    win.keyPressEvent(key(Qt.Key_J))
    assert drawn and win.game.key_name("up") == "J"

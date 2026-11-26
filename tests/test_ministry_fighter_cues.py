"""「정부대전」 화면별 곡 고르기(ministry_fighter/cues, 음악 설계 4절 표)."""
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

from ministry_fighter import cues
from ministry_fighter.cues import TEASER_TRACK, TRACKS, cover_for, ducked, track_for, upcoming_for

ROOT = Path(__file__).resolve().parents[1]


def game(mode: str, arena: str | None = None, result: str | None = None, ending=None, clock: int = 0):
    return SimpleNamespace(mode=mode, arena=arena, result=result, ending=ending, clock=clock)


@pytest.fixture(scope="module")
def shipped_ending():
    from ministry_fighter import content, ending, opening
    data = ROOT / "ministry_fighter" / "data"
    edition = content.load_edition(data)
    return ending.load_ending(data, edition, opening.load_opening(data, edition).roll_call)


@pytest.mark.parametrize("mode, expected", [
    ("opening", "title"), ("title", "title"), ("confirm_new", "title"), ("notice", "title"), ("unlocked", "title"),
    ("endings", "title"), ("pick", "pick"), ("versus", "versus"), ("evolve", "evolve"), ("ending", "ending"),
    ("champion", "ending")])
def test_screen_tracks(mode, expected):
    assert track_for(game(mode, arena="sejong")) == expected


def test_prologue_keeps_the_pick_song():
    """첫판 이야기(4판 대회·첫판 이야기 설계 6.4)는 새 곡 없이 팀 짜기 곡을 잇는다."""
    assert track_for(game("prologue")) == "pick"


@pytest.mark.parametrize("mode", ["fight", "paused", "movelist"])
def test_fight_paused_movelist_use_arena_track(mode):
    assert track_for(game(mode, arena="river")) == "stage_river"
    assert track_for(game(mode, arena="cyber")) == "stage_cyber"


def test_only_menus_duck():
    assert ducked(game("paused", "river")) and ducked(game("movelist", "river"))
    assert not ducked(game("fight", "river")) and not ducked(game("title"))


def test_on_hold_only_while_asking_in_the_ending():
    """엔딩 Esc 확인 창이 떠 있는 동안만 곡을 다 멈춘다(손질 다섯 설계 10절)."""
    def asking(mode, value):
        state = game(mode, "river")
        state.ending_asking = value
        return state
    assert cues.on_hold(asking("ending", True))
    assert not cues.on_hold(asking("ending", False))
    assert not cues.on_hold(asking("paused", True)) and not cues.on_hold(asking("title", True))
    assert not cues.on_hold(game("ending"))                          # 묻는 상태가 없는 상태 객체도 받는다


def test_teaser_pauses_the_ending_track(shipped_ending):
    """크레딧 중간 2027 예고 동안 엔딩 곡을 일시정지했다가 크레딧이 다시 굴러가면 이어 간다(계획 2026-11-19 과제 3)."""
    start, back = shipped_ending.teaser_span()

    def at(clock, mode="ending"):
        return game(mode, ending=shipped_ending, clock=clock)
    assert not ducked(at(start - 1)) and ducked(at(start)) and ducked(at(back - 1)) and not ducked(at(back))
    assert track_for(at(start)) == "ending"
    assert not ducked(at(start, mode="champion")) and not ducked(at(start, mode="endings"))


def test_teaser_covers_the_pause_with_its_quiet_track(shipped_ending):
    """예고 동안 엔딩 곡을 멈춘 자리에 작은 예고 곡을 덮는다(2026-11-19 사용자 '멈춘 구간이 어색, 미스터리한 곡을 아주 작게')."""
    start, back = shipped_ending.teaser_span()

    def at(clock, mode="ending"):
        return game(mode, ending=shipped_ending, clock=clock)
    assert cover_for(at(start)) == TEASER_TRACK == "teaser" and cover_for(at(back - 1)) == "teaser"
    assert cover_for(at(start - 1)) is None and cover_for(at(back)) is None
    assert cover_for(at(start, mode="champion")) is None and cover_for(game("paused", "river")) is None
    assert upcoming_for(at(0)) == "teaser"                      # 엔딩이 시작되면 미리 굽는다
    assert cover_for(game("ending", clock=start)) is None and upcoming_for(game("ending")) is None   # 예고 없는 엔딩


def test_fight_without_arena_is_silent():
    assert track_for(game("fight", arena=None)) is None
    assert track_for(game("fight", arena="nowhere")) is None      # 모르는 무대는 곡이 없다


def test_result_win_and_loss_draw():
    assert track_for(game("result", result="win")) == "win"
    assert track_for(game("result", result="loss")) == "lose"
    assert track_for(game("result", result="draw")) == "lose"


def test_upcoming_is_next_stage_track():
    assert upcoming_for(game("versus", arena="cyber")) == "stage_cyber"
    assert upcoming_for(game("evolve", arena="assembly")) == "stage_assembly"
    assert upcoming_for(game("title", arena="sejong")) is None
    assert upcoming_for(game("versus", arena=None)) is None


def test_every_mode_in_flow_is_covered():
    """flow.py가 쓰는 모든 화면이 곡 표에 있다(새 화면을 더하면 이 표도 정한다)."""
    source = (ROOT / "ministry_fighter" / "flow.py").read_text(encoding="utf-8")
    modes = set(re.findall(r'_go\("(\w+)"', source)) | set(re.findall(r'mode = "(\w+)"', source))
    modes |= set(re.findall(r'mode == "(\w+)"', source))
    assert modes and modes <= set(cues.MODES), sorted(modes - set(cues.MODES))


def test_tracks_are_the_fourteen_of_the_spec():
    """화면 곡 열셋과 덮는 곡(예고) 하나."""
    assert len(TRACKS) == 14 and len(set(TRACKS)) == 14
    assert {track_for(game(mode, arena=arena, result=result)) for mode in cues.MODES
            for arena in ("assembly", "sejong", "parade", "river", "gym", "cyber") for result in ("win", "loss")} \
        | {TEASER_TRACK} == set(TRACKS)


def test_every_track_has_a_file():
    music = ROOT / "ministry_fighter" / "data" / "music"
    assert {path.stem for path in music.glob("*.mid")} >= set(TRACKS)

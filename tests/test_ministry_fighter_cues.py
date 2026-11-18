"""「정부대전」 화면별 곡 고르기(ministry_fighter/cues, 음악 설계 4절 표)."""
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

from ministry_fighter import cues
from ministry_fighter.cues import TRACKS, ducked, track_for, upcoming_for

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


@pytest.mark.parametrize("mode", ["fight", "paused", "movelist"])
def test_fight_paused_movelist_use_arena_track(mode):
    assert track_for(game(mode, arena="river")) == "stage_river"
    assert track_for(game(mode, arena="cyber")) == "stage_cyber"


def test_only_menus_duck():
    assert ducked(game("paused", "river")) and ducked(game("movelist", "river"))
    assert not ducked(game("fight", "river")) and not ducked(game("title"))


def test_teaser_pauses_the_ending_track(shipped_ending):
    """크레딧 중간 2027 예고 동안 엔딩 곡을 일시정지했다가 크레딧이 다시 굴러가면 이어 간다(계획 2026-11-19 과제 3)."""
    start, back = shipped_ending.teaser_span()

    def at(clock, mode="ending"):
        return game(mode, ending=shipped_ending, clock=clock)
    assert not ducked(at(start - 1)) and ducked(at(start)) and ducked(at(back - 1)) and not ducked(at(back))
    assert track_for(at(start)) == "ending"
    assert not ducked(at(start, mode="champion")) and not ducked(at(start, mode="endings"))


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


def test_tracks_are_the_thirteen_of_the_spec():
    assert len(TRACKS) == 13 and len(set(TRACKS)) == 13
    assert {track_for(game(mode, arena=arena, result=result)) for mode in cues.MODES
            for arena in ("assembly", "sejong", "parade", "river", "gym", "cyber") for result in ("win", "loss")} \
        == set(TRACKS)


def test_every_track_has_a_file():
    music = ROOT / "ministry_fighter" / "data" / "music"
    assert {path.stem for path in music.glob("*.mid")} >= set(TRACKS)

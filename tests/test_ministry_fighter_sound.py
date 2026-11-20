"""「정부대전」 음악 조정기(ministry_fighter/sound, 음악 설계 7·8절): 가짜 재생기·가짜 굽기 실행기로 켬끔·일시정지·
멈춤·장치 오류·곡 파일 오류·늦게 끝난 굽기·닫기를 본다. 실제 소리 장치는 열지 않는다."""
from concurrent.futures import Future
import logging
import sys

import pytest

from ministry_fighter import midi, sound
from ministry_fighter.midi import PPQ, Note, Song
from ministry_fighter import synth
from ministry_fighter.sound import VOLUME, Music, SilentPlayer, SoundError


class ManualExecutor:
    """submit한 일을 시험이 run(id)으로 끝낸다(굽는 사이에 화면이 바뀌는 경우)."""
    def __init__(self):
        self.jobs = []

    def submit(self, fn, *args):
        future = Future()
        self.jobs.append((args, fn, future))
        return future

    def run(self, ident=None):
        for args, fn, future in list(self.jobs):
            if ident is None or ident in str(args[0]):
                self.jobs.remove((args, fn, future))
                if future.cancelled():                   # 실제 실행기처럼 취소된 일은 돌리지 않는다
                    continue
                try:
                    future.set_result(fn(*args))
                except Exception as error:      # noqa: BLE001 — 실행기처럼 일의 예외를 future에 담는다
                    future.set_exception(error)

    def shutdown(self, wait=True, cancel_futures=False):
        self.jobs.clear()


class NowExecutor(ManualExecutor):
    def submit(self, fn, *args):
        future = super().submit(fn, *args)
        self.run()
        return future


def write_song(folder, ident, *, loop=True):
    song = Song(PPQ, ((0, 500_000),), (Note(0, 60 + len(ident), 100, 0, 240),), 480, (0, 480) if loop else None)
    (folder / f"{ident}.mid").write_bytes(midi.write(song))


@pytest.fixture
def folder(tmp_path):
    for ident in ("title", "pick", "stage_river", "stage_sejong"):
        write_song(tmp_path, ident)
    write_song(tmp_path, "win", loop=False)
    return tmp_path


def follow(music, track, *, enabled=True, audible=True, ducked=False, upcoming=None, cover=None):
    music.follow(track, enabled=enabled, audible=audible, ducked=ducked, upcoming=upcoming, cover=cover)


def plays(player):
    return [call for call in player.calls if call[0] == "play"]


def test_plays_current_track_with_volume_in_the_samples(folder):
    """소리 크기는 표본에 곱한다(Windows 볼륨 믹서의 앱 소리 크기를 건드리지 않는다, 최종 검토 I1)."""
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "title")
    assert music.playing == "title" and plays(music.player) == [("play",)]
    import numpy as np
    raw = synth.render(midi.read((folder / "title.mid").read_bytes()))
    played = np.abs(np.frombuffer(music.player.pcm.intro, "<i2").astype(int)).max()
    assert abs(played - VOLUME * np.abs(np.frombuffer(raw.intro, "<i2").astype(int)).max()) <= 1


def test_never_touches_the_windows_app_volume():
    import inspect
    code = inspect.getsource(sound).replace(sound.__doc__, "")       # 머리말의 설명 줄은 빼고 코드만
    assert "waveOutSetVolume" not in code


def test_same_track_does_not_restart(folder):
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "title")
    follow(music, "title")
    follow(music, "title", ducked=False)
    assert len(plays(music.player)) == 1


def test_new_track_replaces_old(folder):
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "title")
    follow(music, "pick")
    assert music.playing == "pick" and len(plays(music.player)) == 2


def test_enabled_false_closes_device_and_true_restarts_current(folder):
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "title")
    first = music.player
    follow(music, "title", enabled=False)
    assert first.calls[-1] == ("stop",) and music.player is None and music.playing is None
    follow(music, "title")
    assert music.playing == "title" and plays(music.player) == [("play",)]


def test_not_audible_pauses_and_resumes(folder):
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "title")
    follow(music, "title", audible=False)
    follow(music, "title", audible=False)
    follow(music, "title")
    assert music.player.calls == [("play",), ("pause",), ("resume",)]


def test_menus_pause_and_resume_the_arena_track(folder):
    """멈춤 메뉴·기술표: 무대 곡을 일시정지했다가 이어 간다(소리 크기를 줄이지 않는다, 최종 검토 I1)."""
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "stage_river")
    follow(music, "stage_river", ducked=True)
    follow(music, "stage_river")
    assert music.player.calls == [("play",), ("pause",), ("resume",)]


def test_arena_changed_in_the_menu_starts_after_resuming(folder):
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "stage_river")
    first = music.player
    follow(music, "stage_river", ducked=True)
    follow(music, "stage_sejong", ducked=True)
    assert first.calls[-1] == ("stop",) and music.playing is None
    follow(music, "stage_sejong")
    assert music.playing == "stage_sejong" and plays(music.player) == [("play",)]


def test_one_shot_stays_quiet_after_done(folder):
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "win")
    music.player.done = True
    follow(music, "win")
    music.update()
    assert len(plays(music.player)) == 1
    follow(music, "title")
    assert music.playing == "title"


def test_silent_track_stops_playback(folder):
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "title")
    player = music.player
    follow(music, None)
    assert player.calls[-1] == ("stop",) and music.playing is None


def test_upcoming_is_prerendered_and_cache_holds_two(folder):
    executor = NowExecutor()
    music = Music(folder, SilentPlayer, executor=executor)
    follow(music, "title", upcoming="stage_river")
    assert set(music.rendered) == {"title", "stage_river"}
    follow(music, "pick", upcoming="stage_sejong")
    assert set(music.rendered) == {"pick", "stage_sejong"}


def test_waits_for_render_then_plays(folder):
    executor = ManualExecutor()
    music = Music(folder, SilentPlayer, executor=executor)
    follow(music, "title")
    assert music.busy and music.playing is None
    executor.run("title")
    music.update()
    assert music.playing == "title" and not music.busy


def test_device_error_disables_music(folder, caplog):
    class Broken(SilentPlayer):
        def play(self, pcm):
            raise SoundError("장치 없음")
    music = Music(folder, Broken, executor=NowExecutor())
    with caplog.at_level(logging.ERROR, logger="app_error"):
        follow(music, "title")
        follow(music, "pick")
    assert music.playing is None and music.player is None and music.off
    assert len([r for r in caplog.records if "정부대전" in r.getMessage()]) == 1


def test_device_error_on_resume_disables_music(folder, caplog):
    class Broken(SilentPlayer):
        def resume(self):
            raise SoundError("장치가 사라짐")
    music = Music(folder, Broken, executor=NowExecutor())
    follow(music, "title")
    follow(music, "title", audible=False)
    with caplog.at_level(logging.ERROR, logger="app_error"):
        follow(music, "title")
    assert music.off and music.player is None


def test_broken_track_is_silent_once(folder, caplog):
    (folder / "pick.mid").write_bytes(b"not midi")
    (folder / "stage_river.mid").unlink()
    executor = NowExecutor()
    music = Music(folder, SilentPlayer, executor=executor)
    with caplog.at_level(logging.ERROR, logger="app_error"):
        for _ in range(3):
            follow(music, "pick")
            follow(music, "stage_river")
    assert music.playing is None and not music.off
    errors = [r.getMessage() for r in caplog.records if "정부대전" in r.getMessage()]
    assert len(errors) == 2 and any("pick" in e for e in errors) and any("stage_river" in e for e in errors)
    follow(music, "title")
    assert music.playing == "title"


def test_stale_render_never_plays(folder):
    executor = ManualExecutor()
    music = Music(folder, SilentPlayer, executor=executor)
    follow(music, "title")
    follow(music, "pick")
    executor.run("title")
    music.update()
    assert music.playing is None
    executor.run("pick")
    music.update()
    assert music.playing == "pick" and len(plays(music.player)) == 1


def test_render_done_while_stopped_waits(folder):
    executor = ManualExecutor()
    music = Music(folder, SilentPlayer, executor=executor)
    follow(music, "title")
    music.stop()
    executor.run()
    music.update()
    assert music.playing is None and music.player is None
    follow(music, "title")
    assert music.playing == "title"


def test_stop_then_show_restarts_from_start(folder):
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "title")
    player = music.player
    music.stop()
    assert player.calls[-1] == ("stop",) and music.player is None
    follow(music, "title")
    assert plays(music.player) == [("play",)]


def test_close_is_final(folder):
    executor = ManualExecutor()
    made = []
    music = Music(folder, lambda: made.append(SilentPlayer()) or made[-1], executor=executor)
    follow(music, "title")
    music.close()
    executor.run()
    music.update()
    follow(music, "title")
    assert made == [] and music.playing is None and not music.busy


def test_missing_numpy_turns_music_off(folder, caplog, monkeypatch):
    monkeypatch.setitem(sys.modules, "numpy", None)
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    with caplog.at_level(logging.ERROR, logger="app_error"):
        follow(music, "title")
        follow(music, "pick")
    assert music.off and music.playing is None
    assert len([r for r in caplog.records if "정부대전" in r.getMessage()]) == 1


def test_startup_check_logs_missing_files(tmp_path, caplog):
    write_song(tmp_path, "title")
    with caplog.at_level(logging.ERROR, logger="app_error"):
        Music(tmp_path, SilentPlayer, executor=NowExecutor()).startup_check()
    messages = [r.getMessage() for r in caplog.records]
    assert len(messages) == 1 and "pick" in messages[0] and "title" not in messages[0].split(":", 1)[1]


def test_default_factory_is_looked_up_when_opening(folder, monkeypatch):
    made = []
    monkeypatch.setattr(sound, "make_player", lambda: made.append(SilentPlayer()) or made[-1])
    music = Music(folder, executor=NowExecutor())
    follow(music, "title")
    assert made and music.player is made[0]


def test_tests_never_open_the_real_device():
    assert sound.make_player is sound.SilentPlayer       # tests/conftest.py가 바꿔 둔다


def _all_tracks(folder):
    from ministry_fighter.cues import TRACKS
    for ident in TRACKS:
        write_song(folder, ident, loop=ident.startswith(("title", "pick", "stage", "ending")))


def test_startup_check_bakes_a_small_song_without_playing(tmp_path, caplog):
    """시작 점검은 작은 곡(lose)을 작업 스레드에서 굽기만 한다: EXE 안의 numpy·미디 읽기·합성을 실제로 거친다(최종 검토 I2)."""
    _all_tracks(tmp_path)
    made = []
    with caplog.at_level(logging.ERROR, logger="app_error"):
        Music(tmp_path, lambda: made.append(SilentPlayer()) or made[-1], executor=NowExecutor()).startup_check()
    assert not caplog.records and made == []


def test_startup_check_logs_when_baking_fails(tmp_path, caplog, monkeypatch):
    _all_tracks(tmp_path)
    def broken(song, gain=1.0):
        raise synth.SynthError("합성 모듈을 읽지 못함")
    monkeypatch.setattr(synth, "render", broken)
    with caplog.at_level(logging.ERROR, logger="app_error"):
        Music(tmp_path, SilentPlayer, executor=NowExecutor()).startup_check()
    messages = [r.getMessage() for r in caplog.records]
    assert len(messages) == 1 and "정부대전" in messages[0] and "굽지" in messages[0]


def test_device_error_retries_after_hide_or_toggle(folder, caplog):
    """최종 검토 I3: 장치 오류로 꺼진 음악은 숨겼다 보이거나 M으로 껐다 켜면 한 번 더 시도한다(이어폰을 나중에 꽂는 사무실 PC)."""
    attempts = []

    class Flaky(SilentPlayer):
        def play(self, pcm):
            attempts.append(1)
            if len(attempts) in (1, 3):
                raise SoundError("장치 없음")
            super().play(pcm)

    music = Music(folder, Flaky, executor=NowExecutor())
    with caplog.at_level(logging.ERROR, logger="app_error"):
        follow(music, "title")
        follow(music, "title")
        assert music.off and len(attempts) == 1                   # 그냥은 다시 시도하지 않는다
        music.stop()                                              # 숨김 → 다시 보임
        follow(music, "title")
        assert not music.off and music.playing == "title" and len(attempts) == 2
        follow(music, "pick")                                     # 다시 실패
        assert music.off
        follow(music, "pick", enabled=False)                      # M으로 끄고
        follow(music, "pick")                                     # 켜면 다시 시도
    assert music.playing == "pick" and len(attempts) == 4


def test_missing_numpy_stays_off_after_hide(folder, monkeypatch):
    monkeypatch.setitem(sys.modules, "numpy", None)
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "title")
    music.stop()
    follow(music, "title", enabled=False)
    follow(music, "title")
    assert music.off and music.player is None


# ── 덮는 곡(엔딩 2027 예고, 2026-11-19): 지금 곡이 멈춘 동안 두 번째 재생기로 한 번 튼다 ──
def counted(folder, executor=None, factory=SilentPlayer):
    made = []
    music = Music(folder, lambda: made.append(factory()) or made[-1], executor=executor or NowExecutor())
    return music, made


def test_cover_plays_on_its_own_player_while_the_track_waits(folder):
    write_song(folder, "teaser", loop=False)
    music, made = counted(folder)
    follow(music, "title")
    follow(music, "title", ducked=True, cover="teaser")
    follow(music, "title", ducked=True, cover="teaser")             # 같은 덮는 곡은 다시 틀지 않는다
    main, cover = made
    assert main.calls == [("play",), ("pause",)] and cover.calls == [("play",)]
    assert music.playing == "title" and music.covering == "teaser"
    follow(music, "title")
    assert cover.calls == [("play",), ("stop",)] and main.calls[-1] == ("resume",) and music.covering is None
    assert len(made) == 2


def test_cover_sounds_only_while_the_track_is_ducked(folder):
    write_song(folder, "teaser", loop=False)
    music, made = counted(folder)
    follow(music, "title", cover="teaser")
    assert len(made) == 1 and music.covering is None


def test_cover_pauses_with_the_window_and_resumes(folder):
    write_song(folder, "teaser", loop=False)
    music, made = counted(folder)
    follow(music, "title")
    follow(music, "title", ducked=True, cover="teaser")
    follow(music, "title", audible=False, ducked=True, cover="teaser")
    follow(music, "title", ducked=True, cover="teaser")
    main, cover = made
    assert cover.calls == [("play",), ("pause",), ("resume",)] and main.calls == [("play",), ("pause",)]


def test_hide_and_turning_off_close_the_cover(folder):
    write_song(folder, "teaser", loop=False)
    music, made = counted(folder)
    follow(music, "title")
    follow(music, "title", ducked=True, cover="teaser")
    music.stop()
    assert [player.calls[-1] for player in made] == [("stop",), ("stop",)] and music.covering is None
    follow(music, "title", ducked=True, cover="teaser")             # 보이면 덮는 곡을 처음부터
    assert music.covering == "teaser" and made[-1].calls == [("play",)]
    follow(music, "title", enabled=False, ducked=True, cover="teaser")
    assert made[-1].calls[-1] == ("stop",) and music.covering is None


def test_cover_waits_for_its_render_and_drops_it_when_over(folder):
    write_song(folder, "teaser", loop=False)
    write_song(folder, "teaser2", loop=False)
    executor = ManualExecutor()
    music, made = counted(folder, executor)
    follow(music, "title")
    executor.run("title")
    music.update()
    follow(music, "title", ducked=True, cover="teaser")
    assert len(made) == 1 and music.busy
    executor.run("teaser")
    music.update()
    assert music.covering == "teaser" and made[-1].calls == [("play",)]
    follow(music, "title")
    follow(music, "title", ducked=True, cover="teaser2")
    follow(music, "title")                                          # 굽는 사이에 끝났다
    executor.run("teaser2")
    music.update()
    assert music.covering is None and len(made) == 2


def test_missing_cover_is_silent_and_the_track_still_resumes(folder, caplog):
    music, made = counted(folder)
    follow(music, "title")
    with caplog.at_level(logging.ERROR, logger="app_error"):
        follow(music, "title", ducked=True, cover="teaser")
        follow(music, "title", ducked=True, cover="teaser")
    assert len(made) == 1 and music.covering is None
    assert len([r for r in caplog.records if "teaser" in r.getMessage()]) == 1
    follow(music, "title")
    assert made[0].calls == [("play",), ("pause",), ("resume",)]


@pytest.mark.parametrize("fails", ["play", "pause", "resume"])
def test_cover_device_error_silences_only_the_cover(folder, caplog, fails):
    """덮는 곡(장식)의 장치 오류는 덮는 곡만 끄고 지금 곡은 그대로 이어 간다(검토 2026-11-19: 예전에는 엔딩 곡까지 꺼져
    우승 화면까지 조용했다). 기록은 한 번, 숨겼다 보이면(stop) 한 번 더 시도한다."""
    write_song(folder, "teaser", loop=False)

    class Broken(SilentPlayer):
        pass
    setattr(Broken, fails, lambda self, *args: (_ for _ in ()).throw(SoundError("두 번째 장치 오류")))
    kinds = iter((SilentPlayer, Broken, SilentPlayer, SilentPlayer))
    music, made = counted(folder, factory=lambda: next(kinds)())
    follow(music, "title")
    with caplog.at_level(logging.ERROR, logger="app_error"):
        follow(music, "title", ducked=True, cover="teaser")
        follow(music, "title", audible=False, ducked=True, cover="teaser")
        follow(music, "title", ducked=True, cover="teaser")
        follow(music, "title", ducked=True, cover="teaser")
    main = made[0]
    assert not music.off and music.player is main and music.playing == "title" and music.covering is None
    assert len(made) == 2 and made[1].calls[-1] == ("stop",)                   # 같은 예고에서 다시 열지 않는다
    assert len([r for r in caplog.records if "덮는 곡" in r.getMessage()]) == 1
    follow(music, "title")
    assert main.calls[-1] == ("resume",)
    music.stop()
    follow(music, "title", ducked=True, cover="teaser")                         # 숨겼다 보이면 다시 시도
    assert music.covering == "teaser" and len(made) == 3


# ── 대전 음악 줄이기(효과음 설계 4.3절): 무대 곡 여섯만 절반 크기로 굽는다 ──
def test_stage_tracks_are_baked_at_half_volume():
    from ministry_fighter import cues
    assert sound.volume_for("stage_river") == VOLUME * 0.5 and sound.STAGE_SHARE == 0.5
    stages = [ident for ident in cues.TRACKS if ident.startswith("stage_")]
    assert len(stages) == 6 and all(sound.volume_for(ident) == VOLUME * 0.5 for ident in stages)
    assert all(sound.volume_for(ident) == VOLUME for ident in cues.TRACKS if ident not in stages)


def test_stage_track_samples_are_half_as_loud(folder):
    import numpy as np
    music = Music(folder, SilentPlayer, executor=NowExecutor())
    follow(music, "stage_river")
    raw = synth.render(midi.read((folder / "stage_river.mid").read_bytes()))
    played = np.abs(np.frombuffer(music.player.pcm.intro, "<i2").astype(int)).max()
    assert abs(played - VOLUME * 0.5 * np.abs(np.frombuffer(raw.intro, "<i2").astype(int)).max()) <= 1


# ── 효과음(효과음 설계 4.5절): 두 번째 장치 하나, 우선이 높은 소리 하나, 끔·안 들림·오류 ──
from ministry_fighter import sfx  # noqa: E402


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class Made:
    """재생기를 만들 때마다 모은다(앞 것은 raising이 참이면 SoundError를 낸다)."""
    def __init__(self, *broken: bool):
        self.players: list = []
        self._broken = list(broken)

    def __call__(self):
        player = BrokenPlayer() if (self._broken and self._broken.pop(0)) else SilentPlayer()
        self.players.append(player)
        return player


class BrokenPlayer(SilentPlayer):
    def play(self, pcm) -> None:
        super().play(pcm)
        raise SoundError("waveOutOpen 실패(2)")


def effects(*broken: bool, executor=None):
    clock, made = FakeClock(), Made(*broken)
    fx = sound.Effects(made, executor=executor or NowExecutor(), clock=clock)
    fx.start()
    return fx, made, clock


def hear(fx, *names, enabled=True, audible=True):
    fx.play(list(names), enabled=enabled, audible=audible)


def test_effects_play_the_loudest_sound():
    fx, made, _ = effects()
    assert fx.ready and fx.playing is None and made.players == []
    hear(fx, "hit_light", "crash", "block")
    assert fx.playing == "crash" and plays(made.players[0]) == [("play",)]
    assert made.players[0].pcm == sfx.render("crash", sound.SFX_VOLUME) and sound.SFX_VOLUME == VOLUME


def test_effects_lower_priority_waits_for_a_louder_sound():
    """같은 갱신에 KO와 약한 타격이 함께면 KO만, 울리는 동안 약한 소리가 끊지 못한다(검토 초점 3)."""
    fx, made, clock = effects()
    hear(fx, "crash")
    clock.now = 0.1
    hear(fx, "hit_light")
    assert fx.playing == "crash" and len(plays(made.players[0])) == 1
    clock.now = sfx.seconds(sfx.render("crash")) + 0.001
    hear(fx, "hit_light")
    assert fx.playing == "hit_light" and len(plays(made.players[0])) == 2
    clock.now += 0.01
    hear(fx, "down")                                                   # 같은 우선은 끊고 튼다
    hear(fx, "hit_heavy")                                              # 더 높은 우선도
    assert fx.playing == "hit_heavy" and len(plays(made.players[0])) == 4 and len(made.players) == 1


def test_effects_nothing_to_play_does_nothing():
    fx, made, _ = effects()
    hear(fx)
    assert made.players == [] and fx.playing is None


def test_effects_off_or_unheard_plays_nothing():
    fx, made, _ = effects()
    hear(fx, "crash")
    hear(fx, "block", enabled=False)
    assert made.players[0].calls[-1] == ("stop",) and fx.playing is None and fx.player is None
    hear(fx, "crash", audible=False)
    assert fx.playing is None and len(made.players) == 1


def test_effects_wait_for_the_bake():
    executor = ManualExecutor()
    fx, made, _ = effects(executor=executor)
    hear(fx, "crash")
    assert not fx.ready and made.players == []
    executor.run()
    hear(fx, "crash")
    assert fx.ready and fx.playing == "crash"


def test_effects_bake_even_when_sound_is_off():
    """효과음을 꺼도 창을 만들 때 굽는다(EXE 시나리오가 오류 기록으로 합성을 확인한다)."""
    fx, made, _ = effects()
    hear(fx, "crash", enabled=False)
    assert fx.ready and made.players == []


def test_effects_device_error_turns_off_until_toggled(caplog):
    """장치 오류는 한 번 기록하고 효과음만 끈다. 설정에서 껐다 켜거나 숨겼다 보이면 한 번 더 시도한다(검토 초점 4)."""
    fx, made, _ = effects(True, True)
    with caplog.at_level(logging.ERROR, logger="app_error"):
        hear(fx, "crash")
        hear(fx, "crash")
    assert fx.off and fx.playing is None and len(made.players) == 1
    assert sum("정부대전 효과음" in record.getMessage() for record in caplog.records) == 1
    hear(fx, enabled=False)
    assert not fx.off
    hear(fx, "crash")                                                  # 두 번째도 고장: 다시 끈다
    assert fx.off and len(made.players) == 2
    fx.stop()
    hear(fx, "crash")
    assert not fx.off and fx.playing == "crash" and len(made.players) == 3


def test_effects_without_numpy_stay_off(monkeypatch, caplog):
    def missing(gain):
        raise synth.SynthError("numpy를 읽지 못해 효과음을 합성할 수 없습니다")
    monkeypatch.setattr(sfx, "render_all", missing)
    with caplog.at_level(logging.ERROR, logger="app_error"):
        fx, made, _ = effects()
        hear(fx, "crash")
    assert fx.off and not fx.ready and made.players == []
    assert sum("정부대전 효과음" in record.getMessage() for record in caplog.records) == 1
    hear(fx, enabled=False)
    fx.stop()
    hear(fx, "crash")
    assert fx.off and made.players == []


def test_effects_close_is_final():
    fx, made, _ = effects()
    hear(fx, "crash")
    fx.close()
    assert made.players[0].calls[-1] == ("stop",) and fx.player is None
    hear(fx, "crash")
    fx.start()
    assert fx.player is None and len(made.players) == 1

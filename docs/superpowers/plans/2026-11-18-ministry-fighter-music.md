# 정부대전 음악 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 정부대전 2026에 미디 곡 13개를 게임이 직접 합성해 트는 음악을 넣는다(새 DLL 없음, M 키·멈춤 메뉴로 켬·끔).

**Architecture:** 곡은 `ministry_fighter/data/music/*.mid`(표준 미디 파일)다. `midi.py`가 읽고, `synth.py`(numpy, Qt 없음)가 PCM으로 굽고, `cues.py`(순수 함수)가 게임 상태에서 곡 id를 고르고, `sound.py`가 작업 스레드로 굽고 `winmm` waveOut으로 튼다. 창(`window.py`)은 화면이 바뀔 때마다 `Music.follow`를 부르고 숨김·닫기·폐기 때 멈춘다.

**Tech Stack:** Python 3.13, PySide6(창만), numpy, ctypes `winmm.dll`, pytest.

**Spec:** `docs/superpowers/specs/2026-11-18-ministry-fighter-music-design.md`

## Global Constraints

- 새 DLL·새 패키지 금지. `PySide6.QtMultimedia`는 계속 뺀다. 재생은 `ctypes.WinDLL("winmm")`.
- 런타임 오프라인. 곡은 모두 EXE 안(`ministry_fighter/data/music/`).
- 멜로디는 모두 새로 짓는다. 기존 게임 음악·행진곡·체조 음악·국가 등을 닮게 하지 않는다.
- 분위기: 바깥 화면은 관공서 익살, 대전은 열혈(설계 4절 표 그대로).
- 저장 새 키 `music`(bool, 없거나 틀리면 `True`), 기존 키·검사 규칙은 그대로.
- `flow.py`·`cues.py`·`synth.py`·`midi.py`는 Qt를 import하지 않는다.
- `bare except` 금지, 이유 없는 `except/pass` 금지, 파일은 `with open`, 오류는 `logging.getLogger("app_error")`. 무작위가 필요하면 `secrets`(잡음은 고정 씨앗의 numpy `default_rng(…)`로 같은 입력이면 같은 출력. `random` import 금지).
- 자동 검사는 실제 소리를 내지 않는다.
- 파이썬: `$PY = D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(작업 폴더에는 가상환경이 없다). 작업 폴더 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`.
- 검증은 가볍게(사용자 지침): 과제마다 바꾼 파일의 시험만 `$PY -m pytest <파일> -q`, 묶음 끝에 `tools/verify.py quick --tests …` 한 번. 돌리는 동안 추적 파일을 고치지 않는다. `git add`는 경로를 지정한다.

## Review Focus

1. **소리 장치가 없거나 중간에 사라짐**(헤드셋 뽑기): `play`·`resume`이 `SoundError`를 내면 음악만 끄고 한 번 기록, 게임은 그대로 → Task 5 `test_device_error_disables_music`.
2. **곡 파일이 없거나 깨짐**: 그 곡만 조용히, 다른 곡은 그대로, 같은 곡의 오류는 한 번만 기록 → Task 5 `test_broken_track_is_silent_once`.
3. **굽는 사이에 화면이 또 바뀜**: 늦게 끝난 앞 곡을 틀지 않는다 → Task 5 `test_stale_render_never_plays`.
4. **숨긴 뒤에 굽기가 끝남**: 숨김 중에는 틀지 않고, 다시 보일 때 지금 곡을 처음부터 → Task 5 `test_render_done_while_stopped_waits`.
5. **창을 닫은 뒤**: 작업 스레드가 끝나도 장치를 다시 열지 않고 `close`가 막히지 않는다 → Task 5 `test_close_is_final`.

---

### Task 1: 미디 읽기·쓰기

**Files:**
- Create: `ministry_fighter/midi.py`
- Test: `tests/test_ministry_fighter_midi.py`

**Interfaces:**
- Produces:
  - `class MidiError(ValueError)`
  - `@dataclass(frozen=True) Note(channel: int, pitch: int, velocity: int, start: int, length: int)`: channel 0~15(미디 채널 1 = 0), start·length는 틱
  - `@dataclass(frozen=True) Song(ppq: int, tempos: tuple[tuple[int, int], ...], notes: tuple[Note, ...], end: int, loop: tuple[int, int] | None)`: tempos는 (틱, 박당 마이크로초), 맨 앞은 틱 0. end는 곡 끝 틱. loop는 표식 `loop_start`·`loop_end`의 틱
  - `PPQ = 480`, `LOOP_START, LOOP_END = "loop_start", "loop_end"`
  - `read(data: bytes) -> Song`, `write(song: Song) -> bytes`(형식 1: 0번 트랙에 템포·표식·끝, 채널마다 한 트랙)
  - `seconds_at(song: Song, tick: int) -> float`

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_round_trip_keeps_notes_tempo_and_loop():
    song = Song(PPQ, ((0, 500_000), (960, 400_000)), (Note(0, 72, 100, 0, 240), Note(9, 38, 90, 480, 60)),
                1920, (480, 1920))
    assert read(write(song)) == song

def test_reads_running_status_and_velocity_zero_as_note_off(): ...   # 손으로 만든 바이트: 90 3C 64, (running) 3C 00
def test_seconds_follow_tempo_changes():
    song = Song(PPQ, ((0, 500_000), (960, 250_000)), (), 1920, None)
    assert seconds_at(song, 960) == 1.0 and seconds_at(song, 1920) == 1.25
def test_no_markers_means_no_loop(): ...
def test_broken_file_raises_midi_error():   # 머리 없음, 잘린 트랙, 길이 넘침, 끝나지 않은 음(끝 틱에서 닫는다 — 오류 아님)
    with pytest.raises(MidiError):
        read(b"MThd\x00\x00")
```

- [ ] **Step 2: 실행해 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_midi.py -q` → `ModuleNotFoundError`.
- [ ] **Step 3: `midi.py` 구현** — 가변 길이 수, running status, 메타 이벤트(템포 0x51, 표식 0x06, 끝 0x2F)만 해석하고 나머지(SysEx·조절 신호)는 건너뛴다. 음은 (채널, 음높이)별로 짝지어 Note로. 끝나지 않은 음은 트랙 끝에서 닫는다. notes는 (start, channel, pitch) 순으로 정렬한다.
- [ ] **Step 4: 통과 확인** — 같은 명령 → 모두 PASS.
- [ ] **Step 5: 커밋** — `git add ministry_fighter/midi.py tests/test_ministry_fighter_midi.py` → `feat(ministry-fighter): 미디 파일 읽기·쓰기`

### Task 2: 칩튠 합성

**Files:**
- Create: `ministry_fighter/synth.py`
- Test: `tests/test_ministry_fighter_synth.py`

**Interfaces:**
- Consumes: `midi.Song`, `midi.seconds_at`
- Produces:
  - `RATE = 32000`, `PEAK = 0.5`(−6dBFS), `ATTACK = 0.004`, `RELEASE = 0.02`(초)
  - `VOICES = {0: ("pulse", 0.25), 1: ("pulse", 0.5), 2: ("triangle", None), 3: ("pulse", 0.125)}`, 채널 9는 북
  - `DRUMS = {36: "kick", 38: "snare", 42: "hat", 46: "open_hat", 49: "crash"}`(그 밖 번호는 무시)
  - `@dataclass(frozen=True) Pcm(intro: bytes, loop: bytes | None, rate: int)`: 모노 16비트 리틀엔디언. loop가 None이면 한 번만
  - `render(song: midi.Song) -> Pcm`: loop가 있으면 intro = 0~loop_start, loop = loop_start~loop_end. loop_end 뒤로 울리는 꼬리는 loop 앞쪽에 더해 이음매를 잇는다
  - `class SynthError(RuntimeError)`(numpy를 못 읽을 때 `render`가 낸다)

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_lengths_follow_loop_markers():
    pcm = render(song_with_loop(intro_seconds=0.5, loop_seconds=1.0))
    assert len(pcm.intro) == 2 * round(0.5 * RATE) and len(pcm.loop) == 2 * round(1.0 * RATE)
def test_peak_stays_under_limit(): ...        # 다섯 목소리가 한꺼번에 최고 셈여림 → max(|x|) <= PEAK * 32767 + 1
def test_loop_seam_has_no_jump(): ...         # 이은 소리(loop[-1] → loop[0])의 차이가 곡 안 이웃 표본 차이 최대값 이하
def test_notes_start_and_end_without_click(): ...  # 음 하나: 첫 표본·마지막 표본 근처(RELEASE 뒤)가 0에 가깝다
def test_same_song_same_bytes(): ...          # 북(잡음) 포함 두 번 구워 같은 바이트
def test_one_shot_has_no_loop(): ...
def test_unknown_channel_and_drum_are_ignored(): ...
```

- [ ] **Step 2: 실행해 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_synth.py -q` → 실패.
- [ ] **Step 3: `synth.py` 구현** — numpy는 함수 안에서 import하고 실패하면 `SynthError`. 음마다 numpy로 파형을 만들어 셈여림/127 × 목소리 크기로 더한다(목소리 크기는 빌더가 정하되 다섯이 한꺼번에 울려도 PEAK를 넘지 않게 tanh로 부드럽게 누른다). 큰북은 150→50Hz로 빠르게 내려가는 삼각파, 작은북·심벌은 고정 씨앗 잡음에 길이만 다르게(snare 0.12, hat 0.03, open_hat 0.15, crash 0.6초).
- [ ] **Step 4: 통과 확인** — 같은 명령 → PASS. 60초 곡 하나 굽는 시간을 한 번 재서 작업 기록에 적는다(목표 0.5초 안).
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 칩튠 합성(네모파·삼각파·잡음 북)`

### Task 3: 곡 짓는 도구와 시험 두 곡 — 사용자 확인 관문

**Files:**
- Create: `tools/ministry_fighter_music/compose.py`(곡 정의 → `.mid`), `tools/ministry_fighter_music/preview.py`(`.mid` → WAV)
- Create: `ministry_fighter/data/music/title.mid`, `ministry_fighter/data/music/stage_sejong.mid`
- Test: `tests/test_ministry_fighter_music_data.py`

**Interfaces:**
- Consumes: `midi.Song`·`midi.write`·`midi.read`, `synth.render`
- Produces:
  - `compose.SONGS: dict[str, Callable[[], midi.Song]]`(곡 id → 만드는 함수). 음표 적는 작은 도우미는 빌더가 정한다
  - `$PY tools/ministry_fighter_music/compose.py [--check]`: 모든 곡을 `ministry_fighter/data/music/<id>.mid`로 쓴다. `--check`는 쓰지 않고 다르면 비영 종료
  - `$PY tools/ministry_fighter_music/preview.py --out <폴더> [id …]`: 곡마다 `<id>.wav`(되풀이 곡은 intro + loop 두 번)

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_music_files_match_compose_script():     # compose.SONGS[id]()를 write한 바이트 == data 파일
def test_every_music_file_reads_and_renders():   # data/music/*.mid 모두 read → render, 되풀이 곡은 loop가 있다
def test_song_lengths_in_spec_range():           # title 40~60초 되풀이(seconds_at으로 loop 길이), stage_* 45~75초 되풀이
```

- [ ] **Step 2: 실행해 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_music_data.py -q` → 실패.
- [ ] **Step 3: 도구와 시험 두 곡 짓기** — `title`(관공서 익살: 행사 개막 팡파르 → 경쾌한 행진, 되풀이 40~60초), `stage_sejong`(열혈: 장조 록, 경쾌, 되풀이 45~75초). 채널 쓰임은 설계 6절 표. `compose.py`로 `.mid`를 쓴다.
- [ ] **Step 4: 통과 확인** — 같은 명령 → PASS, `compose.py --check` 종료 코드 0.
- [ ] **Step 5: 들을 것 만들기·보내기** — `preview.py --out output/design/ministry-fighter-music-20261118 title stage_sejong` → 두 WAV를 SendUserFile로 보내고, 칩튠 소리·분위기가 괜찮은지 묻는다. `.mid`도 같이 보낸다(Windows에서 두 번 눌러 들을 수 있다).
- [ ] **Step 6: 커밋** — `git add tools/ministry_fighter_music ministry_fighter/data/music tests/test_ministry_fighter_music_data.py` → `feat(ministry-fighter): 곡 짓는 도구와 시험 두 곡(제목·세종청사)`
- [ ] **관문**: 사용자 답이 오기 전에는 Task 9(나머지 열한 곡)를 하지 않는다. Task 4~8은 곡과 상관없으니 이어서 한다. 음색을 고치라는 답이면 Task 2·3을 고치고 다시 보낸다.

### Task 4: 곡 고르기(cues)

**Files:**
- Create: `ministry_fighter/cues.py`
- Test: `tests/test_ministry_fighter_cues.py`

**Interfaces:**
- Consumes: `flow.Game`의 `mode`·`arena`·`result`(읽기만)
- Produces:
  - `TRACKS = ("title", "pick", "versus", "evolve", "stage_assembly", "stage_sejong", "stage_parade", "stage_river", "stage_gym", "stage_cyber", "win", "lose", "ending")`
  - `track_for(game) -> str | None`, `ducked(game) -> bool`(`paused`·`movelist`), `upcoming_for(game) -> str | None`(`versus`·`evolve`에서 그 겨루기의 무대 곡, 그 밖 None)

- [ ] **Step 1: 실패하는 시험 쓰기** — 설계 4절 표를 그대로 표 시험으로:

```python
@pytest.mark.parametrize("mode, expected", [
    ("opening", "title"), ("title", "title"), ("confirm_new", "title"), ("notice", "title"), ("unlocked", "title"),
    ("endings", "title"), ("pick", "pick"), ("versus", "versus"), ("evolve", "evolve"), ("ending", "ending"),
    ("champion", "ending")])
def test_screen_tracks(mode, expected): ...
def test_fight_paused_movelist_use_arena_track_and_duck_only_menus(): ...  # arena="river" → "stage_river", paused·movelist만 ducked
def test_fight_without_arena_is_silent(): ...                              # arena None → None
def test_result_win_and_loss_draw(): ...                                   # "win"→"win", "loss"·"draw"→"lose"
def test_upcoming_is_next_stage_track(): ...                               # versus·evolve, arena="cyber" → "stage_cyber"
def test_every_mode_in_flow_is_covered(): ...  # flow.py의 _go("…")·mode = "…" 이름을 모두 모아 track_for가 KeyError 없이 답한다
def test_every_track_has_a_file_in_the_end(): ...  # Task 9 뒤 통과: TRACKS 모두 data/music에 있다(그 전에는 xfail(strict=True))
```

- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_cues.py -q`.
- [ ] **Step 3: `cues.py` 구현** — 모드 → 곡 표(dict)와 무대·결과 분기만. 가짜 게임은 `types.SimpleNamespace(mode=…, arena=…, result=…)`.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 화면별 곡 고르기`

### Task 5: 재생기와 음악 조정기(sound)

**Files:**
- Create: `ministry_fighter/sound.py`
- Modify: `tests/conftest.py`(모든 시험에서 실제 재생기 대신 조용한 재생기)
- Test: `tests/test_ministry_fighter_sound.py`

**Interfaces:**
- Consumes: `midi.read`, `synth.render`·`Pcm`·`SynthError`
- Produces:
  - `VOLUME = 0.55`(처음 크기, waveOut 0~1), `DUCK = 0.4`(멈춤 메뉴에서 VOLUME에 곱함)
  - `class SoundError(RuntimeError)`
  - `class SilentPlayer`: 재생기 규약을 지키며 부른 차례를 `calls: list[tuple]`에 남긴다(시험용이자 소리 장치가 없을 때의 대체)
  - `class WaveOutPlayer`: `play(pcm: Pcm, volume: float)`, `pause()`, `resume()`, `set_volume(volume: float)`, `stop()`(멈추고 장치 닫기), `@property done -> bool`(한 번만 트는 곡이 끝났는가). 오류는 `SoundError`
  - `make_player() -> WaveOutPlayer | SilentPlayer`(Windows가 아니면 SilentPlayer)
  - `class Music(folder: Path, player_factory=None, *, executor=None)`: `player_factory`가 None이면 장치를 열 때마다 그때의 `sound.make_player`를 부른다(시험의 monkeypatch가 먹게, 기본 인자로 묶지 않는다). `@property player`는 지금 재생기(없으면 None, 창 시험이 기록을 본다)
    - `follow(track: str | None, *, enabled: bool, audible: bool, ducked: bool, upcoming: str | None = None) -> None`
    - `update() -> None`(다 구운 곡을 튼다), `@property busy -> bool`
    - `stop() -> None`(숨김: 장치를 닫고, 다음 `follow`에서 지금 곡을 처음부터), `close() -> None`(다시 쓰지 않음)
    - `startup_check() -> None`: numpy·`synth` import와 `TRACKS`의 파일이 모두 있는지 확인하고 없으면 기록만(EXE 시나리오가 오류 기록으로 본다)
  - 규칙: 같은 곡 id가 이어지면 다시 시작하지 않는다. 한 번 트는 곡은 끝나면 곡 id가 바뀔 때까지 조용하다. `enabled`가 거짓이면 장치를 닫는다. `audible`이 거짓이면 일시정지, 참으로 돌아오면 이어서. 구운 곡은 지금 곡과 `upcoming`만 남긴다. waveOut 호출은 모두 `follow`·`update`·`stop`을 부르는 스레드(Qt 주 스레드)에서만 한다.

- [ ] **Step 1: 실패하는 시험 쓰기** — 굽기는 즉시 끝나는 가짜 실행기(`executor` 인자, `submit`이 바로 끝난 future를 돌려줌)와 직접 끝내는 가짜 실행기 둘로:

```python
def test_same_track_does_not_restart(): ...
def test_enabled_false_closes_device_and_true_restarts_current(): ...
def test_not_audible_pauses_and_resumes(): ...
def test_ducked_sets_lower_volume(): ...                  # set_volume(VOLUME * DUCK), 돌아오면 VOLUME
def test_one_shot_stays_quiet_after_done(): ...
def test_upcoming_is_prerendered_and_cache_holds_two(): ...
def test_device_error_disables_music(): ...               # Review Focus 1
def test_broken_track_is_silent_once(): ...               # Review Focus 2 (caplog 한 줄)
def test_stale_render_never_plays(): ...                  # Review Focus 3
def test_render_done_while_stopped_waits(): ...           # Review Focus 4
def test_close_is_final(): ...                            # Review Focus 5
def test_missing_numpy_turns_music_off(): ...             # synth.render가 SynthError → 음악 꺼짐, 기록 한 번
```

- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_sound.py -q`.
- [ ] **Step 3: `sound.py` 구현** — `WaveOutPlayer`는 `waveOutOpen`(PCM 모노 16비트, `CALLBACK_NULL`)·`waveOutPrepareHeader`·`waveOutWrite`. 되풀이 부분은 `WHDR_BEGINLOOP | WHDR_ENDLOOP`, `dwLoops = 0xFFFFFFFF`. 버퍼·헤더는 `stop`에서 `waveOutReset` → `waveOutUnprepareHeader` → `waveOutClose`할 때까지 붙잡는다. `done`은 마지막 헤더의 `WHDR_DONE`. 굽기는 `ThreadPoolExecutor(max_workers=1)`. `tests/conftest.py`에 자동 적용 fixture: `ministry_fighter`가 있으면 `monkeypatch.setattr(sound, "make_player", SilentPlayer)`.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 음악 재생기(winmm)와 조정기`

### Task 6: 저장 키·M 키·멈춤 메뉴·제목 안내

**Files:**
- Modify: `ministry_fighter/progress.py`(`Progress.music: bool = True`, `to_dict`, `from_dict`)
- Modify: `ministry_fighter/flow.py`(`toggle_music`, `key_down`, `menu_labels`, `_key_paused`)
- Modify: `ministry_fighter/labels.py`, `ministry_fighter/screens.py:209`
- Test: `tests/test_ministry_fighter_flow.py`(메뉴·M 키, 기존 `test_level_line_cycles_and_is_saved` 옆), `tests/test_ministry_fighter_savefile.py`(저장 읽기), `tests/test_ministry_fighter_screens.py`, `tests/test_ministry_fighter_labels.py`

**Interfaces:**
- Produces:
  - `labels.MENU_MUSIC = "음악"`, `labels.MUSIC_STATES = {True: "켬", False: "끔"}`, `labels.HINT_TITLE = "↑↓ 고르기 · Z 확인 · M 음악"`
  - `Game.toggle_music() -> None`(바꾸고 `save_now`), 동작 이름 `"music"`: `key_down("music")`은 어느 화면에서나 `toggle_music`만 하고 `_held`·`keys`에 넣지 않는다
  - 멈춤 메뉴 줄 `f"{MENU_MUSIC} {MUSIC_STATES[on]}"`: 대회 `[계속하기, 기술표, 난이도, 음악, 그만두기]`, 연습 `[계속하기, 기술표, 상대, (무대), 음악, 제목으로]`, 자유 대전 `[계속하기, 기술표, (난이도), 음악, 다시 겨루기]`

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_old_save_without_music_reads_on(): ...
def test_music_round_trips(): ...                    # to_dict → from_dict, False 그대로
def test_wrong_music_value_reads_on_and_keeps_progress(): ...   # "music": "no" → music True, level·endings 그대로, ProgressError 아님
def test_m_toggles_anywhere_and_saves(): ...         # title·fight·paused·notice(자료 없음)에서 key_down("music"), fight 중 keys에 없음
def test_pause_menu_music_line_toggles(): ...        # 대회·연습·자유 대전 줄 차례 그대로, 고르면 "음악 끔"
def test_title_hint_mentions_music_and_fits(): ...   # 제목 화면 글에 HINT_TITLE, text_width(HINT_TITLE, 5) <= 224 - 8
def test_title_menu_unchanged(): ...                 # 제목 메뉴 줄에 음악 줄이 없다
```

- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_savefile.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_labels.py -q`.
- [ ] **Step 3: 구현** — 기존 시험이 멈춤 메뉴 줄 차례(난이도 뒤 줄 번호)를 보면 새 차례에 맞춰 고친다. 결과 화면(`screens.py:423`)의 `HINT_MENU`는 그대로.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 음악 켬끔(M 키·멈춤 메뉴·저장 키 music)`

### Task 7: 창 연결

**Files:**
- Modify: `ministry_fighter/window.py`
- Test: `tests/test_ministry_fighter_window.py`

**Interfaces:**
- Consumes: `sound.Music`·`SilentPlayer`, `cues.track_for`·`ducked`·`upcoming_for`, `Game.progress.music`
- Produces: `_KEYS`에 `Qt.Key_M: "music"`, `_NATIVE`에 `0x4D: "music"`. 창 속성 `self.music: sound.Music`(폴더 `self.content_folder / "music"`). 굽는 중이면 50ms 간격 `QTimer`(`self._music_timer`)가 `music.update()`를 부르고 `busy`가 거짓이면 멈춘다.
- 연결: 새 메서드 `_follow_music()`이 `self.music.follow(cues.track_for(game), enabled=game.progress.music, audible=self._active and self.isVisible() and not self._closed, ducked=cues.ducked(game), upcoming=cues.upcoming_for(game))`를 부르고, 굽는 중이면 `_music_timer`를 켠다. `_refresh()` 끝, `event()`의 `WindowActivate`·`WindowDeactivate` 처리 뒤(지금 `_lose_focus`·`_update_timer`는 `_refresh`를 부르지 않는다), `showEvent` 끝에서 부른다. `hideEvent` → `music.stop()`. `closeEvent`·`shutdown`·`discard` → `music.close()`. 창을 만들 때 `music.startup_check()` 한 번. `hide_owned_popups`에는 걸지 않는다(화면이 바뀔 때도 불린다).

- [ ] **Step 1: 실패하는 시험 쓰기** — conftest의 SilentPlayer 기록으로:

```python
def test_title_plays_title_track(qtbot): ...
def test_deactivate_pauses_and_activate_resumes(qtbot): ...
def test_hide_stops_and_show_restarts_from_start(qtbot): ...
def test_close_shutdown_discard_close_music(qtbot): ...       # 셋 모두 뒤에 play 없음
def test_m_key_toggles_and_saves(qtbot, tmp_path): ...         # 한글 입력 상태 가상 키 0x4D도
def test_paused_menu_ducks(qtbot): ...
```

- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_window.py -q`.
- [ ] **Step 3: 구현**.
- [ ] **Step 4: 통과 확인** — 같은 명령 + `tests/test_ministry_fighter_app.py`.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 게임 창에 음악 연결(숨김·닫기·폐기 때 멈춤)`

### Task 8: 빌드·묶음·EXE 시나리오

**Files:**
- Modify: `build.spec:22-35`(numpy 조건), `tools/smoke_release.py:749-786`(`ministry_fighter_scenario`)
- Test: `tests/test_packaging.py:350-360`, `tests/test_ministry_fighter_pack.py`

**Interfaces:**
- `build.spec`: numpy를 `_SCREEN_TEXT or _MINISTRY_FIGHTER`일 때 hiddenimports에 넣고 excludes에서 뺀다(onnxruntime은 지금처럼 `_SCREEN_TEXT`만).
- 시나리오: 합성 앱 데이터 폴더의 게임 저장 자리에 `savefile.write`로 `{"edition": 2026, "level": "normal", "home": None, "endings": [], "music": False, …}`(지금 `progress.to_dict(Progress(music=False), 2026)`)를 미리 써서 조용히 띄운다. `startup_check`가 EXE 안의 numpy·곡 파일을 오류 기록으로 확인한다(기존 `check_ministry_fighter_log`).

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_numpy_kept_when_only_game_present(): ...     # 글자 따기 없음 + 게임 있음 → numpy hiddenimports, excludes 아님
def test_pack_copies_music_files(): ...                # 묶음 결과에 music/*.mid가 같은 바이트로
def test_smoke_scenario_writes_music_off_save(): ...   # 시나리오의 저장 만들기 함수가 music False 저장을 만든다(함수로 떼어 시험)
```

- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_packaging.py tests/test_ministry_fighter_pack.py -q`(+ 시나리오 함수 시험이 있는 파일).
- [ ] **Step 3: 구현**.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `build(ministry-fighter): 게임만 있어도 numpy, EXE 시나리오는 음악 끈 저장`

### Task 9: 나머지 열한 곡 (Task 3 관문 승인 뒤)

**Files:**
- Modify: `tools/ministry_fighter_music/compose.py`
- Create: `ministry_fighter/data/music/{pick,versus,evolve,stage_assembly,stage_parade,stage_river,stage_gym,stage_cyber,win,lose,ending}.mid`
- Test: `tests/test_ministry_fighter_music_data.py`(길이 범위 더하기), `tests/test_ministry_fighter_cues.py`(xfail 풀기)

- [ ] **Step 1: 길이 시험 더하기** — pick 30~45초 되풀이, versus ≤ 3초 한 번, evolve ≤ 6.5초 한 번, win·lose 3~4초 한 번, ending 앞부분 약 65초(엔딩 길이, `ending` 모듈의 실제 길이와 ±3초) + 뒷부분 되풀이, stage_* 45~75초 되풀이.
- [ ] **Step 2: 실패 확인**.
- [ ] **Step 3: 곡 짓기** — 설계 4절 분위기 표대로. 사용자가 Task 3에서 준 의견을 반영한다.
- [ ] **Step 4: 통과 확인** — 두 시험 파일 + `compose.py --check`.
- [ ] **Step 5: 들을 것 보내기** — `preview.py --out output/design/ministry-fighter-music-20261118` 전 곡 → SendUserFile. 곡을 바꾸라는 답이면 이 과제 안에서 고친다.
- [ ] **Step 6: 커밋** — `feat(ministry-fighter): 음악 열한 곡`

### Task 10: 문서·검사·최종 검토

**Files:**
- Modify: `docs/MINISTRY_FIGHTER.md`(저장 키 `music`과 틀린 값 예외, 수명: 숨김·닫기·폐기 때 음악 멈춤, 걷어내기에 `data/music`), `docs/agent-guides/MINISTRY_FIGHTER.md`(음악 한 줄), `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(2절·17절 '소리 없음' 줄 옆에 이 설계 링크), `docs/work/2026-11-13-ministry-fighter.md`(새 절: 목표·잰 것·결정·검사 실행 ID)

- [ ] **Step 1: 문서 고치기**.
- [ ] **Step 2: quick** — `$PY tools/verify.py quick --tests tests/test_ministry_fighter_midi.py tests/test_ministry_fighter_synth.py tests/test_ministry_fighter_music_data.py tests/test_ministry_fighter_cues.py tests/test_ministry_fighter_sound.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_savefile.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_app.py tests/test_packaging.py tests/test_ministry_fighter_pack.py` → `output/harness/<run-id>/summary.md` 통과, 실행 ID를 작업 기록에.
- [ ] **Step 3: 일반 빌드 크기** — PowerShell에서 일반 빌드 뒤 EXE 크기를 106,549,128 bytes와 비교해 기록(목표: 늘어난 양 수백 KB 안).
- [ ] **Step 4: 최종 검토** — 새 검토자(가장 좋은 모델)가 브랜치 차이 전체를 본다. 지적을 고치면 관련 시험과 quick을 다시.
- [ ] **Step 5: 커밋** — `docs: 정부대전 음악 계약·작업 기록`
- [ ] **남는 것(사용자)**: 실제 PC에서 소리 크기·분위기·M 키·숨김 때 멈춤. main 합치기 전 `full`·PowerShell `release`·`exe_handoff_check`(전부터 남은 것).

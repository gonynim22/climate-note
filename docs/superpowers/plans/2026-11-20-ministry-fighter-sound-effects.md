# 정부대전 효과음·대전 음악 줄이기·설정 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 겨루는 동안 무대 곡을 절반 크기로 줄이고, 타격 사건마다 합성 효과음을 내고, 제목·멈춤 메뉴의 '설정'에서 음악·효과음을 따로 켜고 끈다(앱·웹 체험판).

**Architecture:** 판(`match.Match`)은 틱마다 소리 이름만 적고(`sounds`), 흐름(`flow.Game`)이 모아 `take_sounds()`로 내준다. 앱 창은 `sound.Effects`(두 번째 waveOut 장치, 우선이 높은 소리 하나)로, 체험판은 Web Audio로 튼다. 소리는 새 모듈 `sfx.py`가 numpy로 굽는다. 설정은 제목·멈춤 화면 위의 열린 상태(`Game.settings_open`)다.

**Tech Stack:** Python 3.13, numpy(이미 있음), ctypes winmm, PySide6(창), Pyodide·Web Audio(체험판).

**Spec:** `docs/superpowers/specs/2026-11-20-ministry-fighter-sound-effects-design.md`

## Global Constraints

- 판 규칙·결과·`Match.snapshot()`은 바뀌지 않는다(소리는 적기만 한다).
- 저장 키 `sfx`: 없으면 켬, 참·거짓이 아니면 켬, 나머지 진행은 그대로 읽는다. 기존 키를 지우지 않는다.
- `waveOutSetVolume`을 쓰지 않는다. 크기는 구울 때 표본에 곱한다.
- 자동 검사·EXE 시나리오는 소리를 내지 않는다(`tests/conftest.py`의 `sound.make_player` 바꿔 끼우기, 조용한 저장에 `sfx: false`).
- numpy는 함수 안에서 읽는다(`synth`와 같다). `random`·`numpy.random`을 쓰지 않는다.
- 게임 모듈에 `src.` 접두 import 금지, Qt 없는 모듈(`sfx`·`match`·`flow`·`progress`)에 Qt를 들이지 않는다.
- 효과음 열 가지 이름·우선은 설계 4.4절 표 그대로: `hit_light 2, hit_heavy 3, block 1, throw 3, down 2, counter 4, shot 1, special 4, crash 5, bell 5`.
- 무대 곡 크기 `sound.VOLUME × 0.5`, 효과음 길이 0.8초 이하, 최고 크기 `synth.PEAK × gain` 안.
- 화면 글: `설정`, `효과음`, `돌아가기`, 안내 `↑↓ 고르기 · Z 바꾸기 · X 돌아가기`.

## Review Focus

1. 멈춤 메뉴에서 설정을 연 채 Esc·X: 설정만 닫히고 멈춤 메뉴에 남는다(겨루기로 돌아가지 않는다) → Task 2 `test_settings_back_closes_only_the_settings`.
2. 효과음을 끈 채 많은 틱을 진행: 모은 소리가 끝없이 쌓이지 않는다(최근 16개) → Task 3 `test_take_sounds_keeps_only_the_latest`.
3. 같은 갱신에 KO와 약한 타격이 함께: KO(`crash`)만 들리고, 울리는 동안 약한 소리가 끊지 못한다 → Task 4 `test_effects_lower_priority_waits_for_a_louder_sound`.
4. 소리 장치 오류 뒤 설정에서 껐다 켬: 한 번 더 시도한다 → Task 4 `test_effects_device_error_turns_off_until_toggled`.
5. `sfx` 값이 문자열인 손댄 저장: 진행을 버리지 않고 효과음 켬 → Task 1 `test_progress_wrong_sfx_value_is_on_and_keeps_progress`.

---

### Task 1: 저장 키 `sfx`와 조용한 EXE 저장

**Files:**
- Modify: `ministry_fighter/progress.py`(필드·to_dict·from_dict·머리 설명)
- Modify: `tools/smoke_release.py:771-790`(`"sfx": False`, 설명 `Progress(music=False, sfx=False)`)
- Test: `tests/test_ministry_fighter_flow.py`(음악 저장 시험 옆), `tests/test_release_smoke.py`(조용한 저장 비교)

**Interfaces:**
- Produces: `Progress.sfx: bool = True`(마지막 필드), `to_dict`에 `"sfx"`.

- [ ] Step 1: 시험 — `test_progress_without_sfx_is_on`(키 없는 저장 → `sfx is True`), `test_progress_wrong_sfx_value_is_on_and_keeps_progress`(`"sfx": "x"` → `sfx is True`, level 등 그대로), `test_progress_round_trips_sfx_off`(`to_dict(Progress(sfx=False))["sfx"] is False`, 다시 읽어 False). 조용한 저장 비교 시험은 `Progress(music=False, sfx=False)`로 바꾼다.
- [ ] Step 2: 실패 확인 `quick --tests tests/test_ministry_fighter_flow.py tests/test_release_smoke.py` 대신 pytest 직접(아래 명령).
- [ ] Step 3: 구현(음악과 같은 규칙).
- [ ] Step 4: 통과 확인 후 커밋 `feat(ministry-fighter): 효과음 켬 저장 키(sfx)`.

### Task 2: 설정(제목·멈춤 메뉴)

**Files:**
- Modify: `ministry_fighter/labels.py`(`MENU_SETTINGS = "설정"`, `MENU_SFX = "효과음"`, `MENU_BACK = "돌아가기"`, `HINT_SETTINGS = "↑↓ 고르기 · Z 바꾸기 · X 돌아가기"`)
- Modify: `ministry_fighter/flow.py`(`settings_open`, `settings_lines()`, `toggle_sfx()`, `_key_settings`, 제목 줄 끝 `설정`, 멈춤 메뉴 음악 줄 → `설정`, `_go`가 닫음, `_key_notice`가 끈 효과음 유지)
- Modify: `ministry_fighter/screens.py`(`_title`: 열려 있으면 설정 줄·`HINT_SETTINGS`, `_paused`: 머리글 `설정`·안내 `HINT_SETTINGS`)
- Test: `tests/test_ministry_fighter_flow.py`, `tests/test_ministry_fighter_screens.py`(멈춤 메뉴 줄 기대값의 `음악 켬` → `설정`)

**Interfaces:**
- Produces: `Game.settings_open: bool`, `Game.settings_lines() -> list[str]`(`[f"음악 {켬/끔}", f"효과음 {켬/끔}", "돌아가기"]`), `Game.toggle_sfx() -> None`. `menu_labels()`는 열려 있으면 `settings_lines()`.

- [ ] Step 1: 시험 — `test_title_menu_ends_with_settings`, `test_settings_toggle_music_and_sfx_and_save`(설정 열고 음악 줄 Z → `progress.music is False`·저장 1회, 효과음 줄 Z → `progress.sfx is False`, 줄 글자 `음악 끔`·`효과음 끔`, 커서 그대로), `test_settings_back_line_returns_to_the_settings_row`(돌아가기 Z → 닫힘, `menu_labels()[menu_index] == "설정"`), `test_settings_back_closes_only_the_settings`(멈춤에서 설정 열고 `menu`·`main_heavy` → `mode == "paused"`, 닫힘, 커서 `설정`), `test_pause_menu_has_settings_instead_of_music`(대회·연습·자유 대전 멈춤 줄), `test_new_start_keeps_sfx_off`(안내 화면 새로 시작 뒤에도 `sfx is False`), 화면: `test_title_settings_draws_settings_lines_and_hint`, `test_pause_settings_header_and_hint`, `HINT_SETTINGS` 폭 `text_width(..., 6) <= VIEW_W - 8`. 옛 시험의 멈춤 메뉴 음악 줄 기대값은 `설정`으로, 멈춤 메뉴 음악 줄 켬끔 시험은 설정 안에서 켬끔으로 바꾼다.
- [ ] Step 2: 실패 확인.
- [ ] Step 3: 구현. 열 때 `menu_index = 0`, 닫을 때 `menu_index = menu_labels().index(labels.MENU_SETTINGS)`. `key_down`은 `settings_open`이면 `_key_settings`로 보낸다(`music`(M) 처리는 그 앞 그대로).
- [ ] Step 4: 통과 확인 후 커밋 `feat(ministry-fighter): 제목·멈춤 메뉴에 설정(음악·효과음 켬끔)`.

### Task 3: 합성(`sfx.py`)·무대 곡 크기·판 사건

**Files:**
- Create: `ministry_fighter/sfx.py`
- Modify: `ministry_fighter/sound.py`(`STAGE_SHARE = 0.5`, `volume_for(ident) -> float`, `_bake`가 `volume_for(path.stem)`)
- Modify: `ministry_fighter/match.py`(`HEAVY_DAMAGE = 9`, `sounds`, 사건 적기)
- Modify: `ministry_fighter/flow.py`(`SOUND_KEEP = 16`, `take_sounds()`, `_step_bout`·`_step_single`이 판의 소리를 모은다)
- Test: Create `tests/test_ministry_fighter_sfx.py`, Modify `tests/test_ministry_fighter_match.py`(끝에 소리 사건), `tests/test_ministry_fighter_sound.py`(크기), `tests/test_ministry_fighter_flow.py`(take_sounds)

**Interfaces:**
- Produces: `sfx.NAMES: tuple[str, ...]`(설계 표 차례), `sfx.PRIORITY: dict[str, int]`, `sfx.render(name: str, gain: float = 1.0) -> synth.Pcm`(loop None), `sfx.render_all(gain: float = 1.0) -> dict[str, synth.Pcm]`, `sfx.seconds(pcm) -> float`. `Match.sounds: list[str]`(step 맨 앞에서 비운다). `Game.take_sounds() -> list[str]`. `sound.volume_for(ident: str) -> float`.
- 사건: 맞음 `hit_heavy`(피해 ≥ `HEAVY_DAMAGE` 또는 넘어뜨림)·`hit_light`, 막음·탄끼리 `block`, 잡기 `throw`, 받아넘기기 `counter`(초필살기 받기면 `crash`도), 탄 나감 `shot`, 멈춤 기술 시작 `special`, 초필살기 타격 `crash`, 넘어지던(`fall`) 사람이 `down`·`exhausted`가 됨 `down`(판 끝 뒤에도), 끝 `ko` → `crash`, `time` → `bell`.

- [ ] Step 1: 시험 — 합성: `test_every_sound_renders_short_and_within_peak`(모든 이름, 길이 ≤ 0.8초, 최고 ≤ `PEAK × gain + 1/32767`, 첫·끝 표본 |값| ≤ 64), `test_sounds_are_the_same_bytes_each_time`, `test_priorities_follow_the_design_table`. 크기: `test_stage_tracks_are_baked_at_half_volume`(`volume_for("stage_river") == VOLUME * 0.5`, `volume_for("title") == VOLUME`, cues.TRACKS의 stage_ 모두). 판: `test_light_and_heavy_hits_sound`, `test_blocked_hit_sounds_block`, `test_throw_sounds_throw_then_down`, `test_counter_sounds_counter`, `test_shot_sounds_when_it_leaves`, `test_super_sounds_special_then_crash`, `test_knockout_sounds_crash`, `test_time_up_sounds_bell`, `test_sounds_do_not_change_the_snapshot`(같은 입력 두 판 snapshot 같음, sounds만 있음), `test_every_sound_name_is_known`(위 시험에서 나온 이름 ⊆ `sfx.NAMES`). 흐름: `test_take_sounds_returns_and_clears`, `test_take_sounds_keeps_only_the_latest`(Match.step을 monkeypatch로 소리를 적게 해 40틱 → 16개).
- [ ] Step 2: 실패 확인.
- [ ] Step 3: 구현. `sfx`는 `synth._noise`·`synth._bytes`를 쓴다(같은 꾸러미). 소리 모양은 만드는 사람 몫(퍽=잡음+낮은 쿵, 탁=짧은 높은 잡음, 챙=높은 네모파 둘, 슝=오르는 네모파, 쮸웅=길게 오르는 네모파, 쾅=잡음+낮은 내려가는 삼각파, 땡=삼각파 종소리, 쿵=낮은 내려가는 삼각파, 턱=중간 쿵).
- [ ] Step 4: 통과 확인 후 커밋 `feat(ministry-fighter): 효과음 합성·판 사건·무대 곡 절반 크기`.

### Task 4: 앱 재생(`sound.Effects`)과 창 연결

**Files:**
- Modify: `ministry_fighter/sound.py`(`SFX_VOLUME = VOLUME`, `class Effects`)
- Modify: `ministry_fighter/window.py`(`self.effects`, `_refresh`에서 `_play_effects()`, 숨김·닫기 `stop`, `_end_music`에서 `close`)
- Test: `tests/test_ministry_fighter_sound.py`, `tests/test_ministry_fighter_window.py`

**Interfaces:**
- Consumes: `sfx.render_all`, `sfx.PRIORITY`, `sfx.seconds`, `Game.take_sounds`, `Progress.sfx`.
- Produces: `Effects(player_factory=None, *, executor=None, clock=time.monotonic)`, `.start() -> None`(작업 스레드에서 모두 굽기), `.play(names, *, enabled: bool, audible: bool) -> None`, `.stop()`, `.close()`, 보기 `.playing: str | None`, `.off: bool`, `.ready: bool`.

- [ ] Step 1: 시험 — `test_effects_play_the_loudest_sound`, `test_effects_lower_priority_waits_for_a_louder_sound`(가짜 시계: crash 뒤 바로 hit_light → 안 틂, 길이 지나면 틂, 같은 우선은 끊고 틂), `test_effects_off_or_unheard_plays_nothing`(enabled False → 장치 닫힘·안 틂, audible False → 안 틂), `test_effects_device_error_turns_off_until_toggled`(SoundError 한 번 기록·off, enabled False 한 번 뒤 다시 시도), `test_effects_without_numpy_stay_off`, `test_effects_bake_even_when_sound_is_off`(start 뒤 ready), 창: `test_window_plays_effects_from_the_fight`(가짜 player, 판 사건 → play 호출), `test_window_hide_stops_effects`, `test_window_shutdown_closes_effects`.
- [ ] Step 2: 실패 확인.
- [ ] Step 3: 구현. 고르는 규칙: `top = max(names, key=PRIORITY)`(같으면 앞), 울리는 소리가 있고 `clock() < until`이고 그 우선이 `top`보다 높으면 건너뛴다. 오류 기록은 `app_error` 로거, 문구 접두 `정부대전 효과음:`.
- [ ] Step 4: 통과 확인 후 커밋 `feat(ministry-fighter): 앱 효과음 재생(두 번째 소리 장치)`.

### Task 5: 웹 체험판(추적하지 않는 도구)

**Files (output/design/ministry-fighter-20261113/web/, 저장소 밖):**
- `music_web.py`: 곡 크기 `sound.volume_for(stem)`(도장에 포함), 효과음 `music/sfx_<이름>.wav`(`sfx.render(name, sound.SFX_VOLUME)`, 도장 = sfx.py 내용 + 설정), 목록 `music/manifest.json`의 `"sfx"` 칸, 남은 WAV 지우기.
- `build_web.py`: `music_manifest()`는 곡만, `sfx_manifest() -> dict | None`({이름: url}), 한 장 확인판은 `/*__SFX__*/`도 None.
- `build_artifact.py`: `/*__SFX__*/` 바꾸기, WAV 올리기.
- `glue.py`: `_music()`에 `"sfx": GAME.progress.sfx`, 두 snapshot에 `"sounds": GAME.take_sounds()`.
- `template.html`: `const SFX = /*__SFX__*/;`, `refresh`에서 `playSounds(state.sounds, state.music)`(소리 장치 같은 것, 처음 한 번 모두 받아 푼다, 한 번에 같은 이름은 한 번).

- [ ] Step 1: `rebuild_local.sh` 실행 → touch 시험·굽기·묶기 통과, 무대 곡 여섯·WAV 열 개가 새로 구워짐.
- [ ] Step 2: 로컬 미리보기에서 설정 화면·멈춤 설정·대전 중 콘솔 오류 없음, `state.sounds`가 겨룰 때 들어옴.

### Task 6: 계약·기록·검사·체험판 올리기

- [ ] `docs/MINISTRY_FIGHTER.md`(저장 키 `sfx`, 음악 절: 멈춤 메뉴 `설정`·무대 곡 절반, 효과음 절 새로), `docs/agent-guides/MINISTRY_FIGHTER.md` 한 줄, 작업 기록 `docs/work/2026-11-13-ministry-fighter.md` 절.
- [ ] `tools/verify.py quick --tests` 바꾼 시험 파일들 → 통과 실행 ID 기록.
- [ ] 아티팩트 HHk9hpZL8wfRM6jdG3y2CP 18판(페이지 + 바뀐 곡 여섯 + WAV 열).
- [ ] 기록 커밋.

"""「정부대전」 개발 도구: 시트 굽기, 동작 모음·대전 녹화, 미리보기."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from tools import dev_ministry_fighter_bake as bake
from tools import dev_ministry_fighter_balance as balance
from tools import dev_ministry_fighter_reel as reel

ROOT = Path(__file__).resolve().parent.parent
SPRITES = ROOT / "ministry_fighter" / "data" / "2026" / "sprites"


def test_committed_sheet_is_what_the_art_sources_bake(qapp, capsys):
    assert bake.main(["--check"]) == 0, capsys.readouterr().out


def test_check_reports_a_stale_sheet(qapp, tmp_path, capsys):
    folder = tmp_path / "sprites"
    shutil.copytree(SPRITES, folder)
    manifest = json.loads((folder / "climate.json").read_text(encoding="utf-8"))
    manifest["animations"]["idle"] = manifest["animations"]["idle"][:-1]
    (folder / "climate.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert bake.main(["--check", "--out", str(folder)]) == 1
    assert "climate" in capsys.readouterr().out


@pytest.fixture(scope="module")
def baked_sprites(qapp, tmp_path_factory):
    """도트 시트를 한 번 구운 폴더. 굽기 한 번이 약 17초라 읽기만 하는 시험이 나눠 쓴다(2026-11-29 full 줄이기).
    이 폴더를 고치는 시험은 쓰지 않는다(test_check_reports_a_stale_sheet는 따로 복사한다)."""
    folder = tmp_path_factory.mktemp("baked") / "sprites"
    assert bake.main(["--out", str(folder)]) == 0
    before = _digests(folder)
    yield folder
    assert _digests(folder) == before, "나눠 쓰는 구운 폴더를 어떤 시험이 고쳤다(그 시험은 따로 복사해 써야 한다)"
    shutil.rmtree(folder.parent, ignore_errors=True)     # --basetemp를 주는 실행에서는 pytest가 지우지 않는다


def _digests(folder):
    import hashlib
    return {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob("*")) if path.is_file()}


def test_bake_writes_png_and_manifest(baked_sprites):
    folder = baked_sprites
    manifest = json.loads((folder / "climate.json").read_text(encoding="utf-8"))
    assert manifest["cell"] and manifest["origin"] and manifest["animations"]["idle"]
    assert (folder / "climate.png").is_file()
    assert bake.main(["--check", "--out", str(folder)]) == 0           # 다시 구워 대조한다(독립 재생성)


def test_bake_also_writes_the_effects_sheet(baked_sprites):
    folder = baked_sprites
    assert (folder / "effects.png").is_file()
    assert json.loads((folder / "effects.json").read_text(encoding="utf-8"))["animations"]["hit_star"]


def test_reel_sheet_writes_a_labelled_overview_and_frames_without_ffmpeg(qapp, tmp_path):
    assert reel.main(["--sheet", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "moves.png").is_file()
    frames = sorted((tmp_path / "moves_frames").glob("*.png"))
    assert len(frames) > 100                                  # 동작마다 두 번씩
    assert not list(tmp_path.glob("*.mp4"))                   # ffmpeg를 주지 않으면 장만 남긴다


def test_launch_reel_writes_frames_for_each_fighter(qapp, tmp_path):
    """올려치기 모음 영상(콤보 둘째 묶음): 캐릭터마다 이름 띠 장 + 보기 콤보를 두 틱마다 한 장(실제 게임 그림)."""
    from tools import dev_ministry_fighter_combo as combo
    folder = reel.write_launch(("climate", "labor"), tmp_path, zoom=1)
    expected = sum(reel.LAUNCH_BAND + len(combo.script(who)) // reel.MATCH_EVERY for who in ("climate", "labor"))
    assert folder == tmp_path / "launch_frames" and len(list(folder.glob("*.png"))) == expected


def test_reel_lineup_puts_new_looks_beside_the_references(qapp, tmp_path):
    """4단계 겉모습 승인 영상: 기준 둘 + 새 넷이 3칸씩 두 줄, 폭 1,600 이하, 동작 순서대로 장이 나온다."""
    from PySide6.QtGui import QImage
    assert reel.main(["--lineup", "budget,finance,foreign,culture", "--out", str(tmp_path)]) == 0
    frames = sorted((tmp_path / "lineup_frames").glob("*.png"))
    first = QImage(str(frames[0]))
    assert first.width() <= 1600 and first.height() > first.width() // 3
    assert first.width() % 2 == 0 and first.height() % 2 == 0          # MP4(yuv420p)로 묶을 수 있다
    assert len(frames) > 100                                  # 공통 동작 열두 가지를 차례로
    assert not list(tmp_path.glob("*.mp4"))                   # ffmpeg를 주지 않으면 장만 남긴다


def test_lineup_pages_loop_some_moves_and_hold_the_rest():
    counts = {"a": {name: 3 for name, _label, _loops in reel.LINEUP_STEPS},
              "b": {name: 5 for name, _label, _loops in reel.LINEUP_STEPS}}
    pages = reel.lineup_pages(counts)
    idle = [pick for _label, pick in pages if pick["a"][0] == "idle"]
    assert len(idle) == 5 * 2 + reel.LINEUP_HOLD                    # 긴 쪽 × 두 번 + 서 있는 장
    assert [pick["a"] for pick in idle[:6]] == [("idle", index) for index in (0, 1, 2, 0, 1, 2)]   # 서기는 되풀이한다
    hits = [pick for _label, pick in pages if pick["a"][0] == "hit_high"]
    assert [pick["a"][1] for pick in hits] == [0, 1, 2, 2, 2, 2, 2, 2, 2]   # 맞기는 마지막 장에서 선다


def test_reel_match_can_record_two_computers(qapp, tmp_path):
    """--cpu: 대본 대신 컴퓨터 둘이 겨루는 한 판을 녹화한다(캐릭터와 씨앗을 고른다)."""
    assert reel.main(["--match", "--cpu", "normal", "--left", "defense", "--right", "climate", "--seed", "3",
                      "--seconds", "2", "--out", str(tmp_path)]) == 0
    assert len(sorted((tmp_path / "match_frames").glob("*.png"))) == 2 * reel.FIGHT_FPS     # 초당 24장(48틱 실시간)


def test_reel_labels_come_from_the_character_data():
    """동작 모음 영상의 이름표는 캐릭터 자료에서 온다(두 캐릭터 모두 필살기 그림 이름이 super다)."""
    defense, climate = reel.labels_for("defense"), reel.labels_for("climate")
    assert (defense["super"], climate["super"]) == ("필살기: 마지막 구호는 생략", "필살기: 탄소중립 2050")
    assert (defense["special_axe"], climate["special_breeze"]) == ("특수기: 철통 경계", "특수기: 바람도 출근한다")
    assert (defense["stand_main_light"], climate["stand_main_light"]) == ("서서 손 약", "서서 장비 약")
    assert defense["idle"] == "서기" and defense["intro"] == "등장"
    boss = reel.labels_for("boss_budget")                               # 명단 밖 보스도 찾는다(진화 보스 과제 6)
    assert (boss["super"], boss["special_review"]) == ("필살기: 나라 살림", "특수기: 꼼꼼한 검토")


def test_reel_reports_a_missing_ffmpeg(qapp, tmp_path, capsys):
    assert reel.main(["--sheet", "--out", str(tmp_path), "--ffmpeg", str(tmp_path / "none.exe")]) == 1
    assert "ffmpeg" in capsys.readouterr().out


def test_reel_match_records_a_scripted_fight(qapp, tmp_path):
    assert reel.main(["--match", "--seconds", "4", "--out", str(tmp_path)]) == 0
    frames = sorted((tmp_path / "match_frames").glob("*.png"))
    assert len(frames) == 4 * reel.FIGHT_FPS                   # 초당 24장(겨루는 화면 48틱 실시간, 2026-11-18)
    from PySide6.QtGui import QImage
    image = QImage(str(frames[-1]))
    assert (image.width(), image.height()) == (224 * 4, 126 * 4)
    assert not list(tmp_path.glob("*.mp4"))


def test_match_script_shows_every_control_and_ends_the_round(qapp):
    """대전 녹화의 대본이 조작 확장의 동작을 모두 한 번씩 보이고 판을 끝까지 겨룬다(그림 없이 규칙만 돌려 본다)."""
    src = str(ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from ministry_fighter import content
    from ministry_fighter.controllers import Dummy
    from ministry_fighter.match import Match

    climate = content.load_edition(content.data_folder()).characters["climate"]
    match, opponent, seen = Match(climate, climate), [Dummy("stand")], set()

    def step(frame, ticks: int = 1) -> None:
        for _ in range(ticks):
            match.step(frame, opponent[0].frame(match, 1))
            me = match.fighters[0]
            seen.add(me.state)
            if me.move is not None:
                seen.add(me.move.name)

    reel.play_script(match, opponent, step)
    assert set(content.NORMALS) <= seen
    assert {"run", "backstep", "block_stand", "throw_toss", "special_breeze_light", "special_spin_light",
            "special_breeze_ex", "special_spin_ex", "special_rise_ex", "super"} <= seen
    assert (match.phase, match.result) == ("over", "left")


def test_reel_needs_something_to_do(qapp, tmp_path, capsys):
    assert reel.main(["--out", str(tmp_path)]) == 2
    assert "--sheet" in capsys.readouterr().out


def test_preview_tool_uses_synthetic_appdata(tmp_path):
    """바깥 LOCALAPPDATA가 실제 AppData여도 미리보기는 output/harness 합성 폴더만 본다."""
    sentinel = tmp_path / "real-appdata"
    sentinel.mkdir()
    env = {**os.environ, "LOCALAPPDATA": str(sentinel), "PYTHONIOENCODING": "utf-8"}
    env.pop("CLIMATENOTE_TEST_APPDATA", None)
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--opponent", "attack", "--show-input", "--check-only"],
                          cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    run_dir = Path(report["run_dir"]).resolve()
    try:
        assert run_dir.parent == (ROOT / "output" / "harness").resolve()
        assert Path(report["app_dir"]).resolve() == run_dir / "appdata" / "MyDesktopCalendar"
        assert (report["opponent"], report["show_input"]) == ("attack", True)
        assert list(sentinel.iterdir()) == [], "바깥 LOCALAPPDATA에는 아무것도 만들지 않는다"
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


@pytest.mark.parametrize("start", ["title", "match"])
def test_preview_tool_reports_start_and_a_synthetic_save_folder(start):
    """미리보기는 기본으로 제목에서 시작하고(--start match는 1대1), 저장 폴더는 합성 앱 데이터 폴더 안이다."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--start", start, "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    run_dir = Path(report["run_dir"]).resolve()
    try:
        assert report["start"] == start
        assert Path(report["save_folder"]).resolve() == Path(report["app_dir"]).resolve() / "ministry_fighter"
        assert run_dir in Path(report["save_folder"]).resolve().parents
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


def test_preview_tool_starts_like_the_shipped_window_by_default():
    """기본은 배포 창처럼 오프닝부터(오프닝 설계 7.1), title은 오프닝 없이 제목, match는 1대1, ending은 엔딩."""
    from tools import dev_ministry_fighter_preview as preview
    assert preview.build_parser().parse_args([]).start == "opening"
    assert preview.STARTS == ("opening", "title", "match", "ending")


def test_preview_tool_rejects_an_unknown_opponent():
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--opponent", "fly", "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 2


def test_preview_tool_reports_the_chosen_characters():
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--player", "defense", "--rival", "climate", "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    try:
        assert (report["player"], report["rival"]) == ("defense", "climate")
    finally:
        shutil.rmtree(Path(report["run_dir"]), ignore_errors=True)


def test_preview_tool_rejects_an_unknown_character():
    before = set((ROOT / "output" / "harness").glob("*")) if (ROOT / "output" / "harness").is_dir() else set()
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--player", "nobody", "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 2 and "명단에 없는 캐릭터: nobody" in done.stdout
    assert set((ROOT / "output" / "harness").glob("*")) <= before          # 합성 폴더를 남기지 않는다


# ── 4단계: 늘어난 명단 ──

def test_preview_tool_accepts_any_character_of_the_roster():
    """미리보기는 명단에 오른 캐릭터면 무엇이든 받는다(첫 묶음의 기획예산처·재정경제부)."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--player", "budget", "--rival", "finance", "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stdout + done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    try:
        assert (report["player"], report["rival"]) == ("budget", "finance")
    finally:
        shutil.rmtree(Path(report["run_dir"]), ignore_errors=True)


def _with_copy(monkeypatch):
    """기후부·국방부와 국방부 사본(copy) 셋만 든 판을 균형 도구에 넣는다."""
    from dataclasses import replace
    real = balance.edition()
    copy = replace(real.characters["defense"], id="copy", short_name="사본")
    characters = {"climate": real.characters["climate"], "defense": real.characters["defense"], "copy": copy}
    monkeypatch.setattr(balance, "_edition", replace(real, characters=characters))
    return ("climate", "defense", "copy")


def test_balance_win_table_covers_every_pair_of_the_roster(monkeypatch):
    ids = _with_copy(monkeypatch)
    table = balance.win_table("normal", 2, 0, ids)
    assert set(table) == {(a, b) for a in ids for b in ids if a != b}
    assert all(table[(a, b)] + table[(b, a)] <= 2 for a, b in balance._pairs(ids))
    assert balance.roster() == ids and balance.roster(("copy", "climate")) == ("copy", "climate")
    with pytest.raises(ValueError):
        balance.roster(("nobody",))


def test_balance_prints_one_row_per_character_with_a_win_rate(monkeypatch, capsys):
    ids = _with_copy(monkeypatch)
    monkeypatch.setattr(balance, "masher_wins_by_cpu", lambda level, matches, seed, final=False, ids=None, indices=None:
                        {name: 1 for name in ids})
    monkeypatch.setattr(balance, "win_table", lambda level, matches, seed, ids, pairs=None:
                        {(a, b): (2 if (a, b) == ("climate", "copy") else 1) for a in ids for b in ids if a != b})
    monkeypatch.setattr(balance, "round_lengths", lambda level, matches, seed, ids: (50.0, 0, 0))
    assert balance.main(["--only", "climate,defense,copy", "--matches", "2"]) == 0
    out = capsys.readouterr().out
    rows = [line for line in out.splitlines() if line.strip().endswith("%")]
    assert len(rows) == 3 and rows[0].split()[0] == "기후부" and rows[0].endswith("75%")    # (2+1) / 4
    assert balance.main(["--only", "nobody"]) == 2


def test_reel_tour_records_the_menus_and_the_fight(qapp, tmp_path):
    """--tour: 제목 → 팀 짜기 → 대진 소개 → 겨루기를 정해 둔 키로 지나가며 게임 창과 같은 그림으로 장을 쓴다."""
    assert reel.main(["--tour", "--seconds", "2", "--out", str(tmp_path)]) == 0
    frames = sorted((tmp_path / "tour_frames").glob("*.png"))
    assert len(frames) == 2 * reel.MATCH_FPS
    from PySide6.QtGui import QImage
    image = QImage(str(frames[0]))
    assert (image.width(), image.height()) == (224 * reel.MATCH_ZOOM, 126 * reel.MATCH_ZOOM)


@pytest.mark.parametrize("mode, phase, fought, clip, kept", [
    ("title", None, 0, 3, True), ("versus", None, 0, 3, True), ("result", "over", 0, 3, True),
    ("fight", "intro", 0, 3, True), ("fight", "fight", 180, 3, True), ("fight", "fight", 181, 3, False),
    ("fight", "over", 9999, 3, True), ("fight", "fight", 9999, None, True)])
def test_reel_tour_clip_keeps_the_start_and_end_of_each_round(mode, phase, fought, clip, kept):
    """--clip N: 판마다 겨루는 장면은 처음 N초만, 등장·판 끝·메뉴 화면은 모두 담는다."""
    assert reel.tour_keeps(mode, phase, fought, clip) is kept


def test_balance_tool_estimates_a_tournament(capsys, monkeypatch):
    from tools import dev_ministry_fighter_balance as balance
    run = balance.tournament_minutes(1)[0]                  # 실제로 한 번 치른다(명단 전체)
    assert run.team == ("climate", "defense", "budget")     # 명단 순서와 무관하게 이름으로 고른 팀(5단계 ① 과제 1)
    assert run.finished and run.minutes > 5 and 5 <= run.bouts < balance.TOURNAMENT_BOUT_LIMIT
    assert len(run.by_stage) == 4 + len(balance.edition().bosses) and sum(run.by_stage) == run.bouts
    assert all(run.by_stage)
    monkeypatch.setattr(balance, "tournament_minutes", lambda count, seed=0, ids=None: [run] * count)
    assert balance.main(["--tournament", "1"]) == 0
    out = capsys.readouterr().out
    assert "④ 대회 1번" in out and f"평균 {run.minutes:.1f}분" in out and f"겨루기 평균 {run.bouts:.1f}번" in out
    assert "끝내지 못함 0번" in out and "단계별 겨루기 평균" in out
    assert "①" not in out                                   # 대회 어림만 찍는다


def test_the_tournament_estimate_reports_runs_that_did_not_finish(capsys, monkeypatch):
    """겨루기 상한에 닿아 우승하지 못한 대회는 끝난 시간처럼 찍지 않는다(최종 검토 #2)."""
    from tools import dev_ministry_fighter_balance as balance
    monkeypatch.setattr(balance, "TOURNAMENT_BOUT_LIMIT", 1)
    capped = balance.tournament_minutes(1)[0]
    assert (capped.finished, capped.bouts, sum(capped.by_stage)) == (False, 1, 1)
    done = balance.TournamentRun(30.0, 6, True, (2, 1, 1, 1, 1))
    monkeypatch.setattr(balance, "tournament_minutes", lambda count, seed=0, ids=None: [done, capped])
    assert balance.main(["--tournament", "2"]) == 0
    out = capsys.readouterr().out
    assert "끝내지 못함 1번" in out and "평균 30.0분" in out                # 끝낸 대회만으로 시간을 낸다


def test_balance_tool_plays_bouts_against_the_final_team(monkeypatch):
    """결승 보정의 세기: 내 쪽 대역이 보통 컴퓨터 팀과 3대3 겨루기를 치른다. final이면 상대만 결승 팀 컴퓨터다."""
    from ministry_fighter import cpu
    from tools import dev_ministry_fighter_balance as balance
    made = []

    class Recorded(cpu.Cpu):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            made.append((self.level, self.final))

    monkeypatch.setattr(cpu, "Cpu", Recorded)
    assert balance.bout_wins("hard", 1, final=True) == 1              # 실제로 한 겨루기를 치른다
    assert made == [("hard", False), ("normal", True)]
    made.clear()
    assert balance.bout_wins("masher", 1) in (0, 1)
    assert made == [("normal", False)]                                  # 아무 단추 대역은 컴퓨터가 아니다


def test_balance_tool_plays_three_against_a_boss(monkeypatch):
    """보스 세기(진화 보스 과제 6): 내 팀 셋 대 보스 하나(3:1). 보스는 결승 보정 컴퓨터이고 판을 이겨도 체력을 되찾지 않는다."""
    from ministry_fighter import cpu, team
    from tools import dev_ministry_fighter_balance as balance
    made, bouts = [], []

    class Recorded(cpu.Cpu):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            made.append((self.level, self.final))

    class Seen(team.TeamBout):
        def __init__(self, characters, teams, **kwargs):
            super().__init__(characters, teams, **kwargs)
            bouts.append((teams, kwargs.get("recover")))

    monkeypatch.setattr(cpu, "Cpu", Recorded)
    monkeypatch.setattr(team, "TeamBout", Seen)
    assert balance.bout_wins("hard", 1, boss="boss_finance") in (0, 1)
    assert made == [("hard", False), ("normal", True)]
    assert bouts == [((balance.MY_TEAM, ("boss_finance",)), (True, False))]


def test_balance_tool_prints_bout_wins_against_the_final(capsys, monkeypatch):
    from tools import dev_ministry_fighter_balance as balance
    calls = []

    def bout_wins(stand_in, bouts, seed=0, *, final=False, boss=None, level="normal"):
        calls.append((stand_in, bouts, boss))
        return {None: 9, "boss_finance": 5, "boss_budget": 3}[boss]

    monkeypatch.setattr(balance, "bout_wins", bout_wins)
    assert balance.main(["--finals", "40"]) == 0
    out = capsys.readouterr().out
    assert "⑤ 겨루기 40번" in out and "보통 상대 9 · 중간 보스 5 · 최종 보스 3" in out   # 결승 보정은 보스에게 옮겼다
    assert sorted(calls, key=str) == sorted([(who, 40, boss) for who in ("masher", "normal")
                                             for boss in (None, "boss_finance", "boss_budget")], key=str)
    assert "①" not in out and "④" not in out                           # 결승 세기만 찍는다


def test_balance_tool_prints_three_tables(capsys):
    from tools import dev_ministry_fighter_balance as balance
    assert balance.main(["--matches", "2"]) == 0
    out = capsys.readouterr().out
    assert "① 아무 단추나 누르는 사람 대 컴퓨터(2판" in out and "쉬움 결승" in out and "어려움" in out
    assert "② 보통 컴퓨터끼리 승수표(짝마다 2판" in out and "기후부" in out and "국방부" in out
    assert "③ 보통 컴퓨터끼리 한 판 길이(2판" in out and "초" in out


def test_preview_tool_reports_a_cpu_opponent_and_its_level():
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--opponent", "cpu", "--level", "hard", "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    try:
        assert (report["opponent"], report["level"]) == ("cpu", "hard")
    finally:
        shutil.rmtree(Path(report["run_dir"]), ignore_errors=True)


def test_masher_faces_each_computer_with_every_other_character(monkeypatch):
    """대역은 컴퓨터 캐릭터마다 다른 캐릭터를 모두 돌아가며 맡고, 짝마다 자리도 반씩이다(최종 검토 I4: 늘 명단의 바로 앞
    캐릭터를 맡아 그 짝과 씨앗 넷에만 맞춘 균형이 됐다. 대역을 돌리면 기획처 63%·외교부 22%였다)."""
    from tools import dev_ministry_fighter_balance as balance
    seen = []

    def fake_play(left, right, left_id, right_id, **_):
        if isinstance(left, balance.Masher):
            seen.append((right_id, left_id, "left"))              # (컴퓨터, 대역이 맡은 캐릭터, 대역 자리)
        else:
            seen.append((left_id, right_id, "right"))
        return "draw"

    monkeypatch.setattr(balance, "play", fake_play)
    ids = ("climate", "defense", "budget", "finance", "foreign", "culture")
    balance.masher_wins_by_cpu("normal", 10 * len(ids), 0, ids=ids)
    for computer in ids:
        faced = [(masher, side) for who, masher, side in seen if who == computer]
        assert len(faced) == 10 and {masher for masher, _ in faced} == set(ids) - {computer}, (computer, faced)
        for masher in set(ids) - {computer}:
            assert sorted(side for name, side in faced if name == masher) == ["left", "right"], (computer, masher)


# ── 4단계 2묶음 과제 3: 균형 도구의 씨앗 묶음·병렬 실행 ──

def test_parse_seeds():
    assert balance.parse_seeds("0-3") == (0, 1, 2, 3)
    assert balance.parse_seeds("4,6") == (4, 6)
    assert balance.parse_seeds("0-1,5") == (0, 1, 5)
    for bad in ("", "3-1", "-1", "a"):
        with pytest.raises(ValueError):
            balance.parse_seeds(bad)


def test_seed_sets_add_up():
    """씨앗 묶음의 표는 씨앗마다 잰 표의 합이다(시험 씨앗 0~3·확인 씨앗 4~7을 도구 한 줄로 잰다)."""
    pair = ("climate", "defense")
    one, two = (balance.win_table("normal", 2, seed, pair) for seed in (0, 1))
    assert balance.win_tables("normal", 2, (0, 1), ids=pair) == {key: one[key] + two[key] for key in one}
    first, second = (balance.masher_wins_by_cpu("normal", 4, seed, ids=pair) for seed in (0, 1))
    assert balance.masher_table("normal", 4, (0, 1), ids=pair) == {key: first[key] + second[key] for key in first}


def test_jobs_give_the_same_numbers():
    pair = ("climate", "defense")
    assert (balance.win_tables("normal", 2, (0, 1), ids=pair, jobs=2)
            == balance.win_tables("normal", 2, (0, 1), ids=pair, jobs=1))


def test_finer_jobs_give_the_same_numbers():
    """씨앗 수보다 많은 프로세스로 판·짝·겨루기 번호 범위를 잘라 돌려도 한 프로세스와 같다(5단계 ① 과제 2: 스무 명 짝
    승률 표가 씨앗 넷으로만 나뉘어 시험당 120초를 넘지 않게). 짝 셋이라 조각 경계가 짝 사이에 걸린다."""
    trio = ("climate", "defense", "budget")
    assert (balance.win_tables("normal", 2, (0, 1), ids=trio, jobs=5)
            == balance.win_tables("normal", 2, (0, 1), ids=trio, jobs=1))
    assert (balance.masher_table("normal", 6, (0, 1), ids=trio, jobs=5)
            == balance.masher_table("normal", 6, (0, 1), ids=trio, jobs=1))
    assert (balance.boss_table("masher", 2, (0, 1), boss="boss_finance", level="easy", jobs=3)
            == sum(balance.bout_wins("masher", 2, seed, boss="boss_finance", level="easy") for seed in (0, 1)))


def test_health_scale_scales_every_fighter():
    """판 길이 후보 '체력 0.8배'는 명단과 보스 모두의 최대 체력만 바꾼다(5단계 ① 과제 4 관문)."""
    plain, smaller = balance.edition(), balance.scaled_edition(0.8)
    assert set(smaller.fighters) == set(plain.fighters)
    for ident, character in plain.fighters.items():
        assert smaller.fighters[ident].stats.health == round(character.stats.health * 0.8)
        assert smaller.fighters[ident].moves == character.moves


def test_conditions_reach_worker_processes():
    """--round-ticks·--health-scale 조건은 나눠 돈 프로세스에도 닿고, 조건을 벗어나면 되돌아간다. 판 시간 1틱이면 모든
    판이 체력 가득으로 시간 끝(비김)이라 아무 단추 대역이 이긴 판이 없다."""
    pair = ("climate", "defense")
    plain = balance.masher_table("normal", 6, (0, 1), ids=pair, jobs=1)
    assert sum(plain.values()) > 0
    with balance.conditions(round_ticks=1):
        assert sum(balance.masher_table("normal", 6, (0, 1), ids=pair, jobs=2).values()) == 0
    assert balance.masher_table("normal", 6, (0, 1), ids=pair, jobs=2) == plain


def test_round_lengths_also_counts_draws():
    seconds, timeouts, draws = balance.round_lengths("normal", 2, 0, ids=("climate", "defense"))
    assert seconds > 0 and 0 <= draws <= timeouts + 2


def test_length_options_reach_the_tournament_estimate(capsys, monkeypatch):
    """--tournament에 --round-ticks·--health-scale을 주면 그 조건으로 재고, 끝나면 조건이 풀린다."""
    from ministry_fighter import match as match_module
    seen = []
    base = balance.edition().fighters["climate"].stats.health

    def fake(count, seed=0, ids=None):
        seen.append((match_module.ROUND_TICKS, balance.edition().fighters["climate"].stats.health))
        return [balance.TournamentRun(30.0, 9, True, (1,) * 7)]

    monkeypatch.setattr(balance, "tournament_minutes", fake)
    game_ticks = match_module.ROUND_TICKS
    assert balance.main(["--tournament", "1", "--round-ticks", "1800", "--health-scale", "0.5"]) == 0
    assert seen == [(1800, round(base * 0.5))]
    assert match_module.ROUND_TICKS == game_ticks and balance.edition().fighters["climate"].stats.health == base


def test_finals_level_option_reaches_the_boss_bouts(capsys, monkeypatch):
    asked = []
    monkeypatch.setattr(balance, "bout_wins", lambda stand_in, bouts, seed=0, **kw: asked.append(kw.get("level")) or 0)
    assert balance.main(["--finals", "1", "--level", "easy"]) == 0
    assert asked and set(asked) == {"easy"}


def test_bad_seed_spec_ends_with_2(capsys):
    assert balance.main(["--seeds", "3-1"]) == 2
    assert "3-1" in capsys.readouterr().out


def test_seed_sets_reach_the_printed_tables(capsys, monkeypatch):
    """표 ①·②는 --seeds의 씨앗을 모두 더해 찍는다(짝마다 판 수 × 씨앗 수를 판 수로 센다)."""
    asked = []
    monkeypatch.setattr(balance, "masher_table", lambda level, matches, seeds, **kw: asked.append(("m", seeds, kw["jobs"]))
                        or {key: 1 for key in kw["ids"]})
    monkeypatch.setattr(balance, "win_tables", lambda level, matches, seeds, **kw: asked.append(("w", seeds, kw["jobs"]))
                        or {(a, b): 1 for a in kw["ids"] for b in kw["ids"] if a != b})
    monkeypatch.setattr(balance, "round_lengths", lambda level, matches, seed, ids: (50.0, 0, 0))
    assert balance.main(["--only", "climate,defense", "--matches", "2", "--seeds", "4-5", "--jobs", "3"]) == 0
    assert asked == [("m", (4, 5), 3)] * 4 + [("w", (4, 5), 3)]
    out = capsys.readouterr().out
    assert "씨앗 4-5" in out and "25%" in out and "50%" not in out   # 1승 / (짝마다 2판 × 씨앗 2)


# ── 몸 다양화 과제 2: 키가 다른 캐릭터를 한 땅 줄에 세운다 ──

def test_the_lineup_stands_different_heights_on_one_ground_line():
    """칸 크기·발 줄이 다른 캐릭터들도 같은 줄의 땅에 발이 닿는다(줄마다 땅 줄이 하나)."""
    cells = {"climate": (77, 50, 49), "tall": (85, 55, 54), "small": (71, 46, 45), "next": (77, 50, 49)}
    width, height, places = reel.lineup_places(cells)
    zoom, columns = reel.LINEUP_ZOOM, reel.LINEUP_COLUMNS
    for seat, (character, (cell_w, cell_h, feet)) in enumerate(cells.items()):
        left, top, ground = places[character]
        assert top + feet * zoom == ground and left + cell_w * zoom <= width and top + cell_h * zoom <= height
        row_mates = [places[other][2] for index, other in enumerate(cells) if index // columns == seat // columns]
        assert len(set(row_mates)) == 1, character
    assert width % 2 == 0 and height % 2 == 0                         # MP4(yuv420p)는 짝수 폭·높이


# ── 몸 다양화 과제 3: 판정 환산 도구(설계 5.1) ──

def _small_character() -> dict:
    """환산할 값과 그대로 둘 값을 모두 가진 작은 합성 자료."""
    return {
        "id": "probe", "stance": "bare",
        "stats": {"health": 300, "walk_forward": 20, "jump_height": 34, "width": 14, "throw_range": 18,
                  "run_speed": 42, "hurt_stand": [-7, 0, 7, 34], "hurt_crouch": [-8, 0, 8, 28], "hurt_air": [-7, 4, 7, 34]},
        "moves": {
            "jab": {"anim": "jab", "ticks": [2, 3], "advance": [[1, 2, 18]],
                    "hits": [{"active": [2, 3], "box": [6, 14, 21, 22], "damage": 5, "guard": "any", "push": 6}]},
            "shot": {"anim": "shot", "ticks": [4, 4], "projectile": {"at": 4, "effect": "breeze", "x": 26, "y": 18,
                                                                     "speed": 32, "box": [-5, -5, 5, 5], "hits": 1,
                                                                     "damage": 8, "life": 150}},
            "stance": {"anim": "stance", "ticks": [2, 14], "counter": {"window": [2, 15], "damage": 6, "toss": "x",
                                                                       "hold": 14}},
        },
    }


def test_scaling_changes_only_body_sizes():
    from tools import dev_ministry_fighter_scale as scale
    original = _small_character()
    grown = scale.scale_character(original, 36, 40)
    assert grown["stats"]["hurt_stand"] == [-8, 0, 8, 38] and grown["stats"]["hurt_crouch"] == [-9, 0, 9, 31]
    assert grown["stats"]["hurt_air"] == [-8, 4, 8, 38]
    assert (grown["stats"]["width"], grown["stats"]["throw_range"]) == (16, 20)
    assert grown["moves"]["jab"]["hits"][0]["box"] == [7, 16, 23, 24] and grown["moves"]["jab"]["advance"] == [[1, 2, 20]]
    shot = grown["moves"]["shot"]["projectile"]
    assert (shot["x"], shot["y"], shot["box"]) == (29, 20, [-6, -6, 6, 6])
    assert (shot["speed"], shot["life"], shot["damage"]) == (32, 150, 8)              # 빠르기·수명·피해는 그대로
    assert grown["moves"]["stance"]["counter"] == original["moves"]["stance"]["counter"]   # 받는 창도 그대로
    for key in ("health", "walk_forward", "jump_height", "run_speed"):
        assert grown["stats"][key] == original["stats"][key], key
    assert original["stats"]["hurt_stand"] == [-7, 0, 7, 34]                        # 받은 자료는 바꾸지 않는다
    shrunk = scale.scale_character(original, 36, 33)
    assert shrunk["stats"]["hurt_stand"] == [-6, 0, 6, 31] and shrunk["stats"]["width"] == 13


def test_scaling_to_the_same_height_changes_nothing():
    from tools import dev_ministry_fighter_scale as scale
    data = json.loads((ROOT / "ministry_fighter" / "data" / "2026" / "characters" / "climate.json").read_text(
        encoding="utf-8"))
    assert scale.scale_character(data, 36, 36) == data


def test_written_file_reads_back_as_the_scaled_data(tmp_path):
    from tools import dev_ministry_fighter_scale as scale
    grown = scale.scale_character(_small_character(), 36, 40)
    path = tmp_path / "probe.json"
    scale.write(path, grown)
    first = path.read_bytes()
    assert json.loads(first.decode("utf-8")) == grown
    scale.write(path, json.loads(first.decode("utf-8")))
    assert path.read_bytes() == first                                                 # 같은 자료면 같은 파일


def test_scale_tool_refuses_an_unknown_character(capsys):
    from tools import dev_ministry_fighter_scale as scale
    assert scale.main(["--character", "nobody", "--from", "36", "--to", "40"]) == 2
    assert "nobody" in capsys.readouterr().out


# ── 몸 다양화 과제 4: 줄 세운 영상에 대기 두 바퀴와 몸짓 도중 끊기는 장면(설계 5.6) ──

def test_the_lineup_shows_idle_and_a_cut_from_the_biggest_gesture():
    counts = {character: {name: 4 for name, _label, _loops in reel.LINEUP_STEPS} for character in ("a", "b")}
    for character in counts:
        counts[character]["idle"] = 16
    pages = reel.lineup_pages(counts, peaks={"a": 9, "b": 0})
    standing = [pick for label, pick in pages if label == "서기"]
    assert len(standing) == 16 * 2 + reel.LINEUP_HOLD               # 대기 두 바퀴 + 서 있는 장
    cut = [pick for label, pick in pages if label == reel.LINEUP_CUT_LABEL]
    a, b = [pick["a"] for pick in cut], [pick["b"] for pick in cut]
    assert a[:10] == [("idle", index) for index in range(10)] and a[10] == ("stand_main_heavy", 0)
    assert b[:2] == [("idle", 0), ("stand_main_heavy", 0)]            # 몸짓이 없으면 곧바로 넘어간다
    assert a[-1] == b[-1] == ("stand_main_heavy", 3)                  # 먼저 끝난 쪽은 마지막 장에서 선다
    labels = [label for label, _pick in pages]
    assert labels.index(reel.LINEUP_CUT_LABEL) == len(standing)       # 서기 바로 뒤



# ── 무대 정리 도구(무대 설계 6절) ──

def _gradient(size: tuple):
    """색이 칸마다 조금씩 다른 그림(팔레트 줄이기를 시험한다)."""
    from PIL import Image
    image = Image.new("RGB", size)
    image.putdata([(x * 255 // size[0], y * 255 // size[1], 128) for y in range(size[1]) for x in range(size[0])])
    return image


def _arena_source(folder: Path, layers: dict, wade=None) -> Path:
    """layers: 파일 이름 → (PIL 그림, speed). 첫 항목이 첫 층."""
    folder.mkdir(parents=True, exist_ok=True)
    spec = {"name": "시험 무대", "layers": []}
    for name, (image, speed) in layers.items():
        image.save(folder / name)
        spec["layers"].append({"files": [name], "speed": speed})
    if wade is not None:
        spec["wade"] = wade
    (folder / "arena_source.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return folder


def _keyed_rectangle(size=(640, 252), box=(60, 120, 180, 200), color=(40, 160, 90)):
    from PIL import Image, ImageDraw
    image = Image.new("RGB", size, (255, 0, 255))
    ImageDraw.Draw(image).rectangle(box, fill=color)
    return image


def test_arena_tool_keys_out_magenta_and_keeps_a_shared_palette(tmp_path):
    """분홍 바탕은 투명, 사각형 칸만 불투명이다. 두 층의 색을 합쳐도 도구의 상한(COLORS) 이하다."""
    from PIL import Image
    from tools import dev_ministry_fighter_arena as arena_tool
    source = _arena_source(tmp_path / "src" / "test", {"sky.png": (_gradient((640, 252)), 100),
                                                      "near.png": (_keyed_rectangle(), 600)})
    folder = arena_tool.build_arena(source, tmp_path / "out")
    assert folder == tmp_path / "out" / "test"
    spec = json.loads((folder / "arena.json").read_text(encoding="utf-8"))
    assert [layer["speed"] for layer in spec["layers"]] == [100, 600]
    sky, near = (Image.open(folder / layer["frames"][0]) for layer in spec["layers"])
    assert sky.size == near.size == (320, 126)
    assert {sky.getpixel((x, y))[3] for x in range(0, 320, 7) for y in range(0, 126, 5)} == {255}
    assert near.getpixel((10, 10))[3] == 0 and near.getpixel((40, 80))[3] == 255     # 사각형 = 원본 (60~180, 120~200)/2
    import numpy as np
    colors = set()
    for image in (sky, near):
        pixels = np.asarray(image)
        colors |= set(map(tuple, pixels[pixels[:, :, 3] == 255][:, :3].tolist()))
    assert len(colors) <= arena_tool.COLORS


def test_arena_tool_drops_the_magenta_fringe(tmp_path):
    """Codex가 분홍 빈자리와 섞어 그린 가장자리(보라빛 화소)도 빈자리다: 남은 칸에 분홍빛(빨강·파랑이 초록보다 60 넘게
    높은 색)이 없다. 연분홍(벚꽃)은 남는다."""
    import numpy as np
    from PIL import Image, ImageDraw
    from tools import dev_ministry_fighter_arena as arena_tool
    near = Image.new("RGB", (640, 252), (255, 0, 255))
    draw = ImageDraw.Draw(near)
    draw.rectangle((40, 80, 200, 200), fill=(170, 60, 180))          # 보라 테두리
    draw.rectangle((52, 92, 188, 188), fill=(60, 150, 70))           # 잎
    draw.rectangle((300, 80, 400, 200), fill=(244, 196, 210))        # 벚꽃 연분홍
    source = _arena_source(tmp_path / "src" / "fringe", {"sky.png": (_gradient((640, 252)), 100), "near.png": (near, 600)})
    folder = arena_tool.build_arena(source, tmp_path / "out")
    spec = json.loads((folder / "arena.json").read_text(encoding="utf-8"))
    pixels = np.asarray(Image.open(folder / spec["layers"][1]["frames"][0])).astype(int)
    opaque = pixels[pixels[:, :, 3] == 255][:, :3]
    assert not np.any(np.minimum(opaque[:, 0], opaque[:, 2]) - opaque[:, 1] > 60)
    assert pixels[70, 175, 3] == 255                                  # 벚꽃 칸(원본 350, 140)은 남는다
    assert pixels[60, 60, 3] == 255 and pixels[45, 21, 3] == 0        # 잎은 남고 테두리 칸은 빈다


def test_arena_tool_extends_the_floor_up_to_close_the_seam(tmp_path):
    """바닥 층(speed 1000)은 위 끝을 2도트 늘려, 앞 층과 바닥 사이 1~2도트 틈으로 뒤 하늘이 비치지 않게 한다."""
    import numpy as np
    from PIL import Image, ImageDraw
    from tools import dev_ministry_fighter_arena as arena_tool
    floor = Image.new("RGB", (640, 252), (255, 0, 255))
    ImageDraw.Draw(floor).rectangle((0, 200, 639, 251), fill=(120, 110, 90))      # 도트 100줄부터
    wall = Image.new("RGB", (640, 252), (255, 0, 255))
    ImageDraw.Draw(wall).rectangle((0, 180, 319, 199), fill=(200, 200, 190))      # 왼쪽 절반만 바닥 바로 위까지 담장
    source = _arena_source(tmp_path / "src" / "seam", {"sky.png": (_gradient((640, 252)), 100),
                                                      "wall.png": (wall, 600), "floor.png": (floor, 1000)})
    folder = arena_tool.build_arena(source, tmp_path / "out")
    spec = json.loads((folder / "arena.json").read_text(encoding="utf-8"))
    pixels = np.asarray(Image.open(folder / spec["layers"][2]["frames"][0]))
    assert pixels[98, 240, 3] == 255 and pixels[97, 240, 3] == 0                  # 빈 틈(오른쪽)은 2도트 채운다
    assert np.array_equal(pixels[98, 240, :3], pixels[100, 240, :3])
    assert pixels[98, 80, 3] == 0 and pixels[99, 80, 3] == 0                      # 담장이 칠한 자리(왼쪽)는 덮지 않는다


def test_arena_tool_crops_to_the_stage_ratio_keeping_the_bottom(tmp_path):
    from PIL import Image, ImageDraw
    from tools import dev_ministry_fighter_arena as arena_tool
    tall = _gradient((640, 400))
    draw = ImageDraw.Draw(tall)
    draw.rectangle((0, 0, 639, 20), fill=(0, 0, 255))
    draw.rectangle((0, 370, 639, 399), fill=(255, 0, 0))
    folder = arena_tool.build_arena(_arena_source(tmp_path / "src" / "tall", {"sky.png": (tall, 100)}), tmp_path / "out")
    image = Image.open(folder / json.loads((folder / "arena.json").read_text(encoding="utf-8"))["layers"][0]["frames"][0])
    assert image.getpixel((160, 125))[:3] == (255, 0, 0)
    assert all(image.getpixel((x, 0))[:3] != (0, 0, 255) for x in range(0, 320, 40))


def test_arena_tool_is_repeatable(tmp_path):
    from tools import dev_ministry_fighter_arena as arena_tool
    source = _arena_source(tmp_path / "src" / "again", {"sky.png": (_gradient((640, 252)), 100),
                                                       "near.png": (_keyed_rectangle(), 600)})
    first = arena_tool.build_arena(source, tmp_path / "one")
    second = arena_tool.build_arena(source, tmp_path / "two")
    names = sorted(path.name for path in first.iterdir())
    assert names == sorted(path.name for path in second.iterdir())
    assert all((first / name).read_bytes() == (second / name).read_bytes() for name in names)


def test_arena_tool_reports_missing_sources(tmp_path, capsys):
    from tools import dev_ministry_fighter_arena as arena_tool
    assert arena_tool.main([str(tmp_path / "nowhere")]) == 2
    assert "nowhere" in capsys.readouterr().out
    source = _arena_source(tmp_path / "src" / "gap", {"sky.png": (_gradient((640, 252)), 100)})
    (source / "sky.png").unlink()
    assert arena_tool.main([str(source), "--out", str(tmp_path / "out")]) == 2
    assert "sky.png" in capsys.readouterr().out



# ── 무대 미리보기·녹화(무대 설계 9절) ──

def test_preview_refuses_an_unknown_arena():
    before = set((ROOT / "output" / "harness").glob("*")) if (ROOT / "output" / "harness").is_dir() else set()
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--arena", "moon", "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 2 and "moon" in done.stdout
    assert set((ROOT / "output" / "harness").glob("*")) <= before


def test_preview_reports_the_arena():
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--arena", "river", "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    try:
        assert report["arena"] == "river"
    finally:
        shutil.rmtree(Path(report["run_dir"]), ignore_errors=True)


def test_arena_reel_pages_cover_every_arena():
    """무대마다 끝에서 끝까지 걷기 4초 + 컴퓨터끼리 6초(초당 MATCH_FPS장), 준 차례대로."""
    pages = reel.arena_pages(("river", "gym"))
    per = 4 * reel.MATCH_FPS + 6 * reel.MATCH_FPS
    assert len(pages) == 2 * per
    assert pages[0] == ("river", "walk", 0) and pages[per - 1] == ("river", "match", 6 * reel.MATCH_FPS - 1)
    assert pages[per] == ("gym", "walk", 0)
    assert [kind for _arena, kind, _index in pages[:per]].count("walk") == 4 * reel.MATCH_FPS


def test_arena_reel_refuses_an_unknown_arena(tmp_path, capsys):
    assert reel.main(["--arenas", "river,moon", "--out", str(tmp_path)]) == 2
    assert "moon" in capsys.readouterr().out



# ── 캐릭터 일러스트(팀 짜기 소개 판, 2026-11-15) ──

def _card_source(tmp_path, noise: bool = False) -> Path:
    """밝은 회색 바탕에 몸(머리 꼭대기 100줄·발바닥 299줄·가운데 200열), 오른쪽으로 뻗은 봉, 윤곽 안 흰 운동화."""
    import numpy as np
    from PIL import Image, ImageDraw
    source = Image.new("RGB", (400, 400), (230, 233, 238))
    draw = ImageDraw.Draw(source)
    draw.rectangle((150, 100, 250, 299), fill=(20, 20, 30))            # 윤곽
    draw.rectangle((155, 105, 245, 294), fill=(40, 140, 130))          # 옷
    draw.rectangle((250, 150, 380, 156), fill=(20, 20, 30))            # 오른쪽으로 뻗은 봉
    draw.rectangle((170, 280, 230, 296), fill=(236, 238, 242))         # 흰 운동화(바탕과 비슷하지만 바깥과 이어지지 않는다)
    if noise:
        pixels = np.asarray(source).astype(np.int16)
        jitter = np.random.default_rng(0).integers(-20, 21, (175, 91, 3))
        pixels[105:280, 155:246] = np.clip(pixels[105:280, 155:246] + jitter, 0, 255)
        source = Image.fromarray(pixels.astype(np.uint8))
    path = tmp_path / ("noisy.png" if noise else "source.png")
    source.save(path)
    return path


def test_art_card_scales_the_body_to_the_battle_height(tmp_path):
    """몸 높이(100~299줄, 200화소)가 dots × px_per_dot(20 × 5 = 100)가 되게 줄이고, 발바닥이 아래 끝이다. 가로는 인물
    (봉까지)만 남긴다(150~380열 → 116화소, 게임이 그림 가운데를 판 가운데에 둔다). 바탕은 투명, 윤곽 안 흰 운동화는 남는다."""
    import numpy as np
    from PIL import Image
    from tools import dev_ministry_fighter_art_card as card
    out = card.make_card(_card_source(tmp_path), tmp_path / "art", "climate", top=100, bottom=299, dots=20,
                         px_per_dot=5)
    assert out == tmp_path / "art" / "climate.png"
    image = np.asarray(Image.open(out).convert("RGBA"))
    assert abs(image.shape[0] - 100) <= 1 and abs(image.shape[1] - 116) <= 1
    assert image[50, 0, 3] == 255                                       # 몸 윤곽이 왼쪽 끝(채운 투명 없음)
    assert image[26, -1, 3] > 128                                       # 봉 끝이 오른쪽 끝에 닿는다
    shoe = image[94, 25]
    assert shoe[3] == 255 and shoe[0] > 200                             # 흰 운동화는 투명이 되지 않는다
    assert image[-1, 25, 3] > 0                                         # 발바닥이 아래 끝


def test_art_card_clears_the_floor_shadow_between_the_feet(tmp_path):
    """발밑 그림자(회색 타원)가 두 다리에 닿아 다리 사이 바탕을 가두어도, 발 근처 띠의 회색 그림자는 바탕처럼 지나가
    다리 사이와 그림자 모두 투명이 된다. 다리(어두운 윤곽)는 그대로다."""
    import numpy as np
    from PIL import Image, ImageDraw
    from tools import dev_ministry_fighter_art_card as card
    source = Image.new("RGB", (400, 400), (230, 233, 238))
    draw = ImageDraw.Draw(source)
    draw.ellipse((90, 285, 310, 315), fill=(150, 152, 166))            # 발밑 그림자(다리 뒤)
    draw.rectangle((120, 150, 280, 200), fill=(20, 20, 30))            # 엉덩이
    draw.rectangle((120, 200, 170, 300), fill=(20, 20, 30))            # 왼다리
    draw.rectangle((230, 200, 280, 300), fill=(20, 20, 30))            # 오른다리
    path = tmp_path / "legs.png"
    source.save(path)
    out = card.make_card(path, tmp_path / "art", "climate", top=150, bottom=300, dots=151, px_per_dot=1)
    image = np.asarray(Image.open(out).convert("RGBA"))
    assert image.shape[:2] == (151, 161)                               # 그림자가 지워져 다리 폭(120~280)만 남는다
    assert image[100, 80, 3] == 0                                      # 다리 사이(200, 250)
    assert image[100, 25, 3] == 255 and image[100, 135, 3] == 255      # 두 다리


def test_art_card_keeps_few_colors(tmp_path):
    from PIL import Image
    from tools import dev_ministry_fighter_art_card as card
    out = card.make_card(_card_source(tmp_path, noise=True), tmp_path / "art", "climate", top=100, bottom=299,
                         dots=20, px_per_dot=5)
    with Image.open(out) as image:
        assert len(image.convert("RGBA").getcolors(1 << 16)) <= 256


def test_art_card_reads_the_measurements_from_the_table(tmp_path, capsys):
    """잰 값을 준 실행이 표에 원본 해시와 함께 적고, 다음 실행은 표에서 읽어 같은 그림을 낸다. 표에 없으면 2."""
    from tools import dev_ministry_fighter_art_card as card
    path, table = _card_source(tmp_path), tmp_path / "table.json"
    common = ["--table", str(table)]
    assert card.main([str(path), "--id", "climate", "--top", "100", "--bottom", "299",
                      "--out", str(tmp_path / "one")] + common) == 0
    saved = json.loads(table.read_text(encoding="utf-8"))["climate"]
    assert (saved["top"], saved["bottom"]) == (100, 299) and len(saved["source"]) == 16
    assert card.main([str(path), "--id", "climate", "--out", str(tmp_path / "two")] + common) == 0
    assert (tmp_path / "one" / "climate.png").read_bytes() == (tmp_path / "two" / "climate.png").read_bytes()
    capsys.readouterr()
    assert card.main([str(path), "--id", "defense", "--out", str(tmp_path / "two")] + common) == 2
    assert "잰 값" in capsys.readouterr().out


def test_art_card_tool_reports_a_missing_source(tmp_path, capsys):
    from tools import dev_ministry_fighter_art_card as card
    assert card.main([str(tmp_path / "none.png"), "--id", "climate", "--out", str(tmp_path), "--top", "1",
                      "--bottom", "2", "--table", str(tmp_path / "table.json")]) == 2
    assert "none.png" in capsys.readouterr().out
    assert not (tmp_path / "table.json").exists()


def test_select_art_table_covers_the_roster():
    """잰 값 표가 명단 모두를 덮고(일러스트를 다시 만들 수 있게) 항목마다 원본 해시·머리 꼭대기 < 발바닥.
    명단에 아직 없는 대표 일러스트도 표에 있다(오프닝, test_canon_art_table_has_dots_for_characters_without_a_sheet)."""
    from ministry_fighter import content
    from tools import dev_ministry_fighter_art_card as card
    table = json.loads(card.TABLE.read_text(encoding="utf-8"))
    assert set(content.load_edition(content.data_folder()).characters) <= set(table)
    for ident, entry in table.items():
        assert len(entry["source"]) == 16 and 0 <= entry["top"] < entry["bottom"], ident


def test_select_reel_writes_a_contact_sheet(qapp, tmp_path):
    """선택 화면 모아 보기: 캐릭터마다 오른쪽 판(PANEL_W 폭)을 잘라 가로로 붙인 select.png와 영상용 장."""
    from PySide6.QtGui import QImage
    from ministry_fighter import screens
    frames = reel.write_select(("climate", "defense"), tmp_path, k=1)
    sheet = QImage(str(tmp_path / "select.png"))
    assert not sheet.isNull() and sheet.width() == 2 * screens.PANEL_W and sheet.height() == screens.VIEW_H
    assert frames == tmp_path / "select_frames" and len(list(frames.glob("*.png"))) >= 2


def test_art_card_refuses_a_redrawn_source_with_old_measurements(tmp_path, capsys):
    """표의 잰 값은 그 원본(해시가 같은 것)에만 쓴다: 다시 그린 원본이면 2로 멈추고 아무것도 쓰지 않는다(최종 검토 중요 2)."""
    from tools import dev_ministry_fighter_art_card as card
    table = tmp_path / "table.json"
    assert card.main([str(_card_source(tmp_path)), "--id", "climate", "--top", "100", "--bottom", "299",
                      "--out", str(tmp_path / "one"), "--table", str(table)]) == 0
    capsys.readouterr()
    redrawn = _card_source(tmp_path, noise=True)
    assert card.main([str(redrawn), "--id", "climate", "--out", str(tmp_path / "two"), "--table", str(table)]) == 2
    assert "원본이 표와 다릅니다" in capsys.readouterr().out
    assert not (tmp_path / "two" / "climate.png").exists()


def test_art_card_needs_both_measurements(tmp_path, capsys):
    """--top만 주면 표의 값으로 몰래 넘어가지 않고 2로 멈춘다(최종 검토 중요 2)."""
    from tools import dev_ministry_fighter_art_card as card
    path, table = _card_source(tmp_path), tmp_path / "table.json"
    assert card.main([str(path), "--id", "climate", "--top", "100", "--bottom", "299", "--out", str(tmp_path / "one"),
                      "--table", str(table)]) == 0
    capsys.readouterr()
    assert card.main([str(path), "--id", "climate", "--top", "120", "--out", str(tmp_path / "two"),
                      "--table", str(table)]) == 2
    assert "함께" in capsys.readouterr().out and not (tmp_path / "two" / "climate.png").exists()


def test_committed_select_arts_keep_the_battle_scale():
    """커밋된 일러스트 높이는 몸(대전 칸 수 × ART_PX_PER_DOT)보다 작지 않고 그 1.35배를 넘지 않는다(머리 위 장식·든 장비 몫).
    옛 잰 값이 다시 그린 원본에 쓰이면 어긋난다."""
    from PIL import Image
    from ministry_fighter import content
    from ministry_fighter.view_math import ART_PX_PER_DOT
    from tools.ministry_fighter_art import sheet
    for ident, character in content.load_edition(content.data_folder()).characters.items():
        body = sheet.CHARACTERS[ident].dots * ART_PX_PER_DOT
        with Image.open(character.art) as image:
            assert body - 1 <= image.height <= body * 1.35, (ident, image.height, body)


# ── 대표 일러스트 스무 장(오프닝, 2026-11-15) ──
CANON = ROOT / "tools" / "ministry_fighter_art" / "reference"
BOSSES = ("boss_budget", "boss_finance")   # 진화 보스 대표 그림(숨은 캐릭터, 명단·선택 화면 밖, README '진화 보스 두 장')


def _roster_canon() -> list[str]:
    """대표 그림 폴더의 스무 명 식별자(모음 그림 roster와 진화 보스 boss_*는 뺀다)."""
    return sorted(path.stem for path in CANON.glob("*.png")
                  if path.stem != "roster" and not path.stem.startswith("boss_"))


def test_evolved_boss_references_are_the_two_bosses():
    """진화 보스 대표 그림은 재경부·기획처 둘뿐이고 다른 대표 그림과 같은 768 정사각이다."""
    from PIL import Image
    assert sorted(path.stem for path in CANON.glob("boss_*.png")) == list(BOSSES)
    for ident in BOSSES:
        with Image.open(CANON / f"{ident}.png") as image:
            assert image.size == (768, 768), ident


def test_art_card_takes_dots_for_a_character_without_a_sheet(tmp_path):
    """대전 도트가 아직 없는 캐릭터는 --dots로 키를 준다. 표에 dots를 적고, 다음 실행은 표의 dots로 같은 그림을 낸다."""
    from PIL import Image
    from tools import dev_ministry_fighter_art_card as card
    from ministry_fighter.view_math import ART_PX_PER_DOT
    source, table = _card_source(tmp_path), tmp_path / "t.json"
    assert card.main([str(source), "--id", "land", "--top", "100", "--bottom", "299", "--dots", "20",
                      "--out", str(tmp_path / "art"), "--table", str(table)]) == 0
    assert json.loads(table.read_text(encoding="utf-8"))["land"]["dots"] == 20
    with Image.open(tmp_path / "art" / "land.png") as made:
        assert abs(made.height - 20 * ART_PX_PER_DOT) <= 1
    assert card.main([str(source), "--id", "land", "--out", str(tmp_path / "again"), "--table", str(table)]) == 0
    assert (tmp_path / "art" / "land.png").read_bytes() == (tmp_path / "again" / "land.png").read_bytes()


def test_twenty_canon_illustrations_are_in_the_game_data():
    """대표 일러스트 스무 명 모두 게임 자료에 일러스트가 있다(오프닝 출전 선수·단체 그림, 명단에 아직 없는 열 명 포함)."""
    from ministry_fighter import content
    art = ROOT / "ministry_fighter" / "data" / "2026" / "art"
    canon = _roster_canon()
    assert len(canon) == 20
    assert sorted(path.stem for path in art.glob("*.png")) == sorted(canon + list(BOSSES))
    assert all(content._png_size(art / f"{ident}.png") for ident in canon)


def test_canon_art_table_has_dots_for_characters_without_a_sheet():
    """잰 값 표가 스무 명을 덮고, 대전 도트가 없는 캐릭터는 dots(33~40)를 함께 적는다."""
    from tools import dev_ministry_fighter_art_card as card
    from tools.ministry_fighter_art import sheet
    table = json.loads(card.TABLE.read_text(encoding="utf-8"))
    canon = set(_roster_canon())
    assert set(table) == canon | set(BOSSES)                   # 진화 보스 둘도 잰 값이 있다(진화 보스 설계 11절)
    for ident in canon - set(sheet.CHARACTERS):
        assert 33 <= table[ident]["dots"] <= 40, ident


# ── 오프닝 그림(오프닝 설계 6절) ──

def test_placeholder_pictures_have_the_game_sizes(tmp_path):
    """임시 그림은 게임 자료 최대 크기 그대로, 오려 낼 그림은 투명 바탕(엔진을 Codex 그림보다 먼저 만든다)."""
    from PIL import Image
    from ministry_fighter import opening
    from tools import dev_ministry_fighter_opening_art as opening_art
    assert set(opening_art.SIZES) == set(opening.PICTURES)
    for name in opening_art.SIZES:
        with Image.open(opening_art.placeholder(tmp_path, name)) as made:
            assert made.size == opening_art.SIZES[name]
            corner = made.convert("RGBA").getpixel((0, 0))[3]
            assert corner == (0 if name in opening_art.KEYED else 255), name


def _magenta_source(tmp_path, size) -> Path:
    """#FF00FF 바탕 가운데에 테두리 있는 흰 별(사각형), 가장자리에 분홍과 섞인 띠."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", size, (255, 0, 255))
    draw = ImageDraw.Draw(image)
    middle_x, middle_y = size[0] // 2, size[1] // 2
    draw.rectangle((middle_x - 210, middle_y - 210, middle_x + 210, middle_y + 210), fill=(200, 60, 210))   # 섞인 가장자리
    draw.rectangle((middle_x - 200, middle_y - 200, middle_x + 200, middle_y + 200), fill=(20, 20, 30))
    draw.rectangle((middle_x - 190, middle_y - 190, middle_x + 190, middle_y + 190), fill=(255, 255, 240))
    path = tmp_path / "keyed.png"
    image.save(path)
    return path


def test_prepare_keys_out_magenta_and_fits_the_size(tmp_path):
    """오려 낼 그림: 분홍과 섞인 가장자리까지 투명, 주제만 남겨 잘라 SIZES 안에 비율을 지켜 줄인다(키우지 않는다)."""
    from PIL import Image
    from tools import dev_ministry_fighter_opening_art as opening_art
    made = opening_art.prepare(_magenta_source(tmp_path, (2000, 900)), tmp_path / "out", "burst")
    assert made == tmp_path / "out" / "burst.png"
    with Image.open(made) as image:
        rgba = image.convert("RGBA")
        assert rgba.width <= 768 and rgba.height <= 768 and abs(rgba.width - rgba.height) <= 2   # 주제(정사각형)만
        assert rgba.getpixel((0, 0))[3] == 0 or rgba.getpixel((0, 0))[:3] == (20, 20, 30)
        assert rgba.getpixel((rgba.width // 2, rgba.height // 2)) == (255, 255, 240, 255)
        assert not any(pixel[3] and pixel[1] < 80 and pixel[0] > 150 and pixel[2] > 150
                       for pixel in rgba.getdata())                                       # 분홍 띠가 남지 않는다
        assert len(rgba.getcolors(1 << 16)) <= 256


def test_prepare_keeps_full_frame_pictures_opaque(tmp_path):
    from PIL import Image
    from tools import dev_ministry_fighter_opening_art as opening_art
    source = tmp_path / "clash_source.png"
    Image.new("RGB", (1670, 941), (30, 120, 200)).save(source)
    with Image.open(opening_art.prepare(source, tmp_path / "out", "clash")) as image:
        assert image.size == (1342, 756) and image.convert("RGBA").getextrema()[3] == (255, 255)


def test_prepare_crops_a_band_before_fitting(tmp_path):
    """눈매 띠: 2:1로 나온 원본에서 crop(x, y, w, h)으로 가로 띠를 자른 뒤 SIZES(1344×240) 안에 맞춘다."""
    from PIL import Image
    from tools import dev_ministry_fighter_opening_art as opening_art
    source = tmp_path / "eyes_source.png"
    image = Image.new("RGB", (1760, 894), (255, 255, 255))
    image.paste((200, 0, 0), (0, 500, 1760, 814))
    image.save(source)
    with Image.open(opening_art.prepare(source, tmp_path / "out", "eyes_climate", crop=(0, 500, 1760, 314))) as made:
        assert made.size == (1344, 240)
        assert made.convert("RGB").getpixel((672, 120)) == (200, 0, 0)


def test_opening_art_table_names_every_source():
    """정리 도구의 표: 그림마다 원본 해시(앞 16자)와 자른 상자(없으면 null). 다시 만들 수 있게 한다."""
    from ministry_fighter import opening
    from tools import dev_ministry_fighter_opening_art as opening_art
    table = json.loads(opening_art.TABLE.read_text(encoding="utf-8"))
    assert set(table) == set(opening.PICTURES)
    for name, entry in table.items():
        assert len(entry["source"]) == 16 and (entry["crop"] is None or len(entry["crop"]) == 4), name


def test_opening_pictures_stay_under_five_megabytes():
    folder = ROOT / "ministry_fighter" / "data" / "2026" / "opening"
    assert sum(path.stat().st_size for path in folder.glob("*.png")) <= 5 * 1024 * 1024


def test_reel_writes_the_opening_frames(qapp, tmp_path):
    """오프닝 녹화: 두 틱마다 한 장(30fps), 30초면 900장. 장은 게임 화면 크기(배율 k)."""
    from PySide6.QtGui import QImage
    frames = reel.write_opening(tmp_path, k=1)
    pages = sorted(frames.glob("*.png"))
    assert frames == tmp_path / "opening_frames" and len(pages) == 1800 // reel.OPENING_STEP
    first = QImage(str(pages[0]))
    assert (first.width(), first.height()) == (224, 126)


def test_opening_paint_times_cover_every_tick(qapp):
    times = reel.opening_paint_times(k=1, every=60)
    assert len(times) == 1800 // 60 and all(value > 0 for value in times)


def test_tournament_estimate_runs_six_rounds():
    """진화 보스 설계 14절: 실제 연도판(edition.json의 보스, 체력 372)으로 대회 어림이 여섯 판(4판 대회 설계 2026-11-26:
    1~4회전 뒤 보스와 3:1 둘)을 끝내고, 최종 보스가 벽이 아니다(씨앗 넷의 최종 보스 겨루기 평균 4번 이하).

    정정(2026-11-21 승률 묶음): 셋째 묶음(컴퓨터 콤보) 기록의 '최종 보스가 보통에서 벽(4~93번)'은 이 시험이 쓰던 대역
    보스(ministry_fighter_variants.with_bosses: 재경부·기획처 사본, 체력 600)로 잰 값이었다. 실제 보스로는 씨앗 0~7 모두
    우승했다(콤보 25%: 최종 보스 1·4·1·1·3·4·6·2번, 중간 보스 1·1·1·1·6·2·1·1번, 대회 19~34분). 대역 보스는 흐름 시험용으로
    그대로 둔다.

    2026-11-26(4판 대회): 씨앗마다 '6번 이하'를 보던 것을 평균으로 바꿨다. 같은 코드에서 일반 회전만 다섯·넷으로 바꿔 씨앗
    0~9를 재면 최종 보스 겨루기가 다섯 판 2·2·1·2·7·4·1·10·16·4번(평균 4.9), 네 판 2·1·1·7·1·6·1·10·6·5번(평균 4.0)으로
    원래 흩어져 있다. 예전 씨앗 0~3은 우연히 모두 6번 이하였고, 회전 수가 바뀌어 주사위 차례가 달라지자 씨앗 3이 7번이 됐다."""
    from tools import dev_ministry_fighter_balance as balance
    assert balance.edition().bosses                       # 실제 보스(edition.json)로 잰다(대역 보스 아님)
    finals = []
    for seed in range(4):
        run = balance.tournament_minutes(1, seed=seed)[0]
        assert run.finished and len(run.by_stage) == 6 and all(run.by_stage), (seed, run)
        finals.append(run.by_stage[5])
    assert sum(finals) / len(finals) <= 4, finals          # 최종 보스 겨루기 평균 4번 이하(벽이 아니다)
    assert max(finals) <= 10, finals                       # 한 씨앗도 10번을 넘지 않는다(평균만으로는 한 씨앗의 벽을 놓친다)


# ── 진화 보스 일러스트(진화 보스 설계 11절) ──

def _glow_source(tmp_path) -> Path:
    """밝은 바탕에 몸(100~299줄), 왼쪽에 어두운 테의 고리(안쪽 주머니), 몸과 고리 사이와 주머니에 붉은 빛이 번진 그림."""
    from PIL import Image, ImageDraw
    source = Image.new("RGB", (400, 400), (230, 233, 238))
    draw = ImageDraw.Draw(source)
    draw.rectangle((140, 100, 149, 299), fill=(225, 136, 139))         # 몸 왼쪽에 번진 붉은 빛(바탕과 이어진다)
    draw.rectangle((60, 150, 140, 250), outline=(20, 20, 30), width=6)  # 어두운 테의 고리
    draw.rectangle((66, 156, 134, 244), fill=(235, 200, 210))          # 고리 안 주머니(바탕 + 옅은 빛)
    draw.rectangle((150, 100, 250, 299), fill=(20, 20, 30))            # 몸 윤곽
    draw.rectangle((155, 105, 245, 294), fill=(40, 140, 130))          # 옷
    path = tmp_path / "glow.png"
    source.save(path)
    return path


@pytest.mark.parametrize("holes, pocket_soft", [(((100, 200),), True), ((), False)])
def test_art_card_unmix_keeps_a_soft_glow(tmp_path, holes, pocket_soft):
    """빼기 오리기(unmix): 바탕과 이어진 빛은 바탕색을 빼 반투명 붉은 빛으로 남고(회색 테가 아니다), 몸은 그대로 불투명이다.
    어두운 테에 갇힌 주머니는 잰 구멍 자리(holes)를 주어야 반투명이 된다."""
    import numpy as np
    from PIL import Image
    from tools import dev_ministry_fighter_art_card as card
    out = card.make_card(_glow_source(tmp_path), tmp_path / "art", "boss_budget", top=100, bottom=299, dots=200,
                         px_per_dot=1, holes=holes, unmix=True)
    image = np.asarray(Image.open(out).convert("RGBA")).astype(int)    # 왼쪽 끝 60열·위 끝 100줄에서 자른다
    glow, pocket, body = image[100, 85], image[100, 40], image[100, 140]
    assert 0 < glow[3] < 255 and glow[0] > 2 * glow[1]                  # 반투명 붉은 빛
    assert body[3] == 255 and tuple(body[:3]) == (40, 140, 130)
    assert (0 < pocket[3] < 255) == pocket_soft and (pocket[3] == 255) != pocket_soft


@pytest.mark.parametrize("holes, cleared", [(((100, 200),), True), ((), False)])
def test_art_card_clears_an_enclosed_pocket_at_a_measured_hole(tmp_path, holes, cleared):
    """지우기 오리기: 어두운 테에 갇힌 바탕 주머니(장비와 다리 사이 등)는 잰 구멍 자리(holes)를 주면 함께 투명이 된다."""
    import numpy as np
    from PIL import Image, ImageDraw
    from tools import dev_ministry_fighter_art_card as card
    source = Image.new("RGB", (400, 400), (230, 233, 238))
    draw = ImageDraw.Draw(source)
    draw.rectangle((60, 150, 140, 250), outline=(20, 20, 30), width=6)  # 바탕을 가둔 고리
    draw.rectangle((150, 100, 250, 299), fill=(20, 20, 30))
    path = tmp_path / "pocket.png"
    source.save(path)
    out = card.make_card(path, tmp_path / "art", "boss_finance", top=100, bottom=299, dots=200, px_per_dot=1,
                         holes=holes)
    image = np.asarray(Image.open(out).convert("RGBA"))
    assert (image[100, 40, 3] == 0) == cleared and image[100, 140, 3] == 255


def test_boss_art_cards_follow_the_same_scale():
    """보스 일러스트 둘도 같은 배율 규칙(대전 칸 수 44·46 × ART_PX_PER_DOT)이고, 최종 보스는 빼기 오리기로 만든다."""
    from PIL import Image
    from ministry_fighter.view_math import ART_PX_PER_DOT
    from tools import dev_ministry_fighter_art_card as card
    table = json.loads(card.TABLE.read_text(encoding="utf-8"))
    art = ROOT / "ministry_fighter" / "data" / "2026" / "art"
    for ident, dots in (("boss_finance", 44), ("boss_budget", 46)):
        assert card._dots(ident, table) == dots and len(table[ident]["source"]) == 16, ident
        body = dots * ART_PX_PER_DOT
        with Image.open(art / f"{ident}.png") as image:
            assert body - 1 <= image.height <= body * 1.35, (ident, image.height, body)
    assert table["boss_budget"]["unmix"] is True and "unmix" not in table["boss_finance"]
    assert table["boss_budget"]["holes"] and table["boss_finance"]["holes"]       # 갇힌 주머니 자리도 표에 있다


def test_the_last_boss_aura_is_translucent_without_a_grey_fringe():
    """최종 보스의 은은한 빛은 몸 둘레(1도트 띠)에 반투명으로 남고, 몸 윤곽 바로 안쪽에 바탕색 같은 불투명 칸이 거의 없다
    (지우기 오리기는 빛을 불투명한 회색 테로 남겼다, 진화 보스 설계 11절)."""
    import numpy as np
    from PIL import Image
    from ministry_fighter.view_math import ART_PX_PER_DOT
    image = np.asarray(Image.open(ROOT / "ministry_fighter" / "data" / "2026" / "art" / "boss_budget.png")
                       .convert("RGBA")).astype(int)
    alpha = image[:, :, 3]
    solid = alpha == 255

    def grown(mask, steps):
        for _ in range(steps):
            padded = np.pad(mask, 1)
            mask = mask | padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
        return mask
    ring = grown(solid, ART_PX_PER_DOT) & ~solid
    soft = ring & (alpha > 0) & (alpha < 255)
    assert soft.sum() >= 0.2 * ring.sum(), (soft.sum(), ring.sum())
    edge = solid & grown(~solid, 2)
    fringe = edge & (np.abs(image[:, :, :3] - np.array([222, 226, 235])).max(axis=2) <= 24)
    assert fringe.sum() <= 0.02 * edge.sum(), (fringe.sum(), edge.sum())


def test_reel_records_the_evolution_scene(qapp, tmp_path):
    """진화 장면 녹화(--evolve ID): 장면 8.5초와 이어지는 대진 소개 앞부분을 두 틱마다 한 장."""
    from ministry_fighter import evolution
    frames = reel.write_evolve("boss_budget", tmp_path, k=1)
    assert len(list(frames.glob("*.png"))) == (evolution.LENGTH + reel.EVOLVE_TAIL) // reel.OPENING_STEP


def test_reel_refuses_an_unknown_boss(qapp, tmp_path, capsys):
    assert reel.main(["--evolve", "finance", "--out", str(tmp_path)]) == 2
    assert "보스" in capsys.readouterr().out


def test_reel_tour_can_start_from_a_saved_round():
    """--tour --stage N: 저장된 대회의 N번째 회전(0부터)에서 '이어 하기'로 시작해 우승까지 담는다(보스 회전과 진화 장면 영상)."""
    from ministry_fighter import content
    edition = content.load_edition(content.data_folder())
    saved = reel.tour_progress(edition, seed=3, stage=3).tournament
    assert (saved.stage, saved.stages, saved.team) == (3, 6, ("climate", "defense", "budget"))
    assert saved.opponents[4:] == (("boss_finance",), ("boss_budget",))
    assert reel.build_parser().parse_args(["--tour", "--stage", "4", "--out", "x"]).stage == 4


# ── 화면 사진(엔딩 계획 과제 1, 글꼴을 바꾸기 전·뒤 비교) ──

SCREEN_SHOTS = ("title", "pick", "versus", "fight", "result_win", "result_loss", "paused", "movelist", "champion")


def test_write_screens_covers_the_menu_screens(qapp, tmp_path):
    """--screens: 제목·팀 짜기·대진 소개·겨루기·이긴/진 결과·멈춤·기술표·우승을 배율 3(672×378)으로 한 장씩 쓴다."""
    from PySide6.QtGui import QImage
    assert reel.main(["--screens", "--out", str(tmp_path)]) == 0
    folder = tmp_path / "screens"
    assert sorted(path.stem for path in folder.glob("*.png")) == sorted(SCREEN_SHOTS)
    for name in SCREEN_SHOTS:
        image = QImage(str(folder / f"{name}.png"))
        assert (image.width(), image.height()) == (672, 378), name


# ── 엔딩 그림 정리(엔딩 계획 과제 4) ──

def test_placeholder_writes_twenty_five_webp_pictures(tmp_path):
    from ministry_fighter import ending
    from tools import dev_ministry_fighter_ending_art as ending_art
    assert ending_art.main(["--placeholder", "--out", str(tmp_path)]) == 0
    made = sorted(path.stem for path in tmp_path.glob("*.webp"))
    assert made == sorted(ending_art.NAMES) and len(made) == 25          # 공통 넷(내민 손 2026-11-27)·주장 스물·예고
    assert {ending.image_size(path) for path in tmp_path.glob("*.webp")} == {ending_art.SIZE}


def test_prepare_crops_to_sixteen_by_nine(tmp_path, monkeypatch):
    """Codex 원본(1672×941)을 16:9 가운데로 잘라 1344×756 WebP로 바꾸고 원본 SHA-256 앞 16자를 표에 적는다."""
    import hashlib
    from PIL import Image
    from ministry_fighter import ending
    from tools import dev_ministry_fighter_ending_art as ending_art
    table = tmp_path / "ending_art.json"
    monkeypatch.setattr(ending_art, "TABLE", table)
    source = tmp_path / "night.png"
    Image.new("RGB", (1672, 941), "#204060").save(source)
    target = ending_art.prepare(source, tmp_path / "out", "night")
    assert target == tmp_path / "out" / "night.webp" and ending.image_size(target) == (1344, 756)
    assert target.read_bytes()[12:16] in (b"VP8 ", b"VP8X")                     # 손실 압축
    recorded = json.loads(table.read_text(encoding="utf-8"))
    assert recorded["night"] == {"source": hashlib.sha256(source.read_bytes()).hexdigest()[:16]}


# ── 첫판 이야기 그림 정리(4판 대회·첫판 이야기 계획 과제 3) ──

def test_prologue_placeholder_writes_twenty_webp_pictures(tmp_path):
    from ministry_fighter import ending
    from tools import dev_ministry_fighter_prologue_art as prologue_art
    assert prologue_art.main(["--placeholder", "--out", str(tmp_path)]) == 0
    made = sorted(path.stem for path in tmp_path.glob("*.webp"))
    wanted = [f"prologue_{ident}" for ident in prologue_art.ROLL_CALL] + [f"prologue_{ident}_2" for ident in prologue_art.ROLL_CALL]
    assert made == sorted(wanted) and len(made) == 40                    # 두 컷(설계 6.7)
    assert {ending.image_size(path) for path in tmp_path.glob("*.webp")} == {(1344, 756)}


def test_prologue_prepare_crops_and_records(tmp_path, monkeypatch):
    """Codex 원본을 16:9 가운데로 잘라 1344×756 WebP(품질 75, 엔딩과 같다)로 바꾸고 원본 SHA-256 앞 16자를 표에 적는다."""
    import hashlib
    from PIL import Image
    from ministry_fighter import ending
    from tools import dev_ministry_fighter_prologue_art as prologue_art
    table = tmp_path / "prologue_art.json"
    monkeypatch.setattr(prologue_art, "TABLE", table)
    source = tmp_path / "climate.png"
    Image.new("RGB", (2000, 1200), "#203048").save(source)
    target = prologue_art.prepare(source, tmp_path / "out", "climate")
    assert target == tmp_path / "out" / "prologue_climate.webp" and ending.image_size(target) == (1344, 756)
    assert target.read_bytes()[12:16] in (b"VP8 ", b"VP8X")                     # 손실 압축
    recorded = json.loads(table.read_text(encoding="utf-8"))
    assert recorded["climate"] == {"source": hashlib.sha256(source.read_bytes()).hexdigest()[:16]}
    with pytest.raises(ValueError):
        prologue_art.prepare(source, tmp_path / "out", "nobody")
    second = prologue_art.prepare(source, tmp_path / "out", "climate", cut=2)          # 2컷(설계 6.7)
    assert second == tmp_path / "out" / "prologue_climate_2.webp" and ending.image_size(second) == (1344, 756)
    assert "climate_2" in json.loads(table.read_text(encoding="utf-8"))
    with pytest.raises(ValueError):
        prologue_art.prepare(source, tmp_path / "out", "climate", cut=3)


def test_reel_writes_prologue_frames(qapp, tmp_path, capsys):
    """--prologue <주장>: 첫판 이야기 690틱을 두 틱마다 한 장씩 게임 창과 같은 그림으로 쓴다(견본 승인 영상)."""
    from ministry_fighter import prologue
    folder = reel.write_prologue("climate", tmp_path, k=1)
    assert len(list(folder.glob("*.png"))) == prologue.LENGTH // reel.OPENING_STEP
    assert reel.main(["--prologue", "nobody", "--out", str(tmp_path)]) == 2
    assert "주장" in capsys.readouterr().out


def test_write_ending_covers_every_tick_step(qapp, tmp_path):
    """엔딩 녹화는 96.5초(5790틱, 내민 손 2026-11-27)를 2틱마다 한 장씩 빠짐없이 쓴다."""
    folder = reel.write_ending("climate", tmp_path, k=1)
    assert len(list(folder.glob("*.png"))) == 5790 // reel.OPENING_STEP == 2895


def test_ending_paint_times_cover_every_tick(qapp):
    """그리기 시간은 엔딩 틱마다 하나씩(5790개), 모두 0 이상이다."""
    times = reel.ending_paint_times("climate", k=1)
    assert len(times) == 5790 and min(times) >= 0


def test_preview_can_start_at_the_ending():
    """미리보기 --start ending --captain은 그 주장의 엔딩부터 띄운다. 엔딩 주장이 아니면 2로 끝난다."""
    tool = [sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py")]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    done = subprocess.run(tool + ["--start", "ending", "--captain", "climate", "--check-only"], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
    assert done.returncode == 0, done.stdout + done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    try:
        assert (report["start"], report["captain"]) == ("ending", "climate")
    finally:
        shutil.rmtree(Path(report["run_dir"]), ignore_errors=True)
    wrong = subprocess.run(tool + ["--start", "ending", "--captain", "boss_finance", "--check-only"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
    assert wrong.returncode == 2 and "엔딩 주장" in wrong.stdout


def test_tour_game_carries_the_ending(qapp):
    """--tour의 게임은 오프닝·엔딩 자료를 싣는다: 최종 보스를 이기면 엔딩을 거쳐 우승 화면으로 간다(관문 3 영상)."""
    painter, game = reel.tour_game(seed=0, stage=6)
    assert game.ending is not None and painter.ending is game.ending
    assert game.progress.tournament.stage == 6


def test_reel_tour_runs_as_a_script(tmp_path):
    """--tour는 스크립트로 바로 실행해도(앱 모듈 경로를 도구가 넣는다) 장을 쓴다."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_reel.py"), "--tour",
                           "--seconds", "1", "--out", str(tmp_path)],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8", "QT_QPA_PLATFORM": "offscreen"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert list((tmp_path / "tour_frames").glob("*.png"))


def test_masher_seeds_rotate_through_every_other_character(monkeypatch):
    """대역 표: 컴퓨터 캐릭터마다 씨앗 넷이 다른 캐릭터 모두와 두 자리를 고루 맡는다(5단계 ① 과제 5: 스무 명이면 판 수
    10 × 명단이 씨앗마다 명단 앞 열 명만, 늘 왼쪽 자리로 돌았다)."""
    names = balance.roster()
    seen = []
    monkeypatch.setattr(balance, "play", lambda left, right, left_id, right_id, **kw:
                        seen.append((left_id, right_id, isinstance(left, balance.Masher))) or "draw")
    for seed in range(4):
        balance.masher_wins_by_cpu("normal", 10 * len(names), seed)
    them = names[0]
    faced = [(a, False) if masher_left else (b, True) for a, b, masher_left in seen
             if (b if masher_left else a) == them]
    assert len(faced) == 40
    assert {who for who, _ in faced} == set(names) - {them}
    assert 15 <= sum(computer_left for _, computer_left in faced) <= 25


# ── 5단계 ② 과제 5: Windows 프로세스 수 상한(5단계 ① 최종 검토 사소 ⑦) ──
def test_jobs_stay_under_windows_process_limit(monkeypatch):
    """ProcessPoolExecutor는 Windows에서 61개를 넘는 일꾼을 거부한다: 코어가 많아도 61에서 멈춘다."""
    import importlib
    import os
    from tools import dev_ministry_fighter_balance as balance
    monkeypatch.setattr(os, "cpu_count", lambda: 128)
    assert balance.default_jobs() == 61
    monkeypatch.setattr(os, "cpu_count", lambda: None)
    assert balance.default_jobs() == 1


# ── 5단계 ② 과제 8: 문구·그림 훑어보기 페이지 ──
def test_review_page_lists_every_text_and_picture(tmp_path, qapp):
    """훑어보기 페이지에 화면 문구 전부, 스무 명·보스 둘의 이름·기술 이름·한마디, 오프닝·엔딩·크레딧의 모든 줄,
    일러스트·엔딩·오프닝·무대 그림과 아이콘이 하나도 빠짐없이 든다."""
    import html
    import json
    from ministry_fighter import content
    from tools import dev_ministry_fighter_review as review

    data = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
    page = review.build(data, tmp_path / "review.html").read_text(encoding="utf-8")
    texts = review.label_texts()
    assert len(texts) >= 80 and all(html.escape(text) in page for _name, text in texts)
    edition = content.load_edition(data)
    for ident, character in [*edition.characters.items(), *edition.bosses.items()]:
        assert html.escape(character.name) in page and html.escape(character.short_name) in page, ident
        raw = json.loads((data / "2026" / "characters" / f"{ident}.json").read_text(encoding="utf-8"))
        assert all(html.escape(move) in page for move in raw["names"].values()), ident
    assert all(html.escape(line) in page for line in edition.boss_lines.values())
    stories = review.story_texts(data)
    assert len(stories["엔딩·크레딧"]) > 60 and all(html.escape(text) in page for group in stories.values() for text in group)
    shown = review.pictures(data)
    assert len([item for item in shown if item[0] == "대표 일러스트"]) == 22
    assert len([item for item in shown if item[0] == "엔딩 그림"]) == 25
    assert all(f'alt="{html.escape(relative)}"' in page for _group, relative, _side in shown)
    assert page.count("<img ") == len(shown)


def test_review_page_shows_arena_names_and_fight_texts(tmp_path, qapp):
    """최종 검토 중요 2(5단계 ②): 훑어보기 페이지에 무대 이름(실제 장소 이름, 멈춤 메뉴에 나온다)과 대전 중 상태 표시의
    글(hud.py)이 든다. 도구의 목록이 아니라 자료·모듈에서 직접 대조한다."""
    import html
    from ministry_fighter import content, hud
    from tools import dev_ministry_fighter_review as review

    data = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
    page = review.build(data, tmp_path / "review.html").read_text(encoding="utf-8")
    edition = content.load_edition(data)
    assert len(edition.arenas) == 6
    assert all(html.escape(arena.name) in page for arena in edition.arenas.values())
    for name in ("TEXT_WIN", "TEXT_LOSE", "TEXT_DRAW", "TEXT_TIME", "TEXT_AGAIN", "TEXT_READY", "TEXT_METER"):
        assert html.escape(getattr(hud, name)) in page, name


# ── 시작·결과 글 그림(손질 1묶음 과제 1) ──
BANNERS = ROOT / "ministry_fighter" / "data" / "banners"


def test_committed_banners_are_what_the_tool_bakes(capsys):
    from tools import dev_ministry_fighter_banners as banners
    assert banners.main(["--check"]) == 0, capsys.readouterr().out


def test_banner_check_reports_a_changed_picture(tmp_path, capsys):
    from tools import dev_ministry_fighter_banners as banners
    folder = tmp_path / "b"
    shutil.copytree(BANNERS, folder)
    (folder / "ko.png").unlink()
    assert banners.main(["--check", "--out", str(folder)]) == 1
    assert "ko" in capsys.readouterr().out


def test_banner_check_reports_a_leftover_picture(tmp_path, capsys):
    from tools import dev_ministry_fighter_banners as banners
    folder = tmp_path / "b"
    shutil.copytree(BANNERS, folder)
    shutil.copy(folder / "ko.png", folder / "old.png")
    assert banners.main(["--check", "--out", str(folder)]) == 1
    assert "old" in capsys.readouterr().out


def test_banner_sizes_fit_the_screen_and_the_result_panel():
    from PIL import Image
    from tools import dev_ministry_fighter_banners as banners
    assert {path.stem for path in BANNERS.glob("*.png")} == set(banners.SPECS)
    for name in banners.SPECS:
        image = Image.open(BANNERS / f"{name}.png")
        w, h = image.size
        if name.startswith("super_"):
            assert w == h == banners.SPECS[name][2], (name, w, h)   # 초필살기 마무리: 게임이 키워 그리는 정사각 그림
        elif name.startswith("stamp_") and name.endswith("_small"):
            assert 52 <= w <= 64 and 34 <= h <= 40, (name, w, h)   # 결과 판 모서리(2026-11-18 1.25배·기울임)
        elif name.endswith("_small"):
            assert w <= 108 and h <= 22, (name, w, h)          # 결과 판(짐 112칸) 안
        elif name.startswith("stamp_"):
            assert 0.4 * 224 <= w <= 100 and h <= 68, (name, w, h)   # 대전 끝(2배·기울임, 결과 줄 y 24~92 안)
        else:
            assert w <= 200 and h <= 40, (name, w, h)          # 224칸 화면, 띠 높이 40
        assert image.mode == "RGBA", name
        alpha = image.getchannel("A")
        assert alpha.getbbox() == (0, 0, w, h), name         # 글자에 딱 맞게 자른다(바깥 투명 여백 없음)


# ── 대전 얼굴 칸 그림(손질 3묶음) ──
FACES = ROOT / "ministry_fighter" / "data" / "2026" / "faces"


def test_committed_faces_are_what_the_tool_bakes(capsys):
    from tools import dev_ministry_fighter_faces as faces
    assert faces.main(["--check"]) == 0, capsys.readouterr().out


def test_face_check_reports_a_missing_face(tmp_path, capsys):
    from tools import dev_ministry_fighter_faces as faces
    folder = tmp_path / "faces"
    shutil.copytree(FACES, folder)
    (folder / "climate.png").unlink()
    assert faces.main(["--check", "--out", str(folder)]) == 1
    assert "climate" in capsys.readouterr().out


def test_every_fighter_has_a_face_for_the_fight_screen():
    """명단 스무 명과 진화 보스 둘 모두 126×126(얼굴 칸 21도트 × 배율 6) 얼굴 그림이 있다."""
    from PIL import Image
    from ministry_fighter import content
    edition = content.load_edition(ROOT / "ministry_fighter" / "data")
    assert {path.stem for path in FACES.glob("*.png")} == set(edition.fighters)
    for path in FACES.glob("*.png"):
        image = Image.open(path)
        assert (image.size, image.mode) == ((126, 126), "RGBA"), path.name


# ── --hd·--zoom(2026-11-18 기후부 시험 교체) ──
def test_reel_records_an_hd_match_at_zoom_six(qapp, tmp_path):
    from PySide6.QtGui import QImage
    from ministry_fighter.view_math import VIEW_H, VIEW_W
    folder = reel.write_match(tmp_path, seconds=1, hd=True, zoom=6)
    frames = sorted(folder.glob("*.png"))
    assert len(frames) == reel.FIGHT_FPS                       # 겨루는 화면 초당 48틱을 실제 빠르기로(2026-11-18)
    image = QImage(str(frames[0]))
    assert (image.width(), image.height()) == (VIEW_W * 6, VIEW_H * 6)


def test_reel_accepts_hd_zoom_and_match_timing():
    args = reel.build_parser().parse_args(["--match", "--hd", "--zoom", "6", "--time", "--out", "x"])
    assert args.hd and args.zoom == 6 and args.time
    assert reel.build_parser().parse_args(["--match", "--out", "x"]).zoom == reel.MATCH_ZOOM


def test_preview_tool_reports_hd():
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                           "--start", "match", "--hd", "--check-only"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout.strip().splitlines()[-1])
    try:
        assert report["hd"] is True
    finally:
        shutil.rmtree(Path(report["run_dir"]).resolve(), ignore_errors=True)


# ── 128 모아 보기(22명이 같은 동작을 같은 때, 2026-11-18) ──
def test_roster_playlist_maps_the_three_specials_and_uses_move_ticks():
    from ministry_fighter import content
    from tools import dev_ministry_fighter_hd_roster as roster

    edition = content.load_edition(content.data_folder())
    defense = edition.fighters["defense"]
    playlist = roster.playlist(defense)
    names = [anim for anim, _ticks in playlist]
    assert names[11:14] == ["special_rush", "special_axe", "special_knee"]
    assert len(names) == len(roster.PLAYLIST)
    rush = dict(playlist)["special_rush"]
    assert rush == list(defense.moves["special_rush_light"].ticks)
    assert dict(playlist)["walk_f"] == [roster.DEFAULT_TICKS] * len(defense.sheet.animations["walk_f"])


def test_roster_writes_frames_with_every_fighter_in_its_cell(tmp_path):
    from PIL import Image
    import numpy as np
    from ministry_fighter import content
    from tools import dev_ministry_fighter_hd_roster as roster

    fighters = content.load_edition(content.data_folder()).fighters
    total = roster.write_frames(fighters, tmp_path, limit=1)
    assert total == roster.frame_count(fighters) and total > 0
    frame = np.asarray(Image.open(tmp_path / "frames" / "0000.png").convert("RGB"))
    assert frame.shape == (roster.ROWS * roster.TILE[1], roster.COLUMNS * roster.TILE[0], 3)
    index = list(fighters).index("climate")
    x, y = (index % roster.COLUMNS) * roster.TILE[0], (index // roster.COLUMNS) * roster.TILE[1]
    tile = frame[y + 30:y + roster.TILE[1], x:x + roster.TILE[0]]
    assert (np.abs(tile.astype(int) - roster.BACKGROUND).sum(axis=2) > 60).sum() > 2000      # 기후부 대기 그림


def test_roster_names_the_evolved_bosses_apart_from_their_ministry():
    from ministry_fighter import content
    from tools import dev_ministry_fighter_hd_roster as roster

    fighters = content.load_edition(content.data_folder()).fighters
    assert roster.title(fighters["boss_finance"]) == f"{fighters['boss_finance'].short_name} · {fighters['boss_finance'].tag}"
    assert roster.title(fighters["finance"]) == fighters["finance"].short_name


def test_preview_tool_draws_fine_sheets_unless_dots_is_asked():
    """2026-11-18 기본이 새 그림: 미리보기도 기본은 새 그림, --dots면 옛 도트."""
    for extra, expected in (([], True), (["--dots"], False)):
        done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_preview.py"),
                               "--start", "match", "--check-only", *extra],
                              cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        assert done.returncode == 0, done.stderr
        report = json.loads(done.stdout.strip().splitlines()[-1])
        try:
            assert report["hd"] is expected
        finally:
            shutil.rmtree(Path(report["run_dir"]).resolve(), ignore_errors=True)


# ── 2027 예고 그림 상징만 색 살리기(손질 다섯 설계 9절, 2026-11-25) ──
def _grey_with_marks(size=(64, 32)):
    from PIL import Image
    original = Image.new("RGB", size, (40, 42, 50))
    colored = original.copy()
    colored.putpixel((10, 10), (220, 30, 30))                    # 상자 안 빨간 상징
    colored.putpixel((50, 20), (30, 200, 60))                    # 상자 밖 초록(덧붙이면 안 된다)
    colored.putpixel((12, 12), (45, 47, 55))                     # 상자 안이지만 채도가 오르지 않은 흔들림
    return original, colored


def test_teaser_logos_composite_changes_only_inside_boxes():
    from tools.ministry_fighter_art import teaser_logos
    original, colored = _grey_with_marks()
    boxes = [(6, 6, 12, 12)]
    out = teaser_logos.composite(original, colored, boxes)
    assert out.size == original.size
    assert teaser_logos.outside_changed(original, out, boxes) == 0
    red = out.getpixel((10, 10))
    assert red[0] > 150 and red[1] < 80                          # 상징 색이 들어왔다
    assert out.getpixel((12, 12)) == original.getpixel((12, 12))  # 채도가 오르지 않은 곳은 원본


def test_teaser_logos_composite_uses_the_given_feather():
    """feather 인자가 흐림 폭이다(전에는 켬끔만 보고 늘 FEATHER로 흐렸다, 손질 다섯 최종 검토의 미룬 사소)."""
    from PIL import Image
    from tools.ministry_fighter_art import teaser_logos
    original = Image.new("RGB", (40, 40), (40, 42, 50))
    colored = Image.new("RGB", (40, 40), (80, 84, 100))          # 다시 칠한 그림의 바탕: 채도는 같고 밝기만 두 배
    colored.paste((220, 30, 30), (16, 16, 22, 22))               # 상자 안 6×6 빨간 상징(x 16~21)
    boxes = [(4, 4, 32, 32)]
    sharp, narrow, middle, wide = (teaser_logos.composite(original, colored, boxes, feather=f) for f in (0, 1, 2, 4))
    assert len({out.tobytes() for out in (narrow, middle, wide)}) == 3   # 폭마다 결과가 다르다(옛 코드는 셋이 같았다)
    beside, near, far = (22, 19), (24, 19), (27, 19)             # 상징 오른쪽 1·3·6화소
    assert sharp.getpixel(beside) == original.getpixel(beside)   # 흐리지 않으면 상징만 가져온다
    assert narrow.getpixel(beside) != original.getpixel(beside)  # 흐림 1은 바로 옆만 섞는다
    assert narrow.getpixel(near) == original.getpixel(near)
    assert middle.getpixel(near) != original.getpixel(near)      # 흐림 2는 3화소까지
    assert middle.getpixel(far) == original.getpixel(far)
    assert wide.getpixel(far) != original.getpixel(far)          # 흐림 4는 6화소까지
    for out in (sharp, narrow, middle, wide):
        assert teaser_logos.outside_changed(original, out, boxes) == 0


def test_teaser_logos_tint_keeps_outside_pixels():
    from tools.ministry_fighter_art import teaser_logos
    original, _ = _grey_with_marks()
    original.putpixel((10, 10), (90, 92, 100))                   # 상자 안 조금 밝은 상징 획
    out = teaser_logos.tint(original, [(6, 6, 12, 12)], ["#2E9BE8"])
    assert teaser_logos.outside_changed(original, out, [(6, 6, 12, 12)]) == 0
    r, g, b = out.getpixel((10, 10))
    assert b > r + 30                                            # 밝은 획에 색이 입혀졌다


def test_teaser_logo_boxes_cover_every_emblem_inside_the_picture():
    from tools.ministry_fighter_art import teaser_logos
    marks = teaser_logos.load_marks()
    assert len(marks) == 16                                      # 그림의 시도 상징 열여섯(2026-11-18 요청서)
    for mark in marks:
        x, y, w, h = mark["box"]
        assert 0 <= x and 0 <= y and x + w <= 1344 and y + h <= 756 and 6 <= w <= 160 and 6 <= h <= 120, mark
        assert teaser_logos.is_color(mark["color"]), mark


# ── 겨루기 앞 연출 녹화(손질 다섯 2026-11-25) ──
def test_reel_prelude_writes_the_rival_prelude(qapp, tmp_path):
    """--prelude climate:industry: 대진 소개 뒤 첫 판의 맞수 연출부터 등장이 끝나고 1초까지를 두 틱마다 한 장."""
    from ministry_fighter import prelude
    frames, phases = reel.write_prelude("climate", "industry", tmp_path, k=1)
    assert "prelude" in phases and phases[-1] == "fight"
    assert len(list(frames.glob("*.png"))) >= prelude.RIVAL_TICKS // reel.OPENING_STEP


def test_reel_prelude_boss_goes_through_the_evolve_scene(qapp, tmp_path):
    """--prelude climate:boss_budget --boss: 진화 장면 → 대진 소개 → 무대 변신 → 등장 → 겨루기 1초."""
    from ministry_fighter import evolution, prelude
    frames, phases = reel.write_prelude("climate", "boss_budget", tmp_path, k=1, boss=True)
    assert phases[0] == "evolve" and "prelude" in phases and phases[-1] == "fight"
    assert len(list(frames.glob("*.png"))) >= (evolution.LENGTH + prelude.EVOLVE_TICKS) // reel.OPENING_STEP


def test_reel_prelude_refuses_unknown_names(tmp_path):
    assert reel.main(["--prelude", "climate:nobody", "--out", str(tmp_path)]) == 2
    assert reel.main(["--prelude", "climate", "--out", str(tmp_path)]) == 2


def test_reel_prelude_keeps_the_real_speed(qapp, tmp_path):
    """최종 검토 중요 1: 겨루는 화면은 초당 48틱이라 녹화는 실제 시간으로 1/30초마다 한 장이다(앞 연출 150틱 = 약 3.1초 =
    약 94장). 메뉴·진화 장면(60틱)은 두 틱마다 한 장."""
    from ministry_fighter import flow, prelude
    _, phases = reel.write_prelude("climate", "industry", tmp_path, k=1)
    expected = prelude.RIVAL_TICKS * reel.FPS_REAL / flow.FIGHT_TICK_RATE
    assert abs(phases.count("prelude") - expected) <= 1, phases.count("prelude")


# ── 제목 그림 두 장(제목 명단 띠 계획 과제 1) ──

OPENING_DATA = ROOT / "ministry_fighter" / "data" / "2026" / "opening"


def _build_title_art(out: Path):
    from tools import dev_ministry_fighter_title_art as title_art
    roll_call = tuple(json.loads((OPENING_DATA / "opening.json").read_text(encoding="utf-8"))["roll_call"])
    return title_art, roll_call, title_art.build(out, roll_call, OPENING_DATA / "hall.png",
                                                 ROOT / "ministry_fighter" / "data" / "2026" / "faces")


def test_title_art_tool_builds_the_backdrop_and_band(tmp_path):
    """사선 바탕(1344×756)과 얼굴 띠(스무 명 × 16도트 × 세 바퀴 × 6배, 높이 18도트 × 6): 띠는 한 바퀴(1920px)마다 같고,
    위아래 6px는 금색, 그 사이 첫 96px는 출전 순서 첫 사람 얼굴이다. 바탕은 왼쪽 빨강·오른쪽 파랑에 대회장이 옅게 섞인다."""
    from PIL import Image
    title_art, roll_call, (backdrop, band) = _build_title_art(tmp_path)
    with Image.open(backdrop) as opened:
        back = opened.convert("RGB")
    with Image.open(band) as opened:
        strip = opened.convert("RGB")
    assert back.size == (1344, 756) and strip.size == (5760, 108)
    assert strip.crop((0, 0, 1920, 108)).tobytes() == strip.crop((1920, 0, 3840, 108)).tobytes()
    gold = strip.getpixel((300, 2))
    assert all(strip.getpixel((x, y)) == gold for x in (10, 2000, 5000) for y in (0, 5, 102, 107))
    with Image.open(ROOT / "ministry_fighter" / "data" / "2026" / "faces" / f"{roll_call[0]}.png") as opened:
        face = opened.convert("RGBA").resize((96, 96), Image.Resampling.NEAREST)
    ground = Image.new("RGBA", (96, 96), title_art.BAND_GROUND + (255,))
    ground.alpha_composite(face)
    assert strip.crop((0, 6, 96, 102)).tobytes() == ground.convert("RGB").tobytes()
    red, blue = back.getpixel((20, 600)), back.getpixel((1300, 100))
    assert all(abs(a - b) <= 40 for a, b in zip(red, title_art.RED))
    assert all(abs(a - b) <= 40 for a, b in zip(blue, title_art.BLUE))


def test_shipped_title_art_matches_the_tool(tmp_path):
    from PIL import Image
    _, _, made = _build_title_art(tmp_path)
    for path in made:
        with Image.open(path) as fresh, Image.open(OPENING_DATA / path.name) as shipped:
            assert fresh.convert("RGB").tobytes() == shipped.convert("RGB").tobytes(), path.name

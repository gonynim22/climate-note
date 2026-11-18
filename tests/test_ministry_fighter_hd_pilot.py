"""128 동작 시험판 도구(tools/ministry_fighter_art/hd_pilot.py): 캐릭터 준비물, 조립, 검사.

Codex는 그림만 그리고, 준비물(목표 크기 대기 자세·옛 도트 동작 띠·판정 목표·요청서)과 조립·검사는 이 도구가
한다(계획 2026-11-18-ministry-fighter-hd-roster 과제 2·3).
"""
import json

import numpy as np
import pytest
from PIL import Image

from ministry_fighter import content
from tools.ministry_fighter_art import hd_pilot

needs_roster = pytest.mark.skipif(not hd_pilot.ROSTER.is_file(),
                                  reason="128 대기 자세 모음(메인 작업 폴더 output/, 추적 안 함)이 없다")


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(content.data_folder())


def _png(path, pixels: np.ndarray):
    Image.fromarray(pixels, "RGBA").save(path)
    return path


# ── 칸 크기 ──
def test_geometry_scales_the_old_cell_and_pads_it():
    assert hd_pilot.geometry((75, 50), (28, 48)) == ((289, 198), (116, 192))
    assert hd_pilot.geometry((101, 66), (38, 64)) == ((367, 246), (146, 240))   # 기획처 보스


# ── 대기 자세 다시 줄이기 ──
def test_derive_idle_has_the_asked_height_48_colors_and_binary_alpha(tmp_path):
    source = np.zeros((800, 400, 4), np.uint8)
    ys, xs = np.mgrid[0:700, 0:300]
    source[50:750, 50:350, 0] = (xs * 255 // 300).astype(np.uint8)              # 색이 수백 가지
    source[50:750, 50:350, 1] = (ys * 255 // 700).astype(np.uint8)
    source[50:750, 50:350, 2] = 90
    source[50:750, 50:350, 3] = 255
    source[50:750, 50:52, 3] = 100                                               # 반투명 가장자리
    idle = hd_pilot.derive_idle(_png(tmp_path / "src.png", source), [50, 50, 350, 750], 128, 120)
    px = np.asarray(idle)
    assert idle.size == (round(300 * 120 / 700), 120)
    assert set(np.unique(px[:, :, 3]).tolist()) <= {0, 255}
    opaque = px[px[:, :, 3] == 255][:, :3]
    assert len(np.unique(opaque, axis=0)) <= hd_pilot.COLORS


# ── 키 고르기 ──
def test_fit_height_follows_the_body_not_a_tall_prop(tmp_path):
    body, prop = (90, 120, 200, 255), (200, 200, 60, 255)
    old = np.zeros((40, 30, 4), np.uint8)
    old[6:36, 10:20] = body                                                      # 몸 10×30칸(발 줄 35)
    old[2:6, 14:16] = prop                                                       # 머리 위 짧은 소품 2×4
    source = np.zeros((520, 200, 4), np.uint8)
    source[210:510, 50:150] = body                                               # 몸 100×300
    source[10:210, 90:110] = prop                                                # 머리 위 긴 소품 20×200
    height, iou = hd_pilot.fit_height(old, _png(tmp_path / "src.png", source), [50, 10, 150, 510], 128)
    assert abs(height - 150) <= 6                # 소품까지 잰 키를 102(34칸×3)에 맞춘 값(몸 61화소)이 아니다
    assert iou > 0.6


@needs_roster
def test_fit_height_of_climate_is_close_to_its_approved_128(edition):
    climate = edition.fighters["climate"]
    old = hd_pilot.idle_cell(climate.sheet)
    entry = hd_pilot.roster_entry("climate")
    height, _iou = hd_pilot.fit_height(old, entry["source"], entry["source_bbox"], entry["source_alpha_threshold"])
    assert 118 <= height <= 132


# ── 준비물 ──
@needs_roster
def test_brief_matches_the_old_sheet_and_every_hit(tmp_path, edition):
    data = hd_pilot.brief("defense", tmp_path, edition=edition)
    defense = edition.fighters["defense"]
    assert {a: v["slots"] for a, v in data["anims"].items()} == {a: len(c) for a, c in defense.sheet.animations.items()}
    assert len(data["hits"]) == sum(len(m.hits) for m in defense.moves.values())
    assert Image.open(tmp_path / "idle.png").height == data["target_height"]
    text = (tmp_path / "REQUEST.md").read_text(encoding="utf-8")
    assert "gpt-6.2-sol" in text and defense.short_name in text and "{{" not in text
    assert json.loads((tmp_path / "brief.json").read_text(encoding="utf-8")) == data


@needs_roster
def test_brief_targets_are_measured_from_the_old_torso(tmp_path, edition):
    data = hd_pilot.brief("defense", tmp_path, edition=edition)
    for row in data["hits"]:
        frame = data["anims"][row["anim"]]["frames"][row["frame"]]
        box = edition.fighters["defense"].moves[row["move"]].hits[row["hit"] - 1].box
        assert row["front_px"] == (box[2] - (frame["old_torso_dx"] or 0)) * hd_pilot.DOT_SCALE
        assert row["band_px"] == [box[1] * hd_pilot.DOT_SCALE, box[3] * hd_pilot.DOT_SCALE]
        assert frame["phase"] == "active"


@needs_roster
def test_brief_draws_one_old_strip_per_animation(tmp_path, edition):
    data = hd_pilot.brief("defense", tmp_path, edition=edition)
    w = edition.fighters["defense"].sheet.cell[0]
    for anim, spec in data["anims"].items():
        assert Image.open(tmp_path / "old" / f"{anim}.png").width == spec["slots"] * w * hd_pilot.STRIP_ZOOM
    assert (tmp_path / "refs" / "idle-128.png").is_file()


@needs_roster
def test_brief_for_a_boss_fits_its_idle_in_the_cell(tmp_path, edition):
    data = hd_pilot.brief("boss_budget", tmp_path, edition=edition)
    assert data["target_height"] + 2 <= data["origin"][1]


# ── 조립·검사(합성 시험판) ──
SKIN = (240, 190, 150, 255)
JACKET = (40, 150, 140, 255)
LEG = (40, 40, 90, 255)
PROP = (200, 60, 60, 255)
ROOT = hd_pilot.ROOT


def _person(zoom: int = 1, arm: int = 0, back: int = 0) -> np.ndarray:
    """키 20칸 인형(얼굴·겉옷·다리), arm칸 앞으로 뻗은 팔, back칸 뒤로 든 소품. zoom배로 그린다."""
    px = np.zeros((20, 10 + arm + back, 4), np.uint8)
    x = back
    px[0:6, x + 2:x + 8] = SKIN
    px[6:14, x + 1:x + 9] = JACKET
    px[14:20, x + 2:x + 4] = LEG
    px[14:20, x + 6:x + 8] = LEG
    if arm:
        px[8:10, x + 9:x + 9 + arm] = SKIN
    if back:
        px[7:9, 0:x + 1] = PROP
    return np.kron(px, np.ones((zoom, zoom, 1), np.uint8))


def _sheet(figures: list, size=(400, 200)) -> np.ndarray:
    """4열×2줄(칸 100×100), 칸마다 인형을 가운데 아래쪽에."""
    sheet = np.zeros((size[1], size[0], 4), np.uint8)
    for index, figure in enumerate(figures):
        if figure is None:
            continue
        h, w = figure.shape[:2]
        x0, y0 = (index % 4) * 100 + (100 - w) // 2, (index // 4) * 100 + 90 - h
        sheet[y0:y0 + h, x0:x0 + w] = figure
    return sheet


def _write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def pilot(tmp_path):
    """기준 칸(대기 40칸 키)과 자세 둘(서 있기·주먹, 팔 8칸)이 든 묶음 하나, 목표 키 20."""
    frame = {"ticks": 4, "phase": "loop", "hit": None, "old_torso_dx": 0.0, "front_limit_px": 20, "back_limit_px": 12}
    brief = {"character": "test", "short_name": "시험부", "stance": "bare", "dot_scale": 3, "cell": [60, 80],
             "origin": [30, 70], "columns": 4, "target_height": 20,
             "anims": {"idle": {"slots": 2, "cells": [0, 1], "frames": [frame, frame]},
                       "stand_main_light": {"slots": 3, "cells": [2, 3, 4], "frames": [
                           {**frame, "phase": "startup"}, {**frame, "phase": "active", "hit": 1},
                           {**frame, "phase": "recovery"}]}},
             "hits": [{"move": "jab", "anim": "stand_main_light", "hit": 1, "frame": 1, "band_px": [6, 15],
                       "front_px": 12}]}
    _write(tmp_path / "brief.json", brief)
    _png(tmp_path / "idle.png", _person())
    _write(tmp_path / "poses.json", {"poses": {"stand": "standing", "punch": "punch"},
                                     "sequences": {"idle": ["idle", "idle"],
                                                   "stand_main_light": ["stand", "punch", "stand"]}})
    (tmp_path / "generated").mkdir()
    _png(tmp_path / "generated" / "01-a.png", _sheet([_person(2), _person(2), _person(2, arm=8)]))
    _write(tmp_path / "generated" / "manifest.json",
           {"sheets": [{"file": "01-a.png", "columns": 4, "rows": 2, "reference_cell": 0,
                        "poses": [{"id": "stand", "description": "s"}, {"id": "punch", "description": "p"}]}]})
    return tmp_path


def _pose(pilot, name: str) -> np.ndarray:
    return np.asarray(Image.open(pilot / "poses" / f"{name}.png").convert("RGBA"))


def test_build_scales_each_sheet_by_its_reference_idle(pilot):
    hd_pilot.build(pilot)
    ys = np.flatnonzero(_pose(pilot, "stand")[:, :, 3].any(axis=1))
    assert ys[-1] + 1 - ys[0] == 20                                              # 기준 칸 40 → 목표 20


def test_build_puts_the_torso_on_the_origin_and_the_feet_on_the_floor(pilot):
    hd_pilot.build(pilot)
    stand = _pose(pilot, "stand")
    colors = torso_colors = hd_pilot.torso.sample_colors(np.asarray(Image.open(pilot / "idle.png").convert("RGBA")))
    assert abs(hd_pilot.torso.torso_x(stand, torso_colors) - 30) <= 0.5
    assert np.flatnonzero(stand[:, :, 3].any(axis=1))[-1] == 69                  # 발 줄(기준 y 70) 바로 위
    assert len(colors)


def test_build_keeps_the_old_cell_numbers(pilot):
    built = hd_pilot.build(pilot)
    manifest = json.loads((pilot / "test.json").read_text(encoding="utf-8"))
    assert manifest["animations"] == {"idle": [0, 1], "stand_main_light": [2, 3, 4]}
    assert (manifest["cell"], manifest["origin"], manifest["columns"]) == ([60, 80], [30, 70], 4)
    assert Image.open(pilot / "test.png").size == (4 * 60, 2 * 80)
    assert (built.poses, built.sheets, built.slots) == (3, 1, 5)
    names = json.loads((pilot / "animations.json").read_text(encoding="utf-8"))
    assert {row["id"]: row["poses"] for row in names["animations"]}["stand_main_light"] == ["stand", "punch", "stand"]


def test_build_uses_the_later_sheet_for_a_redrawn_pose(pilot):
    _png(pilot / "generated" / "01-a.png", _sheet([_person(2), _person(2), _person(2)]))          # 팔 없는 주먹
    _png(pilot / "generated" / "02-fix.png", _sheet([_person(2), _person(2, arm=8)]))
    manifest = json.loads((pilot / "generated" / "manifest.json").read_text(encoding="utf-8"))
    manifest["sheets"].append({"file": "02-fix.png", "columns": 4, "rows": 2, "reference_cell": 0,
                               "poses": [{"id": "punch", "description": "p2"}]})
    _write(pilot / "generated" / "manifest.json", manifest)
    hd_pilot.build(pilot)
    assert hd_pilot.check(pilot) == []


def test_build_refuses_two_figures_touching(pilot):
    sheet = _sheet([_person(2), _person(2), _person(2, arm=8)])
    sheet[60:64, 120:250] = JACKET                                               # 둘째·셋째 칸 인형을 잇는 막대
    _png(pilot / "generated" / "01-a.png", sheet)
    with pytest.raises(hd_pilot.PilotError, match="01-a.png"):
        hd_pilot.build(pilot)


def test_build_refuses_a_wrong_slot_count(pilot):
    _write(pilot / "poses.json", {"poses": {}, "sequences": {"idle": ["idle", "idle"],
                                                            "stand_main_light": ["stand", "punch"]}})
    with pytest.raises(hd_pilot.PilotError, match="stand_main_light"):
        hd_pilot.build(pilot)


def test_build_refuses_a_pose_that_no_sheet_drew(pilot):
    _write(pilot / "poses.json", {"poses": {}, "sequences": {"idle": ["idle", "idle"],
                                                            "stand_main_light": ["stand", "kick", "stand"]}})
    with pytest.raises(hd_pilot.PilotError, match="kick"):
        hd_pilot.build(pilot)


def test_check_reports_a_short_reach(pilot):
    _png(pilot / "generated" / "01-a.png", _sheet([_person(2), _person(2), _person(2)]))    # 앞끝 5, 목표 12±6
    hd_pilot.build(pilot)
    misses = hd_pilot.check(pilot)
    assert [(m.kind, m.pose, m.anim, m.frame) for m in misses] == [("reach", "punch", "stand_main_light", 1)]
    assert "punch" in (pilot / "check.md").read_text(encoding="utf-8")


def test_check_reports_art_past_the_back_limit(pilot):
    _png(pilot / "generated" / "01-a.png", _sheet([_person(2), _person(2, back=12), _person(2, arm=8)]))
    hd_pilot.build(pilot)
    assert {(m.kind, m.pose) for m in hd_pilot.check(pilot)} == {("back", "stand")}


def test_check_is_clean_when_the_reach_is_on_target(pilot):
    hd_pilot.build(pilot)
    assert hd_pilot.check(pilot) == []
    assert "어긋남 0" in (pilot / "check.md").read_text(encoding="utf-8")


def test_the_pilot_command_builds_and_checks(pilot):
    import subprocess
    import sys
    tool = ROOT / "tools" / "dev_ministry_fighter_pilot.py"
    for step, code in (("build", 0), ("check", 0)):
        done = subprocess.run([sys.executable, "-B", str(tool), step, "--out", str(pilot)], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8", timeout=120,
                              env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
        assert done.returncode == code, done.stderr
    assert (pilot / "check.md").is_file() and (pilot / "review.png").is_file()


def test_build_records_whether_each_torso_was_found(pilot):
    """최종 검토 I1: 몸통을 못 재 그림 가운데에 놓은 자세를 pose-index에 남긴다."""
    hd_pilot.build(pilot)
    records = {row["id"]: row for row in json.loads((pilot / "pose-index.json").read_text(encoding="utf-8"))}
    assert records["stand"]["torso_known"] is True and records["idle"]["torso_known"] is True


@needs_roster
def test_brief_measures_the_old_torso_with_the_same_rule_as_baking(tmp_path, edition):
    """해수부처럼 손으로 적은 몸통 규칙이 있으면 준비물의 옛 몸통도 그 규칙으로 잰다(굽기와 같은 기준)."""
    data = hd_pilot.brief("ocean", tmp_path, edition=edition)
    ocean = edition.fighters["ocean"]
    cells = hd_pilot.sheet_cells(ocean.sheet)
    idle = cells[ocean.sheet.animations["idle"][0]]
    expected = hd_pilot.torso.torso_rule("ocean", idle)(idle) - ocean.sheet.origin[0]
    assert data["anims"]["idle"]["frames"][0]["old_torso_dx"] == round(expected, 1)

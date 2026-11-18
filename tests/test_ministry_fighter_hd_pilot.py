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

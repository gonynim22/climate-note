"""「정부대전」 EXE용 자료 묶음(tools/ministry_fighter_pack.py)과 게임이 묶음을 읽는 길.

묶음은 PNG를 같은 이름의 무손실 WebP로 바꾸고, 새 그림이 모든 자리를 맡는 캐릭터의 옛 도트 그림을 뺀다. 화면이 한 화소도
달라지면 안 된다: 묶음의 모든 그림을 Qt로 풀어 원본과 견주고, 묶음으로 그린 화면을 저장소 자료로 그린 화면과 견준다.
"""
import json
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtGui import QImage

from ministry_fighter import content, ending, opening, render
from ministry_fighter.flow import Game
from ministry_fighter.match import Match
from tools import ministry_fighter_pack as packer

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "ministry_fighter" / "data"


def _png(path: Path, mode: str = "RGBA", size: tuple = (6, 4)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    for x in range(size[0]):
        for y in range(size[1]):
            image.putpixel((x, y), (40 * x, 60 * y, 200 - 30 * x, 0 if (x + y) % 3 == 0 else 255 - 20 * y))
    if mode == "P":
        image = image.convert("RGB").quantize(8)
    elif mode != "RGBA":
        image = image.convert(mode)
    image.save(path)


def _json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _tiny(source: Path, *, menu: bool = True, face: bool = True, portrait: bool = True) -> None:
    """옛 도트와 새 그림이 있는 캐릭터 a 하나, 효과 시트, 엔딩 WebP 한 장."""
    year = source / "2026"
    _json(year / "edition.json", {"year": 2026})
    for name in ("a", "effects"):
        _png(year / "sprites" / f"{name}.png")
        _json(year / "sprites" / f"{name}.json", {})
    _png(year / "sprites_hd" / "a.png", "P")
    _json(year / "sprites_hd" / "a.json", {})
    if menu:
        _png(year / "sprites_hd" / "menu" / "a.png", "P")
        _json(year / "sprites_hd" / "menu" / "a.json", {})
    _png(year / "sprites_hd" / "menu" / "portraits.png")
    _json(year / "sprites_hd" / "menu" / "portraits.json", {"animations": {"a": [0]} if portrait else {}})
    if face:
        _png(year / "faces" / "a.png")
    _png(year / "art" / "a.png", "RGB")
    (year / "ending").mkdir()
    Image.new("RGB", (8, 8), "#336699").save(year / "ending" / "dusk.webp", quality=75)
    _png(source / "banners" / "ko.png")


def _rgba(path: Path) -> bytes:
    with Image.open(path) as opened:
        return opened.convert("RGBA").tobytes()


# ── 묶음 도구 ──
def test_pack_turns_png_into_identical_lossless_webp_and_copies_the_rest(tmp_path):
    source, target = tmp_path / "data", tmp_path / "build" / "packed"
    _tiny(source)
    report = packer.pack(source, target, jobs=1)
    assert not list(target.rglob("*.png"))
    for name in ("2026/sprites/effects", "2026/sprites_hd/a", "2026/sprites_hd/menu/a", "2026/sprites_hd/menu/portraits",
                 "2026/faces/a", "2026/art/a", "banners/ko"):
        packed = target / f"{name}.webp"
        assert packed.read_bytes()[12:16] == b"VP8L", name                       # 무손실 WebP
        assert _rgba(packed) == _rgba(source / f"{name}.png"), name             # 투명 화소의 색까지 같다
    assert (target / "2026/ending/dusk.webp").read_bytes() == (source / "2026/ending/dusk.webp").read_bytes()
    assert (target / "2026/edition.json").read_bytes() == (source / "2026/edition.json").read_bytes()
    assert report["converted"] == 7 and report["reused"] == 0 and report["files"] == len(packer.packed_names(source))
    assert sorted(path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file()) \
        == packer.packed_names(source)
    assert not (target / "packed.manifest.json").exists()                       # 기록은 묶음 밖(EXE에 들어가지 않게)
    assert (target.parent / "packed.manifest.json").is_file()


def test_pack_drops_old_dots_only_when_new_art_covers_every_place(tmp_path):
    full = tmp_path / "full"
    _tiny(full)
    files, gone = packer.plan(full)
    assert gone == ["2026/sprites/a.png"]
    assert "2026/sprites/a.json" in files and "2026/sprites/a.webp" not in files   # 목록은 넣고 그림만 뺀다
    assert "2026/sprites/effects.webp" in files                                   # 효과 시트는 옛 도트가 아니다
    for missing in ("menu", "face", "portrait"):
        partial = tmp_path / missing
        _tiny(partial, **{missing: False})
        files, gone = packer.plan(partial)
        assert gone == [] and files["2026/sprites/a.webp"] == "2026/sprites/a.png", missing


def test_pack_reuses_unchanged_files_and_removes_stale_ones(tmp_path):
    source, target = tmp_path / "data", tmp_path / "packed"
    _tiny(source)
    packer.pack(source, target, jobs=1)
    again = packer.pack(source, target, jobs=1)
    assert again["converted"] == 0 and again["copied"] == 0 and again["reused"] == again["files"]
    _png(source / "banners" / "ko.png", size=(9, 5))                              # 원본이 바뀌면 그 파일만 다시
    (source / "2026" / "art" / "a.png").unlink()                                  # 원본에서 사라지면 묶음에서도
    (target / "2026" / "faces" / "a.webp").unlink()                               # 묶음 파일이 없어지면 다시
    changed = packer.pack(source, target, jobs=1)
    assert changed["converted"] == 2 and not (target / "2026" / "art").exists()
    assert _rgba(target / "banners" / "ko.webp") == _rgba(source / "banners" / "ko.png")
    assert (target / "2026" / "faces" / "a.webp").is_file()


def test_pack_stops_when_the_webp_differs_or_the_source_is_missing(tmp_path, monkeypatch):
    with pytest.raises(packer.PackError, match="게임 자료 폴더가 없습니다"):
        packer.pack(tmp_path / "absent", tmp_path / "packed")
    source = tmp_path / "data"
    _tiny(source)
    real_open = Image.open

    def lossy(target, *args, **kwargs):
        opened = real_open(target, *args, **kwargs)
        if not isinstance(target, (str, Path)):                                   # 다시 푼 것만 한 화소 바꾼다
            opened = opened.convert("RGBA")
            opened.putpixel((0, 0), (1, 2, 3, 4))
        return opened

    monkeypatch.setattr(Image, "open", lossy)
    with pytest.raises(packer.PackError, match="원본과 다릅니다"):
        packer.pack(source, tmp_path / "packed", jobs=1)
    assert not (tmp_path / "packed.manifest.json").exists()                       # 멈추면 기록을 남기지 않는다


def test_pack_runs_in_worker_processes(tmp_path):
    source = tmp_path / "data"
    _tiny(source)
    report = packer.pack(source, tmp_path / "packed", jobs=2)
    assert report["converted"] == 7
    assert _rgba(tmp_path / "packed" / "2026/art/a.webp") == _rgba(source / "2026/art/a.png")


# ── 게임이 묶음을 찾는 길 ──
def test_image_file_prefers_png_and_falls_back_to_packed_webp(tmp_path):
    _png(tmp_path / "both.png")
    Image.new("RGBA", (3, 2)).save(tmp_path / "both.webp", lossless=True)
    Image.new("RGBA", (5, 7)).save(tmp_path / "packed.webp", lossless=True)
    assert content.image_file(tmp_path / "both.png") == tmp_path / "both.png"
    assert content.image_file(tmp_path / "packed.png") == tmp_path / "packed.webp"
    assert content.image_file(tmp_path / "none.png") == tmp_path / "none.png"     # 없는 파일로 다루게 그대로
    assert content.image_file(tmp_path / "packed.json") == tmp_path / "packed.json"
    assert content.image_size(tmp_path / "both.png") == (6, 4)
    assert content.image_size(tmp_path / "packed.webp") == (5, 7)
    assert content.image_size(tmp_path / "none.png") is None


# ── 실제 자료 ──
# 실제 자료를 모두 무손실 WebP로 바꾸는 고정물이 혼자 돌 때 약 2분이고, 이를 처음 쓰는 시험의 준비 시간에 들어간다.
# 다른 무거운 작업과 겹치면 기본 한도 120초를 넘겨 멈췄다(2026-11-25 quick 두 판). 이 고정물을 쓰는 시험만 600초로 늘린다.
PACKING = pytest.mark.timeout(600)


@pytest.fixture(scope="module")
def packed(tmp_path_factory):
    target = tmp_path_factory.mktemp("ministry-fighter-pack") / "data"
    return target, packer.pack(DATA, target)


def _premultiplied(path: Path) -> QImage:
    return QImage(str(path)).convertToFormat(QImage.Format_ARGB32_Premultiplied)


@PACKING
def test_real_data_packs_smaller_without_png_or_replaced_dots(packed):
    target, report = packed
    edition = content.load_edition(DATA)
    assert not list(target.rglob("*.png"))
    assert report["skipped"] == sorted(f"2026/sprites/{ident}.png" for ident in edition.fighters)
    assert report["converted"] == len(list(DATA.rglob("*.png"))) - len(report["skipped"])
    assert report["bytes_after"] < report["bytes_before"] * 0.8
    assert (target / "2026" / "sprites" / "effects.webp").is_file()
    for ident in edition.fighters:
        assert (target / "2026" / "sprites" / f"{ident}.json").is_file()


@PACKING
def test_every_packed_picture_decodes_to_the_same_pixels_in_qt(packed, qapp):
    """EXE가 쓰는 Qt의 WebP 읽기로 풀어도 저장소 PNG와 화소가 같다(미리 곱한 알파: 게임이 칠하는 형식)."""
    target, _report = packed
    files, _gone = packer.plan(DATA)
    checked = 0
    for name, source in files.items():
        if source.endswith(".png"):
            original, again = _premultiplied(DATA / source), _premultiplied(target / name)
            assert not again.isNull() and again == original, name
            checked += 1
    assert checked > 100


@PACKING
def test_game_loads_the_packed_data(packed, qapp):
    target, _report = packed
    edition = content.load_edition(target)
    shipped = opening.load_opening(target, edition)
    ending.load_ending(target, edition, shipped.roll_call)
    source = content.load_edition(DATA)
    assert list(edition.fighters) == list(source.fighters)
    for ident, character in edition.fighters.items():
        assert not character.sheet.path.is_file()                                 # 옛 도트 그림은 묶음에 없다
        assert character.sheet_hd is not None and character.sheet_hd.path.suffix == ".webp"
        assert character.sheet_menu is not None and ident in edition.portraits.animations
        assert character.art.suffix == ".webp" and character.art_size == source.fighters[ident].art_size


@PACKING
def test_old_dots_may_be_missing_only_when_new_art_covers_the_character(packed, tmp_path, qapp):
    import shutil
    target, _report = packed
    for broken in ("2026/sprites_hd/climate.webp", "2026/sprites_hd/menu/climate.json", "2026/faces/climate.webp"):
        copy = tmp_path / broken.replace("/", "_")
        shutil.copytree(target, copy)
        (copy / broken).unlink()
        with pytest.raises(content.ContentError) as caught:
            content.load_edition(copy)
        assert any("climate" in problem for problem in caught.value.problems), broken
    copy = tmp_path / "portraits"
    shutil.copytree(target, copy)
    listing = copy / "2026" / "sprites_hd" / "menu" / "portraits.json"
    raw = json.loads(listing.read_text(encoding="utf-8"))
    del raw["animations"]["climate"]
    listing.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(content.ContentError):
        content.load_edition(copy)


def _tour(folder: Path, monkeypatch) -> list:
    """그 자료 폴더로 그린 화면들: 대전(스물두 명·무대 여섯), 오프닝, 제목, 엔딩, 일러스트, 얼굴 칸, 시작·결과 그림."""
    monkeypatch.setattr(content, "data_folder", lambda: folder)
    edition = content.load_edition(folder)
    shipped = opening.load_opening(folder, edition)
    finale = ending.load_ending(folder, edition, shipped.roll_call)
    painter = render.GamePainter(edition, shipped, finale, hd=True)
    shots = []
    fighters, arenas = list(edition.fighters.values()), list(edition.arenas)
    for index in range(0, len(fighters), 2):
        match = Match(fighters[index], fighters[index + 1], intro=False)
        shots.append(painter.scene.paint_scaled(match, 3, arena=arenas[index // 2 % len(arenas)]))
        overlay = QImage(shots[-1])
        from PySide6.QtGui import QPainter
        brush = QPainter(overlay)
        try:
            painter.scene.overlay(brush, match, 3)
        finally:
            brush.end()
        shots.append(overlay)
    game = Game(edition, opening=shipped, ending=finale, play_opening=True)
    game.show(True)
    for tick in range(shipped.length + 30):
        if tick % 90 == 0 or tick == shipped.length + 29:
            shots.append(painter.frame(game, 3))
        game.tick()
    replay = Game(edition, opening=shipped, ending=finale)
    replay.preview_ending("land")
    for tick in range(finale.length):
        if tick % 240 == 0:
            shots.append(painter.frame(replay, 3))
        replay.tick()
    for ident in edition.fighters:
        shots.append(painter.art(ident, 300, 330))
        shots.append(painter.scene.face(ident))
    shots.extend(painter.scene.banner(f"banner:{path.stem}") for path in sorted((DATA / "banners").glob("*.png")))
    assert all(shot is not None and not shot.isNull() for shot in shots)
    return [shot.convertToFormat(QImage.Format_ARGB32_Premultiplied) for shot in shots]


@PACKING
def test_packed_data_draws_the_same_screens_as_the_repository_data(packed, qapp, monkeypatch):
    target, _report = packed
    before, after = _tour(DATA, monkeypatch), _tour(target, monkeypatch)
    assert len(before) == len(after) > 80
    differ = [index for index, (a, b) in enumerate(zip(before, after)) if a != b]
    assert differ == []


@PACKING
def test_pack_copies_music_files_as_they_are(packed):
    """곡 자료(.mid)는 바꾸지 않고 그대로 묶는다(음악 설계 9절)."""
    target, _ = packed
    music = sorted((DATA / "music").glob("*.mid"))
    assert music
    for path in music:
        assert (target / "music" / path.name).read_bytes() == path.read_bytes(), path.name

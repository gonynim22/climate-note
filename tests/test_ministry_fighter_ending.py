"""「정부대전」 엔딩(엔딩 설계 2026-11-16): 자료 읽기와 그림 크기."""
import json
from pathlib import Path
import shutil

import pytest

from ministry_fighter import content, ending, opening

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "ministry_fighter" / "data"
ENDING = DATA / "2026" / "ending"


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


@pytest.fixture(scope="module")
def shipped_opening(edition):
    return opening.load_opening(DATA, edition)


@pytest.fixture(scope="module")
def shipped(edition, shipped_opening):
    return ending.load_ending(DATA, edition, shipped_opening.roll_call)


def _copy_data(tmp_path: Path) -> Path:
    folder = tmp_path / "data"
    shutil.copytree(DATA, folder)
    return folder


def _edit(folder: Path, change) -> None:
    path = folder / "2026" / "ending" / "ending.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    change(raw)
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")


# ── 자료 ──

def test_shipped_ending_loads_with_twenty_captains(shipped, shipped_opening):
    roll = [entry.id for entry in shipped_opening.roll_call]
    assert set(shipped.captains) == set(roll) and len(roll) == 20
    assert shipped.length == 3900 and shipped.scenes == (0, 540, 1440, 2100, 2700, 3360)
    assert shipped.captains["climate"].partner == "industry"
    assert shipped.captains["defense"].partner == "interior"
    assert len({captain.partner for captain in shipped.captains.values()}) == 20
    assert all(len(captain.lines) == 2 for captain in shipped.captains.values())
    assert shipped.credits[0] == ("만든이", "기후에너지환경부 보문산불주먹")
    assert shipped.farewell[-1] == "내년 대회에서 다시 만나요."
    assert [line.who for line in shipped.lines["wake"]] == ["finance", "budget"]
    assert {line.who for line in shipped.lines["night"]} == {None}
    assert shipped.names["family"][0] == "성평등부" and set(shipped.names) == set(roll)    # 명단 밖도 출전 순서에서
    assert set(shipped.pictures) == {*ending.COMMON, *(f"captain_{ident}" for ident in roll)}


def _drop_sme(raw):
    del raw["captains"]["sme"]


def _bad_speaker(raw):
    raw["lines"]["dusk"][0]["who"] = "nobody"


def _empty_text(raw):
    raw["lines"]["spring"][1]["text"] = ""


def _self_partner(raw):
    raw["captains"]["climate"]["partner"] = "climate"


def _same_partner(raw):
    raw["captains"]["climate"]["partner"] = raw["captains"]["defense"]["partner"]


def _shrinking_scenes(raw):
    raw["scenes"] = [0, 540, 500, 2100, 2700, 3360]


def _no_picture(folder):
    (folder / "2026" / "ending" / "captain_sme.webp").unlink()


def _small_picture(folder):
    from PIL import Image
    Image.new("RGB", (100, 56), "#336699").save(folder / "2026" / "ending" / "dusk.webp", quality=90)


@pytest.mark.parametrize("change, in_files", [
    (_self_partner, False), (_same_partner, False), (_drop_sme, False), (_bad_speaker, False), (_empty_text, False),
    (_no_picture, True), (_small_picture, True), (_shrinking_scenes, False)])
def test_bad_ending_data_are_problems(tmp_path, edition, shipped_opening, change, in_files):
    folder = _copy_data(tmp_path)
    if in_files:
        change(folder)
    else:
        _edit(folder, change)
    with pytest.raises(content.ContentError) as caught:
        ending.load_ending(folder, edition, shipped_opening.roll_call)
    assert caught.value.problems


def test_image_size_reads_three_webp_kinds(tmp_path):
    """손실(VP8 ), 무손실(VP8L), 알파 있는 손실(VP8X)의 머리에서 크기를 읽고, PNG·빈 파일은 None."""
    from PIL import Image
    kinds = {}
    for name, mode, options in (("lossy", "RGB", {"quality": 90}), ("lossless", "RGB", {"lossless": True}),
                                ("alpha", "RGBA", {"quality": 90})):
        path = tmp_path / f"{name}.webp"
        Image.new(mode, (1344, 756), (10, 120, 200, 128)[:len(mode)]).save(path, **options)
        kinds[path.read_bytes()[12:16]] = ending.image_size(path)
    assert kinds == {b"VP8 ": (1344, 756), b"VP8L": (1344, 756), b"VP8X": (1344, 756)}
    Image.new("RGB", (20, 10)).save(tmp_path / "picture.png")
    (tmp_path / "empty.webp").write_bytes(b"")
    assert ending.image_size(tmp_path / "picture.png") is None and ending.image_size(tmp_path / "empty.webp") is None
    assert ending.image_size(tmp_path / "missing.webp") is None


def test_ending_pictures_fit_the_size_limit():
    pictures = sorted(ENDING.glob("*.webp"))
    assert len(pictures) == 23
    assert sum(path.stat().st_size for path in pictures) <= ending.LIMIT_BYTES

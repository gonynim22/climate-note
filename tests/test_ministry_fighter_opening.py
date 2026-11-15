"""「정부대전」 오프닝(오프닝 설계 2026-11-15): 자료 읽기와 장면 층."""
import json
from pathlib import Path
import shutil

import pytest

from ministry_fighter import content, opening

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "ministry_fighter" / "data"
ROLL_CALL = ["budget", "finance", "science", "education", "foreign", "unification", "justice", "defense", "interior",
             "veterans", "culture", "agriculture", "industry", "welfare", "climate", "labor", "family", "land", "ocean",
             "sme"]


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


@pytest.fixture(scope="module")
def shipped(edition):
    return opening.load_opening(DATA, edition)


def _copy_data(tmp_path: Path) -> Path:
    folder = tmp_path / "data"
    shutil.copytree(DATA, folder)
    return folder


def _edit_opening(folder: Path, change) -> None:
    path = folder / "2026" / "opening" / "opening.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    change(raw)
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")


def _problems(folder: Path, edition) -> str:
    with pytest.raises(content.ContentError) as caught:
        opening.load_opening(folder, edition)
    assert caught.value.problems
    return "\n".join(caught.value.problems)


# ── 자료 ──

def test_shipped_opening_loads_with_twenty_in_law_order(shipped):
    assert [entry.id for entry in shipped.roll_call] == ROLL_CALL
    assert shipped.length == 1800 and shipped.scenes == (0, 180, 300, 960, 1260, 1500)
    assert shipped.pair == ("climate", "defense") and set(shipped.pictures) == set(opening.PICTURES)
    assert shipped.arenas == {"clash": "parade", "boss": "cyber", "menu": "sejong"}
    assert shipped.texts == {"dawn_1": "해마다 한 번,", "dawn_2": "스무 부처가 한자리에",
                             "festival": "범정부 친선 무술 대회", "boss": "???", "press": "아무 키나 누르세요"}
    assert all(shipped.sizes[name] for name in opening.PICTURES)


def test_roster_names_and_colors_come_from_the_characters(edition, shipped):
    found = {entry.id: entry for entry in shipped.roll_call}
    for ident, character in edition.characters.items():
        assert (found[ident].name, found[ident].short_name, found[ident].accent, found[ident].art) == \
            (character.name, character.short_name, character.accent, character.art)


def test_every_roll_call_member_has_art_and_a_face_box(shipped):
    assert all(entry.art.is_file() and len(entry.art_size) == 2 for entry in shipped.roll_call)
    assert set(shipped.faces) == {entry.id for entry in shipped.roll_call}
    for entry in shipped.roll_call:
        x, y, w, h = shipped.faces[entry.id]
        assert w == h > 0 and x >= 0 and y >= 0 and x + w <= entry.art_size[0] and y + h <= entry.art_size[1]


def test_a_missing_picture_rejects_the_whole_opening(edition, tmp_path):   # Review Focus 3
    copy = _copy_data(tmp_path)
    (copy / "2026" / "opening" / "clash.png").unlink()
    assert "clash.png" in _problems(copy, edition)


def test_a_broken_picture_rejects_the_whole_opening(edition, tmp_path):
    copy = _copy_data(tmp_path)
    (copy / "2026" / "opening" / "bosses.png").write_bytes(b"not a png")
    assert "bosses.png" in _problems(copy, edition)


def test_a_missing_opening_file_is_a_problem(edition, tmp_path):
    copy = _copy_data(tmp_path)
    (copy / "2026" / "opening" / "opening.json").unlink()
    assert "opening.json" in _problems(copy, edition)


@pytest.mark.parametrize("change, word", [
    (lambda raw: raw["roll_call"].pop(), "roll_call"),
    (lambda raw: raw["roll_call"].append("climate"), "roll_call"),
    (lambda raw: raw.update(pair=["climate", "nobody"]), "pair"),
    (lambda raw: raw["arenas"].update(boss="moon"), "arenas"),
    (lambda raw: raw["extra"]["land"].update(accent="blue"), "land"),
    (lambda raw: raw["extra"].pop("ocean"), "ocean"),
    (lambda raw: raw["extra"].update(climate={"name": "기후부처", "short_name": "기후부", "accent": "#25a797"}),
     "climate"),
    (lambda raw: raw["faces"].update(sme=[0, 0, 10, 12]), "sme"),
    (lambda raw: raw["faces"].pop("budget"), "budget"),
    (lambda raw: raw.update(scenes=[0, 180, 300]), "scenes"),
    (lambda raw: raw["texts"].pop("press"), "texts"),
    (lambda raw: raw["pictures"].pop("ink"), "ink"),
])
def test_bad_opening_data_is_named(edition, tmp_path, change, word):
    copy = _copy_data(tmp_path)
    _edit_opening(copy, change)
    assert word in _problems(copy, edition)

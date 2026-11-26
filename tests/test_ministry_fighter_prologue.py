"""「정부대전」 첫판 이야기(4판 대회·첫판 이야기 설계 2026-11-26 6절): 자료(prologue.json·그림 스물)와 장면."""
import json
from pathlib import Path
import shutil

from PIL import Image
import pytest

from ministry_fighter import content, ending_scenes, opening, prologue, screens
from ministry_fighter.view_math import VIEW_W

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
LINES_JSON = DATA / "2026" / "prologue" / "prologue.json"


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


@pytest.fixture(scope="module")
def roll_call(edition):
    return opening.load_opening(DATA, edition).roll_call


def _shipped_lines() -> dict:
    return json.loads(LINES_JSON.read_text(encoding="utf-8"))["captains"]


def _folder(tmp_path: Path, roll_call, *, size=(1344, 756), skip: str | None = None, pad: int = 0,
            change=None) -> Path:
    """실제 대사(prologue.json 사본)와 Pillow로 만든 그림 스물이 든 임시 data 폴더."""
    base = tmp_path / "data" / "2026" / "prologue"
    base.mkdir(parents=True)
    raw = json.loads(LINES_JSON.read_text(encoding="utf-8"))
    if change is not None:
        change(raw)
    (base / "prologue.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    for entry in roll_call:
        if entry.id == skip:
            continue
        path = base / f"prologue_{entry.id}.webp"
        Image.new("RGB", size, (20, 30, 60)).save(path, "WEBP", quality=50)
    if pad:
        first = base / f"prologue_{roll_call[0].id}.webp"
        with open(first, "ab") as handle:
            handle.write(b"\0" * pad)                    # 머리는 그대로라 크기는 읽히고, 파일만 커진다
    return tmp_path / "data"


# ── 자료 ──

def test_shipped_lines_cover_the_roll_call(roll_call):
    """스무 명 모두 대사 세 줄(빈 줄 없음), 출전 순서 밖의 식별자는 없다."""
    captains = _shipped_lines()
    assert set(captains) == {entry.id for entry in roll_call} and len(captains) == 20
    for ident, item in captains.items():
        assert isinstance(item["scene"], str) and item["scene"].strip(), ident
        assert len(item["lines"]) == prologue.LINES == 3, ident
        assert all(isinstance(line, str) and line.strip() for line in item["lines"]), ident


def test_each_line_fits_the_band(roll_call):
    """글 띠 한 줄(말하는 사람 약칭 + 대사)이 화면 폭 안에 든다(엔딩과 같은 글자 크기)."""
    shorts = {entry.id: entry.short_name for entry in roll_call}
    for ident, item in _shipped_lines().items():
        for line in item["lines"]:
            words = f"{shorts[ident]} {line}"
            assert screens.text_width(words, ending_scenes.TEXT_PX) <= VIEW_W - 8, words


def test_loads_with_pictures(tmp_path, roll_call):
    loaded = prologue.load_prologue(_folder(tmp_path, roll_call), roll_call)
    assert set(loaded.lines) == set(loaded.pictures) == set(loaded.names) == {entry.id for entry in roll_call}
    assert loaded.lines["climate"] == tuple(_shipped_lines()["climate"]["lines"])
    climate = next(entry for entry in roll_call if entry.id == "climate")
    assert loaded.names["climate"] == (climate.short_name, climate.accent)
    assert loaded.pictures["climate"].name == "prologue_climate.webp"
    assert prologue.picture_name("climate") == "prologue:climate"


def test_shipped_prologue_loads(roll_call):
    """실제 자료(대사와 그림 스물)가 읽힌다."""
    loaded = prologue.load_prologue(DATA, roll_call)
    assert set(loaded.pictures) == {entry.id for entry in roll_call} and len(loaded.lines) == 20


def _drop(ident):
    return lambda raw: raw["captains"].pop(ident)


def _set_lines(ident, lines):
    return lambda raw: raw["captains"][ident].update(lines=lines)


@pytest.mark.parametrize("options", [
    {"change": _drop("labor")},                                          # 주장 하나 빠짐
    {"change": _set_lines("climate", ["한 줄", "두 줄"])},                 # 두 줄
    {"change": _set_lines("climate", ["한 줄", " ", "세 줄"])},             # 빈 줄
    {"change": _set_lines("climate", ["한 줄", 2, "세 줄"])},               # 글이 아님
    {"change": lambda raw: raw["captains"].update(nobody={"scene": "x", "lines": ["a", "b", "c"]})},   # 출전 순서 밖
    {"change": lambda raw: raw.update(captains=[1, 2])},                  # 형식
    {"skip": "budget"},                                                  # 그림 하나 없음
    {"size": (1280, 720)},                                               # 그림 크기
    {"pad": prologue.LIMIT_BYTES},                                       # 그림 합계가 상한을 넘음
])
def test_bad_prologue_data_are_problems(tmp_path, roll_call, options):
    with pytest.raises(content.ContentError):
        prologue.load_prologue(_folder(tmp_path, roll_call, **options), roll_call)


def test_missing_prologue_json_is_a_problem(tmp_path, roll_call):
    with pytest.raises(content.ContentError):
        prologue.load_prologue(tmp_path / "data", roll_call)

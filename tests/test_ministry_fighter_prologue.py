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
            change=None, skip_cut2: str | None = None) -> Path:
    """실제 대사(prologue.json 사본)와 Pillow로 만든 그림 마흔(주장마다 1컷·2컷)이 든 임시 data 폴더."""
    base = tmp_path / "data" / "2026" / "prologue"
    base.mkdir(parents=True)
    raw = json.loads(LINES_JSON.read_text(encoding="utf-8"))
    if change is not None:
        change(raw)
    (base / "prologue.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    for entry in roll_call:
        if entry.id == skip:
            continue
        Image.new("RGB", size, (20, 30, 60)).save(base / f"prologue_{entry.id}.webp", "WEBP", quality=50)
        if entry.id != skip_cut2:
            Image.new("RGB", size, (60, 30, 20)).save(base / f"prologue_{entry.id}_2.webp", "WEBP", quality=50)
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
    ids = {entry.id for entry in roll_call}
    assert set(loaded.lines) == set(loaded.names) == ids
    assert set(loaded.pictures) == ids | {f"{ident}_2" for ident in ids}          # 주장마다 1컷·2컷(설계 6.7)
    assert loaded.lines["climate"] == tuple(_shipped_lines()["climate"]["lines"])
    climate = next(entry for entry in roll_call if entry.id == "climate")
    assert loaded.names["climate"] == (climate.short_name, climate.accent)
    assert loaded.pictures["climate"].name == "prologue_climate.webp"
    assert loaded.pictures["climate_2"].name == "prologue_climate_2.webp"
    assert prologue.picture_name("climate") == prologue.picture_name("climate", 1) == "prologue:climate"
    assert prologue.picture_name("climate", 2) == "prologue:climate_2"
    assert prologue.CUTS == 2 and prologue.LIMIT_BYTES == 6 * 1024 * 1024


def test_shipped_prologue_loads(roll_call):
    """실제 자료(대사와 그림 스물)가 읽힌다."""
    loaded = prologue.load_prologue(DATA, roll_call)
    assert len(loaded.pictures) == 40 and len(loaded.lines) == 20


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
    {"skip_cut2": "labor"},                                              # 2컷 하나 없음
    {"size": (1280, 720)},                                               # 그림 크기
    {"pad": prologue.LIMIT_BYTES},                                       # 그림 합계가 상한을 넘음
])
def test_bad_prologue_data_are_problems(tmp_path, roll_call, options):
    with pytest.raises(content.ContentError):
        prologue.load_prologue(_folder(tmp_path, roll_call, **options), roll_call)


def test_missing_prologue_json_is_a_problem(tmp_path, roll_call):
    with pytest.raises(content.ContentError):
        prologue.load_prologue(tmp_path / "data", roll_call)


# ── 장면(계획 과제 4) ──

from ministry_fighter import labels, prologue_scenes  # noqa: E402
from ministry_fighter.hud import WHITE  # noqa: E402
from ministry_fighter.view_math import VIEW_H  # noqa: E402


@pytest.fixture(scope="module")
def shipped(roll_call):
    return prologue.load_prologue(DATA, roll_call)


def _all(shot, kind):
    return [item for layout in shot.layers for item in getattr(layout, kind)]


def _band(shot):
    """글 띠의 글자(화면 아래 절반)."""
    return [text for text in _all(shot, "texts") if text.y > VIEW_H // 2]


def _middles():
    return [(prologue_scenes.line_start(index) + prologue_scenes.line_start(index + 1)) // 2
            for index in range(prologue.LINES)]


def test_prologue_timeline():
    """떠오름 0.5초(30틱) + 세 줄 × 3.5초(210틱) + 어두워짐 0.5초 = 690틱(설계 6.2·6.3)."""
    assert prologue_scenes.LENGTH == 690
    assert prologue_scenes.line_start(0) == 30 and prologue_scenes.line_start(1) == 240
    assert prologue_scenes.skip_to(0) == prologue_scenes.skip_to(30) == 240
    assert prologue_scenes.skip_to(300) == 450
    assert prologue_scenes.skip_to(450) == prologue_scenes.skip_to(659) == prologue_scenes.LENGTH


def test_one_line_at_a_time_with_the_captain_name(shipped):
    for captain in ("climate", "budget", "family"):
        short, accent = shipped.names[captain]
        for index, tick in enumerate(_middles()):
            band = _band(prologue_scenes.scene(shipped, captain, tick))
            assert [(text.lead, text.text, text.color) for text in band] == [(short, shipped.lines[captain][index], WHITE)]
            assert band[0].lead_color == prologue_scenes.speaker_color(accent)
    for tick in range(0, prologue_scenes.LENGTH, 5):
        assert len({text.y for text in _band(prologue_scenes.scene(shipped, "climate", tick))}) <= 1, tick


def test_tag_names_the_night_and_the_captain(shipped):
    shot = prologue_scenes.scene(shipped, "labor", _middles()[1])
    words = [text.text for text in _all(shot, "texts") if text.y < VIEW_H // 2]
    assert words == [f"{labels.PROLOGUE_TAG} · {shipped.names['labor'][0]}"]
    assert shipped.names["labor"][1].lower() in {box.color.lower() for box in _all(shot, "boxes")}


def test_picture_fades_in_and_out(shipped):
    def alpha(tick, name):
        pictures = _all(prologue_scenes.scene(shipped, "climate", tick), "pictures")
        assert [item.name for item in pictures] == [name]
        return pictures[0].alpha
    assert alpha(0, "prologue:climate") < 255 and alpha(100, "prologue:climate") == 255
    assert alpha(prologue_scenes.LENGTH - 1, "prologue:climate_2") < 255          # 끝 어두워짐은 2컷에(설계 6.7)


def _names(tick, motion=True, shipped=None):
    return [(item.name, item.alpha) for item in _all(prologue_scenes.scene(shipped, "climate", tick, motion), "pictures")]


def test_first_line_shows_the_first_cut(shipped):
    for tick in (100, prologue.CUT_AT - 1):
        assert [name for name, _ in _names(tick, shipped=shipped)] == ["prologue:climate"], tick


def test_second_cut_from_the_second_line(shipped):
    """둘째 대사(CUT_AT = line_start(1))부터 2컷, CUT_FADE틱 동안 1컷 위로 떠오른다(설계 6.7)."""
    assert prologue.CUT_AT == prologue.line_start(1) == 240 and prologue.CUT_FADE == 12
    for tick in (prologue.CUT_AT + prologue.CUT_FADE, 450, 600):
        assert [name for name, _ in _names(tick, shipped=shipped)] == ["prologue:climate_2"], tick
    (first, first_alpha), (second, second_alpha) = _names(prologue.CUT_AT + 6, shipped=shipped)
    assert (first, second) == ("prologue:climate", "prologue:climate_2") and first_alpha > second_alpha > 0


def _box(tick, motion=True, shipped=None):
    item = _all(prologue_scenes.scene(shipped, "climate", tick, motion), "pictures")[-1]
    return item.x, item.y, item.w, item.h


def test_second_cut_zooms_in(shipped):
    """2컷은 가운데를 기준으로 천천히 다가간다(ZOOM_CUT2 1.0 → 1.06)."""
    assert prologue_scenes.ZOOM_CUT2 == (1.0, 1.06)
    early, late = _box(300, shipped=shipped), _box(600, shipped=shipped)
    assert late[2] > early[2] and late[3] > early[3]
    for x, y, w, h in (early, late):
        assert abs((x + w / 2) - VIEW_W / 2) < 0.5 and abs((y + h / 2) - VIEW_H / 2) < 0.5


def test_motion_off_cuts_without_overlap(shipped):
    assert [name for name, _ in _names(prologue.CUT_AT - 1, False, shipped)] == ["prologue:climate"]
    assert [name for name, _ in _names(prologue.CUT_AT, False, shipped)] == ["prologue:climate_2"]
    assert _box(300, False, shipped) == _box(600, False, shipped)


def test_skip_lands_on_the_second_cut(shipped):
    """첫 줄에서 Z로 넘기면 2컷이 떠오르기 시작하는 틱이다."""
    assert prologue.skip_to(60) == prologue.CUT_AT
    assert "prologue:climate_2" in [name for name, _ in _names(prologue.CUT_AT, shipped=shipped)]


def test_motion_off_holds_the_picture_still(shipped):
    still = [prologue_scenes.scene(shipped, "climate", tick, motion=False) for tick in (100, 600)]
    boxes = [[(item.x, item.y, item.w, item.h) for item in _all(shot, "pictures")] for shot in still]
    assert boxes[0] == boxes[1]
    moving = [prologue_scenes.scene(shipped, "climate", tick) for tick in (100, 600)]
    assert [(item.x, item.y) for item in _all(moving[0], "pictures")] != [(item.x, item.y) for item in _all(moving[1], "pictures")]
    for index in range(prologue.LINES):                       # 줄의 첫 틱·끝 틱: 켜면 옅고 끄면 끊어서 바로 다 보인다
        for tick in (prologue_scenes.line_start(index), prologue_scenes.line_start(index + 1) - 1):
            still_band = _band(prologue_scenes.scene(shipped, "climate", tick, motion=False))
            moving_band = _band(prologue_scenes.scene(shipped, "climate", tick))
            assert [text.alpha for text in still_band] == [255], (index, tick)
            assert [text.alpha for text in moving_band][0] < 255, (index, tick)
    first = _all(prologue_scenes.scene(shipped, "climate", 0, motion=False), "pictures")
    assert [item.alpha for item in first] == [255]                # 그림도 떠오르지 않고 처음부터 다 보인다


def test_every_prologue_tick_stays_on_screen(shipped):
    for captain in ("climate", "labor", "budget"):
        for tick in range(0, prologue_scenes.LENGTH, 15):
            shot = prologue_scenes.scene(shipped, captain, tick)
            for box in _all(shot, "boxes"):
                assert 0 <= box.x and box.x + box.w <= VIEW_W and 0 <= box.y and box.y + box.h <= VIEW_H, (tick, box)
            for item in _all(shot, "pictures"):
                covers = item.x <= 0 and item.y <= 0 and item.x + item.w >= VIEW_W and item.y + item.h >= VIEW_H
                assert covers, (tick, item)
            for text in _all(shot, "texts"):
                assert 0 <= text.x <= VIEW_W and 0 <= text.y and text.y + text.px <= VIEW_H, (tick, text.text)


def test_prologue_art_table_covers_the_roll_call(roll_call):
    """배포 전 지킴(최종 검토 2026-11-26): 그림 마흔이 모두 Codex 원본에서 만든 것이다(임시 그림이 남지 않는다).
    그림 정리 도구가 원본 해시를 적는 표(prologue_art.json)에 출전 순서 스무 명의 1컷·2컷(설계 6.7) 열쇠가 모두 있어야 한다."""
    table = json.loads((DATA.parent.parent / "tools" / "ministry_fighter_art" / "prologue_art.json").read_text(encoding="utf-8"))
    assert set(table) == {key for entry in roll_call for key in (entry.id, f"{entry.id}_2")}
    assert all(len(item["source"]) == 16 for item in table.values())


def test_prologue_pictures_are_the_captains_two():
    assert prologue_scenes.pictures("labor") == ("prologue:labor", "prologue:labor_2")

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
    assert shipped.length == 5790 and shipped.scenes == (0, 540, 1440, 2100, 2700, 3300, 3960)
    assert shipped.captains["climate"].partner == "industry"
    assert shipped.captains["defense"].partner == "interior"
    assert len({captain.partner for captain in shipped.captains.values()}) == 20
    assert all(len(captain.lines) == 2 for captain in shipped.captains.values())
    assert shipped.credits[0] == ("만든이", "기후에너지환경부 보문산불주먹")
    assert shipped.farewell[-1] == "내년 대회에서 다시 만나요."
    assert [line.who for line in shipped.lines["wake"]] == ["finance", "budget"]
    assert {line.who for line in shipped.lines["night"]} == {None}
    assert [line.text for line in shipped.lines["comfort"]] == ["그때, 누군가 먼저 손을 내밀었다.", "\"같이 가요. 다들 기다려요.\""]
    assert {line.who for line in shipped.lines["comfort"]} == {None}                   # 실루엣은 누구도 아니다
    assert shipped.names["family"][0] == "성평등부" and set(shipped.names) == set(roll)    # 명단 밖도 출전 순서에서
    assert set(shipped.pictures) == {*ending.COMMON, *(f"captain_{ident}" for ident in roll), ending.TEASER}


# ── 크레딧 중간 2027 예고(계획 2026-11-19 과제 1) ──

def test_shipped_ending_has_the_2027_teaser(shipped):
    assert shipped.length == 5790 and shipped.scenes == (0, 540, 1440, 2100, 2700, 3300, 3960)
    assert shipped.teaser == ending.Teaser(195, "???", "다음 판은… 우리 차례다.", ("그들은", "정부대전 2027로 돌아온다."))
    assert shipped.teaser_span() == (4155, 5445) and shipped.credit_ticks() == 540
    assert ending.image_size(shipped.pictures["teaser"]) == ending.PICTURE_SIZE


def _without_teaser(folder):
    def change(raw):
        del raw["teaser"]
        raw["length"] = 4500                         # 크레딧 시작 3960 + 540
    _edit(folder, change)
    (folder / "2026" / "ending" / "teaser.webp").unlink()


def test_ending_without_teaser_keeps_the_old_credits(tmp_path, edition, shipped_opening):
    folder = _copy_data(tmp_path)
    _without_teaser(folder)
    story = ending.load_ending(folder, edition, shipped_opening.roll_call)
    assert story.teaser is None and story.teaser_span() is None and story.credit_ticks() == 540
    assert "teaser" not in story.pictures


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
    raw["scenes"] = [0, 540, 500, 2100, 2700, 3300, 3960]


def _no_picture(folder):
    (folder / "2026" / "ending" / "captain_sme.webp").unlink()


def _small_picture(folder):
    from PIL import Image
    Image.new("RGB", (100, 56), "#336699").save(folder / "2026" / "ending" / "dusk.webp", quality=90)


def _teaser_at_zero(raw):
    raw["teaser"]["at"] = 0


def _teaser_past_credits(raw):
    raw["teaser"]["at"] = 540                       # 예고를 뺀 크레딧 길이와 같다


def _teaser_no_text(raw):
    raw["teaser"]["text"] = ""


def _teaser_no_who(raw):
    del raw["teaser"]["who"]


def _teaser_short_ending(raw):
    raw["length"] = 4600                            # 예고를 빼면 크레딧이 −650틱


def _teaser_no_card(raw):
    del raw["teaser"]["card"]


def _teaser_card_text(raw):
    raw["teaser"]["card"] = "그들은"                 # 줄 목록이 아니다


def _teaser_card_blank(raw):
    raw["teaser"]["card"] = ["그들은", " "]


def _teaser_card_three(raw):
    raw["teaser"]["card"] = ["그들은", "정부대전 2027로", "돌아온다."]


def _no_teaser_picture(folder):
    (folder / "2026" / "ending" / "teaser.webp").unlink()


@pytest.mark.parametrize("change, in_files", [
    (_self_partner, False), (_same_partner, False), (_drop_sme, False), (_bad_speaker, False), (_empty_text, False),
    (_no_picture, True), (_small_picture, True), (_shrinking_scenes, False),
    (_teaser_at_zero, False), (_teaser_past_credits, False), (_teaser_no_text, False), (_teaser_no_who, False),
    (_teaser_short_ending, False), (_no_teaser_picture, True), (_teaser_no_card, False), (_teaser_card_text, False),
    (_teaser_card_blank, False), (_teaser_card_three, False)])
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
    assert len(pictures) == 25                      # 공통 넷(내민 손 2026-11-27) + 주장 스물 + 예고
    assert sum(path.stat().st_size for path in pictures) <= ending.LIMIT_BYTES


# ── 엔딩 장면(계획 과제 8) ──

from ministry_fighter import ending_scenes, screens  # noqa: E402
from ministry_fighter.hud import GOLD, WHITE  # noqa: E402
from ministry_fighter.view_math import VIEW_H, VIEW_W  # noqa: E402


def _shot(shipped, edition, captain, tick, motion=True, sizes=None):
    return ending_scenes.scene(shipped, edition, captain, tick, motion, sizes=sizes)


def _all(shot, kind):
    return [item for layout in shot.layers for item in getattr(layout, kind)]


def _band(shot):
    """글 띠의 글자(화면 아래 절반)."""
    return [text for text in _all(shot, "texts") if text.y > VIEW_H // 2]


def _checkpoints(shipped):
    starts = shipped.scenes + (shipped.length,)
    for start, end in zip(starts, starts[1:]):
        yield start
        yield (start + end) // 2
    if shipped.teaser_span() is not None:                                      # 예고 구간(깨짐 조각·암전·그림)
        yield from range(*shipped.teaser_span(), 15)
    yield shipped.length - 1


def test_every_ending_tick_stays_on_screen(edition, shipped, shipped_opening):
    for captain in ("climate", "labor", "budget"):
        for tick in _checkpoints(shipped):
            shot = _shot(shipped, edition, captain, tick, sizes=shipped_opening.sizes)
            for box in _all(shot, "boxes"):
                assert 0 <= box.x and box.x + box.w <= VIEW_W and 0 <= box.y and box.y + box.h <= VIEW_H, (tick, box)
            for item in _all(shot, "pictures"):
                inside = 0 <= item.x and item.x + item.w <= VIEW_W and 0 <= item.y and item.y + item.h <= VIEW_H
                covers = item.x <= 0 and item.y <= 0 and item.x + item.w >= VIEW_W and item.y + item.h >= VIEW_H
                assert inside or covers, (tick, item)
            for text in _all(shot, "texts"):
                assert 0 <= text.x <= VIEW_W and 0 <= text.y and text.y + text.px <= VIEW_H, (tick, text.text)
            for figure in _all(shot, "figures"):
                assert 0 <= figure.x <= VIEW_W and 0 <= figure.y <= VIEW_H, (tick, figure)


def test_only_the_captain_scene_changes_with_the_captain(edition, shipped):
    captain_start, spring_start = shipped.scenes[4], shipped.scenes[5]
    outside = (100, 600, 1500, captain_start - 1, spring_start + 40, 3500, shipped.length - 1)
    inside = (captain_start + 50, (captain_start + spring_start) // 2, spring_start - 30)
    for tick in outside:
        shots = [_shot(shipped, edition, who, tick) for who in ("climate", "defense", "budget")]
        assert shots[0] == shots[1] == shots[2], tick
    for tick in inside:
        shots = [_shot(shipped, edition, who, tick) for who in ("climate", "defense", "budget")]
        assert shots[0] != shots[1] and shots[1] != shots[2] and shots[0] != shots[2], tick


def test_the_wake_scene_shows_only_the_two_bosses(edition, shipped):
    for captain in ("climate", "budget"):
        def bodies(tick):
            return sorted(figure.character_id for figure in _all(_shot(shipped, edition, captain, tick), "figures"))
        assert bodies(149) == ["boss_budget", "boss_finance"]
        assert bodies(151) == ["budget", "finance"]
        for tick in range(0, shipped.scenes[1], 30):
            assert len(bodies(tick)) == 2 and set(bodies(tick)) <= {"boss_budget", "boss_finance", "budget", "finance"}


def test_the_captain_tag_names_both_ministries(edition, shipped):
    shot = _shot(shipped, edition, "labor", (shipped.scenes[4] + shipped.scenes[5]) // 2)
    words = [text.text for text in _all(shot, "texts")]
    assert "노동부" in words and "성평등부" in words
    colours = {box.color.lower() for box in _all(shot, "boxes")}
    assert shipped.names["labor"][1].lower() in colours and shipped.names["family"][1].lower() in colours


def _middles(shipped, number):
    return [(start + end) // 2 for start, end in ending_scenes.slots(shipped, number)]


def test_one_line_at_a_time_in_the_right_colours(edition, shipped):
    for index, tick in enumerate(_middles(shipped, 1)):                      # ② 대사: 말하는 사람 색 + 흰 글
        band, line = _band(_shot(shipped, edition, "climate", tick)), shipped.lines["dusk"][index]
        assert [(text.lead, text.text, text.color) for text in band] == [(shipped.names[line.who][0], line.text, WHITE)]
        assert band[0].lead_color == ending_scenes.speaker_color(shipped.names[line.who][1]) != GOLD   # 한 줄 앞에
    for tick in _middles(shipped, 2) + _middles(shipped, 3):                  # ③ 겨울밤·④ 내민 손
        assert {text.color for text in _band(_shot(shipped, edition, "climate", tick))} == {ending_scenes.NIGHT}
    last = _band(_shot(shipped, edition, "climate", _middles(shipped, 5)[-1]))  # ⑥ 마지막 줄
    assert [(text.text, text.color) for text in last] == [(shipped.lines["spring"][-1].text, ending_scenes.BLOSSOM)]
    roles = {text.lead: text.lead_color for text in _all(_shot(shipped, edition, "climate", shipped.scenes[6] + 200),
                                                         "texts") if text.lead}
    assert any(word.startswith(shipped.credits[0][0]) and colour == ending_scenes.ROLE for word, colour in roles.items())
    for tick in range(0, shipped.length, 15):
        shot = _shot(shipped, edition, "climate", tick)
        assert len({colour for text in _all(shot, "texts") for colour in (text.color, text.lead_color) if colour}) <= 3, tick
        if tick < shipped.scenes[6]:
            assert len({text.y for text in _band(shot)}) <= 1, tick                # 한 번에 한 줄


def _luminance(colour: str) -> float:
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    red, green, blue = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)


def test_speaker_colours_are_readable(shipped):
    for _, accent in shipped.names.values():
        assert _luminance(ending_scenes.speaker_color(accent)) >= 0.45, accent


def test_motion_off_holds_still_within_a_line(edition, shipped):
    for number in range(6):
        for start, end in ending_scenes.slots(shipped, number):
            first = _shot(shipped, edition, "climate", start + 30, motion=False)
            assert first == _shot(shipped, edition, "climate", end - 30, motion=False), (number, start)
            assert not [box for box in _all(first, "boxes") if box.w * box.h <= 4], (number, start)    # 눈송이·꽃잎 없음


def test_ending_pictures_are_the_six_scene_pictures():
    assert ending_scenes.pictures("labor") == ("ending:dusk", "ending:night", "ending:comfort", "ending:captain_labor",
                                               "ending:spring", "ending:teaser")


# ── 크레딧 중간 2027 예고 장면(계획 2026-11-19 과제 2) ──

def _credit_rows(shot):
    """크레딧 역할 줄(역할 · 이름)의 y."""
    return sorted(text.y for text in _all(shot, "texts") if text.lead and text.lead != "???")


def _black(shot):
    return any(box.color == ending_scenes.BLACK and box.alpha == 255 and (box.x, box.y, box.w, box.h) == (0, 0, VIEW_W, VIEW_H)
               for box in _all(shot, "boxes"))


def test_teaser_breaks_in_and_the_credits_resume_where_they_stopped(edition, shipped):
    start, back = shipped.teaser_span()
    assert _credit_rows(_shot(shipped, edition, "climate", start - 1))          # 굴러가던 중에 끼어든다
    line = _shot(shipped, edition, "climate", start + 300)
    assert [(t.lead, t.text, t.lead_color) for t in _band(line)] == [("???", "다음 판은… 우리 차례다.", ending_scenes.SHADOW)]
    assert not _credit_rows(line)
    for t in (520, 950):                                                       # 그림은 10초(사용자 11-19 '두 배')
        show = _shot(shipped, edition, "climate", start + t)
        assert any(p.name == "ending:teaser" and p.alpha == 255 and p.source is None for p in _all(show, "pictures")), t
    before = _credit_rows(_shot(shipped, edition, "climate", start - 1))
    after = _credit_rows(_shot(shipped, edition, "climate", back))
    assert len(before) == len(after) and all(abs(a - b) <= 1 for a, b in zip(before, after))   # 멈춘 자리부터


def test_credits_still_end_on_the_farewell(edition, shipped):
    last = _shot(shipped, edition, "climate", shipped.length - 1)
    rows = [t.y for t in _all(last, "texts") if t.text in shipped.farewell]
    assert rows == [ending_scenes.FAREWELL_Y, ending_scenes.FAREWELL_Y + ending_scenes.ROW]


def test_teaser_phases(edition, shipped):
    start, _ = shipped.teaser_span()
    for t in (31, 89, 148, 160, 1000, 1210):                                    # 짧은 암전 셋·암전(그림 뒤·문구 뒤)
        assert _black(_shot(shipped, edition, "climate", start + t)), t
    glitch = _shot(shipped, edition, "climate", start + 70)
    assert any(p.name == "ending:spring" and p.source is not None for p in _all(glitch, "pictures"))
    assert {b.color for b in _all(glitch, "boxes")} & {ending_scenes.CYAN, ending_scenes.PINK}
    shut = _shot(shipped, edition, "climate", start + 970)
    assert any(p.name == "ending:teaser" and p.source is not None for p in _all(shut, "pictures"))


def _card(shot):
    return [(t.y, t.text, t.color, t.alpha) for t in _all(shot, "texts") if not t.lead]


def test_teaser_ends_on_the_return_card(edition, shipped):
    """그림이 깨져 사라진 뒤 검은 화면 가운데 두 줄(마블식 '돌아온다', 사용자 11-19): 3초, 떠오르고 옅어진다."""
    start, _ = shipped.teaser_span()
    card = _shot(shipped, edition, "climate", start + 1110)
    assert _black(card) and not _all(card, "pictures")
    row = ending_scenes.FAREWELL_Y
    assert _card(card) == [(row, "그들은", ending_scenes.SHADOW, 255),
                           (row + ending_scenes.ROW, "정부대전 2027로 돌아온다.", WHITE, 255)]
    rising = _card(_shot(shipped, edition, "climate", start + 1025))
    assert rising and all(0 < alpha < 255 for *_, alpha in rising)
    for t in (1019, 1200):
        assert not _card(_shot(shipped, edition, "climate", start + t)), t


def test_glitch_slices_stay_inside_the_picture(edition, shipped):
    start, _ = shipped.teaser_span()
    for t in [*range(0, 150), *range(960, 990), *(t for start, end in ending_scenes.GLITCHES for t in range(start, end))]:
        for p in _all(_shot(shipped, edition, "climate", start + t), "pictures"):
            if p.source is not None:
                x, y, w, h = p.source
                assert 0 <= x and 0 <= y and x + w <= 1344 and y + h <= 756, (t, p)


def test_motion_off_teaser_cuts_without_glitch(edition, shipped):
    start, _ = shipped.teaser_span()
    for t in range(0, 1290, 3):
        shot = _shot(shipped, edition, "climate", start + t, motion=False)
        assert not [p for p in _all(shot, "pictures") if p.source is not None], t
        assert not {b.color for b in _all(shot, "boxes")} & {ending_scenes.CYAN, ending_scenes.PINK}, t
        assert not [b for b in _all(shot, "boxes") if b.w * b.h <= 2 or (b.h == 1 and b.w == VIEW_W)], t   # 잡음·주사선 없음
    for a, b in ((0, 149), (150, 179), (180, 359), (360, 539), (540, 959), (960, 1019), (1020, 1199), (1200, 1229),
                 (1230, 1289)):
        assert _shot(shipped, edition, "climate", start + a, motion=False) == \
            _shot(shipped, edition, "climate", start + b, motion=False), (a, b)


def _slices(shot, name):
    return [p for p in _all(shot, "pictures") if p.name == name and p.source is not None]


def test_teaser_glitches_four_times_while_the_picture_shows(edition, shipped):
    """그림이 떠 있는 10초 동안에도 고르지 않은 간격으로 네 번 0.3초씩 깨진다(손질 다섯 설계 8절). 암전은 없다."""
    start, _ = shipped.teaser_span()
    assert len(ending_scenes.GLITCHES) == 4 and all(end - begin == 18 for begin, end in ending_scenes.GLITCHES)
    gaps = {b[0] - a[0] for a, b in zip(ending_scenes.GLITCHES, ending_scenes.GLITCHES[1:])}
    assert len(gaps) > 1                                                       # 고르지 않은 간격
    for begin, end in ending_scenes.GLITCHES:
        assert ending_scenes.SHOW_FROM < begin and end < ending_scenes.SHUT_FROM
        for t in (begin, begin + 9, end - 1):
            shot = _shot(shipped, edition, "climate", start + t)                # 그림 그대로 위에 조각(암전 없음)
            assert _slices(shot, "ending:teaser"), t
            assert any(p.name == "ending:teaser" and p.source is None and p.alpha == 255 for p in _all(shot, "pictures")), t
            assert {b.color for b in _all(shot, "boxes")} & {ending_scenes.CYAN, ending_scenes.PINK}, t
    for t in (530, 660, 800, 940):                                             # 사이는 깨끗한 그림
        assert not _slices(_shot(shipped, edition, "climate", start + t), "ending:teaser"), t


def test_break_is_longer_and_has_scanlines_and_noise(edition, shipped):
    """시작 깨짐은 2.5초이고, 가장 셀 때 조각 14개·주사선·잡음 점·색 번짐(반대로 민 옅은 겹침)이 있다."""
    start, _ = shipped.teaser_span()
    assert ending_scenes.BREAK_TO == 150
    shot = _shot(shipped, edition, "climate", start + 120)
    pieces = _slices(shot, "ending:spring")
    assert len([p for p in pieces if p.alpha == ending_scenes.CREDIT_DIM]) >= 14
    assert [p for p in pieces if p.alpha < ending_scenes.CREDIT_DIM]            # 색 번짐 겹침
    boxes = _all(shot, "boxes")
    assert len([b for b in boxes if b.h == 1 and b.w == VIEW_W]) >= 40            # 주사선
    assert len([b for b in boxes if b.w * b.h <= 2]) >= 20                         # 잡음 점
    early = _shot(shipped, edition, "climate", start + 10)
    assert 0 < len([p for p in _slices(early, "ending:spring") if p.alpha == ending_scenes.CREDIT_DIM]) < 14


def test_blank_screen_gets_faint_noise_now_and_then(edition, shipped):
    """'??? 글' 검은 화면에도 잡음 점·색 줄이 가끔 옅게 스친다."""
    start, _ = shipped.teaser_span()
    noisy = [t for t in range(180, 360) if [b for b in _all(_shot(shipped, edition, "climate", start + t), "boxes")
                                            if b.w * b.h <= 2]]
    assert 0 < len(noisy) <= 30


def test_teaser_noise_is_deterministic(edition, shipped):
    start, _ = shipped.teaser_span()
    for t in (40, 120, 495, 970):
        assert _shot(shipped, edition, "climate", start + t) == _shot(shipped, edition, "climate", start + t), t


def test_no_teaser_means_no_break(tmp_path, edition, shipped_opening):
    folder = _copy_data(tmp_path)
    _without_teaser(folder)
    story = ending.load_ending(folder, edition, shipped_opening.roll_call)
    for tick in range(story.scenes[6], story.length, 15):
        texts = _all(_shot(story, edition, "climate", tick), "texts")
        assert not [t for t in texts if t.lead == "???"], tick
    last = _shot(story, edition, "climate", story.length - 1)
    assert [t.y for t in _all(last, "texts") if t.text in story.farewell] == \
        [ending_scenes.FAREWELL_Y, ending_scenes.FAREWELL_Y + ending_scenes.ROW]


# ── 5단계 ② 과제 5: 장면 ①의 무대·보스는 연도판에서(엔딩 최종 검토 사소 ③) ──
def test_ending_uses_edition_final_arena_and_bosses(edition, shipped, shipped_opening):
    import dataclasses
    from ministry_fighter import ending_scenes
    wake = ending_scenes.scene(shipped, edition, "climate", 10)
    assert wake.stage.arena == edition.final_arena
    assert {figure.character_id for layout in wake.layers for figure in layout.figures} == set(edition.bosses)
    moved = dataclasses.replace(edition, final_arena=edition.regular_arenas[0])
    assert ending_scenes.scene(shipped, moved, "climate", 10).stage.arena == edition.regular_arenas[0]
    with pytest.raises(content.ContentError):
        ending.load_ending(DATA, dataclasses.replace(edition, final_arena=None), shipped_opening.roll_call)
    with pytest.raises(content.ContentError):
        ending.load_ending(DATA, dataclasses.replace(edition, bosses={}, boss_bases={}), shipped_opening.roll_call)


# ── 내민 손(엔딩 '내민 손' 설계, 2026-11-27) ──

def test_comfort_scene_sits_between_the_night_and_the_captain(edition, shipped):
    start, end = shipped.scenes[3], shipped.scenes[4]
    assert ending.SCENE_KEYS[3] == "comfort" and end - start == 600
    middle = _shot(shipped, edition, "climate", (start + end) // 2)
    assert [p.name for p in _all(middle, "pictures")] == ["ending:comfort"]
    assert any(box.w * box.h <= 4 for box in _all(middle, "boxes"))                    # 눈송이
    still = _shot(shipped, edition, "climate", (start + end) // 2, motion=False)
    assert not [box for box in _all(still, "boxes") if box.w * box.h <= 4]
    crossing = _shot(shipped, edition, "climate", start + 10)                           # 겨울밤 위로 떠오른다
    assert {"ending:night", "ending:comfort"} <= {p.name for p in _all(crossing, "pictures")}


def test_comfort_picture_slowly_comes_closer(edition, shipped):
    start, end = shipped.scenes[3], shipped.scenes[4]
    widths = [_all(_shot(shipped, edition, "climate", tick), "pictures")[-1].w for tick in (start + 40, end - 1)]
    assert widths[0] < widths[1] <= VIEW_W * 1.05 + 1

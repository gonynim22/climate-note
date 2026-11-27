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


def test_the_opening_runs_with_no_extra(edition, shipped):
    """검토 초점 5(5묶음): 스무 명이 다 명단에 들어 extra가 비어도 오프닝이 읽히고, 이름 부르기 스무 명이 모두 명단에서 온다."""
    with open(content.data_folder() / "2026" / "opening" / "opening.json", encoding="utf-8") as handle:
        assert json.load(handle)["extra"] == {}
    assert len(shipped.roll_call) == 20 and {entry.id for entry in shipped.roll_call} == set(edition.characters)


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
    (lambda raw: (raw["roll_call"].__setitem__(0, "future"),                   # 아직 명단에 없는 캐릭터(5묶음 뒤에는
                  raw["extra"].update(future={"name": "미래부", "short_name": "미래부", "accent": "blue"})), "future"),
    (lambda raw: raw["roll_call"].__setitem__(0, "future"), "future"),        # 명단이 다 찼으므로 가짜 식별자로 본다)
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


# ── 장면 층(오프닝 설계 5절) ──
from ministry_fighter import opening_scenes, screens  # noqa: E402
from ministry_fighter.opening_scenes import MENU_CAMERA, Stage, scene  # noqa: E402
from ministry_fighter.view_math import STAGE_W, VIEW_H, VIEW_W  # noqa: E402


def names(shot) -> list:
    return [picture.name for layout in shot.layers for picture in layout.pictures]


def words(shot) -> list:
    return [text.text for layout in shot.layers for text in layout.texts]


def _full_box_alpha(shot, color: str) -> int:
    found = [box.alpha for layout in shot.layers for box in layout.boxes
             if (box.x, box.y, box.w, box.h, box.color) == (0, 0, VIEW_W, VIEW_H, color)]
    return max(found, default=0)


def _art_h(shipped, picture) -> int:
    return next(entry.art_size[1] for entry in shipped.roll_call if f"art:{entry.id}" == picture.name)


def test_menu_camera_matches_the_painter():
    assert MENU_CAMERA == (STAGE_W - VIEW_W) // 2


def test_dawn_fades_in_over_the_hall(edition, shipped):
    first, later = scene(shipped, edition, 0), scene(shipped, edition, 120)
    assert "hall" in names(first) and _full_box_alpha(first, "#000000") == 255
    assert _full_box_alpha(later, "#000000") == 0
    assert "해마다 한 번," in words(later) and "스무 부처가 한자리에" in words(later)
    assert "해마다 한 번," not in words(scene(shipped, edition, 30))
    hall = [p for layout in later.layers for p in layout.pictures if p.name == "hall"][0]
    start = [p for layout in first.layers for p in layout.pictures if p.name == "hall"][0]
    assert hall.x < start.x and hall.h == VIEW_H                               # 오른쪽으로 흐른다


def test_twenty_face_pieces_gather_in_roll_call_order(edition, shipped):
    shot = scene(shipped, edition, 239)
    faces = [p for layout in shot.layers for p in layout.pictures if p.name.startswith("art:")]
    assert [p.name[4:] for p in faces] == [entry.id for entry in shipped.roll_call]
    assert all(p.source == shipped.faces[p.name[4:]] and p.w == p.h for p in faces)
    assert "범정부 친선 무술 대회" in words(scene(shipped, edition, 260))


@pytest.mark.parametrize("index", range(20))
def test_each_fighter_gets_the_same_time_and_scale(edition, shipped, index):
    entry = shipped.roll_call[index]
    shot = scene(shipped, edition, 300 + 33 * index + 10)
    art = next(p for layout in shot.layers for p in layout.pictures if p.name == f"art:{entry.id}")
    assert entry.short_name in words(shot) and entry.name in words(shot)
    assert art.h / entry.art_size[1] == pytest.approx(opening_scenes.ROLL_SCALE)       # 스무 명 같은 배율
    assert any(box.color == entry.accent for layout in shot.layers for box in layout.boxes)
    assert f"art:{entry.id}" not in names(scene(shipped, edition, 300 + 33 * (index + 1) + 10))
    assert entry.short_name not in words(scene(shipped, edition, 300 + 33 * index + 7))   # 8틱째부터


def test_face_off_then_clash_with_a_shake(edition, shipped):
    assert {"eyes_climate", "eyes_defense"} <= set(names(scene(shipped, edition, 990)))
    assert {"art:climate", "art:defense", "versus", "wind", "spirit"} <= set(names(scene(shipped, edition, 1060)))
    dots = scene(shipped, edition, 1150)
    assert dots.stage == Stage("parade", MENU_CAMERA, 0)
    assert {figure.character_id for layout in dots.layers for figure in layout.figures} == {"climate", "defense"}
    for tick in range(1080, 1200, 3):                                         # 정해 둔 장만 쓴다
        for layout in scene(shipped, edition, tick).layers:
            for figure in layout.figures:
                frames = edition.characters[figure.character_id].sheet.animations[figure.anim]
                assert 0 <= figure.frame < len(frames)
    hit = scene(shipped, edition, 1206)
    assert {"clash", "burst"} <= set(names(hit)) and hit.shake != (0, 0)
    assert scene(shipped, edition, 1240).shake == (0, 0)


def test_the_boss_scene_hides_who_they_are(edition, shipped):
    roster_words = {entry.short_name for entry in shipped.roll_call} | {entry.name for entry in shipped.roll_call}
    for tick in range(1260, 1500, 5):
        shot = scene(shipped, edition, tick)
        assert shot.stage.arena == "cyber" and shot.stage.dim > 0
        assert not any(name.startswith("art:") for name in names(shot))
        assert not roster_words & set(words(shot))
    late = scene(shipped, edition, 1400)
    assert "bosses" in names(late) and "???" in words(late)
    assert "???" not in words(scene(shipped, edition, 1370)) and "ink" in names(scene(shipped, edition, 1470))


def _group(shot):
    return [p for layout in shot.layers for p in layout.pictures if p.name == "group"]


def _covers(picture) -> bool:
    return (picture.x <= 0.001 and picture.y <= 0.001 and picture.x + picture.w >= VIEW_W - 0.001
            and picture.y + picture.h >= VIEW_H - 0.001)


def test_the_group_key_art_covers_the_screen_from_the_flash_until_the_fade(edition, shipped):
    """보스 장면 다음 흰 번쩍부터 단체 그림이 화면을 꽉 채운다(사용자 2026-11-15 "뜬금없는 배경이 잠깐 나오고 집체 이미지가
    위로 올라오는 어색한 모습"): 아래에서 올라오지 않고, 메뉴 무대는 끝에 옅어질 때만 드러난다."""
    title = shipped.scenes[5]
    for tick in range(title, title + 240):
        found = _group(scene(shipped, edition, tick))
        assert found and _covers(found[0]) and found[0].alpha == 255, tick


def test_the_group_key_art_zooms_out_to_the_whole_cast_as_the_logo_lands(edition, shipped):
    """번쩍 직후는 크게 당겨 보였다가 로고가 박히는 순간(1560틱) 그림 전체(화면 크기)가 된다."""
    near, landed = _group(scene(shipped, edition, 1501))[0], _group(scene(shipped, edition, 1560))[0]
    assert near.w > VIEW_W * 1.2 and (landed.x, landed.y, landed.w, landed.h) == pytest.approx((0, 0, VIEW_W, VIEW_H))


def test_the_group_key_art_is_one_picture_that_fades_to_the_menu_stage(edition, shipped):
    """장면 6의 스무 명은 Codex 단체 그림 한 장이다(사용자 2026-11-15 "따로따로 느낌, 한 장으로"): 끝 1초 동안
    옅어져 메뉴 무대가 드러난다. 따로 배치한 일러스트는 없다."""
    full, fading = scene(shipped, edition, 1620), scene(shipped, edition, 1770)
    assert not any(p.name.startswith("art:") for p in [q for l in full.layers for q in l.pictures])
    assert _covers(_group(full)[0]) and _group(full)[0].alpha == 255
    assert 0 < _group(fading)[0].alpha < 255
    assert not _group(scene(shipped, edition, 1799)) or _group(scene(shipped, edition, 1799))[0].alpha <= 10
    assert {"logo_title", "logo_year"} <= set(names(full))
    assert "아무 키나 누르세요" in words(scene(shipped, edition, 1660))
    last = scene(shipped, edition, 1799)
    logo = {p.name: (p.x, p.y, p.w, p.h) for layout in last.layers for p in layout.pictures}
    assert logo["logo_title"] == pytest.approx(screens.fit_box(screens.LOGO_BOX, shipped.sizes["logo_title"]))
    assert logo["logo_year"] == pytest.approx(screens.fit_box(screens.YEAR_BOX, shipped.sizes["logo_year"]))
    assert last.stage == Stage("sejong", MENU_CAMERA, 0)
    assert scene(shipped, edition, 5000) == last                              # 끝 밖은 마지막 틱


def test_logo_boxes_sit_in_the_middle_of_the_title():
    """제목 명단 띠(2026-11-27): 로고판이 없어졌다. 로고·연도는 화면 안 가운데이고 연도는 로고 바로 밑."""
    (lx, ly, lw, lh), (yx, yy, yw, yh) = screens.LOGO_BOX, screens.YEAR_BOX
    assert 0 <= lx and lx + lw <= VIEW_W and 0 <= yx and yx + yw <= VIEW_W
    assert lx + lw / 2 == yx + yw / 2 == VIEW_W / 2 and ly + lh - 2 <= yy <= ly + lh


def test_opening_ends_on_the_title_backdrop(edition, shipped):
    """오프닝 마지막 장면의 맨 아래 층은 제목 바탕과 띠 둘(띠는 제목 첫 틱과 같은 자리), 단체 그림은 그 위에서 옅어진다.
    그래서 오프닝 끝과 제목 첫 장면이 같은 바탕으로 이어진다."""
    from ministry_fighter.screens import _Layer
    wanted = _Layer()
    screens.title_backdrop(wanted, 0, False)
    for tick in (1620, 1799):
        shot = scene(shipped, edition, tick)
        assert shot.layers[0].pictures == tuple(wanted.done().pictures)
        assert "group" not in [p.name for p in shot.layers[0].pictures] and _group(shot) is not None


def test_only_four_white_flashes(edition, shipped):
    lit = [_full_box_alpha(scene(shipped, edition, tick), "#ffffff") for tick in range(-1, 1800)]
    starts = [tick for tick in range(1800) if lit[tick + 1] and not lit[tick]]
    assert starts == [240, 1200, 1500, 1560]
    assert all(alpha <= 200 for alpha in lit)


def test_texts_stay_on_screen(edition, shipped):
    for tick in range(0, 1800, 3):
        for layout in scene(shipped, edition, tick).layers:
            for text in layout.texts:
                width = screens.text_width(text.text, text.px)
                left = text.x - {"left": 0, "center": width // 2, "right": width}[text.align]
                assert 0 <= left and left + width <= VIEW_W and 0 <= text.y and text.y + text.px <= VIEW_H, \
                    (tick, text.text)


# ── 진화 보스 그림자(진화 보스 설계 10절, 계획 과제 9) ──

def _boss_shadow():
    import numpy as np
    from PIL import Image
    with Image.open(DATA / "2026" / "opening" / "bosses.png") as made:
        pixels = np.asarray(made.convert("RGBA")).astype(int)
    r, g, b, a = (pixels[..., channel] for channel in range(4))
    solid = a > 128
    gold = solid & (r > 170) & (g > 120) & (b < 110) & (r - b > 90)
    red = solid & (r > 140) & (g < 90) & (b < 90) & (r - g > 80)
    return solid, gold, red, 0.299 * r + 0.587 * g + 0.114 * b


def test_boss_shadow_eyes_sit_inside_the_new_silhouettes():
    """눈빛 두 점은 실루엣 안의 눈빛 자리(왼쪽 재경부 금빛, 오른쪽 기획처 붉은빛). 옷 무늬·얼굴을 읽을 밝은 칸이 없고
    (금빛·붉은빛을 뺀 칸의 1% 미만이 밝다), 기획처가 더 크며, 기획처만 윤곽 둘레에 옅은 붉은 기운이 돈다."""
    import numpy as np
    from ministry_fighter.opening_scenes import BOSS_EYES
    solid, gold, red, lum = _boss_shadow()
    height, width = solid.shape
    (left_x, left_y), (right_x, right_y) = BOSS_EYES
    assert left_x < 0.5 < right_x
    reach = max(6, width // 60)
    for (spot_x, spot_y), glow in (((left_x, left_y), gold), ((right_x, right_y), red)):
        x, y = round(spot_x * width), round(spot_y * height)
        window = (slice(max(0, y - reach), y + reach + 1), slice(max(0, x - reach), x + reach + 1))
        assert solid[window].mean() > 0.5 and glow[window].any(), (spot_x, spot_y)
    plain = solid & ~gold & ~red
    assert (lum[plain] > 70).mean() < 0.01
    half = width // 2
    tops = [np.nonzero(solid[:, cols].any(axis=1))[0].min() for cols in (slice(0, half), slice(half, width))]
    assert tops[1] < tops[0]                                               # 오른쪽(최종 보스)이 더 크다
    padded = np.pad(solid, 3)
    near_edge = solid & ~np.logical_and.reduce([padded[3 + dy:3 + dy + height, 3 + dx:3 + dx + width]
                                                for dy in range(-3, 4) for dx in range(-3, 4)])
    rims = [(red & near_edge)[:, cols].sum() / max(1, near_edge[:, cols].sum())
            for cols in (slice(0, half), slice(half, width))]
    assert rims[1] >= 0.25 and rims[0] <= 0.05, rims


@pytest.mark.parametrize("k", [3, 4, 5, 6])
def test_texts_fit_the_screen_in_the_game_font(qapp, edition, shipped, k):
    """게임 글꼴(Neo둥근모)은 배율마다 16화소 배수라 배율 3~6에서 실제로 칠하는 자리가 화면 안이다(엔딩 계획 과제 3)."""
    from ministry_fighter import render
    for tick in range(0, 1800, 6):
        for layout in scene(shipped, edition, tick).layers:
            for text in layout.texts:
                x, y, w, h = render.text_rect(text, k)
                assert 0 <= x and x + w <= VIEW_W * k and 0 <= y and y + h <= VIEW_H * k, (tick, text.text, k)


# ── 5단계 ② 과제 5: 오프닝 자료 형(오프닝 최종 검토 사소 ③·④) ──
@pytest.mark.parametrize("change", [
    lambda raw: raw.__setitem__("pair", [["climate"], ["defense"]]),
    lambda raw: raw.__setitem__("arenas", {key: [value] for key, value in raw["arenas"].items()}),
    lambda raw: raw.__setitem__("texts", ["글"]),
])
def test_opening_wrong_types_are_content_errors(edition, tmp_path, change):
    folder = _copy_data(tmp_path)
    _edit_opening(folder, change)
    assert _problems(folder, edition)


def test_short_scene_three_is_a_content_error(edition, tmp_path):
    """장면 3(출전 선수)은 스무 명이 한 틱 이상씩 나와야 한다(짧으면 0으로 나눴다)."""
    folder = _copy_data(tmp_path)

    def squeeze(raw):
        scenes = raw["scenes"]
        scenes[3] = scenes[2] + len(edition.characters) - 1
    _edit_opening(folder, squeeze)
    assert "장면 3" in _problems(folder, edition)


def test_opening_has_the_title_pictures(shipped):
    """제목 명단 띠(2026-11-27): 사선 바탕과 얼굴 띠는 오프닝 그림이다(앱과 웹 체험판이 같은 이름으로 읽는다)."""
    assert shipped.sizes["title_backdrop"] == (1344, 756)
    assert shipped.sizes["title_band"] == (5760, 108)
    assert {"title_backdrop", "title_band"} <= set(shipped.pictures)

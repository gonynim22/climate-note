"""캐릭터의 모든 동작과 효과를 구워 시트(PNG)와 목록(JSON)으로 만든다. 게임은 이 둘만 읽는다.

목록: {"cell": [칸 폭, 칸 높이], "origin": [기준 x, 기준 y], "columns": 열 수, "animations": {"<동작>": [칸 번호, ...]}}
칸 번호는 왼쪽 위부터 오른쪽으로 센다. 캐릭터 시트의 기준 x는 두 발 사이, 기준 y는 발바닥이 닿는 줄이다(칸 안의
도트 좌표). 효과 시트의 기준점은 effects.py에 적은 자리(대개 한가운데)다.
"""
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage, QPainter

from tools.ministry_fighter_art import effects, poses, raster, rig
from tools.ministry_fighter_art.looks import (agriculture, boss_budget, boss_finance, budget, climate, culture,
                                              defense, education, family, finance, foreign, industry, interior,
                                              justice, labor, land, ocean, science, sme, unification, veterans,
                                              welfare)
from tools.ministry_fighter_art.rig import js_round

ROOT = Path(__file__).resolve().parents[2]
SPRITES = ROOT / "ministry_fighter" / "data" / "2026" / "sprites"
BOUNDS = (76, 30, 206, 131)              # 넘어질 때 뒤로, 올려칠 때 위로 나가는 만큼 시안보다 넓다
COLUMNS = 16
DOTS = 36                                # 캐릭터 키(칸)


@dataclass(frozen=True)
class Source:
    look: raster.Look
    pose_files: tuple                    # 앞 파일의 동작을 뒤 파일이 덮어쓸 수 있다
    stance: str                          # 자세 벌: equipped(장비)·bare(맨몸). 동작이 출발하는 서 있는 모습을 정한다
    label: str                           # 도구에서 쓰는 약칭(설계 5절 표, 명단에 오르면 short_name과 같아야 한다)
    dots: int = DOTS                     # 그리는 칸 수(키). 33~40, 기후부 36이 기준(몸 다양화 설계 5.1)


STANCE_POSES = {"equipped": rig.Pose(), "bare": rig.BARE_STANCE}
CHARACTERS = {
    "climate": Source(climate.LOOK, ("equipped", "climate"), "equipped", "기후부"),
    "defense": Source(defense.LOOK, ("bare", "defense"), "bare", "국방부", dots=34),
    # 4단계 첫 묶음: 겉모습 승인(2026-11-14) 뒤 고유 동작을 더한다(설계 13절)
    "budget": Source(budget.LOOK, ("equipped", "budget"), "equipped", "기획처", dots=36),
    "finance": Source(finance.LOOK, ("equipped", "finance"), "equipped", "재경부", dots=34),
    "foreign": Source(foreign.LOOK, ("bare", "foreign"), "bare", "외교부", dots=37),
    "culture": Source(culture.LOOK, ("bare", "culture"), "bare", "문체부", dots=38),
    # 4단계 2묶음: 몸 다양화 겉모습 승인(2026-11-14 '아홉 다 승인') 뒤 고유 동작을 더했다(설계 13절)
    "veterans": Source(veterans.LOOK, ("bare", "veterans"), "bare", "보훈부", dots=33),
    "science": Source(science.LOOK, ("equipped", "science"), "equipped", "과기정통부", dots=35),
    "labor": Source(labor.LOOK, ("bare", "labor"), "bare", "노동부", dots=40),
    "education": Source(education.LOOK, ("equipped", "education"), "equipped", "교육부", dots=35),
    # 4단계 3묶음: 겉모습·대기는 대표 일러스트를 따른다. 겉모습 승인 뒤 고유 동작을 더한다(설계 13절)
    "unification": Source(unification.LOOK, ("bare", "unification"), "bare", "통일부", dots=35),
    "land": Source(land.LOOK, ("equipped", "land"), "equipped", "국토부", dots=39),
    "industry": Source(industry.LOOK, ("equipped", "industry"), "equipped", "산업부", dots=36),
    "interior": Source(interior.LOOK, ("equipped", "interior"), "equipped", "행안부", dots=37),
    # 4단계 4묶음: 겉모습·대기는 대표 일러스트를 따른다. 겉모습 승인 뒤 고유 동작을 더한다(설계 13절)
    "family": Source(family.LOOK, ("bare", "family"), "bare", "성평등부", dots=36),
    "sme": Source(sme.LOOK, ("equipped", "sme"), "equipped", "중기부", dots=35),
    "ocean": Source(ocean.LOOK, ("equipped", "ocean"), "equipped", "해수부", dots=37),
    # 4단계 5묶음: 겉모습·대기는 대표 일러스트를 따른다. 겉모습 승인 뒤 고유 동작을 더한다(설계 13절)
    "justice": Source(justice.LOOK, ("equipped", "justice"), "equipped", "법무부", dots=38),
    "agriculture": Source(agriculture.LOOK, ("equipped", "agriculture"), "equipped", "농식품부", dots=34),
    "welfare": Source(welfare.LOOK, ("bare", "welfare"), "bare", "복지부", dots=33),
    # 진화 보스(명단 밖, 진화 보스 설계 6.2): 키 44·46칸(약 1.2배). 겉모습 승인 뒤 고유 동작을 더한다
    "boss_finance": Source(boss_finance.LOOK, ("equipped", "boss_finance"), "equipped", "재경부·진화", dots=44),
    "boss_budget": Source(boss_budget.LOOK, ("equipped", "boss_budget"), "equipped", "기획처·진화", dots=46),
}


# 올려치기(콤보 설계 5절)는 다른 동작의 장을 골라 빌려 썼다. 전용 그림을 넣은 캐릭터(LAUNCH_DRAWN, 올려치기 그림
# 설계 2026-11-23)는 도트 시트에도 launch 동작이 있어야 한다(자료 검사가 새 그림 시트와 동작·장 수를 대 본다).
# 도트 시트는 새 그림을 못 읽을 때만 쓰므로 빌린 장을 끝 칸에 베낀다(칸 번호가 겹치지 않고, 앞 칸 번호는 그대로).
LAUNCH_ANIM = "launch"
LAUNCH_FROM = {                          # 캐릭터 → (빌린 동작, 고른 장): 전용 그림 전 characters/<id>.json의 launch
    "climate": ("special_rise", (0, 1, 4, 5, 6)),
    "defense": ("special_knee", (0, 1, 2, 5, 6)),
    "budget": ("crouch_sub_heavy", (0, 1, 2, 3, 4)),
    "finance": ("special_rebound", (0, 2, 3, 5, 6)),
    "foreign": ("special_twirl", (0, 1, 3, 5, 6)),
    "culture": ("special_whirl", (0, 2, 3, 5, 6)),
    "veterans": ("crouch_main_heavy", (0, 1, 2, 3, 4)),
    "science": ("special_innovation", (0, 2, 3, 5, 6)),
    "labor": ("crouch_main_heavy", (0, 1, 2, 3, 4)),
    "education": ("special_promotion", (0, 1, 4, 5, 6)),
    "unification": ("special_shoulder", (0, 2, 3, 5, 6)),
    "land": ("special_signal", (0, 2, 3, 4, 6)),
    "industry": ("special_lift", (0, 2, 3, 5, 6)),
    "interior": ("special_alert", (0, 2, 3, 4, 5)),
    "family": ("special_balance", (0, 1, 3, 5, 6)),
    "sme": ("special_invest", (0, 2, 3, 5, 6)),
    "ocean": ("crouch_sub_heavy", (0, 1, 2, 3, 4)),
    "justice": ("special_upright", (0, 2, 3, 5, 6)),
    "agriculture": ("special_vigor", (0, 3, 4, 5, 6)),
    "welfare": ("special_hundred", (0, 2, 3, 4, 7)),
    "boss_finance": ("special_vigor", (0, 2, 3, 4, 6)),
    "boss_budget": ("special_vision", (0, 2, 3, 5, 6)),
}
LAUNCH_DRAWN: tuple = ("climate", "defense", "budget", "finance", "foreign", "culture", "science", "education",
                       "veterans", "labor", "unification", "land", "industry", "interior", "family",
                       "sme", "ocean", "justice", "agriculture", "welfare", "boss_finance", "boss_budget")  # 전용 올려치기 그림을 넣은 캐릭터(묶음마다 더한다)
# 전용 그림을 넣으며 launch 틱을 [4, 3, 7, 8, 8] → [5, 8, 5, 6, 6]으로 바꾼 캐릭터(전체 30틱·판정 7~10틱 그대로).
LAUNCH_RETIMED = ("budget", "defense", "family", "labor", "ocean", "veterans")


def dot_launch_picks(character_id: str) -> tuple:
    """도트 시트 launch 다섯 칸에 베낄 빌린 동작의 장. 틱을 바꾼 6명은 예전 틱에서 같은 때 가장 오래 보이던 장
    (0, 2, 3, 3, 4번째)을 골라 판정 7~10틱에 예전 판정 장이 보이게 한다(마지막 전체 검토 사소 1, 2026-11-23)."""
    picks = LAUNCH_FROM[character_id][1]
    if character_id in LAUNCH_RETIMED:
        return picks[0], picks[2], picks[3], picks[3], picks[4]
    return picks


@dataclass(frozen=True)
class Sheet:
    image: QImage
    manifest: dict
    frames: dict                         # 동작 이름 → [raster.Frame, ...]


def animations(character_id: str) -> dict:
    """캐릭터가 쓰는 동작 전부(공통 자세 + 고유 동작)."""
    source = CHARACTERS[character_id]
    result = {}
    for name in source.pose_files:
        result.update(poses.load(name, STANCE_POSES[source.stance]))
    return result


def _pack(frames: dict, origin: tuple) -> Sheet:
    first = next(iter(frames.values()))[0]
    width, height = first.image.width(), first.image.height()
    total = sum(len(items) for items in frames.values())
    image = QImage(width * COLUMNS, height * -(-total // COLUMNS), QImage.Format_RGBA8888)
    image.fill(0)
    listing, cell = {}, 0
    painter = QPainter(image)
    try:
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        for name, items in frames.items():
            listing[name] = []
            for frame in items:
                painter.drawImage((cell % COLUMNS) * width, (cell // COLUMNS) * height, frame.image)
                listing[name].append(cell)
                cell += 1
    finally:
        painter.end()
    manifest = {"cell": [width, height], "origin": list(origin), "columns": COLUMNS, "animations": listing}
    return Sheet(image, manifest, frames)


def bounds(dots: int) -> tuple:
    """그림 칸(키 100 단위). 기준 칸 수(36)는 BOUNDS 그대로(기후부 시트를 바꾸지 않는다). 다른 칸 수는 반올림으로
    끝 칸에 닿지 않게 사방 4 단위씩 넓힌다(40칸 넘어지기가 왼쪽 끝에 닿았다)."""
    if dots == DOTS:
        return BOUNDS
    left, top, width, height = BOUNDS
    return left + 4, top + 4, width + 8, height + 8


def build(character_id: str) -> Sheet:
    """그 캐릭터의 칸 수로 모든 동작을 굽는다. 목록의 face는 서 있기 첫 장의 얼굴 기준점(기준 x + 2에 머리가 옮겨 간
    만큼, 눈 윗줄)이다. 서 있는 자세가 캐릭터마다 달라 머리 자리도 다르다."""
    source = CHARACTERS[character_id]
    frames = {name: [raster.render(source.look, skeleton, source.dots, bounds(source.dots))
                     for skeleton in poses.skeletons(animation, source.dots)]
              for name, animation in animations(character_id).items()}
    if character_id in LAUNCH_DRAWN:
        borrowed = LAUNCH_FROM[character_id][0]
        frames[LAUNCH_ANIM] = [frames[borrowed][pick] for pick in dot_launch_picks(character_id)]   # 끝 칸에 베낀다
    first = next(iter(frames.values()))[0]
    built = _pack(frames, (first.origin_x, first.feet_y))
    stand = frames["idle"][0]
    built.manifest["face"] = [stand.face_x, stand.face_y]
    return built


def build_effects() -> Sheet:
    s = DOTS / 100
    origin = (js_round(effects.BOUNDS[0] * s) + 1, js_round(effects.BOUNDS[1] * s) + 1)
    return _pack({name: effects.frames(name, DOTS) for name in effects.EFFECTS}, origin)


def build_all() -> dict:
    """시트 이름 → Sheet. 굽기 도구가 이 이름으로 파일을 쓴다."""
    sheets = {name: build(name) for name in CHARACTERS}
    sheets["effects"] = build_effects()
    return sheets


def pixels(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4).copy()


def save(sheet: Sheet, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    if not sheet.image.save(str(folder / f"{name}.png")):
        raise OSError(f"시트를 쓰지 못했습니다: {folder / f'{name}.png'}")
    with open(folder / f"{name}.json", "w", encoding="utf-8", newline="\n") as handle:
        json.dump(sheet.manifest, handle, ensure_ascii=False, indent=1)
        handle.write("\n")


def matches(sheet: Sheet, folder: Path, name: str) -> bool:
    """폴더의 시트·목록이 지금 구운 것과 같은가(PNG는 풀어서 도트로 비교한다)."""
    png, listing = folder / f"{name}.png", folder / f"{name}.json"
    if not png.is_file() or not listing.is_file():
        return False
    with open(listing, encoding="utf-8") as handle:
        if json.load(handle) != sheet.manifest:
            return False
    saved = QImage(str(png))
    if saved.isNull() or saved.size() != sheet.image.size():
        return False
    return bool(np.array_equal(pixels(saved), pixels(sheet.image)))

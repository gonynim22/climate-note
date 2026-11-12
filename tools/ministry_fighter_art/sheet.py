"""캐릭터의 모든 동작을 구워 시트(PNG)와 목록(JSON)으로 만든다. 게임은 이 둘만 읽는다.

목록: {"cell": [칸 폭, 칸 높이], "origin": [기준 x, 땅 y], "columns": 열 수, "animations": {"<동작>": [칸 번호, ...]}}
칸 번호는 왼쪽 위부터 오른쪽으로 센다. 기준 x는 두 발 사이, 땅 y는 발바닥이 닿는 줄이다(칸 안의 도트 좌표).
"""
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage, QPainter

from tools.ministry_fighter_art import poses, raster
from tools.ministry_fighter_art.looks import climate

ROOT = Path(__file__).resolve().parents[2]
SPRITES = ROOT / "ministry_fighter" / "data" / "2026" / "sprites"
BOUNDS = (76, 30, 206, 131)              # 넘어질 때 뒤로, 올려칠 때 위로 나가는 만큼 시안보다 넓다
COLUMNS = 16
DOTS = 36                                # 캐릭터 키(칸)


@dataclass(frozen=True)
class Source:
    look: raster.Look
    pose_files: tuple                    # 앞 파일의 동작을 뒤 파일이 덮어쓸 수 있다


CHARACTERS = {"climate": Source(climate.LOOK, ("equipped",))}


@dataclass(frozen=True)
class Sheet:
    image: QImage
    manifest: dict
    frames: dict                         # 동작 이름 → [raster.Frame, ...]


def build(character_id: str) -> Sheet:
    source = CHARACTERS[character_id]
    animations = {}
    for name in source.pose_files:
        animations.update(poses.load(name))
    frames = {name: [raster.render(source.look, skeleton, DOTS, BOUNDS) for skeleton in poses.skeletons(animation)]
              for name, animation in animations.items()}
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
    manifest = {"cell": [width, height], "origin": [first.origin_x, first.feet_y], "columns": COLUMNS,
                "animations": listing}
    return Sheet(image, manifest, frames)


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

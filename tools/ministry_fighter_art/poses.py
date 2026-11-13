"""자세 자료(poses/*.json) 읽기.

    {"<동작>": {"frames": 장 수, "loop": 참·거짓, "base": {공통 값}, "keys": [[장 번호, {자세 값}], ...]}}

자세 값은 그 자세 벌의 서 있는 모습(장비 자세는 rig.Pose(), 맨몸 자세는 rig.BARE_STANCE)에서 달라지는 것만
적는다. 키 사이는 보간한다.
"""
from dataclasses import dataclass
import json
from pathlib import Path

from tools.ministry_fighter_art import rig

FOLDER = Path(__file__).resolve().parent / "poses"


@dataclass(frozen=True)
class Animation:
    name: str
    frames: int
    loop: bool
    keys: tuple                          # ((장 번호, Pose), ...)


def load(name: str, default: rig.Pose = rig.Pose()) -> dict[str, Animation]:
    """default는 이 파일의 동작이 출발하는 서 있는 모습이다."""
    with open(FOLDER / f"{name}.json", encoding="utf-8") as handle:
        raw = json.load(handle)
    result = {}
    for move, spec in raw.items():
        base = default.but(**spec.get("base", {}))
        keys = tuple((int(at), base.but(**values)) for at, values in spec["keys"])
        result[move] = Animation(move, int(spec["frames"]), bool(spec.get("loop", False)), keys)
    return result


def skeletons(animation: Animation, n: int = 36) -> list:
    return rig.animate(list(animation.keys), animation.frames, n=n, loop=animation.loop)[0]

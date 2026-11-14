"""「정부대전」 판정 환산(개발 도구): 키(그리는 칸 수)를 바꾼 캐릭터의 몸 크기 값을 그 비율로 다시 적는다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_scale.py --character defense --from 36 --to 34
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_scale.py --character defense --from 36 --to 34 --write

- 몸 다양화 설계 5.1: 판정(몸 상자·몸 폭·잡기 거리·타격 상자·탄 자리·전진 거리)을 그린 몸 크기에 맞춘다. 손으로 하지 않고
  이 도구로 한 번(같은 입력이면 같은 결과) 바꾼 뒤 균형에서 다듬는다.
- 바꾸는 값: stats의 hurt_stand·hurt_crouch·hurt_air·width·throw_range, 모든 동작의 hits[].box, projectile의
  x·y·box, advance의 빠르기(세 번째 값). 반올림은 그림 도구와 같은 js_round다.
- 그대로 두는 값: 걷기·달리기 빠르기, 점프 높이·체공, 틱, 피해, 받는 창, hold, cost(균형 손잡이다).
- `--write`면 characters/<id>.json을 고정 형식(최상위 키 순서 그대로, 묶음 안 항목 하나를 한 줄)으로 다시 쓴다.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:                       # `python tools/...` 직접 실행에서 그림 도구를 찾게 한다
    sys.path.insert(0, str(ROOT))

from tools.ministry_fighter_art.rig import js_round  # noqa: E402

CHARACTERS = ROOT / "ministry_fighter" / "data" / "2026" / "characters"
SCALED_STATS = ("hurt_stand", "hurt_crouch", "hurt_air", "width", "throw_range")


def _scaled(value, old_dots: int, new_dots: int):
    if isinstance(value, list):
        return [_scaled(item, old_dots, new_dots) for item in value]
    return js_round(value * new_dots / old_dots)


def scale_character(data: dict, old_dots: int, new_dots: int) -> dict:
    """old_dots칸으로 맞춘 자료를 new_dots칸 몸에 맞춘 새 사전(받은 자료는 바꾸지 않는다)."""
    if old_dots <= 0 or new_dots <= 0:
        raise ValueError("칸 수는 양수여야 합니다")
    out = copy.deepcopy(data)
    stats = out["stats"]
    for key in SCALED_STATS:
        stats[key] = _scaled(stats[key], old_dots, new_dots)
    for move in out["moves"].values():
        for hit in move.get("hits", []):
            hit["box"] = _scaled(hit["box"], old_dots, new_dots)
        shot = move.get("projectile")
        if shot is not None:
            for key in ("x", "y", "box"):
                shot[key] = _scaled(shot[key], old_dots, new_dots)
        if "advance" in move:
            move["advance"] = [[first, last, _scaled(speed, old_dots, new_dots)]
                               for first, last, speed in move["advance"]]
    return out


def dumps(data: dict) -> str:
    """고정 형식: 최상위는 한 칸 들여쓰기, 묶음(stats·moves·commands·names) 안의 항목은 한 줄씩."""
    def one(value) -> str:
        return json.dumps(value, ensure_ascii=False)

    lines = ["{"]
    items = list(data.items())
    for index, (key, value) in enumerate(items):
        comma = "," if index + 1 < len(items) else ""
        if isinstance(value, dict):
            lines.append(f" {one(key)}: {{")
            inner = list(value.items())
            lines += [f"  {one(name)}: {one(item)}{',' if place + 1 < len(inner) else ''}"
                      for place, (name, item) in enumerate(inner)]
            lines.append(f" }}{comma}")
        else:
            lines.append(f" {one(key)}: {one(value)}{comma}")
    return "\n".join(lines + ["}"]) + "\n"


def write(path: Path, data: dict) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(dumps(data))


def _numbers(value) -> list:
    if isinstance(value, dict):
        return [number for item in value.values() for number in _numbers(item)]
    if isinstance(value, list):
        return [number for item in value for number in _numbers(item)]
    return [value] if isinstance(value, (int, float)) and not isinstance(value, bool) else []


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--character", required=True, help="캐릭터 식별자(characters/<id>.json).")
    parser.add_argument("--from", dest="old_dots", type=int, required=True, help="지금 자료가 맞춘 칸 수.")
    parser.add_argument("--to", dest="new_dots", type=int, required=True, help="새 칸 수(33~40).")
    parser.add_argument("--write", action="store_true", help="자료 파일을 다시 쓴다.")
    args = parser.parse_args(argv)
    path = CHARACTERS / f"{args.character}.json"
    if not path.is_file():
        print(f"캐릭터 자료가 없습니다: {args.character}")
        return 2
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    scaled = scale_character(data, args.old_dots, args.new_dots)
    changed = sum(1 for before, after in zip(_numbers(data), _numbers(scaled)) if before != after)
    print(f"{args.character}: {args.old_dots}칸 → {args.new_dots}칸, 바뀐 값 {changed}개")
    print(f"   몸 상자(서서) {data['stats']['hurt_stand']} → {scaled['stats']['hurt_stand']}, "
          f"몸 폭 {data['stats']['width']} → {scaled['stats']['width']}")
    if args.write:
        write(path, scaled)
        print(f"   썼습니다: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

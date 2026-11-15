"""「정부대전」 무대 정리(개발 도구): Codex로 만든 무대 원본을 게임 무대 자료(320×126 도트 층 그림과 arena.json)로 바꾼다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_arena.py output/design/ministry-fighter-arenas/river

- 원본 폴더(이름이 무대 식별자)에 `arena_source.json`과 그 층 원본 PNG들이 있다(무대 설계 6절). 요청서 틀은
  tools/ministry_fighter_art/arena_prompt.md다.
  {"name": 이름, "layers": [{"files": [원본 PNG, ...], "speed": 0~1000, "every"?: 틱, "drift"?: 도트}, ...], "wade"?: {...}}
- 층 원본은 비율을 320:126에 맞춘다(넓으면 가운데, 높으면 위를 자른다) → 1920×756 최근접 → 6×6 칸마다 분홍(#FF00FF,
  세 채널 차이 합 120 미만)이 아닌 화소만 평균한다. 분홍이 절반 넘는 칸은 투명이다. 첫 층은 분홍을 보지 않는다(빈칸 없음).
  Codex가 분홍 빈자리와 섞어 그린 가장자리(빨강·파랑이 둘 다 초록보다 60 넘게 높은 보라빛 화소)도 분홍으로 본다
  (2026-11-15 다시 그린 버드나무·나무 가장자리에 보라 테두리가 남았다). 연분홍(벚꽃)은 남는다.
- 바닥 층(speed 1000, 첫 층 아님)은 칸마다 위 끝을 2도트까지 늘린다. 앞 층과 바닥 사이 1~2도트 틈으로 뒤 하늘이 비치지 않게.
  다른 층(첫 층 빼고)이 이미 칠한 칸은 덮지 않는다(담장 밑동을 바닥 무늬로 덮어 줄무늬가 생겼다).
- 무대의 모든 층 화소로 128색(MEDIANCUT, 번짐 없음) 한 팔레트를 만들어 모든 층을 그 색으로 맞춘다. 같은 원본이면 같은 결과다.
  (2026-11-15 세밀한 그림으로 다시 그리며 64 → 128: 64색은 하늘 그러데이션에 띠가 보였다.)
- 결과: <out>/<식별자>/arena.json(층 frames는 layer<번호>_<장>.png)과 그 PNG들. 확인용 겹친 그림 stacked_x4.png는 원본 폴더에.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다). Pillow·numpy는 개발 환경에만 있다.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:                       # `python tools/...` 직접 실행에서 게임 모듈을 찾게 한다
    sys.path.insert(0, str(ROOT))

from ministry_fighter.view_math import STAGE_W, VIEW_H  # noqa: E402

ARENAS = ROOT / "ministry_fighter" / "data" / "2026" / "arenas"
BLOCK = 6
KEY = np.array([255, 0, 255])
KEY_DISTANCE = 120
FRINGE = 60                 # min(빨강, 파랑) − 초록이 이보다 크면 분홍과 섞인 가장자리
SEAM = 2                    # 바닥 층 위 끝을 늘리는 도트 수
COLORS = 128


def _fit(source: Image.Image) -> Image.Image:
    """비율을 STAGE_W:VIEW_H에 맞춘다: 넓으면 가운데를, 높으면 위(하늘)를 자른다."""
    want = STAGE_W / VIEW_H
    if source.width / source.height > want:
        width = round(source.height * want)
        left = (source.width - width) // 2
        return source.crop((left, 0, left + width, source.height))
    height = round(source.width / want)
    return source.crop((0, source.height - height, source.width, source.height))


def shrink(source: Image.Image, keyed: bool) -> tuple:
    """원본 → (VIEW_H×STAGE_W×3 평균 색 float 배열, 불투명 bool 배열)."""
    image = _fit(source.convert("RGB")).resize((STAGE_W * BLOCK, VIEW_H * BLOCK), Image.Resampling.NEAREST)
    blocks = (np.asarray(image, dtype=float).reshape(VIEW_H, BLOCK, STAGE_W, BLOCK, 3)
              .transpose(0, 2, 1, 3, 4).reshape(VIEW_H, STAGE_W, BLOCK * BLOCK, 3))
    if keyed:
        fringe = np.minimum(blocks[..., 0], blocks[..., 2]) - blocks[..., 1] > FRINGE
        keep = (np.abs(blocks - KEY).sum(axis=3) >= KEY_DISTANCE) & ~fringe
    else:
        keep = np.ones(blocks.shape[:3], bool)
    count = keep.sum(axis=2)
    color = (blocks * keep[..., None]).sum(axis=2) / np.maximum(count, 1)[..., None]
    return color, count * 2 > BLOCK * BLOCK


def _extend_top(color: np.ndarray, opaque: np.ndarray, covered: np.ndarray, rows: int = SEAM) -> tuple:
    """열마다 가장 위 불투명 칸의 색을 위로 rows칸까지 늘린 (색, 불투명) 새 배열. covered(다른 층이 칠한 칸)를 만나면 멈춘다."""
    color, opaque = color.copy(), opaque.copy()
    for x in range(opaque.shape[1]):
        filled = np.flatnonzero(opaque[:, x])
        if filled.size:
            top = filled[0]
            for y in range(top - 1, max(-1, top - rows - 1), -1):
                if covered[y, x]:
                    break
                color[y, x], opaque[y, x] = color[top, x], True
    return color, opaque


def _palette(shrunk: list, colors: int) -> Image.Image:
    pool = np.concatenate([color[opaque] for color, opaque in shrunk]).round().clip(0, 255).astype(np.uint8)
    side = int(np.ceil(np.sqrt(len(pool))))
    canvas = np.zeros((side * side, 3), np.uint8)
    canvas[:len(pool)] = pool
    canvas[len(pool):] = pool[0]                       # 남는 칸은 있는 색으로(팔레트에 없는 검정이 끼지 않게)
    return Image.fromarray(canvas.reshape(side, side, 3)).quantize(colors, method=Image.Quantize.MEDIANCUT,
                                                                  dither=Image.Dither.NONE)


def build_arena(source: Path, out: Path, colors: int = COLORS) -> Path:
    """source(원본 폴더)의 arena_source.json대로 out/<source 이름>/에 무대 자료를 쓰고 그 폴더를 돌려준다.

    원본 폴더·arena_source.json·층 원본이 없으면 FileNotFoundError, 형식이 틀리면 ValueError.
    """
    source, out = Path(source), Path(out)
    spec_path = source / "arena_source.json"
    if not spec_path.is_file():
        raise FileNotFoundError(f"{source.name}: arena_source.json이 없습니다")
    with open(spec_path, encoding="utf-8") as handle:
        spec = json.load(handle)
    layers = spec.get("layers") if isinstance(spec, dict) else None
    if not (isinstance(layers, list) and layers and all(isinstance(layer.get("files"), list) and layer["files"]
                                                         for layer in layers)):
        raise ValueError(f"{source.name}: arena_source.json의 layers가 맞지 않습니다")
    shrunk, names, floors = [], [], []
    for index, layer in enumerate(layers):
        for frame, name in enumerate(layer["files"]):
            path = source / name
            if not path.is_file():
                raise FileNotFoundError(f"{source.name}: {name}이 없습니다")
            with Image.open(path) as opened:
                shrunk.append(shrink(opened, keyed=index > 0))
            names.append(f"layer{index}_{frame}.png")
            floors.append(index > 0 and layer.get("speed") == 1000)
    covered = np.zeros(shrunk[0][1].shape, bool)                  # 바닥이 아닌 층(첫 층 빼고)이 칠한 칸
    for position, (_color, opaque) in enumerate(shrunk):
        if position > 0 and not floors[position] and not names[position].startswith("layer0_"):
            covered |= opaque
    shrunk = [_extend_top(color, opaque, covered) if floors[position] else (color, opaque)
              for position, (color, opaque) in enumerate(shrunk)]
    palette = _palette(shrunk, colors)
    folder = out / source.name
    folder.mkdir(parents=True, exist_ok=True)
    stack = Image.new("RGBA", (STAGE_W, VIEW_H))
    position = 0
    arena = {"name": spec.get("name", source.name), "layers": []}
    for index, layer in enumerate(layers):
        frames = []
        for frame in range(len(layer["files"])):
            color, opaque = shrunk[position]
            rgb = Image.fromarray(color.round().clip(0, 255).astype(np.uint8)).quantize(
                palette=palette, dither=Image.Dither.NONE).convert("RGB")
            alpha = np.where(opaque, 255, 0).astype(np.uint8)
            if index == 0:
                alpha[:] = 255
            picture = Image.fromarray(np.dstack([np.asarray(rgb), alpha]), "RGBA")
            picture.save(folder / names[position], optimize=True)
            if frame == 0:
                stack.alpha_composite(picture)
            frames.append(names[position])
            position += 1
        entry = {"frames": frames, "speed": layer["speed"]}
        for key in ("every", "drift"):
            if key in layer:
                entry[key] = layer[key]
        arena["layers"].append(entry)
    if "wade" in spec:
        arena["wade"] = spec["wade"]
    with open(folder / "arena.json", "w", encoding="utf-8", newline="\n") as handle:
        json.dump(arena, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    stack.resize((STAGE_W * 4, VIEW_H * 4), Image.Resampling.NEAREST).save(source / "stacked_x4.png")
    return folder


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", help="원본 폴더(폴더 이름이 무대 식별자).")
    parser.add_argument("--out", default=str(ARENAS), help="무대 자료 폴더(기본: 연도판 arenas).")
    args = parser.parse_args(argv)
    source = Path(args.source)
    try:
        folder = build_arena(source, Path(args.out))
    except (OSError, ValueError) as error:
        print(f"무대를 만들지 못했습니다({source.name}): {error}")
        return 2
    print(f"썼습니다: {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

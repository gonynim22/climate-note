"""「정부대전」 128 모아 보기: 22명이 같은 동작을 같은 때 하는 영상(사용자가 21명 새 그림을 한 번에 본다).

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd_roster.py --out <폴더> --ffmpeg <ffmpeg.exe>

- 칸 6열×4줄, 칸마다 부처 짧은 이름과 지금 동작. 새 그림 시트(sprites_hd)를 화소 그대로(배율 1, --scale로 키움)
  그린다. 새 시트가 없는 캐릭터 칸에는 '시트 없음'.
- 동작 차례는 PLAYLIST. 특수기 1~3은 그 캐릭터의 qcf·qcb·charge_up 기술 동작, 장마다 틱은 그 동작을 쓰는 첫
  기술의 ticks(기술이 아니면 DEFAULT_TICKS). 동작마다 가장 긴 캐릭터에 맞추고 짧은 캐릭터는 마지막 장을 유지한다.
- `<out>/frames/0000.png…`, `--ffmpeg`를 주면 `<out>/roster.mp4`(60fps)와 첫 장 `<out>/roster.png`.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다.
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # `python tools/...` 직접 실행에서 `tools`를 찾게 한다.

PLAYLIST = ("idle", "walk_f", "run", "jump", "stand_main_light", "stand_main_heavy", "stand_sub_light",
            "stand_sub_heavy", "crouch_main_heavy", "jump_main_heavy", "throw", "special_1", "special_2",
            "special_3", "super", "hit_high", "fall", "getup", "win", "intro")
SPECIALS = {"special_1": "qcf", "special_2": "qcb", "special_3": "charge_up"}
DEFAULT_TICKS = 5
TILE = (380, 270)                        # 칸(새 그림 화소). 가장 큰 칸(기획처 보스 367×246)이 든다
FEET = 252                               # 칸 안 발 줄
COLUMNS, ROWS = 6, 4
BACKGROUND = (169, 176, 186)
FPS = 60


def anim_for(character, name: str) -> str:
    """PLAYLIST 이름을 그 캐릭터의 동작 이름으로(특수기 1~3은 커맨드의 약 기술 동작)."""
    if name not in SPECIALS:
        return name
    moves = character.commands[SPECIALS[name]]
    move = moves.get("light") or next(iter(moves.values()))
    return character.moves[move].anim


def title(character) -> str:
    """칸 이름: 부처 짧은 이름, 진화 보스는 `약칭 · 딱지`(화면과 같다)."""
    return f"{character.short_name} · {character.tag}" if character.tag else character.short_name


def _sheet(character):
    return character.sheet_hd or character.sheet


def playlist(character) -> list[tuple[str, list[int]]]:
    """(동작, 장마다 틱) PLAYLIST 차례대로."""
    rows = []
    for name in PLAYLIST:
        anim = anim_for(character, name)
        frames = len(_sheet(character).animations[anim])
        ticks = next((list(move.ticks) for move in character.moves.values()
                      if move.anim == anim and len(move.ticks) == frames), [DEFAULT_TICKS] * frames)
        rows.append((anim, ticks))
    return rows


def _segments(fighters) -> list[int]:
    lists = [playlist(fighter) for fighter in fighters.values()]
    return [max(sum(rows[index][1]) for rows in lists) for index in range(len(PLAYLIST))]


def frame_count(fighters) -> int:
    return sum(_segments(fighters))


def _frame_of(ticks: list[int], tick: int) -> int:
    passed = 0
    for index, length in enumerate(ticks):
        passed += length
        if tick < passed:
            return index
    return len(ticks) - 1


def write_frames(fighters, out: Path, limit: int | None = None, scale: int = 1) -> int:
    """<out>/frames/에 장을 쓴다(limit장까지). 전체 장 수를 돌려준다."""
    from PIL import Image, ImageDraw, ImageFont

    from tools.ministry_fighter_art.hd_pilot import LABELS

    frames_dir = Path(out) / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    sheets, lists, names = {}, {}, {}
    for ident, fighter in fighters.items():
        lists[ident] = playlist(fighter)
        if fighter.sheet_hd is not None:
            with Image.open(fighter.sheet_hd.path) as image:
                sheets[ident] = image.convert("RGBA")
        names[ident] = {anim: LABELS.get(anim) or fighter.command_names.get(SPECIALS.get(name, ""), "") or anim
                        for name, (anim, _ticks) in zip(PLAYLIST, lists[ident])}
    segments = _segments(fighters)
    total = sum(segments)
    count = total if limit is None else min(limit, total)
    for number in range(count):
        segment, tick = 0, number
        while tick >= segments[segment]:
            tick -= segments[segment]
            segment += 1
        board = Image.new("RGBA", (COLUMNS * TILE[0], ROWS * TILE[1]), BACKGROUND + (255,))
        draw = ImageDraw.Draw(board)
        for index, (ident, fighter) in enumerate(fighters.items()):
            x0, y0 = (index % COLUMNS) * TILE[0], (index // COLUMNS) * TILE[1]
            draw.rectangle((x0, y0, x0 + TILE[0] - 1, y0 + TILE[1] - 1), outline=(140, 147, 158, 255))
            anim, ticks = lists[ident][segment]
            draw.text((x0 + 8, y0 + 5), f"{title(fighter)} — {names[ident][anim]}", font=font,
                      fill=(32, 40, 59, 255))
            if ident not in sheets:
                draw.text((x0 + TILE[0] // 2 - 40, y0 + TILE[1] // 2), "시트 없음", font=font, fill=(90, 90, 90, 255))
                continue
            sheet = fighter.sheet_hd
            cell = sheet.animations[anim][_frame_of(ticks, tick)]
            w, h = sheet.cell
            art = sheets[ident].crop(((cell % sheet.columns) * w, (cell // sheet.columns) * h,
                                      (cell % sheet.columns + 1) * w, (cell // sheet.columns + 1) * h))
            board.alpha_composite(art, (x0 + TILE[0] // 2 - sheet.origin[0], y0 + FEET - sheet.origin[1]))
        if scale > 1:
            board = board.resize((board.width * scale, board.height * scale), Image.Resampling.NEAREST)
        board.convert("RGB").save(frames_dir / f"{number:04d}.png")
    return total


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, metavar="DIR", help="결과 폴더.")
    parser.add_argument("--ffmpeg", metavar="EXE", help="ffmpeg 실행 파일. 주면 roster.mp4까지 만든다.")
    parser.add_argument("--scale", type=int, default=1, help="화소 배율(기본 1).")
    parser.add_argument("--limit", type=int, metavar="N", help="처음 N장만(확인용).")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))          # ministry_fighter.content가 app_paths를 쓴다
    from ministry_fighter import content

    out = Path(args.out)
    fighters = content.load_edition(content.data_folder()).fighters
    total = write_frames(fighters, out, args.limit, args.scale)
    written = total if args.limit is None else min(args.limit, total)
    print(f"모아 보기: {written}/{total}장 → {out / 'frames'}")
    if args.ffmpeg:
        import shutil

        from tools.dev_ministry_fighter_reel import encode

        shutil.copyfile(out / "frames" / "0000.png", out / "roster.png")
        if not encode(args.ffmpeg, out / "frames", out / "roster.mp4", FPS):
            return 1
        print(f"영상 → {out / 'roster.mp4'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

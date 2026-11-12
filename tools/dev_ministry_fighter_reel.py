"""「정부대전」 움직임 모아 보기: 캐릭터의 모든 동작을 한 장의 그림과 영상으로 낸다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_reel.py --sheet --out output/design/<폴더> --ffmpeg <ffmpeg.exe>

- `--sheet`: `<out>/moves.png`(동작마다 한 줄)와 `<out>/moves_frames/`(영상용 장)를 만든다. `--ffmpeg`를 주면
  `<out>/moves.mp4`도 만든다(주지 않으면 장만 남긴다). 사용자는 정지 그림이 아니라 영상으로 캐릭터를 승인한다(설계 13절).
- 영상은 동작마다 이름을 붙여 두 번씩, 초당 12장(게임에서 한 장이 5틱)으로 보여 준다.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # `python tools/...` 직접 실행에서 `tools`를 찾게 한다.

ZOOM, FPS, LABEL_H = 8, 12, 48
SKY, SKY_LOW, GROUND, INK = "#dff1fb", "#eef8fd", "#d2c9bb", "#1a1c2c"
NAMES = {
    "idle": "서기", "walk_f": "앞으로 걷기", "walk_b": "뒤로 걷기", "jump": "점프", "crouch": "앉기",
    "block_stand": "서서 막기", "block_crouch": "앉아 막기", "light": "가볍게", "heavy": "세게",
    "crouch_attack": "앉아 치기", "jump_attack": "점프 치기", "throw": "잡기(헛침)", "throw_toss": "잡기(넘기기)",
    "hit_high": "맞기(위)", "hit_low": "맞기(아래)", "fall": "넘어지기", "getup": "일어서기",
    "exhausted": "지쳐 주저앉기", "win": "이겼을 때", "special_breeze": "특수기: 산들바람",
    "special_spin": "특수기: 바람개비 돌려치기", "special_rise": "특수기: 솟바람", "super": "필살기: 맑은 하늘 큰바람",
    "intro": "등장",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sheet", action="store_true", help="동작 모음 그림과 영상용 장을 만든다.")
    parser.add_argument("--character", default="climate")
    parser.add_argument("--out", required=True, metavar="DIR", help="결과 폴더.")
    parser.add_argument("--ffmpeg", metavar="EXE", help="ffmpeg 실행 파일. 주면 MP4까지 만든다.")
    return parser


def _page(frame, feet_y: int, label: str):
    """영상 한 장: 위에 이름, 아래에 8배로 키운 캐릭터."""
    from PySide6.QtGui import QColor, QFont, QImage, QPainter

    width, height = frame.image.width() * ZOOM, frame.image.height() * ZOOM
    page = QImage(width, LABEL_H + height, QImage.Format_RGB32)
    page.fill(QColor("#ffffff"))
    painter = QPainter(page)
    try:
        painter.fillRect(0, LABEL_H, width, height, QColor(SKY))
        painter.fillRect(0, LABEL_H + height * 45 // 100, width, height, QColor(SKY_LOW))
        painter.fillRect(0, LABEL_H + feet_y * ZOOM, width, height, QColor(GROUND))
        painter.fillRect(0, LABEL_H + feet_y * ZOOM, width, ZOOM, QColor(INK))
        painter.drawImage(0, LABEL_H, frame.image.scaled(width, height))      # 보간 없이 키운다
        font = QFont("Malgun Gothic")
        font.setPixelSize(26)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(INK))
        painter.drawText(14, 34, label)
    finally:
        painter.end()
    return page


def write_sheet(character: str, out: Path) -> Path:
    """모음 그림과 영상용 장을 쓰고 장 폴더를 돌려준다."""
    from tools.ministry_fighter_art import contact, sheet

    built = sheet.build(character)
    feet_y = built.manifest["origin"][1]
    out.mkdir(parents=True, exist_ok=True)
    if not contact.contact_sheet(built.frames, feet_y, zoom=4).save(str(out / "moves.png")):
        raise OSError(f"쓰지 못했습니다: {out / 'moves.png'}")
    folder = out / "moves_frames"
    folder.mkdir(exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    count = 0
    for name, frames in built.frames.items():
        label = NAMES.get(name, name)
        for frame in list(frames) * 2 + [frames[-1]] * 4:      # 두 번 보이고 마지막 장에서 잠깐 선다
            _page(frame, feet_y, label).save(str(folder / f"{count:04d}.png"))
            count += 1
    return folder


def encode(ffmpeg: str, frames: Path, target: Path) -> bool:
    if not Path(ffmpeg).is_file():
        print(f"ffmpeg를 찾지 못했습니다: {ffmpeg}")
        return False
    command = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / "%04d.png"),
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14", "-movflags", "+faststart", str(target)]
    done = subprocess.run(command, check=False)
    if done.returncode != 0:
        print(f"ffmpeg가 실패했습니다(종료 코드 {done.returncode})")
        return False
    return True


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv[:1])  # noqa: F841  (글자를 그리려면 필요하다)
    out = Path(args.out)
    if args.sheet:
        frames = write_sheet(args.character, out)
        print(f"동작 모음: {out / 'moves.png'}, 장 {len(list(frames.glob('*.png')))}개")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "moves.mp4"):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

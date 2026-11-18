"""「정부대전」 곡 짓기: 곡 정의(tools/ministry_fighter_music/)를 미디 파일로 쓰고, 들어 볼 WAV를 만든다(음악 설계 6·10절).

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_music.py                     # .mid 쓰기
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_music.py --check             # 저장소의 .mid가 최신인지
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_music.py --preview <폴더> [id …]   # 들어 볼 WAV

- 결과는 `ministry_fighter/data/music/<곡 id>.mid`다. 다시 돌리면 같은 바이트가 나온다. `--check`는 쓰지 않고, 다르거나
  빠지거나 남는 파일이 있으면 이름을 찍고 1로 끝난다(tests/test_ministry_fighter_music_data.py).
- `--preview`는 게임과 같은 합성(ministry_fighter/synth)으로 굽는다. 되풀이 곡은 첫 판 + 되풀이 한 번 더.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
from pathlib import Path
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ministry_fighter import midi, synth  # noqa: E402
from tools.ministry_fighter_music import SONGS  # noqa: E402

OUT = ROOT / "ministry_fighter" / "data" / "music"


def _write_all() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for ident, make in SONGS.items():
        (OUT / f"{ident}.mid").write_bytes(midi.write(make()))
        print("wrote", ident)
    return 0


def _check() -> int:
    bad = []
    for ident, make in SONGS.items():
        path = OUT / f"{ident}.mid"
        if not path.is_file() or path.read_bytes() != midi.write(make()):
            bad.append(path.name)
    bad += [path.name for path in sorted(OUT.glob("*.mid")) if path.stem not in SONGS]
    for name in bad:
        print("다름:", name)
    return 1 if bad else 0


def _preview(folder: Path, idents: list) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    for ident in idents or list(SONGS):
        pcm = synth.render(SONGS[ident]())
        with wave.open(str(folder / f"{ident}.wav"), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(pcm.rate)
            out.writeframes(pcm.intro + (pcm.loop or b""))
        print("preview", folder / f"{ident}.wav")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--preview", metavar="FOLDER")
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args(argv)
    if args.check:
        return _check()
    if args.preview:
        return _preview(Path(args.preview), args.ids)
    return _write_all()


if __name__ == "__main__":
    sys.exit(main())

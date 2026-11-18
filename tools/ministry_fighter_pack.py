"""「정부대전」 게임 자료를 EXE에 넣을 모양으로 묶는다(빌드 도구, build.spec이 build_app.ministry_fighter_data로 부른다).

    .\\.venv\\Scripts\\python.exe tools/ministry_fighter_pack.py            (build/ministry_fighter_data에 묶고 크기를 보인다)

저장소의 `ministry_fighter/data`는 그대로 두고(개발 도구·시험·브라우저 체험판이 PNG를 읽고 쓴다) EXE에 들어갈 사본만
만든다. 화면은 한 화소도 바뀌지 않는다(2026-11-18 용량 줄이기, docs/MINISTRY_FIGHTER.md '빌드').

- PNG는 같은 이름의 무손실 WebP(.webp)로 바꾼다. 바꾼 것을 다시 풀어 RGBA가 화소 하나까지 같은지 확인하고, 다르면
  멈춘다(빌드 실패). 게임은 PNG가 없으면 같은 이름 .webp를 읽는다(content.image_file). 목록(.json) 안의 파일 이름은
  .png 그대로다.
- 옛 도트 시트 그림(`<연도>/sprites/<id>.png`)은 새 그림이 그 캐릭터의 모든 자리(대전 시트·메뉴 시트·얼굴 모음·얼굴
  칸)를 맡을 때만 뺀다. 목록(`<id>.json`)과 효과 시트(effects)는 넣는다.
- 그 밖의 파일(JSON·엔딩 WebP)은 그대로 복사한다.
- 다시 부르면 원본이 같은 파일은 다시 만들지 않는다(대상 폴더 옆 `<이름>.manifest.json`에 원본 SHA-256). 계획에 없는
  파일은 대상 폴더에서 지운다.
"""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys

RECIPE = 1                                   # 바꾸는 방법이 달라지면 올린다(앞서 만든 사본을 다시 만든다)
EFFECTS = "effects"
PORTRAITS = "portraits"
MAX_JOBS = 8


class PackError(Exception):
    """묶지 못했다(원본이 없음, 바꾼 그림이 원본과 다름)."""


def _replaced_dots(source: Path) -> set:
    """빼도 되는 옛 도트 시트 그림(source 기준 상대 경로, '/' 구분): 새 그림이 모든 자리를 맡는 캐릭터의 것만."""
    gone = set()
    for year in sorted(path for path in source.iterdir() if path.is_dir()):
        fine, menu = year / "sprites_hd", year / "sprites_hd" / "menu"
        try:
            with open(menu / f"{PORTRAITS}.json", encoding="utf-8") as handle:
                faces = json.load(handle).get("animations", {})
        except (OSError, ValueError, AttributeError):
            faces = {}
        if not (menu / f"{PORTRAITS}.png").is_file():
            faces = {}
        for dots in sorted((year / "sprites").glob("*.png")) if (year / "sprites").is_dir() else ():
            ident = dots.stem
            needed = (fine / f"{ident}.json", fine / f"{ident}.png", menu / f"{ident}.json", menu / f"{ident}.png",
                      year / "faces" / f"{ident}.png")
            if ident != EFFECTS and ident in faces and all(path.is_file() for path in needed):
                gone.add(dots.relative_to(source).as_posix())
    return gone


def plan(source: Path) -> tuple:
    """(묶음 상대 경로 → 원본 상대 경로, 뺀 옛 도트 목록). PNG는 묶음에서 .webp가 된다."""
    source = Path(source)
    if not source.is_dir():
        raise PackError(f"게임 자료 폴더가 없습니다: {source}")
    gone = _replaced_dots(source)
    files = {}
    for path in sorted(source.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        name = path.relative_to(source).as_posix()
        if name in gone:
            continue
        packed = name[:-len(".png")] + ".webp" if name.endswith(".png") else name
        if packed in files:
            raise PackError(f"묶음에서 이름이 겹칩니다: {packed}({files[packed]}, {name})")
        files[packed] = name
    return files, sorted(gone)


def packed_names(source: Path) -> list:
    """EXE의 ministry_fighter/data 아래에 있어야 하는 파일 이름('/' 구분, release 묶음 검사가 대조한다)."""
    return sorted(plan(source)[0])


def _digest(path: Path) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def _lossless(job: tuple) -> int:
    """PNG 하나를 무손실 WebP로 쓴다. 다시 풀어 RGBA가 같지 않으면 PackError. 쓴 크기를 돌려준다."""
    from PIL import Image
    source, target = Path(job[0]), Path(job[1])
    with Image.open(source) as opened:
        image = opened.convert("RGB" if opened.mode == "RGB" else "RGBA")
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", lossless=True, quality=100, method=6, exact=True)   # exact: 투명 화소의 색도 그대로
    with Image.open(io.BytesIO(buffer.getvalue())) as opened:
        again = opened.convert(image.mode)
    if again.size != image.size or again.tobytes() != image.tobytes():
        raise PackError(f"무손실 WebP가 원본과 다릅니다: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "wb") as handle:
        handle.write(buffer.getvalue())
    return buffer.tell()


def _read_manifest(path: Path) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            found = json.load(handle)
    except (OSError, ValueError):
        return {}
    if not (isinstance(found, dict) and found.get("recipe") == RECIPE and isinstance(found.get("files"), dict)):
        return {}
    return found["files"]


def pack(source: Path, target: Path, *, jobs: int | None = None) -> dict:
    """source(ministry_fighter/data)를 target에 묶는다. 돌려주는 것: 바꾼·복사한·다시 쓰지 않은 파일 수, 뺀 옛 도트,
    원본·묶음 바이트."""
    source, target = Path(source), Path(target)
    files, gone = plan(source)
    manifest = target.parent / f"{target.name}.manifest.json"
    known = _read_manifest(manifest)
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted(target.rglob("*"), reverse=True):              # 계획에 없는 파일과 빈 폴더를 지운다
        if path.is_file() and path.relative_to(target).as_posix() not in files:
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    digests, convert, copied, reused = {}, [], 0, 0
    for packed, name in files.items():
        digests[packed] = _digest(source / name)
        if known.get(packed) == digests[packed] and (target / packed).is_file():
            reused += 1
        elif name.endswith(".png"):
            convert.append((str(source / name), str(target / packed)))
        else:
            (target / packed).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target / packed)
            copied += 1
    if manifest.is_file():
        manifest.unlink()                                             # 도중에 멈추면 다음에 모두 다시 확인한다
    workers = max(1, min(jobs or os.cpu_count() or 1, MAX_JOBS, len(convert) or 1))
    if workers == 1:
        for job in convert:
            _lossless(job)
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            list(pool.map(_lossless, convert))
    with open(manifest, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps({"recipe": RECIPE, "files": digests}, ensure_ascii=False, indent=1, sort_keys=True)
                     + "\n")
    before = sum(path.stat().st_size for path in source.rglob("*") if path.is_file() and "__pycache__" not in path.parts)
    after = sum((target / packed).stat().st_size for packed in files)
    return {"converted": len(convert), "copied": copied, "reused": reused, "skipped": gone, "files": len(files),
            "bytes_before": before, "bytes_after": after}


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[1]
    try:
        report = pack(root / "ministry_fighter" / "data", root / "build" / "ministry_fighter_data")
    except (PackError, OSError) as error:
        print(f"묶지 못했습니다: {error}")
        return 2
    print(f"묶었습니다: 파일 {report['files']}개(바꿈 {report['converted']}·복사 {report['copied']}·그대로 "
          f"{report['reused']}), 뺀 옛 도트 {len(report['skipped'])}장, "
          f"{report['bytes_before'] / 1e6:.2f}MB → {report['bytes_after'] / 1e6:.2f}MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

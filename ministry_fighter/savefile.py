"""게임 저장 파일(설계 9절). 일정 DB와 무관한 별도 JSON이다. Qt·DB·시계를 쓰지 않는다.

「미르내의 전설」 저장 파일(river-game 브랜치 river_game/savefile.py)과 같은 규칙이다.
폴더는 <앱 데이터 폴더>/SUBFOLDER(창이 security.APP_DIR로 정한다). 초기화 성공 때 지우는 연결은 5단계(erase).

파일 모양: {"version": 1, "sha256": <payload 확인값>, "payload": {...}}
- 쓰기는 save.tmp에 쓴 뒤 바꿔치기하고, 직전 저장을 save.bak.json으로 한 세대 남긴다.
- 읽지 못한 파일은 지우지 않는다. quarantine이 이름만 바꿔 보관한다.
- 확인값은 hashlib.sha256(배포 EXE에 OpenSSL이 없어도 내장 구현이 같은 값을 낸다).
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re

SAVE_VERSION = 1
SUBFOLDER = "ministry_fighter"
MAIN_NAME, BACKUP_NAME, TEMP_NAME = "save.json", "save.bak.json", "save.tmp"
_CORRUPT = re.compile(r"save\.corrupt-(\d+)\.json")


@dataclass(frozen=True)
class Loaded:
    status: str                  # "none" | "ok" | "recovered" | "unreadable" | "newer" | "locked"
    data: dict | None


def _digest(payload: dict) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def write(folder: Path, data: dict) -> None:
    """실패하면 OSError를 올린다. 그때도 직전 저장(save.json 또는 save.bak.json)은 남는다. 지금 save.json을 다른
    프로그램이 잡고 있으면 아무 파일도 쓰거나 옮기지 않고 PermissionError(좋은 저장을 corrupt로 밀어내지 않는다)."""
    folder = Path(folder)
    if _classify(folder / MAIN_NAME)[0] == "locked":
        raise PermissionError(f"다른 프로그램이 {MAIN_NAME}을 쓰고 있습니다")
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"version": SAVE_VERSION, "sha256": _digest(data), "payload": data},
                      ensure_ascii=False, indent=1)
    temp, main = folder / TEMP_NAME, folder / MAIN_NAME
    # 실패해 남은 save.tmp는 다음 쓰기가 덮어쓰고 erase가 지운다.
    with open(temp, "w", encoding="utf-8") as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())
    current = _classify(main)[0]
    if current == "ok":
        os.replace(main, folder / BACKUP_NAME)          # 온전한 저장만 한 세대 보관본이 된다
    elif current != "missing":
        os.replace(main, _next_corrupt(folder))         # 읽지 못한 저장은 좋은 보관본을 덮지 않고 따로 남긴다
    os.replace(temp, main)


def _classify(path: Path) -> tuple[str, dict | None]:
    """("missing" | "ok" | "newer" | "bad" | "locked", payload). 어떤 내용이 와도 예외를 내지 않는다.
    locked: 다른 프로그램이 잡고 있어 열지 못했다(PermissionError, 공유 위반). 깨진 것이 아니므로 옮기지 않는다."""
    try:
        with open(path, "rb") as stream:
            raw = json.loads(stream.read().decode("utf-8"))
        if not isinstance(raw, dict):
            return "bad", None
        version = raw.get("version")
        if not isinstance(version, int) or isinstance(version, bool):
            return "bad", None
        if version > SAVE_VERSION:
            return "newer", None
        payload = raw.get("payload")
        if version != SAVE_VERSION or not isinstance(payload, dict) or raw.get("sha256") != _digest(payload):
            return "bad", None
    except FileNotFoundError:
        return "missing", None
    except PermissionError:
        return "locked", None
    except (OSError, ValueError, RecursionError):
        # ValueError: 깨진 JSON·UTF-8이 아닌 글자·짝 없는 대리 문자(UnicodeError). RecursionError: 너무 깊은 중첩.
        return "bad", None
    return "ok", payload


def read(folder: Path) -> Loaded:
    """아무것도 쓰거나 옮기지 않는다."""
    folder = Path(folder)
    main, main_data = _classify(folder / MAIN_NAME)
    if main == "ok":
        return Loaded("ok", main_data)
    if main in ("newer", "locked"):
        return Loaded(main, None)
    backup, backup_data = _classify(folder / BACKUP_NAME)
    if backup == "ok":
        return Loaded("recovered", backup_data)
    if backup in ("newer", "locked"):
        return Loaded(backup, None)
    if main == "missing" and backup == "missing":
        return Loaded("none", None)
    return Loaded("unreadable", None)


def _corrupt_numbers(folder: Path) -> list[int]:
    return [int(match.group(1)) for path in folder.glob("save.corrupt-*.json")
            if (match := _CORRUPT.fullmatch(path.name))]


def _next_corrupt(folder: Path) -> Path:
    return folder / f"save.corrupt-{max(_corrupt_numbers(folder), default=0) + 1}.json"


def quarantine(folder: Path) -> list[Path]:
    """save.json·save.bak.json을 save.corrupt-<n>.json으로 이름만 바꾼다. 지우지 않는다."""
    folder = Path(folder)
    moved = []
    for name in (MAIN_NAME, BACKUP_NAME):
        source = folder / name
        if source.exists():
            target = _next_corrupt(folder)
            os.replace(source, target)
            moved.append(target)
    return moved


def erase(folder: Path) -> None:
    """게임이 만든 파일만 지운다. 폴더가 비면 폴더도 지운다. 지우지 못한 파일이 있어도 나머지는 끝까지 지우고
    마지막 오류를 올린다(잠긴 save.json 하나 때문에 보관본·격리본이 남지 않게, 2026-11-20 최종 검토 사소 1)."""
    folder = Path(folder)
    if not folder.is_dir():
        return
    targets = [folder / name for name in (MAIN_NAME, BACKUP_NAME, TEMP_NAME)]
    targets += [path for path in folder.glob("save.corrupt-*.json") if _CORRUPT.fullmatch(path.name)]
    failure: OSError | None = None
    for path in targets:
        try:
            path.unlink(missing_ok=True)
        except OSError as error:                 # 잠김·권한: 이 파일만 남기고 다음 파일로 간다
            failure = error
    if failure is not None:
        raise failure
    if not any(folder.iterdir()):
        folder.rmdir()

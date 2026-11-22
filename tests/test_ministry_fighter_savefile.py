"""「정부대전」 저장 파일(ministry_fighter/savefile, 3단계): 확인값, 한 세대 보관, 보관 이름 바꾸기, 지우기.

「미르내의 전설」(2026-11-22 폐기)에서 정한 규칙을 이어받았다(사용자 결정: 별도 파일, PC 이동 파일 제외, 초기화 때 삭제)."""
import ast
import hashlib
import json

import pytest

from pathlib import Path

from ministry_fighter import savefile as s

A = {"edition": 2026, "level": "normal", "home": None, "endings": [], "tournament": None}
B = {"edition": 2026, "level": "hard", "home": None, "endings": [], "tournament": {"team": ["기후부"], "stage": 1}}


def test_nothing_saved(tmp_path):
    assert s.read(tmp_path / "save") == s.Loaded("none", None)
    assert not (tmp_path / "save").exists()            # 읽기는 폴더도 만들지 않는다


def test_round_trip_and_file_shape(tmp_path):
    s.write(tmp_path, A)
    assert s.read(tmp_path) == s.Loaded("ok", A)
    raw = json.loads((tmp_path / "save.json").read_text(encoding="utf-8"))
    assert set(raw) == {"version", "sha256", "payload"} and raw["version"] == 1
    canonical = json.dumps(A, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert raw["sha256"] == hashlib.sha256(canonical).hexdigest()
    assert not (tmp_path / "save.tmp").exists()


def test_previous_save_is_kept_one_generation(tmp_path):
    s.write(tmp_path, A)
    s.write(tmp_path, B)
    assert s.read(tmp_path) == s.Loaded("ok", B)
    (tmp_path / "save.json").write_bytes(b'{"version": 1, "payl')
    assert s.read(tmp_path) == s.Loaded("recovered", A)
    (tmp_path / "save.json").unlink()
    assert s.read(tmp_path) == s.Loaded("recovered", A)


def test_edited_payload_fails_the_check(tmp_path):
    s.write(tmp_path, A)
    path = tmp_path / "save.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["payload"]["level"] = "easy"
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    assert s.read(tmp_path) == s.Loaded("unreadable", None)


GARBAGE = {
    "empty": b"", "open brace": b"{", "list": b"[]", "string version": b'{"version": "1"}',
    "no payload": b'{"version": 1, "sha256": "x"}', "list payload": b'{"version": 1, "sha256": "x", "payload": []}',
    "not utf-8": b"\xff\xfe",
    "lone surrogate": b'{"version": 1, "sha256": "x", "payload": {"a": "\\ud800"}}',
    "too deep": b"[" * 200000,
}


@pytest.mark.parametrize("case", sorted(GARBAGE))
def test_garbage_is_unreadable(tmp_path, case):
    (tmp_path / "save.json").write_bytes(GARBAGE[case])
    assert s.read(tmp_path) == s.Loaded("unreadable", None)


def test_newer_save_wins_over_backup_and_is_untouched(tmp_path):
    s.write(tmp_path, A)
    s.write(tmp_path, B)
    newer = json.dumps({"version": 2, "sha256": "x", "payload": {"new": True}}).encode("utf-8")
    (tmp_path / "save.json").write_bytes(newer)
    assert s.read(tmp_path) == s.Loaded("newer", None)
    assert (tmp_path / "save.json").read_bytes() == newer


def test_write_failure_keeps_previous_save(tmp_path, monkeypatch):
    s.write(tmp_path, A)

    def refuse(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(s.os, "replace", refuse)
    with pytest.raises(OSError):
        s.write(tmp_path, B)
    monkeypatch.undo()
    assert s.read(tmp_path) == s.Loaded("ok", A)


def test_write_after_recovery_keeps_the_good_backup(tmp_path, monkeypatch):
    s.write(tmp_path, A)
    s.write(tmp_path, B)
    (tmp_path / "save.json").write_bytes(b"{broken")
    assert s.read(tmp_path) == s.Loaded("recovered", A)
    real_replace, calls = s.os.replace, []

    def second_fails(src, dst):
        calls.append((src, dst))
        if str(dst).endswith("save.json"):
            raise OSError("disk full")
        real_replace(src, dst)

    monkeypatch.setattr(s.os, "replace", second_fails)
    with pytest.raises(OSError):
        s.write(tmp_path, {"x": 3})
    monkeypatch.undo()
    assert s.read(tmp_path) == s.Loaded("recovered", A)          # 좋은 직전 저장이 남는다
    s.write(tmp_path, {"x": 3})
    assert s.read(tmp_path) == s.Loaded("ok", {"x": 3})
    assert (tmp_path / "save.bak.json").exists() and s._classify(tmp_path / "save.bak.json") == ("ok", A)
    kept = sorted(tmp_path.glob("save.corrupt-*.json"))
    assert [path.read_bytes() for path in kept] == [b"{broken"]   # 읽지 못한 파일은 지우지 않고 남긴다


def test_quarantine_renames_and_never_deletes(tmp_path):
    (tmp_path / "save.json").write_bytes(b"main")
    (tmp_path / "save.bak.json").write_bytes(b"backup")
    moved = s.quarantine(tmp_path)
    assert [path.name for path in moved] == ["save.corrupt-1.json", "save.corrupt-2.json"]
    assert [path.read_bytes() for path in moved] == [b"main", b"backup"]
    assert s.read(tmp_path) == s.Loaded("none", None)
    (tmp_path / "save.json").write_bytes(b"again")
    assert [path.name for path in s.quarantine(tmp_path)] == ["save.corrupt-3.json"]


def test_erase_keeps_going_past_a_locked_file(tmp_path, monkeypatch):
    """2026-11-20 최종 검토 사소 1: 잠긴 save.json 하나 때문에 보관본·격리본까지 남지 않게 끝까지 지우고, 오류는 올린다."""
    folder = tmp_path / "save"
    s.write(folder, A)
    s.write(folder, B)
    (folder / "save.corrupt-1.json").write_bytes(b"x")
    unlink = Path.unlink

    def locked(path, missing_ok=False):
        if path.name == "save.json":
            raise PermissionError("잠김")
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", locked)
    with pytest.raises(PermissionError):
        s.erase(folder)
    assert [path.name for path in folder.iterdir()] == ["save.json"]


def test_erase_removes_only_game_files(tmp_path):
    folder = tmp_path / "save"
    s.erase(folder)                                     # 없는 폴더
    s.write(folder, A)
    s.write(folder, B)
    (folder / "save.tmp").write_bytes(b"x")
    (folder / "save.corrupt-1.json").write_bytes(b"x")
    (folder / "note.txt").write_text("남의 것", encoding="utf-8")
    s.erase(folder)
    assert [path.name for path in folder.iterdir()] == ["note.txt"]
    (folder / "note.txt").unlink()
    s.write(folder, A)
    s.erase(folder)
    assert not folder.exists()


def test_the_game_folder_and_file_names():
    assert (s.SUBFOLDER, s.MAIN_NAME, s.BACKUP_NAME, s.TEMP_NAME) == ("ministry_fighter", "save.json", "save.bak.json",
                                                                       "save.tmp")


def test_a_file_where_the_folder_should_be_is_no_save(tmp_path):
    """폴더 자리에 다른 파일이 있으면 저장이 없는 것이다(그 파일은 읽거나 옮기지 않는다). 쓰기는 OSError."""
    stray = tmp_path / s.SUBFOLDER
    stray.write_bytes(b"not ours")
    assert s.read(stray) == s.Loaded("none", None)
    assert s.quarantine(stray) == []
    with pytest.raises(OSError):
        s.write(stray, {"a": 1})
    assert stray.read_bytes() == b"not ours"


def test_savefile_uses_only_sha256_and_no_qt_clock_or_app():
    tree = ast.parse(Path(s.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert not names & {"PySide6", "time", "random", "security", "database", "ssl"}
    calls = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert "sha256" in calls and not calls & {"pbkdf2_hmac", "scrypt", "new"}


# ── 5단계 ② 과제 5: 잠긴 저장·옛 저장 모양 ──
def _lock(monkeypatch, path: Path) -> None:
    """path를 다른 프로그램이 잡고 있는 것처럼: 그 파일을 열면 PermissionError(공유 위반)."""
    real = open

    def guarded(file, *args, **kwargs):
        if Path(file) == path:
            raise PermissionError(32, "다른 프로세스가 파일을 사용 중")
        return real(file, *args, **kwargs)

    monkeypatch.setattr(s, "open", guarded, raising=False)


def test_locked_save_is_neither_moved_nor_overwritten(tmp_path, monkeypatch):
    s.write(tmp_path, A)
    s.write(tmp_path, B)
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    _lock(monkeypatch, tmp_path / s.MAIN_NAME)
    assert s.read(tmp_path) == s.Loaded("locked", None)
    with pytest.raises(PermissionError):
        s.write(tmp_path, A)
    monkeypatch.undo()
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before   # 좋은 저장이 corrupt로 밀려나지 않는다
    assert s.read(tmp_path) == s.Loaded("ok", B)


def test_level_list_is_a_progress_error():
    from ministry_fighter import progress
    with pytest.raises(progress.ProgressError):
        progress.from_dict({**A, "level": ["normal"]}, ("climate",), 2026)


def test_duplicate_endings_count_once():
    from ministry_fighter import progress
    loaded, _ = progress.from_dict({**A, "endings": ["ocean", "climate", "ocean"]}, ("climate", "ocean"), 2026)
    assert loaded.endings == ("ocean", "climate")

"""개인정보 가림 미니앱의 등록: 주머니 타일·아이콘·빌드 자료·고지·worker 갈래."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtTest import QTest
from qfluentwidgets.common.font import fontFamilies, setFontFamilies

from app_fonts import apply_app_font
from app_paths import resource_root
import database as db
import optional_mini_apps
import ui_main
from redaction import APP
from test_packaging import _spec_analysis
from ui_licenses import license_entries
from ui_mini_apps import TILE_SLOTS, pocket_body_height

ROOT = Path(__file__).resolve().parents[1]


def test_app_spec():
    assert APP.app_id == "redaction"
    assert APP.title == "개인정보\n가림" and APP.accessible_name == "개인정보 가림 실행"
    assert APP.description == "사진·PDF의 개인정보와 얼굴을 찾아 가림"
    assert APP.icon_path == resource_root() / "redaction" / "icon.svg" and APP.icon_path.is_file()
    assert APP.clear_data is None and APP.reset_note == "" and APP.closed_notice is None     # 저장하는 자기 데이터가 없다


def test_app_is_registered_between_screen_text_and_game():
    ids = [app.app_id for app in optional_mini_apps.OPTIONAL_MINI_APPS]
    assert ids.index("screen_text") < ids.index("redaction")
    if "ministry_fighter" in ids:
        assert ids.index("redaction") < ids.index("ministry_fighter")


def test_importing_redaction_does_not_import_window_or_onnxruntime():
    code = ("import sys; sys.path[:0] = [r'%s', r'%s']; import redaction; "
            "print('redaction.window' in sys.modules, 'redaction.runner' in sys.modules, 'onnxruntime' in sys.modules, 'numpy' in sys.modules)"
            % (ROOT, ROOT / "src"))
    result = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True, timeout=120)
    assert result.stdout.split() == ["False", "False", "False", "False"], result.stderr[-400:]


def test_pocket_height_by_tile_count():
    assert [pocket_body_height(n) for n in (4, 5, 6, 7, 8, 9)] == [280, 390, 390, 500, 500, 500]


@pytest.mark.parametrize("scale", [1, 1.25, 1.5])
def test_icon_follows_mini_app_icon_rules(qapp, scale):
    path = resource_root() / "redaction" / "icon.svg"
    with open(path, encoding="utf-8") as stream:
        text = stream.read()
    for banned in ("<text", "<image", "<filter", "<mask", "<style", "https://", "xlink:href"):
        assert banned not in text
    size = round(48 * scale)
    picture = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    picture.fill(Qt.transparent)
    painter = QPainter(picture)
    QSvgRenderer(str(path)).render(painter, QRectF(0, 0, size, size))
    painter.end()

    def near(color, expected):
        target = QColor(expected)
        return abs(color.red() - target.red()) + abs(color.green() - target.green()) + abs(color.blue() - target.blue()) <= 90

    assert picture.pixelColor(0, 0).alpha() == 0                                    # 둥근 모서리 밖은 투명
    assert near(picture.pixelColor(round(size * .16), round(size * .10)), "#8593A3")   # 왼쪽 위 밝은 회청
    assert near(picture.pixelColor(round(size * .84), round(size * .90)), "#3E4C59")   # 오른쪽 아래 진한 회청
    inner = range(round(size * .2), round(size * .8))
    white = sum(1 for x in inner for y in inner if near(picture.pixelColor(x, y), "#FFFFFF"))
    assert white > size * size * 0.04                                               # 흰 그림이 보인다
    assert "#D92D20" not in text and "#F04438" not in text                          # 빨강 계열은 오류·공휴일 색이라 쓰지 않는다


def test_license_catalog_lists_redaction_models(tmp_path):
    by_id = {entry["id"]: entry for entry in license_entries(ROOT)}
    assert {"redaction-name-model", "redaction-face-model"} <= set(by_id)
    for key in ("redaction-name-model", "redaction-face-model"):
        for filename in by_id[key]["files"]:
            assert (ROOT / filename).is_file(), filename
            assert filename.startswith("redaction/")
    assert "Apache-2.0" in by_id["redaction-name-model"]["license"] and "CC BY 4.0" in by_id["redaction-name-model"]["license"]
    assert "MIT" in by_id["redaction-face-model"]["license"]
    assert "redaction/licenses/YuNet-LICENSE.txt" in by_id["redaction-face-model"]["files"]
    yunet = (ROOT / "redaction/licenses/YuNet-LICENSE.txt").read_text(encoding="utf-8")
    assert yunet.startswith("MIT License") and "Copyright (c) 2020 Shiqi Yu" in yunet   # 공급자 원문(저작권 줄 포함)
    (tmp_path / "licenses").mkdir()
    (tmp_path / "licenses/components.json").write_text("[]", encoding="utf-8")
    assert license_entries(tmp_path) == []                                          # 폴더가 없으면 고지도 빠진다
    assert "PaddlePaddle" not in (ROOT / "redaction/licenses/Apache-2.0.txt").read_text(encoding="utf-8")   # 다른 모델의 저작권 줄이 섞이지 않는다


def test_manifest_matches_bundled_files():
    manifest = json.loads((ROOT / "redaction/models/MANIFEST.json").read_text(encoding="utf-8"))
    assert {entry["role"] for entry in manifest["files"]} == {"ner", "tokenizer", "ner_config", "face"}
    assert all((ROOT / "redaction/models" / entry["name"]).stat().st_size == entry["size"] for entry in manifest["files"])
    for entry in manifest["files"]:                                                 # 공급 저장소의 어느 개정과 같은 파일인지 적는다
        assert len(entry["revision"]) == 40 and set(entry["revision"]) <= set("0123456789abcdef"), entry["name"]
        assert entry["path"], entry["name"]


def test_build_spec_includes_redaction_data_only_with_screen_text(tmp_path):
    both = tmp_path / "both"
    (both / "screen_text").mkdir(parents=True)
    (both / "redaction").mkdir()
    alone = tmp_path / "alone"
    (alone / "redaction").mkdir(parents=True)
    without = tmp_path / "without"
    (without / "screen_text").mkdir(parents=True)
    datas = _spec_analysis(both)["datas"]
    for pair in (("redaction/models", "redaction/models"), ("redaction/icon.svg", "redaction"), ("redaction/licenses", "redaction/licenses")):
        assert pair in datas
    assert not any("redaction" in source for source, _ in _spec_analysis(alone)["datas"])       # 글자 따기 없이는 가림도 뺀다
    assert not any("redaction" in source for source, _ in _spec_analysis(without)["datas"])     # 걷어낸 뒤


def test_main_branches_to_redaction_worker_before_app_imports():
    text = (ROOT / "main.py").read_text(encoding="utf-8")
    branch = text.index('"--redaction-worker"')
    assert text.index("from redaction.worker import worker_main") > branch
    assert branch < text.index("import database as db") and branch < text.index("import security")


def test_registered_tile_opens_window_and_lock_hides_it(qtbot, app_dir, qapp, monkeypatch):
    from redaction.window import RedactionWindow
    previous_font, previous_families = qapp.font(), fontFamilies()
    apply_app_font(db.DEFAULT_APP_FONT, qapp)
    db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")
    db.save_setting(db.SETTING_SHOW_SIDEBAR, "1")
    monkeypatch.setattr(ui_main.InfoBar, "error", lambda **kw: None)
    win = ui_main.MainCalendarWindow()
    qtbot.addWidget(win)
    win.show()
    assert QTest.qWaitForWindowExposed(win)
    qtbot.mouseClick(win.sidebar.mini_apps_button, Qt.LeftButton)
    qtbot.waitUntil(lambda: win._mini_apps_popup is not None and win._mini_apps_popup.isVisible())
    popup = win._mini_apps_popup
    assert popup.card.height() == pocket_body_height(TILE_SLOTS + len(optional_mini_apps.OPTIONAL_MINI_APPS))
    assert popup.optional_cards["redaction"].accessibleName().startswith("개인정보 가림 실행")
    qtbot.mouseClick(popup.optional_cards["redaction"], Qt.LeftButton)
    qtbot.waitUntil(lambda: "redaction" in win._optional_windows)
    tool = win._optional_windows["redaction"]
    assert isinstance(tool, RedactionWindow) and tool.isVisible()
    win._lock()
    assert not tool.isVisible() and not tool.isEnabled()
    win._unlock()
    qapp.setFont(previous_font)
    setFontFamilies(previous_families, save=False)


def test_redaction_is_imported_only_from_registry_worker_branch_and_own_tests():
    """걷어낼 수 있게: 가림을 불러 쓰는 곳은 등록부 한 줄과 main.py의 worker 갈래뿐이다."""
    pattern = re.compile(r"^\s*(from|import)\s+redaction\b", re.M)
    names = subprocess.run(["git", "ls-files", "-z", "*.py"], cwd=ROOT, check=True,
                           capture_output=True).stdout.decode("utf-8").split("\0")
    allowed = {"src/optional_mini_apps.py", "main.py"}
    offenders, hits = [], set()
    for relative in filter(None, names):
        with open(ROOT / relative, encoding="utf-8") as stream:
            found = bool(pattern.search(stream.read()))
        if relative in allowed:
            hits |= {relative} if found else set()
        elif found and not relative.startswith(("redaction/", "tests/test_redaction_", "tests/redaction_corpus")):
            offenders.append(relative)
    assert hits == allowed and offenders == []

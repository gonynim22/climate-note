"""「정부대전 2026」 문구·그림 훑어보기 페이지를 만든다(개발 도구, EXE에 넣지 않음).

설계 2절 위험(실제 부처 이름)과 14절 5단계의 '사용자 훑어보기' 관문용이다. 화면 문구(labels.py), 스무 명·보스 둘의
이름·기술 이름·한마디, 오프닝·엔딩·크레딧의 모든 줄, 대표 일러스트·엔딩 그림·오프닝 그림·무대 그림·아이콘을 그림을
넣은 HTML 한 파일로 모은다(휴대폰에서도 열린다). 그림은 보기 좋은 크기로 줄여 넣는다(원본은 바꾸지 않는다).

    D:\\04_Project\\GC\\MyDesktopCalendar\\.venv\\Scripts\\python.exe tools\\dev_ministry_fighter_review.py
"""
import argparse
import base64
import html
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "src"):                   # `python tools/...` 직접 실행에서 게임과 app_paths를 찾게 한다
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

DATA = ROOT / "ministry_fighter" / "data"
OUT = ROOT / "output" / "design" / "ministry-fighter-review-20261117" / "review.html"
CHECKS = (
    "실제 부처 이름이 서열·정책 평가·풍자로 읽히는 곳",
    "실존 인물의 이름·직급이 떠오르는 곳",
    "다치는 묘사(피·부상)로 읽히는 곳",
    "띄어쓰기·맞춤법",
    "기관에서 불편해할 그림",
)
_IDENT = re.compile(r"^[A-Za-z0-9_./\-]+$")          # 식별자·파일 이름(훑어볼 글이 아니다)


def _strings(value) -> list:
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in _strings(item)]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    return []


def label_texts(module=None) -> list:
    """labels.py(또는 module)의 (이름, 글) 모두: 글자 상수와 그 묶음(튜플·사전)의 글."""
    if module is None:
        from ministry_fighter import labels as module
    found = []
    for name in sorted(vars(module)):
        if name.startswith("_") or name != name.upper():         # 상수만(함수·가져온 클래스는 뺀다)
            continue
        for text in _strings(getattr(module, name)):
            if text.strip() and not _IDENT.match(text) and not text.startswith("#"):   # 식별자·색 값은 뺀다
                found.append((name, text))
    return found


def story_texts(folder: Path, year: int = 2026) -> dict:
    """오프닝·엔딩 자료의 글(식별자·파일 이름은 뺀다): {"오프닝": [...], "엔딩": [...]}."""
    found = {}
    for title, relative in (("오프닝", "opening/opening.json"), ("엔딩·크레딧", "ending/ending.json")):
        with open(folder / str(year) / relative, encoding="utf-8") as stream:
            raw = json.load(stream)
        found[title] = [text for text in _strings(raw) if text.strip() and not _IDENT.match(text)]
    return found


def pictures(folder: Path, year: int = 2026) -> list:
    """(묶음 이름, 데이터 폴더 기준 경로, 줄일 긴 변) 목록: 일러스트·엔딩·오프닝·무대 그림과 아이콘."""
    base = folder / str(year)
    groups = [("대표 일러스트", sorted((base / "art").glob("*.png")), 360),
              ("엔딩 그림", sorted((base / "ending").glob("*.webp")), 560),
              ("오프닝 그림", sorted((base / "opening").glob("*.png")), 480),
              ("무대 그림", sorted((base / "arenas").rglob("*.png")), 480)]
    found = [(group, path.relative_to(folder).as_posix(), side) for group, paths, side in groups for path in paths]
    found.append(("아이콘", "../icon.png", 256))
    return found


def _data_uri(path: Path, side: int) -> str:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImage

    image = QImage(str(path))
    if image.isNull():
        raise OSError(f"그림을 읽지 못했습니다: {path}")
    if max(image.width(), image.height()) > side:
        image = image.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    opaque = not image.hasAlphaChannel()
    image.save(buffer, "JPG" if opaque else "PNG", 82 if opaque else -1)
    buffer.close()
    kind = "jpeg" if opaque else "png"
    return f"data:image/{kind};base64,{base64.b64encode(bytes(data)).decode('ascii')}"


STYLE = """
:root { --bg: #ffffff; --ink: #1b1b2a; --soft: #5b6577; --line: #d7dbe6; --mark: #fff4c2; }
@media (prefers-color-scheme: dark) { :root { --bg: #14161d; --ink: #eceef4; --soft: #a3abbd; --line: #333a4a;
  --mark: #4a3f12; } }
* { box-sizing: border-box; }
body { margin: 0; padding: 16px; background: var(--bg); color: var(--ink);
  font: 15px/1.6 "Malgun Gothic", "Apple SD Gothic Neo", sans-serif; }
main { max-width: 960px; margin: 0 auto; }
h1 { font-size: 22px; } h2 { font-size: 18px; margin-top: 32px; border-bottom: 1px solid var(--line); }
.checks { background: var(--mark); padding: 8px 16px; border-radius: 8px; }
table { border-collapse: collapse; width: 100%; } td, th { border-bottom: 1px solid var(--line); padding: 4px 6px;
  vertical-align: top; text-align: left; } th { color: var(--soft); font-weight: 600; white-space: nowrap; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
figure { margin: 0; } figure img { max-width: 100%; height: auto; display: block; background: #8a93a8; }
figcaption { font-size: 12px; color: var(--soft); word-break: break-all; }
"""


def build(folder: Path = DATA, out: Path = OUT) -> Path:
    from ministry_fighter import content

    edition = content.load_edition(folder)
    rows = []
    for ident, character in [*edition.characters.items(), *edition.bosses.items()]:
        with open(folder / str(edition.year) / "characters" / f"{ident}.json", encoding="utf-8") as stream:
            moves = json.load(stream).get("names", {})
        name = f"{character.name} · {character.tag}" if character.tag else character.name
        line = edition.boss_lines.get(ident, "")
        rows.append((name, character.short_name, character.gear or "", " · ".join(moves.values()), line))
    parts = [f"<h1>{html.escape(edition.title)} · 문구·그림 훑어보기</h1>",
             "<div class='checks'><p>볼 것</p><ul>" + "".join(f"<li>{html.escape(item)}</li>" for item in CHECKS)
             + "</ul></div>",
             "<h2>캐릭터 스무 명과 진화 보스 둘</h2><table><tr><th>이름</th><th>약칭</th><th>장비·무술</th>"
             "<th>기술 이름</th><th>한마디</th></tr>"
             + "".join("<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in row) + "</tr>" for row in rows)
             + "</table>"]
    for title, texts in story_texts(folder, edition.year).items():
        parts.append(f"<h2>{html.escape(title)}</h2><ol>"
                     + "".join(f"<li>{html.escape(text)}</li>" for text in texts) + "</ol>")
    from ministry_fighter import hud
    parts.append("<h2>무대 이름(멈춤 메뉴·연습 방)</h2><table>"
                 + "".join(f"<tr><th>{html.escape(ident)}</th><td>{html.escape(arena.name)}</td></tr>"
                           for ident, arena in edition.arenas.items()) + "</table>")
    parts.append("<h2>대전 중 글(hud.py)</h2><table>"
                 + "".join(f"<tr><th>{html.escape(name)}</th><td>{html.escape(text)}</td></tr>"
                           for name, text in label_texts(hud)) + "</table>")
    parts.append("<h2>화면 문구(labels.py)</h2><table>"
                 + "".join(f"<tr><th>{html.escape(name)}</th><td>{html.escape(text)}</td></tr>"
                           for name, text in label_texts()) + "</table>")
    current = None
    for group, relative, side in pictures(folder, edition.year):
        if group != current:
            parts.append(("</div>" if current else "") + f"<h2>{html.escape(group)}</h2><div class='grid'>")
            current = group
        uri = _data_uri((folder / relative).resolve(), side)
        parts.append(f"<figure><img src='{uri}' alt=\"{html.escape(relative)}\">"
                     f"<figcaption>{html.escape(relative)}</figcaption></figure>")
    parts.append("</div>")
    page = ("<!doctype html><html lang='ko'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>정부대전 훑어보기</title><style>{STYLE}</style></head><body><main>"
            + "".join(parts) + "</main></body></html>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out


def main(argv=None) -> int:
    from PySide6.QtWidgets import QApplication

    parser = argparse.ArgumentParser(description="정부대전 문구·그림 훑어보기 페이지")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    _app = QApplication.instance() or QApplication(sys.argv[:1])
    path = build(DATA, args.out)
    print(path, f"{path.stat().st_size / 1024 / 1024:.1f}MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

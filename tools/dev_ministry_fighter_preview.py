"""「정부대전」 개발 미리보기: 주머니에 등록하기 전의 게임 창을 합성 데이터 폴더에서 띄운다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_preview.py
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_preview.py --start match --opponent attack --show-input
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_preview.py --start match --player defense --rival climate
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_preview.py --start ending --captain defense

- 기본은 배포 창처럼 오프닝부터 시작한다(아무 키로 건너뛰면 제목). `--start title`은 오프닝 없이 제목,
  `--start match`는 1대1로 바로 시작하고
  아래 `--player`·`--rival`·`--opponent`·`--level`은 그때만 쓴다.
- `--start ending --captain ID`: 그 주장의 엔딩(85.5초)을 엔딩 모음에서 다시 보듯 튼다(끝나면 엔딩 모음, 본 엔딩으로
  적지 않는다). ID는 엔딩 주장 스무 명(오프닝 출전 순서) 가운데 하나, 기본은 climate.
- 조작: 방향키 이동, Z 장비 약·X 장비 강·A 몸 약·S 몸 강, Esc 멈춤 메뉴(기술표). 뒤로 가는 방향을 누르고 있으면 막는다.
- `--player`·`--rival`: 나(왼쪽)와 상대(오른쪽)의 캐릭터. climate(기후부)·defense(국방부), 기본은 둘 다 climate.
- `--opponent cpu --level easy|normal|hard`: 컴퓨터 상대와 난이도(멈춤 메뉴의 '난이도' 줄로도 바꾼다).
- `--opponent`: 연습 상대. stand 가만히(기본), crouch 앉기, block 막기, jump 점프, attack 번갈아 치기.
- `--show-input`: 아래 띠에 최근 입력과 인식된 기술 이름을 보인다(커맨드가 잘 나가는지 볼 때).
- `--arena ID`: `--start match`의 무대(river 등, 연도판 arenas). 없으면 메뉴 무대나 첫 무대다.
- 데이터 폴더는 `output/harness/<run-id>/appdata`(합성)다. 실제 AppData·일정 DB·salt를 건드리지 않는다.
  게임 저장은 그 안의 `ministry_fighter/` 폴더에만 쓴다(실행마다 새 폴더라 대회는 이어지지 않는다).
- 배포 EXE에는 진행 상태를 바꾸는 옵션이나 환경 변수를 두지 않는다. 이 도구는 `build.spec`·`build_app.py`에
  넣지 않는다(tests/test_source_layout.py가 막는다).
- 시작할 때 {"run_dir": ..., "app_dir": ..., "save_folder": ..., "start": ..., "player": ..., "rival": ...,
  "opponent": ..., "show_input": ..., "captain": ...}를 한 줄 JSON으로 찍는다.
"""

import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # `python tools/...` 직접 실행에서 `tools`·`ministry_fighter`를 찾게 한다.

from tools import dev_holiday_theme_preview as theme_preview  # noqa: E402  (합성 폴더 만들기 공유)

OPPONENTS = ("stand", "crouch", "block", "jump", "attack", "cpu")
STARTS = ("opening", "title", "match", "ending")
LEVELS = ("easy", "normal", "hard")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", choices=STARTS, default="opening",
                        help="opening 배포 창처럼 오프닝부터(기본), title 오프닝 없이 제목, match 1대1로 바로, "
                             "ending --captain의 엔딩.")
    parser.add_argument("--player", default="climate", help="내 캐릭터(왼쪽, 명단의 식별자).")
    parser.add_argument("--rival", default="climate", help="상대 캐릭터(오른쪽, 명단의 식별자).")
    parser.add_argument("--opponent", choices=OPPONENTS, default="stand", help="연습 상대가 하는 일(cpu는 컴퓨터 상대).")
    parser.add_argument("--level", choices=LEVELS, default="normal", help="컴퓨터 상대의 난이도(쉬움·보통·어려움).")
    parser.add_argument("--show-input", action="store_true", help="최근 입력과 인식된 기술을 아래 띠에 보인다.")
    parser.add_argument("--arena", help="--start match의 무대 식별자(연도판 arenas).")
    parser.add_argument("--captain", default="climate", help="--start ending의 주장(엔딩 주장 스무 명의 식별자).")
    parser.add_argument("--dots", action="store_true",
                        help="대전 화면의 캐릭터를 옛 도트로 그린다(기본은 새 그림 시트 sprites_hd, 2026-11-18).")
    parser.add_argument("--hd", action="store_true", help="새 그림 시트로 그린다(기본이라 지금은 하는 일이 없다).")
    parser.add_argument("--check-only", action="store_true", help="창을 띄우지 않고 격리 경로만 JSON으로 출력한다.")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    run_dir = theme_preview.prepare_run()                 # 앱 모듈을 import하기 전에 격리 환경을 건다
    appdata = run_dir / "appdata"
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from ministry_fighter import content, ending, opening  # 판 자료만 읽는다(앱 데이터 폴더를 열지 않는다)

    edition = content.load_edition(content.data_folder())
    roster = edition.characters
    unknown = [name for name in (args.player, args.rival) if name not in roster]
    if unknown:
        print(f"명단에 없는 캐릭터: {', '.join(unknown)} (명단: {', '.join(roster)})")
        shutil.rmtree(run_dir, ignore_errors=True)       # 쓰지 않을 합성 폴더를 남기지 않는다
        return 2
    if args.arena is not None and args.arena not in edition.arenas:
        print(f"없는 무대: {args.arena} (무대: {', '.join(edition.arenas)})")
        shutil.rmtree(run_dir, ignore_errors=True)
        return 2
    if args.start == "ending":
        story = ending.load_ending(content.data_folder(), edition,
                                   opening.load_opening(content.data_folder(), edition).roll_call)
        if args.captain not in story.captains:
            print(f"엔딩 주장이 아닙니다: {args.captain} (주장: {', '.join(story.captains)})")
            shutil.rmtree(run_dir, ignore_errors=True)
            return 2
    import security

    if Path(security.APP_DIR).resolve().parent != appdata.resolve():
        raise SystemExit(f"격리 실패: 앱 데이터 폴더가 합성 폴더가 아닙니다: {security.APP_DIR}")
    from ministry_fighter import savefile

    save_folder = Path(security.APP_DIR) / savefile.SUBFOLDER
    print(json.dumps({"run_dir": str(run_dir), "app_dir": str(security.APP_DIR), "save_folder": str(save_folder),
                      "start": args.start, "player": args.player,
                      "rival": args.rival, "opponent": args.opponent, "level": args.level,
                      "show_input": args.show_input, "arena": args.arena,
                      "captain": args.captain, "hd": not args.dots}, ensure_ascii=False), flush=True)
    if args.check_only:
        return 0

    from PySide6.QtCore import QEvent, QObject, QRect
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from ministry_fighter import window as game_window

    app = QApplication.instance() or QApplication(sys.argv[:1])
    font = QFont("Malgun Gothic")
    font.setPixelSize(13)
    app.setFont(font)
    win = game_window.MinistryFighterWindow(save_folder=save_folder, start=args.start, player=args.player,
                                            rival=args.rival, opponent=args.opponent, level=args.level,
                                            show_input=args.show_input, arena=args.arena, captain=args.captain,
                                            hd=not args.dots)

    class _QuitOnClose(QObject):
        def eventFilter(self, watched, event):
            if watched is win and event.type() == QEvent.Close:
                app.quit()
            return False

    closer = _QuitOnClose(app)
    win.installEventFilter(closer)
    screen = app.primaryScreen().availableGeometry()
    anchor = QRect(screen.center().x() - 380, screen.center().y() - 260, 1, 1)
    win.show_near(anchor, screen)
    code = app.exec()
    win.shutdown()
    return code


if __name__ == "__main__":
    raise SystemExit(main())

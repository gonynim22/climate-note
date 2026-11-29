"""「정부대전」 움직임 모아 보기: 캐릭터의 모든 동작을 한 장의 그림과 영상으로 낸다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_reel.py --sheet --out output/design/<폴더> --ffmpeg <ffmpeg.exe>

- `--sheet`: `<out>/moves.png`(동작마다 한 줄)와 `<out>/moves_frames/`(영상용 장)를 만든다. `--ffmpeg`를 주면
  `<out>/moves.mp4`도 만든다(주지 않으면 장만 남긴다). 사용자는 정지 그림이 아니라 영상으로 캐릭터를 승인한다(설계 13절).
- 영상은 동작마다 이름을 붙여 두 번씩, 초당 12장(게임에서 한 장이 5틱)으로 보여 준다.
- `--match`: 정해 둔 입력으로 한 판을 돌려 실제 게임 화면을 `<out>/match_frames/`(초당 24장 = 겨루는 화면 48틱 실제 빠르기, 4배)와
  `<out>/match.mp4`로 낸다. 기본기 12개·달리기·뒤로 빠지기·이어 넣기·잡기·특수기·강화판 셋·필살기·막기·끝내기
  순서다(`play_script`).
- `--match --cpu easy|normal|hard --left ID --right ID --seed S`: 대본 대신 컴퓨터 둘이 겨루는 한 판을 녹화한다
  (주사위는 tools/dev_ministry_fighter_balance.SeededDice, 같은 씨앗이면 같은 판). 판이 끝난 뒤 3초를 더 담는다.
- `--tour --seed S [--seconds N] [--clip N]`: 대회 흐름(제목 → 팀 짜기 → 대진 소개 → 3대3 겨루기 → 결과)을 정해 둔
  키로 지나가며 게임 창과 같은 그림(render.GamePainter)으로 `<out>/tour_frames/`와 `<out>/tour.mp4`에 낸다. 내 쪽은
  보통 컴퓨터가 대신 친다. `--clip N`이면 판마다 겨루는 장면은 처음 N초만 담는다(등장·판 끝·메뉴 화면은 모두).
  `--stage N`이면 같은 팀의 대회를 N번째 회전(0부터)에 저장해 두고 '이어 하기'로 시작해 우승·보스 열림 알림까지 담는다
  (`--stage 3`: 4회전 → 진화 장면 → 중간 보스 → 진화 장면 → 최종 보스). 진 겨루기는 다시 겨룬다.
- `--lineup budget,finance,…`: 새 캐릭터 겉모습을 기준 캐릭터(기후부·국방부) 옆에 3칸씩 줄 세워 같은 공통 동작
  (서기·걷기·기본기 넷·앉기·점프·막기·맞기·지침·이김)을 함께 하는 `<out>/lineup_frames/`와 `lineup.mp4`(초당 12장)를
  낸다. 명단에 오르기 전(고유 동작이 없을 때)에도 그림 자료만으로 만든다. 4단계 묶음마다 이 영상으로 겉모습을 승인받는다.
- `--evolve boss_finance|boss_budget`: 그 보스의 진화 장면(8.5초)과 이어지는 대진 소개 앞부분을 게임 창과 같은 그림으로
  `<out>/evolve_frames/`와 `evolve.mp4`(초당 30장)에 낸다. `--time`이면 배율 6에서 틱마다 그리는 시간도 잰다.
- `--prelude LEFT:RIGHT [--boss]`: 겨루기 앞 연출(손질 다섯 2026-11-25). 맞수 짝이면 대진 소개 뒤 첫 판의 맞수
  말풍선부터, `--boss`면(RIGHT는 보스) 진화 장면 → 대진 소개 → 무대 변신부터 등장이 끝나고 1초까지를 게임 창과 같은
  그림으로 `<out>/prelude_frames/`와 `prelude.mp4`(초당 30장)에 낸다.
- `--ending <주장>`: 그 주장의 엔딩 96.5초를 게임 창과 같은 그림으로 `<out>/ending_frames/`와 `ending.mp4`(초당 30장)에
  낸다. `--still`이면 움직임 끄기로, `--time`이면 배율 6에서 틱마다 그리는 시간도 잰다.
- `--prologue <주장>`: 그 주장의 첫판 이야기 11.5초(4판 대회·첫판 이야기 설계 2026-11-26)를 게임 창과 같은 그림으로
  `<out>/prologue_frames/`와 `prologue.mp4`(초당 30장)에 낸다(견본 승인 영상). `--still`이면 움직임 끄기로.
- `--launch [IDS]`: 올려치기 모음(콤보 둘째 묶음). 캐릭터마다 보기 콤보를 실제 게임 그림으로 `<out>/launch_frames/`와
  `launch.mp4`(초당 24장, 실제 빠르기)에 낸다. IDS가 없으면 명단 20명과 진화 보스 둘.
- `--screens`: 제목·팀 짜기·대진 소개·겨루기·이긴/진 결과·멈춤·기술표·우승 화면을 배율 3으로 `<out>/screens/`에
  한 장씩 쓴다(글꼴을 바꾸기 전·뒤 비교, 엔딩 계획 관문 0).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # `python tools/...` 직접 실행에서 `tools`를 찾게 한다.

ZOOM, FPS, LABEL_H = 8, 12, 48
SKY, SKY_LOW, GROUND, INK = "#dff1fb", "#eef8fd", "#d2c9bb", "#1a1c2c"
NAMES = {                                # 캐릭터와 무관한 공통 동작의 이름표(기본기·고유 동작은 자료에서 읽는다)
    "idle": "서기", "walk_f": "앞으로 걷기", "walk_b": "뒤로 걷기", "jump": "점프", "crouch": "앉기",
    "block_stand": "서서 막기", "block_crouch": "앉아 막기", "run": "달리기", "backstep": "뒤로 빠지기",
    "throw": "잡기(헛침)", "throw_toss": "잡기(넘기기)", "hit_high": "맞기(위)", "hit_low": "맞기(아래)",
    "fall": "넘어지기", "getup": "일어서기", "exhausted": "지쳐 주저앉기", "win": "이겼을 때", "intro": "등장",
}


def labels_for(character_id: str) -> dict:
    """그림 이름 → 영상 이름표. 기본기는 자세 벌(장비·맨몸)의 단추 이름, 고유 동작은 기술 이름이다."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))          # ministry_fighter.content가 app_paths를 쓴다
    from ministry_fighter import content, labels

    character = content.load_edition(content.data_folder()).fighters[character_id]
    names = dict(NAMES)
    names.update({name: labels.display_name(character, name) for name in content.NORMALS})
    for motion, versions in character.commands.items():
        if motion == content.LAUNCH:             # 올려치기는 강 판뿐이고 그림을 솟구치는 기술에서 빌린다(이름표는 그 기술의 것)
            continue
        kind = "필살기" if motion == "super" else "특수기"
        names[character.moves[versions["light"]].anim] = f"{kind}: {character.command_names[motion]}"
    return names


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sheet", action="store_true", help="동작 모음 그림과 영상용 장을 만든다.")
    parser.add_argument("--match", action="store_true", help="정해 둔 입력으로 한 판을 돌려 게임 화면을 녹화한다.")
    parser.add_argument("--tour", action="store_true", help="대회 흐름(제목부터 첫 겨루기의 결과까지)을 녹화한다.")
    parser.add_argument("--opening", action="store_true", help="오프닝 30초를 녹화한다(opening_frames/, opening.mp4).")
    parser.add_argument("--time", action="store_true",
                        help="--opening·--evolve: 배율 6에서 틱마다 그리는 시간을 재어 가장 느린 값과 95번째 백분위를 찍는다. "
                             "--match: 녹화하는 장마다 판 장면을 그린 시간(--zoom 배율)을 같은 방식으로 찍는다.")
    parser.add_argument("--hd", action="store_true",
                        help="--match·--arenas: 캐릭터를 새 그림 시트(sprites_hd, 지금은 기후부만)로 그린다(2026-11-18 시험 교체).")
    parser.add_argument("--zoom", type=int, default=MATCH_ZOOM, metavar="K",
                        help=f"--match·--arenas: 화면 배율(기본 {MATCH_ZOOM}, 배율 6이 1344×756).")
    parser.add_argument("--evolve", metavar="ID", help="진화 장면을 녹화한다(보스 식별자, evolve_frames/, evolve.mp4).")
    parser.add_argument("--prelude", metavar="LEFT:RIGHT",
                        help="겨루기 앞 연출을 녹화한다(맞수 짝, --boss면 RIGHT는 보스: 진화 장면부터, prelude_frames/).")
    parser.add_argument("--boss", action="store_true", help="--prelude: 보스 회전(진화 장면·무대 변신)으로.")
    parser.add_argument("--ending", metavar="ID", help="그 주장의 엔딩 96.5초를 녹화한다(ending_frames/, ending.mp4).")
    parser.add_argument("--prologue", metavar="ID", help="그 주장의 첫판 이야기를 녹화한다(prologue_frames/, prologue.mp4).")
    parser.add_argument("--still", action="store_true",
                        help="--ending·--prologue: 움직임 끄기(Windows '애니메이션 효과' 끔)로 그린다.")
    parser.add_argument("--screens", action="store_true", help="메뉴 화면 사진 아홉 장을 쓴다(screens/, 배율 3).")
    parser.add_argument("--select", action="store_true",
                        help="선택 화면 모아 보기(명단 모두의 오른쪽 판 select.png와 커서가 지나는 영상용 장).")
    parser.add_argument("--clip", type=int, metavar="N", help="--tour: 판마다 겨루는 장면은 처음 N초만 담는다.")
    parser.add_argument("--stage", type=int, metavar="N",
                        help="--tour: 대회를 N번째 회전(0부터)에 저장해 두고 이어 하기로 우승까지 녹화한다.")
    parser.add_argument("--seconds", type=int, metavar="N", help="--match·--tour: 처음 N초만 녹화한다.")
    parser.add_argument("--lineup", metavar="IDS",
                        help="겉모습 승인 영상: 쉼표로 적은 캐릭터를 기후부·국방부 옆에 줄 세워 공통 동작을 함께 한다.")
    parser.add_argument("--character", default="climate")
    parser.add_argument("--cpu", choices=("easy", "normal", "hard"), help="--match: 컴퓨터끼리 겨룬다(난이도).")
    parser.add_argument("--left", default="climate", help="--cpu: 왼쪽 캐릭터.")
    parser.add_argument("--right", default="climate", help="--cpu: 오른쪽 캐릭터.")
    parser.add_argument("--seed", type=int, default=0, help="--cpu: 주사위 씨앗.")
    parser.add_argument("--arena", help="--match: 무대 식별자(연도판 arenas).")
    parser.add_argument("--arenas", metavar="IDS",
                        help="무대마다 끝에서 끝까지 걷기 4초 + 보통 컴퓨터끼리 6초를 이어 녹화한다(쉼표로 구분).")
    parser.add_argument("--out", required=True, metavar="DIR", help="결과 폴더.")
    parser.add_argument("--ffmpeg", metavar="EXE", help="ffmpeg 실행 파일. 주면 MP4까지 만든다.")
    parser.add_argument("--launch", nargs="?", const="", metavar="IDS",
                        help="올려치기 모음 영상(launch_frames/, launch.mp4). 쉼표로 캐릭터, 없으면 22명 모두.")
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
    names = labels_for(character)
    for name, frames in built.frames.items():
        label = names.get(name, name)
        for frame in list(frames) * 2 + [frames[-1]] * 4:      # 두 번 보이고 마지막 장에서 잠깐 선다
            _page(frame, feet_y, label).save(str(folder / f"{count:04d}.png"))
            count += 1
    return folder


LINEUP_REFERENCE = ("climate", "defense")              # 겉모습 승인 영상에서 앞에 세우는 기준 캐릭터(설계 13절)
LINEUP_ZOOM, LINEUP_COLUMNS, LINEUP_NAME_H, LINEUP_HOLD = 5, 3, 34, 4
LINEUP_STEPS = (                                       # (그림, 이름표, 되풀이 수). 공통 동작은 겉모습만 있으면 나온다
    ("idle", "서기", 2), ("walk_f", "앞으로 걷기", 1), ("stand_main_light", "서서 Z", 1),
    ("stand_main_heavy", "서서 X", 1), ("stand_sub_light", "서서 A", 1), ("stand_sub_heavy", "서서 S", 1),
    ("crouch", "앉기", 1), ("jump", "점프", 1), ("block_stand", "서서 막기", 1), ("hit_high", "맞기(위)", 1),
    ("exhausted", "지쳐 주저앉기", 1), ("win", "이겼을 때", 1),
)
LINEUP_LOOPED = {"idle", "walk_f", "crouch", "win"}


LINEUP_CUT_LABEL = "몸짓 도중 서서 X"                     # 대기에서 몸짓이 가장 큰 장에서 기본기로 넘어가는 장면(설계 5.6)


def lineup_pages(frame_counts: dict, peaks: dict | None = None) -> list:
    """[(이름표, {캐릭터: (그림, 장 번호)})] 한 장씩. 되풀이 동작은 돌고, 나머지는 마지막 장에서 선다.

    peaks(캐릭터 → 대기에서 손·장비가 가장 크게 벗어난 장)를 주면 서기 바로 뒤에 '몸짓 도중 서서 X'를 넣는다:
    캐릭터마다 대기를 0장부터 그 장까지 돌린 다음 장에 서서 X 첫 장으로 넘어간다. 먼저 끝난 캐릭터는 마지막 장에서 선다.
    """
    pages = []
    for name, label, loops in LINEUP_STEPS:
        length = max(counts[name] for counts in frame_counts.values()) * loops
        for index in range(length + LINEUP_HOLD):
            pages.append((label, {character: (name, index % counts[name] if name in LINEUP_LOOPED
                                              else min(index, counts[name] - 1))
                                  for character, counts in frame_counts.items()}))
        if name == "idle" and peaks:
            runs = {character: [("idle", index) for index in range(peaks[character] + 1)]
                    + [("stand_main_heavy", index) for index in range(counts["stand_main_heavy"])]
                    for character, counts in frame_counts.items()}
            longest = max(len(run) for run in runs.values())
            pages += [(LINEUP_CUT_LABEL, {character: run[min(index, len(run) - 1)] for character, run in runs.items()})
                      for index in range(longest + LINEUP_HOLD)]
    return pages


def lineup_places(cells: dict) -> tuple:
    """캐릭터마다 (칸 폭, 칸 높이, 발 줄)인 줄 세운 장의 (폭, 높이, {캐릭터: (왼쪽, 위, 땅 줄)}). LINEUP_ZOOM배다.

    키(칸 수)가 달라 칸 크기·발 줄이 달라도 줄마다 땅 줄이 하나라 발이 같은 땅에 닿는다(몸 다양화 설계 5.1).
    자리 폭은 가장 넓은 칸이고 그림은 자리 가운데에 놓는다.
    """
    zoom = LINEUP_ZOOM
    seat_w = max(w for w, _h, _feet in cells.values()) * zoom
    above = max(feet for _w, _h, feet in cells.values()) * zoom
    row_h = above + max(h - feet for _w, h, feet in cells.values()) * zoom
    places = {}
    for seat, (character, (w, _h, feet)) in enumerate(cells.items()):
        ground = LABEL_H + seat // LINEUP_COLUMNS * (row_h + LINEUP_NAME_H) + above
        left = seat % LINEUP_COLUMNS * seat_w + (seat_w - w * zoom) // 2
        places[character] = (left, ground - feet * zoom, ground)
    rows = -(-len(cells) // LINEUP_COLUMNS)
    width, height = seat_w * LINEUP_COLUMNS, LABEL_H + rows * (row_h + LINEUP_NAME_H)
    return width + width % 2, height + height % 2, places        # MP4(yuv420p)는 폭·높이가 짝수여야 한다


def write_lineup(ids: tuple, out: Path) -> Path:
    """새 캐릭터 겉모습을 기준 캐릭터 옆에 줄 세워 공통 동작을 함께 하는 영상용 장을 쓰고 장 폴더를 돌려준다."""
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter

    from tools.ministry_fighter_art import idle, sheet

    cast = tuple(dict.fromkeys(LINEUP_REFERENCE + tuple(ids)))
    built = {character: sheet.build(character) for character in cast}
    cells = {character: (*built[character].manifest["cell"], built[character].manifest["origin"][1])
             for character in cast}
    width, height, places = lineup_places(cells)
    seat_w = max(w for w, _h, _feet in cells.values()) * LINEUP_ZOOM
    above = max(feet for _w, _h, feet in cells.values()) * LINEUP_ZOOM
    row_h = above + max(h - feet for _w, h, feet in cells.values()) * LINEUP_ZOOM
    folder = out / "lineup_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    counts = {character: {name: len(built[character].frames[name]) for name, _label, _loops in LINEUP_STEPS}
              for character in cast}
    peaks = {character: idle.peak(character) for character in cast}
    title_font, name_font = QFont("Malgun Gothic"), QFont("Malgun Gothic")
    title_font.setPixelSize(26)
    title_font.setBold(True)
    name_font.setPixelSize(22)
    name_font.setBold(True)
    for number, (label, pick) in enumerate(lineup_pages(counts, peaks)):
        page = QImage(width, height, QImage.Format_RGB32)
        page.fill(QColor("#ffffff"))
        painter = QPainter(page)
        try:
            painter.setPen(QColor(INK))
            painter.setFont(title_font)
            painter.drawText(14, 34, label)
            for seat, character in enumerate(cast):
                left, top, ground = places[character]
                seat_left, row_top = seat % LINEUP_COLUMNS * seat_w, ground - above
                painter.fillRect(seat_left, row_top, seat_w, row_h, QColor(SKY))
                painter.fillRect(seat_left, row_top + row_h * 45 // 100, seat_w, row_h - row_h * 45 // 100,
                                 QColor(SKY_LOW))
                painter.fillRect(seat_left, ground, seat_w, row_top + row_h - ground, QColor(GROUND))
                painter.fillRect(seat_left, ground, seat_w, LINEUP_ZOOM, QColor(INK))
                anim, index = pick[character]
                image = built[character].frames[anim][index].image
                painter.drawImage(left, top, image.scaled(image.width() * LINEUP_ZOOM,
                                                          image.height() * LINEUP_ZOOM))   # 보간 없이 키운다
                painter.setFont(name_font)
                painter.drawText(QRect(seat_left, row_top + row_h, seat_w, LINEUP_NAME_H), Qt.AlignCenter,
                                 sheet.CHARACTERS[character].label)
        finally:
            painter.end()
        if not page.save(str(folder / f"{number:04d}.png")):
            raise OSError(f"쓰지 못했습니다: {folder}")
    return folder


MATCH_ZOOM, MATCH_FPS, MATCH_EVERY = 4, 30, 2          # 두 틱마다 한 장
FIGHT_FPS = 24          # 겨루는 화면은 초당 48틱(2026-11-18): 대전 녹화(--match)는 두 틱마다 한 장을 초당 24장으로 실제 빠르기
TICKS_PER_SECOND = 60


def play_script(match, opponent: list, step) -> None:
    """대전 녹화의 입력 대본. step(입력, 틱 수)로 진행한다. opponent[0]을 바꿔 상대의 행동을 바꾼다.

    서서·앉아·점프 기본기 12개 → 달리기 → 뒤로 빠지기 → 이어 넣기 → 잡기 → ↓↘→ 특수기 → 강화판 셋 → 필살기 → 막기 →
    끝내기 순서다. 보여 주려는 것이라 중간에 상대 체력과 내 기력을 채운다.
    """
    from ministry_fighter import inputs
    from ministry_fighter.controllers import Dummy
    from ministry_fighter.view_math import SUB

    me, other = match.fighters
    both = ("main_light", "main_heavy")

    def hold(direction: int, ticks: int = 1) -> None:
        step(inputs.hold(direction), ticks)

    def tap(direction: int, *buttons: str) -> None:
        step(inputs.tap(direction, *buttons))

    def gap() -> int:
        return abs(other.x - me.x) // SUB

    def close_in(distance: int) -> None:
        for _ in range(300):
            if gap() <= distance or not me.actionable():
                break
            hold(6)

    def back_off(distance: int) -> None:
        for _ in range(300):
            if gap() >= distance:
                break
            hold(4)

    def settle() -> None:
        for _ in range(240):
            if me.actionable() and other.actionable():
                break
            hold(5)

    def refill() -> None:
        other.health = other.stats.health

    hold(5, 100)                                               # 등장
    for button, wait in (("main_light", 20), ("sub_light", 18), ("main_heavy", 36), ("sub_heavy", 34)):
        settle(); close_in(20)
        tap(5, button); hold(5, wait)                          # 서서 네 단추
    settle(); close_in(17)
    hold(2, 6)
    for button, wait in (("main_light", 18), ("sub_light", 20), ("sub_heavy", 34), ("main_heavy", 34)):
        tap(2, button); hold(2, wait)                          # 앉아 네 단추(마지막은 넘어뜨린다)
    refill()
    for button in ("main_light", "sub_light", "sub_heavy", "main_heavy"):
        settle(); back_off(48)
        hold(9, 5); hold(5, 13); tap(5, button)                # 점프 네 단추
        hold(5, 30)
    settle(); back_off(120)
    hold(5, 14)
    hold(6, 2); hold(5, 2); hold(6, 26)                        # 달리기
    settle(); hold(5, 14)
    hold(4, 2); hold(5, 2); hold(4); hold(5, 26)               # 뒤로 빠지기
    refill()
    settle(); close_in(24)
    tap(5, "main_heavy")                                       # 이어 넣기: 길게 찌르기가 닿으면 자원 순환(↓↙←)
    for _ in range(40):
        if me.connected:
            break
        hold(5)
    hold(5, 5)
    hold(2); hold(1); tap(4, "main_light"); hold(5, 60)
    settle(); close_in(15)
    tap(6, "main_heavy"); hold(5, 30)                          # 잡기
    settle(); back_off(90)
    hold(2); hold(3); tap(6, "main_light"); hold(5, 70)        # 바람도 출근한다
    refill()
    for last, turn, wait in ((6, 3, 80), (4, 1, 70)):          # 강화판: 바람도 출근한다, 자원 순환
        settle(); back_off(60)
        me.meter = 50
        hold(2); hold(turn); tap(last, *both); hold(5, wait)
    settle(); close_in(20)
    me.meter = 50
    hold(5, 39)                                                # 걷던 →와 끊는다(→↓→의 첫 →는 톡 친 것이어야 한다).
    # 길이는 옛 모으기(↓ 42틱 + 단추)와 같게 둔다: 뒤의 '상대가 치고 나는 막는다'가 상대의 치는 박자에 맞춰져 있다
    hold(6); hold(2, 2); tap(6, *both); hold(5, 70)            # 강화판: 새싹 쑥쑥(→↓→ + 약·강, 모으기는 없앴다)
    refill()
    settle(); back_off(70)
    me.meter = 100
    for direction in (2, 3, 6, 2, 3):
        hold(direction)
    tap(6, "main_heavy"); hold(5, 130)                         # 탄소중립 2050
    settle()
    opponent[0] = Dummy("attack")                              # 상대가 치고 나는 막는다
    back_off(40)
    hold(4, 200)
    opponent[0] = Dummy("stand")
    other.health = min(other.health, other.stats.health // 10)  # 끝내기는 짧게(체력 300이면 세 번쯤)
    for _ in range(20):                                        # 끝내기
        if match.phase == "over":
            break
        settle(); close_in(24)
        tap(5, "main_heavy"); hold(5, 40)
    hold(5, 180)


def write_match(out: Path, seconds: int | None = None, cpu: str | None = None, left: str = "climate",
                right: str = "climate", seed: int = 0, arena: str | None = None, *, hd: bool = False,
                zoom: int = MATCH_ZOOM, times: list | None = None) -> Path:
    """한 판을 돌려 게임 화면 장을 쓰고 그 폴더를 돌려준다. cpu가 없으면 정해 둔 입력(play_script), 있으면 컴퓨터끼리.
    hd면 새 그림 시트로 그리고(2026-11-18 시험 교체), zoom은 화면 배율이다. times를 주면 장마다 판 장면과 글자를 그린
    시간(ms)을 덧붙인다(--match --time)."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))          # ministry_fighter.content가 app_paths를 쓴다
    from PySide6.QtGui import QPainter

    from ministry_fighter import content, render
    from ministry_fighter.controllers import Dummy
    from ministry_fighter import inputs
    from ministry_fighter.inputs import InputFrame
    from ministry_fighter.match import Match
    from ministry_fighter.view_math import SUB

    edition = content.load_edition(content.data_folder())
    painter = render.ScenePainter(edition, hd=hd)
    if cpu is None:
        climate = edition.characters["climate"]
        match = Match(climate, climate)
        players = None
    else:
        from ministry_fighter.cpu import Cpu
        from tools.dev_ministry_fighter_balance import SeededDice
        match = Match(edition.fighters[left], edition.fighters[right])
        players = (Cpu(cpu, SeededDice(seed)), Cpu(cpu, SeededDice(seed + 500)))
    opponent = [Dummy("stand")]
    folder = out / "match_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    limit = None if seconds is None else seconds * FIGHT_FPS
    written = [0]

    class Done(Exception):
        pass

    def step(frame=InputFrame(), ticks: int = 1) -> None:
        for _ in range(ticks):
            if players is not None:
                frame = players[0].frame(match, 0)
            match.step(frame, (players[1] if players is not None else opponent[0]).frame(match, 1))
            if match.tick % MATCH_EVERY:
                continue
            start = time.perf_counter()
            image = painter.paint_scaled(match, zoom, arena=arena)
            brush = QPainter(image)
            try:
                painter.overlay(brush, match, zoom)                  # 시작·결과 그림과 글자(게임 창과 같다)
            finally:
                brush.end()
            if times is not None:
                times.append((time.perf_counter() - start) * 1000)
            image.save(str(folder / f"{written[0]:04d}.png"))
            written[0] += 1
            if limit is not None and written[0] >= limit:
                raise Done

    try:
        if players is None:
            play_script(match, opponent, step)
        else:
            while match.phase != "over":
                step()
            step(ticks=3 * TICKS_PER_SECOND)                 # 이긴 쪽이 기뻐하고 진 쪽이 주저앉는 모습까지
    except Done:
        pass
    return folder


LAUNCH_BAND = FIGHT_FPS // 2                             # 올려치기 모음: 캐릭터마다 이름 띠만 보이는 장(0.5초)


def write_launch(ids: tuple, out: Path, *, zoom: int = MATCH_ZOOM) -> Path:
    """올려치기 모음(콤보 둘째 묶음): 캐릭터마다 이름 띠 0.5초 뒤 보기 콤보(약 → 약 → 올려치기 → 받아치기 → 특수기,
    tools/dev_ministry_fighter_combo.script)를 실제 게임 그림(새 그림 시트)으로 두 틱마다 한 장씩 `<out>/launch_frames/`에
    쓰고 그 폴더를 돌려준다. 맞는 쪽은 같은 캐릭터다. 고른 그림 장이 타격 틱에 위로 치는지 사용자가 영상으로 본다."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtGui import QColor, QFont, QPainter

    from ministry_fighter import content, render
    from tools import dev_ministry_fighter_combo as combo

    edition = content.load_edition(content.data_folder())
    painter = render.ScenePainter(edition, hd=True)
    folder = out / "launch_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    count = 0

    def save(match, label: str) -> None:
        nonlocal count
        image = painter.paint_scaled(match, zoom)
        brush = QPainter(image)
        try:
            painter.overlay(brush, match, zoom)
            band = 12 * zoom                                  # 아래쪽 띠: 기관 이름 · 올려치기
            brush.fillRect(0, image.height() - band, image.width(), band, QColor(0, 0, 0, 160))
            font = QFont("Malgun Gothic")
            font.setPixelSize(max(9, 8 * zoom))
            font.setBold(True)
            brush.setFont(font)
            brush.setPen(QColor("#ffffff"))
            brush.drawText(4 * zoom, image.height() - 3 * zoom, label)
        finally:
            brush.end()
        image.save(str(folder / f"{count:04d}.png"))
        count += 1

    for ident in ids:
        character = combo._characters()[ident]
        frames = combo.script(ident)
        match = combo.start(character)
        label = f"{character.name} · 올려치기"
        for _ in range(LAUNCH_BAND):
            save(match, label)
        for frame in frames:
            match.step(frame, combo.NEUTRAL)
            if match.tick % MATCH_EVERY == 0:
                save(match, label)
    return folder


ARENA_WALK_SECONDS, ARENA_MATCH_SECONDS = 4, 6
ARENA_PAIRS = (("climate", "labor"), ("defense", "culture"), ("budget", "veterans"), ("science", "education"),
               ("foreign", "finance"), ("labor", "budget"))


def arena_pages(ids: tuple) -> list:
    """무대 영상의 장 차례: 무대마다 ("무대", "walk", 0..) 걷기 4초 다음 ("무대", "match", 0..) 컴퓨터끼리 6초."""
    pages = []
    for ident in ids:
        pages += [(ident, "walk", index) for index in range(ARENA_WALK_SECONDS * MATCH_FPS)]
        pages += [(ident, "match", index) for index in range(ARENA_MATCH_SECONDS * MATCH_FPS)]
    return pages


def write_arenas(ids: tuple, out: Path, *, hd: bool = False, zoom: int = MATCH_ZOOM) -> Path:
    """무대마다 두 사람이 무대 왼쪽 끝에서 오른쪽 끝까지 걸어가는 4초(층이 서로 다른 속도로 움직인다)와 보통 컴퓨터끼리
    대전 6초를 이어 장 폴더에 쓰고 그 폴더를 돌려준다(무대 설계 6절 5). hd·zoom은 write_match와 같다."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtGui import QPainter

    from ministry_fighter import content, render
    from ministry_fighter.cpu import Cpu
    from ministry_fighter.match import Match
    from ministry_fighter.view_math import STAGE_W, SUB
    from tools.dev_ministry_fighter_balance import SeededDice

    edition = content.load_edition(content.data_folder())
    painter = render.ScenePainter(edition, hd=hd)
    folder = out / "arena_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    walk = ARENA_WALK_SECONDS * MATCH_FPS
    count = 0

    def save(match, arena) -> None:
        nonlocal count
        image = painter.paint_scaled(match, zoom, arena=arena)
        brush = QPainter(image)
        try:
            painter.overlay(brush, match, zoom)                      # 시작·결과 그림과 글자(게임 창과 같다)
        finally:
            brush.end()
        image.save(str(folder / f"{count:04d}.png"))
        count += 1

    for number, ident in enumerate(ids):
        left, right = (name if name in edition.characters else "climate" for name in ARENA_PAIRS[number % len(ARENA_PAIRS)])
        match = Match(edition.fighters[left], edition.fighters[right], intro=False)
        for index in range(walk):                            # 왼쪽 끝 → 오른쪽 끝(오른쪽 사람은 무대 끝 30 안)
            lead = 30 + index * (STAGE_W - 100) // (walk - 1)
            match.fighters[0].x, match.fighters[1].x = lead * SUB, (lead + 40) * SUB
            match.tick = index * MATCH_EVERY
            save(match, ident)
        match = Match(edition.fighters[left], edition.fighters[right], intro=False)
        players = (Cpu("normal", SeededDice(number)), Cpu("normal", SeededDice(number + 500)))
        for _index in range(ARENA_MATCH_SECONDS * MATCH_FPS):
            for _tick in range(MATCH_EVERY):
                if match.phase != "over":
                    match.step(players[0].frame(match, 0), players[1].frame(match, 1))
            save(match, ident)
    return folder


def tour_keeps(mode: str, phase: str | None, fought: int, clip: int | None) -> bool:
    """--tour의 이 장을 담는가: 겨루는 장면(fight)은 그 판에서 clip초까지만, 나머지는 모두."""
    return clip is None or mode != "fight" or phase != "fight" or fought <= clip * TICKS_PER_SECOND


TOUR_TEAM = ("climate", "defense", "budget")          # --tour --stage의 팀(보스와 바탕이 같은 기획처도 든다)
TOUR_TICK_LIMIT = 60 * 60 * 30                         # --tour --stage: 이만큼(30분) 지나도 우승하지 못하면 멈춘다


def tour_progress(edition, seed: int, stage: int):
    """--tour --stage: TOUR_TEAM의 새 대회(보스 회전 포함)를 stage번째 회전에 둔 진행."""
    from dataclasses import replace

    from ministry_fighter.progress import HOME_NONE, Progress
    from ministry_fighter.tournament import new_tournament
    from tools.dev_ministry_fighter_balance import SeededDice

    fresh = new_tournament(tuple(edition.characters), TOUR_TEAM, SeededDice(seed), bosses=tuple(edition.bosses),
                           arenas=edition.regular_arenas, boss_arena=edition.final_arena)
    return Progress(home=HOME_NONE, tournament=replace(fresh, stage=stage))


def tour_game(seed: int = 0, stage: int | None = None):
    """--tour의 (그리기, 게임): 오프닝(진화 장면의 빛 그림)·엔딩 자료를 싣고(오프닝은 틀지 않는다) 내 쪽은 컴퓨터가
    조종한다. stage를 주면 그 회전에 저장된 대회다."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from ministry_fighter import content, ending, opening, render
    from ministry_fighter.cpu import Cpu
    from ministry_fighter.flow import Game
    from ministry_fighter.progress import HOME_NONE, Progress
    from tools.dev_ministry_fighter_balance import SeededDice

    edition = content.load_edition(content.data_folder())
    shipped = opening.load_opening(content.data_folder(), edition)
    story = ending.load_ending(content.data_folder(), edition, shipped.roll_call)
    start = tour_progress(edition, seed, stage) if stage is not None else Progress(home=HOME_NONE)   # 우리 기관은 물은 뒤
    game = Game(edition, start, dice=SeededDice(seed), autoplay=Cpu("normal", SeededDice(seed + 7)), opening=shipped,
                ending=story)
    return render.GamePainter(edition, shipped, story), game


def write_tour(out: Path, seconds: int | None = None, seed: int = 0, clip: int | None = None,
               stage: int | None = None) -> Path:
    """대회 흐름을 녹화하고 장 폴더를 돌려준다: 제목 → 새 대회 → 기후부·국방부·기후부 → 대진 소개 → 겨루기 → 결과.
    stage를 주면 그 회전에 저장된 대회를 이어 해 우승(최종 보스를 이기면 주장의 엔딩 96.5초를 거쳐)과 보스 열림
    알림까지."""
    painter, game = tour_game(seed, stage)                   # 앱 모듈 경로(src)를 여기서 넣는다
    from ministry_fighter.flow import RESULT_DELAY

    folder = out / "tour_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    limit = None if seconds is None else seconds * MATCH_FPS
    count = {"ticks": 0, "written": 0, "fought": 0, "match": None}

    class Done(Exception):
        pass

    def tick(ticks: int = 1) -> None:
        for _ in range(ticks):
            game.tick()
            count["ticks"] += 1
            match = game.match
            if match is not count["match"]:
                count["match"], count["fought"] = match, 0
            phase = match.phase if match is not None else None
            if game.mode == "fight" and phase == "fight":
                count["fought"] += 1
            if count["ticks"] % MATCH_EVERY or not tour_keeps(game.mode, phase, count["fought"], clip):
                continue
            painter.frame(game, MATCH_ZOOM).save(str(folder / f"{count['written']:04d}.png"))
            count["written"] += 1
            if limit is not None and count["written"] >= limit:
                raise Done

    def tap(action: str, wait: int) -> None:
        game.key_down(action)
        game.key_up(action)
        tick(wait)

    try:
        if stage is not None:
            tick(60)                                                 # 제목(첫 줄 '이어 하기')
            tap("main_light", 1)
            while game.mode != "champion":
                if count["ticks"] > TOUR_TICK_LIMIT:
                    raise RuntimeError("우승하지 못했습니다(녹화 상한)")
                if game.mode == "result":                            # 이겼으면 다음, 졌으면 첫 줄 '다시 겨루기'
                    tick(RESULT_DELAY + 75)
                    tap("main_light", 1)
                else:
                    tick()
            for _ in range(2):                                       # 우승 → 보스 열림 알림(처음이면)
                tick(RESULT_DELAY + 75)
                tap("main_light", 1)
            raise Done
        tick(60)                                                     # 제목
        tap("main_light", 30)                                        # 새 대회
        for action in ("main_light", "right", "main_light", "left", "main_light"):
            tap(action, 18)                                          # 기후부 · 국방부 · 기후부
        tap("main_light", 1)                                         # 확정 → 대진 소개 → 겨루기
        while game.mode not in ("result", "champion"):
            tick()
        tick(RESULT_DELAY + 75)                                      # 결과 화면
    except Done:
        pass
    return folder


SELECT_SECONDS = 1                                     # 선택 화면 영상에서 캐릭터마다 머무는 초


def write_select(ids: tuple, out: Path, k: int = 4) -> Path:
    """선택 화면 모아 보기(일러스트·대표색 승인용, 선택 화면 설계 7절)를 쓰고 장 폴더를 돌려준다.

    팀 짜기에서 커서를 ids 차례로 옮기며 앱 그리기(k배)로 화면을 그려, 캐릭터마다 오른쪽 판(PANEL_X부터 화면 끝)을
    잘라 가로로 붙인 select.png와 캐릭터마다 SELECT_SECONDS초(MATCH_FPS)의 select_frames/를 쓴다."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtGui import QImage, QPainter
    from ministry_fighter import content, render, screens
    from ministry_fighter.flow import Game
    from tools.dev_ministry_fighter_balance import SeededDice

    edition = content.load_edition(content.data_folder())
    painter = render.GamePainter(edition)
    game = Game(edition, dice=SeededDice(0))
    game.key_down("main_light")
    game.key_up("main_light")                                    # 제목 → 팀 짜기
    folder = out / "select_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    sheet = QImage(len(ids) * screens.PANEL_W * k, screens.VIEW_H * k, QImage.Format_RGB32)
    canvas = QPainter(sheet)
    written = 0
    try:
        for place, ident in enumerate(ids):
            game.pick.cursor = game.pick.entries.index(ident)
            for _ in range(SELECT_SECONDS * MATCH_FPS):
                game.tick()
                frame = painter.frame(game, k)
                if not frame.save(str(folder / f"{written:04d}.png")):
                    raise OSError(f"쓰지 못했습니다: {folder}")
                written += 1
            canvas.drawImage(place * screens.PANEL_W * k, 0,
                             frame.copy(screens.PANEL_X * k, 0, screens.PANEL_W * k, screens.VIEW_H * k))
    finally:
        canvas.end()
    if not sheet.save(str(out / "select.png")):
        raise OSError(f"쓰지 못했습니다: {out / 'select.png'}")
    return folder


OPENING_STEP = 2                                       # 오프닝 영상은 두 틱마다 한 장(30fps)


def _opening_game():
    """실제 자료로 오프닝을 막 시작한 (그리기, 게임)."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from ministry_fighter import content, opening, render
    from ministry_fighter.flow import Game

    edition = content.load_edition(content.data_folder())
    shipped = opening.load_opening(content.data_folder(), edition)
    game = Game(edition, opening=shipped, play_opening=True)
    game.show(True)
    return render.GamePainter(edition, shipped), game, shipped


def write_opening(out: Path, k: int = 4) -> Path:
    """오프닝 30초(오프닝 설계 5절)를 OPENING_STEP 틱마다 앱 그리기(k배)로 그려 opening_frames/에 쓴다."""
    painter, game, shipped = _opening_game()
    folder = out / "opening_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    for index, tick in enumerate(range(0, shipped.length, OPENING_STEP)):
        game.clock = tick
        if not painter.frame(game, k).save(str(folder / f"{index:04d}.png")):
            raise OSError(f"쓰지 못했습니다: {folder}")
    return folder


def opening_paint_times(k: int = 6, every: int = 1) -> list:
    """오프닝 틱마다 한 장 그리는 데 걸린 ms(every 틱마다). 창은 60틱이라 16ms 안이어야 한다(설계 8절)."""
    painter, game, shipped = _opening_game()
    times = []
    for tick in range(0, shipped.length, every):
        game.clock = tick
        start = time.perf_counter()
        painter.frame(game, k)
        times.append((time.perf_counter() - start) * 1000)
    return times


EVOLVE_TAIL = 90                                       # 진화 장면 뒤에 담는 대진 소개(틱)


def _evolve_game(ident: str):
    """실제 자료로 그 보스의 진화 장면을 막 시작한 (그리기, 게임). 앞 회전 상대는 기후부·국방부 팀이다."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from ministry_fighter import content, opening, render
    from ministry_fighter.flow import Game
    from ministry_fighter.progress import Progress
    from ministry_fighter.tournament import TEAM_STAGES, Tournament

    edition = content.load_edition(content.data_folder())
    shipped = opening.load_opening(content.data_folder(), edition)
    bosses = tuple((boss,) for boss in edition.bosses)
    rounds = (("defense", "climate", "defense"),) * TEAM_STAGES + bosses
    stage = TEAM_STAGES + bosses.index((ident,))
    game = Game(edition, Progress(tournament=Tournament(("climate", "defense", "budget"), rounds, stage)),
                opening=shipped)
    game._next_round()                                   # 앞 회전을 이긴 결과 화면에서 Z를 누른 것과 같다
    return render.GamePainter(edition, shipped), game


PRELUDE_TAIL = 60                                      # 앞 연출 녹화: 겨루기가 시작된 뒤 담는 틱
FPS_REAL = 30                                          # 앞 연출 녹화: 실제 시간 1/30초마다 한 장(겨루는 화면 48틱/초도 실제 빠르기)
PRELUDE_LIMIT = 3000                                   # 앞 연출 녹화가 끝나지 않으면 멈추는 틱


def _prelude_game(left: str, right: str, boss: bool):
    """앞 연출 녹화용 (그리기, 게임): 보스면 진화 장면을 막 시작한 게임(_evolve_game, 내 팀 첫 사람 LEFT), 아니면 내 팀 LEFT
    셋 대 RIGHT 셋 첫 회전의 대진 소개."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from ministry_fighter import content, opening, render
    from ministry_fighter.flow import Game
    from ministry_fighter.progress import Progress
    from ministry_fighter.tournament import TEAM_STAGES, Tournament

    edition = content.load_edition(content.data_folder())
    shipped = opening.load_opening(content.data_folder(), edition)
    if boss:
        bosses = tuple((ident,) for ident in edition.bosses)
        rounds = (("defense", "climate", "defense"),) * TEAM_STAGES + bosses
        saved = Tournament((left, "defense", "budget"), rounds, TEAM_STAGES + bosses.index((right,)))
        game = Game(edition, Progress(tournament=saved), opening=shipped)
        game._next_round()                               # 앞 회전을 이긴 결과 화면에서 Z를 누른 것과 같다(진화 장면)
    else:
        rounds = ((right,) * 3,) + (("defense", "climate", "defense"),) * (TEAM_STAGES - 1)
        game = Game(edition, Progress(tournament=Tournament((left,) * 3, rounds, 0)), opening=shipped)
        game._versus()
    return render.GamePainter(edition, shipped, hd=True), game            # 게임 창 기본값(새 그림 시트)과 같게


def write_prelude(left: str, right: str, out: Path, k: int = 4, boss: bool = False) -> tuple:
    """앞 연출 녹화: (prelude_frames/ 폴더, 녹화한 장마다의 차례(화면 mode, 겨루는 중이면 판 phase)). 등장 뒤
    PRELUDE_TAIL틱까지. 겨루는 동안 내 쪽은 아무 키도 누르지 않는다(앞 연출·등장은 입력을 받지 않는다). 화면마다 빠르기가
    다르므로(game.tick_rate: 겨루기 48·그 밖 60틱/초) 실제 시간을 쌓아 1/FPS_REAL초마다 한 장을 쓴다(최종 검토 중요 1)."""
    painter, game = _prelude_game(left, right, boss)
    folder = out / "prelude_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    phases, fighting, count, elapsed = [], 0, 0, 0.0
    for _ in range(PRELUDE_LIMIT):
        match = game.match if game.mode == "fight" else None
        phase = match.phase if match is not None else game.mode
        if elapsed >= count / FPS_REAL - 1e-9:
            if not painter.frame(game, k).save(str(folder / f"{count:04d}.png")):
                raise OSError(f"쓰지 못했습니다: {folder}")
            phases.append(phase)
            count += 1
        if phase == "fight":
            fighting += 1
            if fighting >= PRELUDE_TAIL:
                break
        elapsed += 1 / game.tick_rate
        game.tick()
    return folder, phases


def write_evolve(ident: str, out: Path, k: int = 4) -> Path:
    """진화 장면과 대진 소개 앞부분(EVOLVE_TAIL틱)을 OPENING_STEP 틱마다 앱 그리기(k배)로 evolve_frames/에 쓴다."""
    from ministry_fighter import evolution
    painter, game = _evolve_game(ident)
    folder = out / "evolve_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    for tick in range(evolution.LENGTH + EVOLVE_TAIL):
        if tick % OPENING_STEP == 0 and not painter.frame(game, k).save(str(folder / f"{tick // OPENING_STEP:04d}.png")):
            raise OSError(f"쓰지 못했습니다: {folder}")
        game.tick()
    return folder


def evolve_paint_times(ident: str, k: int = 6) -> list:
    """진화 장면 틱마다 한 장 그리는 데 걸린 ms(창은 60틱이라 16ms 안이어야 한다)."""
    from ministry_fighter import evolution
    painter, game = _evolve_game(ident)
    times = []
    for _ in range(evolution.LENGTH):
        start = time.perf_counter()
        painter.frame(game, k)
        times.append((time.perf_counter() - start) * 1000)
        game.tick()
    return times


def _ending_game(captain: str):
    """실제 자료로 그 주장의 엔딩을 막 시작한 (그리기, 게임, 엔딩 자료)."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from ministry_fighter import content, ending, opening, render
    from ministry_fighter.flow import Game

    edition = content.load_edition(content.data_folder())
    shipped = opening.load_opening(content.data_folder(), edition)
    story = ending.load_ending(content.data_folder(), edition, shipped.roll_call)
    game = Game(edition, opening=shipped, ending=story)
    game.ending_captain = captain
    game._go("ending")
    return render.GamePainter(edition, shipped, story), game, story


def write_ending(captain: str, out: Path, k: int = 4, motion: bool = True) -> Path:
    """엔딩 96.5초(엔딩 설계 5절)를 OPENING_STEP 틱마다 앱 그리기(k배)로 ending_frames/에 쓴다."""
    painter, game, story = _ending_game(captain)
    folder = out / "ending_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    for index, tick in enumerate(range(0, story.length, OPENING_STEP)):
        game.clock = tick
        if not painter.frame(game, k, motion=motion).save(str(folder / f"{index:04d}.png")):
            raise OSError(f"쓰지 못했습니다: {folder}")
    return folder


def _prologue_game(captain: str):
    """실제 자료로 그 주장의 첫판 이야기를 막 시작한 (그리기, 게임, 이야기 자료). 주장이 자료에 없으면 None."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from ministry_fighter import content, opening, prologue, render
    from ministry_fighter.flow import Game

    edition = content.load_edition(content.data_folder())
    shipped = opening.load_opening(content.data_folder(), edition)
    story = prologue.load_prologue(content.data_folder(), shipped.roll_call)
    if captain not in story.lines:
        return None
    game = Game(edition, opening=shipped, prologue=story)
    game.prologue_captain = captain
    game._go("prologue")
    return render.GamePainter(edition, shipped, prologue=story, hd=True), game, story


def write_prologue(captain: str, out: Path, k: int = 4, motion: bool = True) -> Path:
    """첫판 이야기(prologue.LENGTH틱)를 OPENING_STEP 틱마다 앱 그리기(k배)로 prologue_frames/에 쓴다."""
    made = _prologue_game(captain)                       # src 경로를 넣은 뒤에 게임 모듈을 부른다
    if made is None:
        raise ValueError(f"첫판 이야기에 없는 주장: {captain}")
    from ministry_fighter import prologue
    painter, game, _story = made
    folder = out / "prologue_frames"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()
    for index, tick in enumerate(range(0, prologue.LENGTH, OPENING_STEP)):
        game.clock = tick
        if not painter.frame(game, k, motion=motion).save(str(folder / f"{index:04d}.png")):
            raise OSError(f"쓰지 못했습니다: {folder}")
    return folder


def ending_paint_times(captain: str, k: int = 6) -> list:
    """엔딩 틱마다 한 장 그리는 데 걸린 ms(창은 60틱이라 16ms 안이어야 한다)."""
    painter, game, story = _ending_game(captain)
    times = []
    for tick in range(story.length):
        game.clock = tick
        start = time.perf_counter()
        painter.frame(game, k)
        times.append((time.perf_counter() - start) * 1000)
    return times


SCREEN_MINE = ("climate", "defense", "budget")         # --screens: 내 팀과 다섯 회전 상대(보스 없는 대회)
SCREEN_THEIRS = (("defense", "climate", "defense"), ("climate", "defense", "defense"),
                 ("defense", "defense", "climate"), ("climate", "climate", "defense"), ("defense", "climate", "climate"))


def write_screens(out: Path, k: int = 3) -> Path:
    """메뉴 화면을 앱 그리기(k배)로 한 장씩 `<out>/screens/<이름>.png`에 쓰고 폴더를 돌려준다(글꼴 바꾸기 전·뒤 비교).

    제목(이어 하기)·팀 짜기(한 명 넣음)·대진 소개·겨루기·이긴 결과·진 결과·멈춤·기술표·우승(5회전을 이김)이다."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from ministry_fighter import content, labels, render
    from ministry_fighter.flow import RESULT_DELAY, VERSUS_TICKS, Game
    from ministry_fighter.progress import Progress
    from ministry_fighter.tournament import Tournament
    from tools.dev_ministry_fighter_balance import SeededDice

    edition = content.load_edition(content.data_folder())
    painter = render.GamePainter(edition)
    folder = out / "screens"
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):
        stale.unlink()

    def game_at(stage: int):
        return Game(edition, Progress(tournament=Tournament(SCREEN_MINE, SCREEN_THEIRS, stage)), dice=SeededDice(0))

    def run(game, ticks: int) -> None:
        for _ in range(ticks):
            game.tick()

    def press(game, *actions: str) -> None:
        for action in actions:
            game.key_down(action)
            game.key_up(action)

    def choose(game, prefix: str) -> None:
        lines = game.menu_labels()
        index = next(i for i, line in enumerate(lines) if line.startswith(prefix))
        while game.menu_index != index:
            press(game, "down")
        press(game, "main_light")

    def shoot(game, name: str) -> None:
        if not painter.frame(game, k).save(str(folder / f"{name}.png")):
            raise OSError(f"쓰지 못했습니다: {folder}")

    def to_fight(game) -> None:
        choose(game, labels.TITLE_CONTINUE)
        run(game, VERSUS_TICKS)
        while game.match.phase != "fight":
            game.tick()

    def end_bout(game, loser: int) -> None:
        for _ in range(5000):
            if game.mode != "fight":
                run(game, RESULT_DELAY + 30)
                return
            if game.match.phase == "fight":
                game.match.fighters[loser].health = 0
            game.tick()
        raise RuntimeError("겨루기가 끝나지 않았습니다")

    title = game_at(0)
    run(title, 60)
    shoot(title, "title")
    from ministry_fighter.progress import HOME_NONE, Progress
    pick = Game(edition, Progress(home=HOME_NONE), dice=SeededDice(0))   # 대회가 없고 우리 기관을 물은 뒤여야 새 대회가 바로 팀 짜기다
    choose(pick, labels.TITLE_NEW)
    run(pick, 30)
    press(pick, "main_light")
    run(pick, 20)
    shoot(pick, "pick")
    versus = game_at(0)
    choose(versus, labels.TITLE_CONTINUE)
    run(versus, 60)
    shoot(versus, "versus")
    fight = game_at(0)
    to_fight(fight)
    run(fight, 90)
    shoot(fight, "fight")
    press(fight, "menu")
    shoot(fight, "paused")
    choose(fight, labels.MENU_MOVES)
    shoot(fight, "movelist")
    win = game_at(0)
    to_fight(win)
    end_bout(win, 1)
    shoot(win, "result_win")
    loss = game_at(0)
    to_fight(loss)
    end_bout(loss, 0)
    shoot(loss, "result_loss")
    champion = game_at(len(SCREEN_THEIRS) - 1)
    to_fight(champion)
    end_bout(champion, 1)
    shoot(champion, "champion")
    return folder


def encode(ffmpeg: str, frames: Path, target: Path, fps: int = FPS) -> bool:
    if not Path(ffmpeg).is_file():
        print(f"ffmpeg를 찾지 못했습니다: {ffmpeg}")
        return False
    command = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frames / "%04d.png"),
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
    if not (args.sheet or args.match or args.tour or args.lineup or args.arenas or args.select or args.opening
            or args.evolve or args.screens or args.ending or args.launch is not None or args.prelude or args.prologue):
        print("할 일을 골라 주세요: --sheet(동작 모음), --match(대전 녹화), --tour(대회 흐름 녹화), --lineup(겉모습 줄 세우기),"
              " --arenas(무대 영상), --select(선택 화면 모아 보기), --opening(오프닝 녹화), --evolve(진화 장면)"
              " 또는 --screens(메뉴 화면 사진), --launch(올려치기 모음), --prologue(첫판 이야기 녹화)")
        return 2
    if args.launch is not None:
        from tools import dev_ministry_fighter_combo as combo
        ids = tuple(name for name in args.launch.split(",") if name) or combo.WHO
        unknown = [name for name in ids if name not in combo.WHO]
        if unknown:
            print(f"없는 캐릭터: {', '.join(unknown)}")
            return 2
        frames = write_launch(ids, out, zoom=args.zoom)
        print(f"올려치기 모음: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "launch.mp4", FIGHT_FPS):
            return 1
    if args.screens:
        folder = write_screens(out)
        print(f"메뉴 화면 사진: {len(list(folder.glob('*.png')))}장 → {folder}")
    if args.evolve:
        if str(ROOT / "src") not in sys.path:
            sys.path.insert(0, str(ROOT / "src"))
        from ministry_fighter import content
        bosses = tuple(content.load_edition(content.data_folder()).bosses)
        if args.evolve not in bosses:
            print(f"없는 보스: {args.evolve} (진화 보스: {', '.join(bosses)})")
            return 2
        if args.time:
            times = sorted(evolve_paint_times(args.evolve))
            print(f"진화 장면 그리기(배율 6): 가장 느림 {times[-1]:.1f}ms, 95% {times[len(times) * 95 // 100]:.1f}ms")
        frames = write_evolve(args.evolve, out)
        print(f"진화 장면 녹화: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "evolve.mp4", 60 // OPENING_STEP):
            return 1
    if args.prelude:
        names = args.prelude.split(":")
        if str(ROOT / "src") not in sys.path:
            sys.path.insert(0, str(ROOT / "src"))
        from ministry_fighter import content
        edition = content.load_edition(content.data_folder())
        rights = edition.bosses if args.boss else edition.characters
        if len(names) != 2 or names[0] not in edition.characters or names[1] not in rights:
            print(f"--prelude는 LEFT:RIGHT(명단 식별자, --boss면 RIGHT는 보스: {', '.join(edition.bosses)})입니다")
            return 2
        frames, _ = write_prelude(*names, out, k=args.zoom, boss=args.boss)
        print(f"앞 연출 녹화: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "prelude.mp4", FPS_REAL):
            return 1
    if args.prologue:
        try:
            frames = write_prologue(args.prologue, out, motion=not args.still)
        except ValueError as error:
            print(f"첫판 이야기 주장이 아닙니다: {error}")
            return 2
        print(f"첫판 이야기 녹화: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "prologue.mp4", 60 // OPENING_STEP):
            return 1
    if args.ending:
        if args.time:
            times = sorted(ending_paint_times(args.ending))
            print(f"엔딩 그리기(배율 6): 가장 느림 {times[-1]:.1f}ms, 95% {times[len(times) * 95 // 100]:.1f}ms")
        frames = write_ending(args.ending, out, motion=not args.still)
        print(f"엔딩 녹화: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "ending.mp4", 60 // OPENING_STEP):
            return 1
    if args.opening:
        if args.time:
            times = sorted(opening_paint_times())
            print(f"오프닝 그리기(배율 6): 가장 느림 {times[-1]:.1f}ms, 95% {times[len(times) * 95 // 100]:.1f}ms")
        frames = write_opening(out)
        print(f"오프닝 녹화: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "opening.mp4", 60 // OPENING_STEP):
            return 1
    wanted = [name for name in (args.arenas or "").split(",") if name] + ([args.arena] if args.arena else [])
    if wanted:
        if str(ROOT / "src") not in sys.path:
            sys.path.insert(0, str(ROOT / "src"))
        from ministry_fighter import content
        known = content.load_edition(content.data_folder()).arenas
        unknown = [name for name in wanted if name not in known]
        if unknown:
            print(f"없는 무대: {', '.join(unknown)} (무대: {', '.join(known)})")
            return 2
    if args.arenas:
        frames = write_arenas(tuple(name for name in args.arenas.split(",") if name), out, hd=args.hd, zoom=args.zoom)
        print(f"무대 영상: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "arenas.mp4", MATCH_FPS):
            return 1
    if args.lineup:
        frames = write_lineup(tuple(name for name in args.lineup.split(",") if name), out)
        print(f"겉모습 줄 세우기: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "lineup.mp4"):
            return 1
    if args.select:
        if str(ROOT / "src") not in sys.path:
            sys.path.insert(0, str(ROOT / "src"))
        from ministry_fighter import content
        roster = tuple(content.load_edition(content.data_folder()).characters)
        frames = write_select(roster, out)
        print(f"선택 화면 모아 보기: {out / 'select.png'}, 장 {len(list(frames.glob('*.png')))}개")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "select.mp4", MATCH_FPS):
            return 1
    if args.tour:
        frames = write_tour(out, args.seconds, args.seed, args.clip, args.stage)
        print(f"대회 흐름 녹화: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "tour.mp4", MATCH_FPS):
            return 1
    if args.sheet:
        frames = write_sheet(args.character, out)
        print(f"동작 모음: {out / 'moves.png'}, 장 {len(list(frames.glob('*.png')))}개")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "moves.mp4"):
            return 1
    if args.match:
        times = [] if args.time else None
        frames = write_match(out, args.seconds, args.cpu, args.left, args.right, args.seed, args.arena,
                             hd=args.hd, zoom=args.zoom, times=times)
        print(f"대전 녹화: 장 {len(list(frames.glob('*.png')))}개 → {frames}")
        if times:
            times.sort()
            print(f"대전 그리기(배율 {args.zoom}): 가장 느림 {times[-1]:.1f}ms, 95% {times[len(times) * 95 // 100]:.1f}ms")
        if args.ffmpeg and not encode(args.ffmpeg, frames, out / "match.mp4", FIGHT_FPS):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

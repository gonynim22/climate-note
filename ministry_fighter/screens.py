"""메뉴 화면의 배치(설계 7절, A안 '층진 금속 틀', 2026-11-13 사용자 결정). Qt·시계를 쓰지 않는다.

layers(game)이 지금 화면에 칠할 층(hud.Layout)을 차례로 낸다. 앱 창(render.GamePainter)과 브라우저 확인판이 같은 층을
칠한다. 한 층은 상자 → 몸 그림 → 얼굴 칸 → 글자 순서로 칠하고, 뒤 층이 앞 층을 덮는다.

- 메뉴 화면의 바닥은 대전 무대(가운데)다. 판이 있는 화면(겨루기·멈춤·기술표)은 장면과 상태 표시 위에 얹는다:
  겨루는 동안은 얹을 것이 없고, 멈춤·기술표는 장면을 가라앉히고 메뉴를 얹는다(1단계 창의 모양 그대로).
- 판은 상태 표시와 같은 틀(바깥 어두운 줄 + 밝은·어두운 테두리)에 남색 바탕, 강조는 금색이다.
- 팀 안의 사람은 자리 번호로 가른다: 같은 캐릭터를 두 번 골라도 번호·주장 표시가 자리마다 붙는다.
- 글자 폭은 Qt 없이 어림한다(text_width). 실제 폭이 화면 안에 드는지는 그림 시험이 잰다.
"""
from ministry_fighter import labels
from ministry_fighter.flow import PICK_COLUMNS
from ministry_fighter.hud import (FACE_BG, FACE_BG_TOP, GOLD, INK, PLATE, PLATE_LIGHT, TEXT_DRAW, TEXT_LOSE, TEXT_WIN,
                                  WHITE, Art, Box, Figure, Layout, Portrait, Text, frame_boxes)
from ministry_fighter.view_math import GROUND_Y, VIEW_H, VIEW_W

DIM = "#141c38"                                   # 아래를 가라앉히는 색
PAUSE_ALPHA, PICK_ALPHA, VERSUS_ALPHA, RESULT_ALPHA, NOTICE_ALPHA, CONFIRM_ALPHA = 215, 170, 110, 120, 170, 150
LOCKED, LOCKED_SHAPE, LOCKED_FACE = "#2f3552", "#4a5275", "#5b6489"   # 아직 없는 자리(4단계에 채운다)
GRID_X, GRID_Y, CELL, GAP, GRID_CELLS = 7, 21, 18, 3, 20                # 팀 짜기 선택판: 20칸, PICK_COLUMNS열
TITLE_PAIR = ("climate", "defense")                                     # 제목 화면 양옆(기준 캐릭터와 첫 승인 캐릭터)
TEAM_SLOT_X, TEAM_SLOT_Y = (121, 154, 187), 89                          # 팀 세 자리
MIDDLE = VIEW_W // 2
IDLE_TICKS, WIN_TICKS, REST_TICKS = 5, 5, 10      # 몸 그림의 장을 넘기는 틱(대전 중의 서 있기·이김·숨 고르기와 같다)
_COMMANDS = ("qcf", "qcb", "charge_up", "super")  # 소개 판의 기술 차례(기술표와 같다)
_CONFETTI = ((30, 44), (54, 30), (170, 34), (196, 48), (24, 70), (204, 72), (60, 58), (164, 60))


def scene_options(game) -> dict:
    """판이 있는 화면의 상태 표시 선택: 3대3 팀 표, 'Z: 다시 겨루기'는 자유 대전만."""
    return {"marks": game.hud_marks(), "again": game.kind == "free"}


def layers(game) -> tuple:
    draw = _SCREENS.get(game.mode)
    return draw(game) if draw is not None else ()


def text_width(words: str, px: int) -> int:
    """글자 폭 어림(도트): 한글·전각은 글자 높이만큼, 나머지는 그 0.6배(실제보다 넉넉하다)."""
    wide = sum(1 for letter in words if ord(letter) >= 0x1100)
    return (wide * px * 10 + (len(words) - wide) * px * 6 + 9) // 10


class _Layer:
    def __init__(self):
        self.boxes, self.portraits, self.texts, self.figures, self.arts = [], [], [], [], []

    def box(self, x: int, y: int, w: int, h: int, color: str, alpha: int = 255) -> None:
        self.boxes.append(Box(x, y, w, h, color, alpha))

    def dim(self, alpha: int) -> None:
        self.box(0, 0, VIEW_W, VIEW_H, DIM, alpha)

    def panel(self, x: int, y: int, w: int, h: int) -> None:
        self.boxes.extend(frame_boxes(x, y, w, h))
        self.box(x + 2, y + 2, w - 4, h - 4, PLATE)

    def centered_panel(self, y: int, w: int, h: int) -> None:
        w += w % 2
        self.panel(MIDDLE - w // 2, y, w, h)

    def text(self, x: int, y: int, words: str, px: int, align: str = "center", color: str = WHITE,
             bold: bool = True, outline: str | None = INK) -> None:
        self.texts.append(Text(x, y, words, px, align, color, bold, outline))

    def figure(self, x: int, y: int, ident: str, anim: str, frame: int, facing: int) -> None:
        self.figures.append(Figure(x, y, ident, anim, frame, facing))

    def art(self, x: int, y: int, w: int, h: int, ident: str) -> None:
        self.arts.append(Art(x, y, w, h, ident))

    def face(self, x: int, y: int, ident: str, *, locked: bool = False) -> None:
        self.box(x, y, CELL, CELL, LOCKED if locked else FACE_BG)
        self.box(x, y, CELL, CELL * 4 // 9, LOCKED_SHAPE if locked else FACE_BG_TOP)
        self.portraits.append(Portrait(x, y, CELL, CELL, ident, 1, LOCKED_FACE if locked else None))

    def menu(self, lines: list, picked: int, *, top: int, px: int, step: int, minimum: int) -> None:
        """가운데 판에 줄을 세운다. 고른 줄은 ▶와 금색."""
        widest = max((text_width(f"▶ {line}", px) for line in lines), default=0)
        self.centered_panel(top, max(minimum, widest + 12), 6 + step * len(lines))
        for index, line in enumerate(lines):
            here = index == picked
            self.text(MIDDLE, top + 4 + index * step, f"▶ {line}" if here else line, px, color=GOLD if here else WHITE)

    def done(self) -> Layout:
        return Layout(tuple(self.boxes), tuple(self.portraits), tuple(self.texts), tuple(self.figures),
                      tuple(self.arts))


def _frames(game, ident: str, anim: str) -> int:
    return len(game.edition.characters[ident].sheet.animations[anim])


def _looped(game, ident: str, anim: str, ticks: int, offset: int = 0) -> int:
    return (game.clock // ticks + offset) % _frames(game, ident, anim)


def _resting(game, ident: str) -> int:
    """지쳐 주저앉은 뒤 숨 고르는 장(뒤 절반을 되풀이한다. 대전 중의 지침과 같다)."""
    half = _frames(game, ident, "exhausted") // 2
    return half + game.clock // REST_TICKS % half


def _pose(game, ident: str, anim: str) -> int:
    return _looped(game, ident, anim, WIN_TICKS) if anim == "win" else _resting(game, ident)


def _names(game, team: tuple) -> str:
    return " · ".join(game.edition.characters[ident].short_name for ident in team)


def _seat(cell: int) -> tuple:
    return (GRID_X + cell % PICK_COLUMNS * (CELL + GAP), GRID_Y + cell // PICK_COLUMNS * (CELL + GAP))


def _sentences(words: str) -> list:
    parts = words.split(". ")
    return [f"{part}." for part in parts[:-1]] + parts[-1:]


# ── 제목 ──
def title_pair(roster: tuple) -> tuple:
    """제목 화면 양옆의 두 캐릭터: 기준 둘(TITLE_PAIR)이 명단에 있으면 그 둘, 아니면 명단의 첫·끝(명단이 늘어도 그대로)."""
    if all(ident in roster for ident in TITLE_PAIR):
        return TITLE_PAIR
    return roster[0], roster[-1]


def _title(game) -> tuple:
    layer = _Layer()
    left, right = title_pair(tuple(game.edition.characters))
    layer.figure(34, GROUND_Y, left, "idle", _looped(game, left, "idle", IDLE_TICKS), 1)
    layer.figure(190, GROUND_Y, right, "idle", _looped(game, right, "idle", IDLE_TICKS), -1)
    layer.panel(40, 6, 144, 38)
    layer.box(42, 8, 140, 1, PLATE_LIGHT)
    layer.text(MIDDLE, 9, labels.GAME_NAME, 16)
    layer.text(MIDDLE, 28, str(game.edition.year), 9, color=GOLD)
    layer.text(MIDDLE, 47, labels.SUBTITLE, 6)
    lines = game.title_lines()
    picked = game.menu_index if game.mode == "title" else lines.index(labels.TITLE_NEW)
    layer.menu(lines, picked, top=58, px=6, step=10, minimum=76)
    layer.text(MIDDLE, 114, labels.HINT_MENU, 5)
    return (layer.done(),)


def _confirm_new(game) -> tuple:
    ask = _Layer()
    ask.dim(CONFIRM_ALPHA)
    ask.centered_panel(42, max(144, text_width(labels.CONFIRM_NEW, 6) + 16), 40)
    ask.text(MIDDLE, 48, labels.CONFIRM_NEW, 6)
    for index, (word, x) in enumerate(((labels.ASK_NO, MIDDLE - 26), (labels.ASK_YES, MIDDLE + 26))):
        here = index == game.menu_index
        ask.text(x, 64, f"▶ {word}" if here else word, 7, color=GOLD if here else WHITE)
    return _title(game) + (ask.done(),)


# ── 팀 짜기·순서 바꾸기·연습 캐릭터 고르기 ──
def _pick(game) -> tuple:
    pick = game.pick
    board, marks = _Layer(), _Layer()
    board.dim(PICK_ALPHA)
    board.panel(3, 2, 218, 14)
    instruction = {"team": labels.PICK_TEAM, "order": labels.PICK_ORDER, "practice": labels.PICK_PRACTICE}
    board.text(MIDDLE, 4, f"{labels.PICK_HEADINGS[pick.purpose]} · {instruction[pick.purpose]}", 6)
    seats = len(pick.entries) if pick.purpose == "order" else max(GRID_CELLS, len(pick.entries))
    for cell in range(seats):
        x, y = _seat(cell)
        board.box(x - 1, y - 1, CELL + 2, CELL + 2, INK)
        known = cell < len(pick.entries)
        board.face(x, y, pick.entries[cell] if known else pick.entries[0], locked=not known)
    x, y = _seat(pick.cursor)
    for left, top, w, h in ((x - 2, y - 2, CELL + 4, 1), (x - 2, y + CELL + 1, CELL + 4, 1),
                            (x - 2, y - 2, 1, CELL + 4), (x + CELL + 1, y - 2, 1, CELL + 4)):
        marks.box(left, top, w, h, GOLD)
    stacked: dict = {}
    for order, cell in enumerate(pick.chosen):                  # 같은 칸을 또 골랐으면 번호를 옆에 붙인다
        x, y = _seat(cell)
        shift = 7 * stacked.get(cell, 0)
        stacked[cell] = stacked.get(cell, 0) + 1
        marks.box(x + shift, y, 6, 6, GOLD)
        marks.text(x + shift + 3, y - 1, str(order + 1), 5, color=INK, outline=None)
    _profile(board, game, game.edition.characters[pick.entries[pick.cursor]])
    _slots(board, pick)
    board.text(MIDDLE, 116, labels.PICK_HINT_FULL if pick.full else labels.PICK_HINT, 5)
    return board.done(), marks.done()


PROFILE_ART = (115, 37, 47, 45)          # 소개 판 일러스트 상자(도트 x·y·폭·높이): 형 · 무기 줄 아래, 기술 왼쪽
PROFILE_MOVES_X = 164                    # 기술 넷의 왼쪽 끝(가장 긴 '마지막 구호는 생략'이 214에서 끝난다)


def _profile(layer: _Layer, game, character) -> None:
    """커서가 가리키는 캐릭터의 소개: 일러스트(없으면 서 있는 도트), 부처 이름, 형 · 무기, 기술 넷."""
    layer.panel(113, 19, 108, 64)
    if character.art is not None:
        layer.art(*PROFILE_ART, character.id)
    else:
        layer.figure(127, 79, character.id, "idle", _looped(game, character.id, "idle", IDLE_TICKS), 1)
    layer.text(170, 22, character.name, 6)
    style = labels.STANCE_NAMES[character.stance] + (f" · {character.gear}" if character.gear else "")
    layer.text(170, 31, style, 5, color=GOLD)
    moves = [character.command_names[motion] for motion in _COMMANDS if motion in character.command_names]
    for index, name in enumerate(moves):
        layer.text(PROFILE_MOVES_X, 41 + index * 9, name, 5, "left", bold=False)


def _slots(layer: _Layer, pick) -> None:
    """고른 사람의 자리: 팀이면 세 자리(1·2·3, 첫째 아래 '주장'), 연습이면 한 자리."""
    layer.panel(113, 86, 108, 24)
    team = pick.count > 1
    for slot, x in enumerate(TEAM_SLOT_X[:pick.count] if team else TEAM_SLOT_X[1:2]):
        layer.box(x - 1, TEAM_SLOT_Y - 1, CELL + 2, CELL + 2, INK)
        if slot < len(pick.chosen):
            layer.face(x, TEAM_SLOT_Y, pick.entries[pick.chosen[slot]])
        else:
            layer.box(x, TEAM_SLOT_Y, CELL, CELL, LOCKED)
            layer.text(x + CELL // 2, TEAM_SLOT_Y + 3, labels.EMPTY_SEAT, 8, color=LOCKED_SHAPE, outline=None)
        if team:
            layer.text(x + 23, TEAM_SLOT_Y + 3, str(slot + 1), 6, color=GOLD)
    if team:
        layer.text(TEAM_SLOT_X[0] + 10, 109, labels.CAPTAIN, 4, color=GOLD)


# ── 대진 소개 ──
def _versus(game) -> tuple:
    """진 겨루기를 다시 하면(진 겨루기 이어 하기) 이미 이긴 상대는 지쳐 앉아 있고 상대 판에는 남은 사람만 적는다."""
    saved = game.progress.tournament
    stage, plates = _Layer(), _Layer()
    stage.dim(VERSUS_ALPHA)
    for index in (2, 1, 0):                                      # 뒤에서 앞으로(맨 앞이 첫째)
        mine, theirs = saved.team[index], saved.opponent[index]
        stage.figure(56 - index * 17, 97, mine, "idle", _looped(game, mine, "idle", IDLE_TICKS, index * 3), 1)
        if index < saved.beaten:
            stage.figure(168 + index * 17, 97, theirs, "exhausted", _resting(game, theirs), -1)
        else:
            stage.figure(168 + index * 17, 97, theirs, "idle", _looped(game, theirs, "idle", IDLE_TICKS, index * 3), -1)
    name = game.stage_name(saved)
    plates.centered_panel(3, max(76, text_width(name, 9) + 16), 18)
    plates.text(MIDDLE, 6, name, 9, color=GOLD)
    plates.text(MIDDLE, 44, labels.VERSUS, 18, color=GOLD)
    rivals = labels.RIVALS_LEFT if saved.beaten else labels.THEIR_TEAM
    for x, team, caption in ((4, saved.team, labels.OUR_TEAM), (122, saved.remaining, rivals)):
        plates.panel(x, 104, 98, 19)
        plates.text(x + 49, 106, caption, 4, color=GOLD)
        plates.text(x + 49, 113, _names(game, team), 5)
    return stage.done(), plates.done()


# ── 결과·우승 ──
def _result(game) -> tuple:
    me, them = (fighter.character.id for fighter in game.bout.match.fighters)
    won, drawn = game.result == "win", game.result == "draw"
    mine, theirs = ("win", "exhausted") if won else ("exhausted", "exhausted") if drawn else ("exhausted", "win")
    scene, panel = _Layer(), _Layer()
    scene.figure(96, GROUND_Y, me, mine, _pose(game, me, mine), 1)
    scene.figure(132, GROUND_Y, them, theirs, _pose(game, them, theirs), -1)
    panel.dim(RESULT_ALPHA)
    saved = game.progress.tournament
    if won:
        panel.panel(50, 4, 124, 56)
        panel.text(MIDDLE, 7, TEXT_WIN, 14, color=GOLD)
        panel.text(MIDDLE, 26, f"{labels.stage_name(saved.stage - 1, False)} {labels.CLEARED}", 6)
        panel.text(MIDDLE, 36, f"{labels.NEXT_OPPONENT}: {_names(game, saved.opponent)}", 5, bold=False)
        panel.text(MIDDLE, 47, labels.RESULT_NEXT, 6, color=GOLD)
        return scene.done(), panel.done()
    rival = game.edition.characters[saved.opponent[0]].short_name
    left = [f"{labels.RIVALS_LEFT}: {_names(game, saved.remaining)}"] if saved.beaten else []   # 다시 겨룰 상대
    panel.panel(56, 3, 112, 64 + 8 * len(left))
    panel.text(MIDDLE, 6, TEXT_DRAW if drawn else TEXT_LOSE, 14)
    panel.text(MIDDLE, 25, f"{game.stage_name(saved)} · {rival} {labels.DREW_WITH if drawn else labels.LOST_TO}",
               5, bold=False)
    for line in left:
        panel.text(MIDDLE, 33, line, 5, bold=False, color=GOLD)
    for index, line in enumerate(game.menu_labels()):
        here = index == game.menu_index
        panel.text(MIDDLE, 35 + 8 * len(left) + index * 9, f"▶ {line}" if here else line, 6,
                   color=GOLD if here else WHITE)
    panel.text(MIDDLE, 114, labels.HINT_MENU, 5)
    return scene.done(), panel.done()


def _champion(game) -> tuple:
    scene, panel = _Layer(), _Layer()
    for x, y in _CONFETTI:
        scene.box(x, y, 2, 2, GOLD)
        scene.box(x - 1, y + 1, 4, 1, GOLD)
    for index, ident in enumerate(game.champion_team):
        scene.figure(80 + index * 32, GROUND_Y, ident, "win", _looped(game, ident, "win", WIN_TICKS, index * 3),
                     -1 if index == 2 else 1)
    panel.panel(52, 6, 120, 34)
    panel.text(MIDDLE, 8, labels.CHAMPION, 15, color=GOLD)
    panel.text(MIDDLE, 28, f"{labels.SUBTITLE} {game.edition.year}", 5)
    panel.text(MIDDLE, 114, labels.TO_TITLE, 5)
    return scene.done(), panel.done()


# ── 안내 ──
def _notice(game) -> tuple:
    layer = _Layer()
    layer.dim(NOTICE_ALPHA)
    lines = _sentences(game.notice)
    px = 6 if all(text_width(line, 6) <= 196 for line in lines) else 5
    height = 16 + 12 * len(lines)
    top = (VIEW_H - height) // 2
    layer.panel(12, top, VIEW_W - 24, height)
    for index, line in enumerate(lines):
        layer.text(MIDDLE, top + 8 + index * 12, line, px)
    return (layer.done(),)


# ── 멈춤 메뉴·기술표(장면 위) ──
def _paused(game) -> tuple:
    layer = _Layer()
    layer.dim(PAUSE_ALPHA)
    layer.text(MIDDLE, 26, labels.MENU_TITLE, 12, outline=None)
    lines = game.menu_labels()
    # 네 줄까지는 A안 자리(48부터 14 간격). 연습 방은 무대 줄이 더해져 다섯 줄이라 42부터 안내 줄(104) 위에 들게 좁힌다
    top, step = (48, 14) if len(lines) <= 4 else (42, min(14, (104 - 11 - 42) // (len(lines) - 1)))
    for index, line in enumerate(lines):
        here = index == game.menu_index
        layer.text(MIDDLE, top + index * step, f"▶ {line}" if here else line, 9, color=GOLD if here else WHITE,
                   outline=None)
    layer.text(MIDDLE, 104, labels.MENU_HINT, 6, bold=False, outline=None)
    return (layer.done(),)


def _movelist(game) -> tuple:
    me = game.match.fighters[0].character
    layer = _Layer()
    layer.dim(PAUSE_ALPHA)
    layer.text(MIDDLE, 5, f"{labels.MENU_MOVES} · {me.short_name} {labels.MOVES_FACING}", 8, color=GOLD, outline=None)
    for index, line in enumerate(game.move_list_lines()):
        layer.text(14, 17 + index * 8, line, 7, "left", bold=False, outline=None)
    layer.text(MIDDLE, 114, labels.MOVES_HINT, 6, bold=False, outline=None)
    return (layer.done(),)


_SCREENS = {"title": _title, "confirm_new": _confirm_new, "pick": _pick, "versus": _versus, "result": _result,
            "champion": _champion, "notice": _notice, "paused": _paused, "movelist": _movelist}

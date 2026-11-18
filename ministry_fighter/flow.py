"""화면 흐름(설계 3절): 제목 → 팀 짜기 → 대진 소개 → 3대3 겨루기 → 결과 → … → 우승. Qt·시계·파일을 쓰지 않는다.

앱 창과 브라우저 확인판이 같은 Game을 쓴다. 창은 키 누름·뗌(동작 이름)과 틱만 넘기고 파일 쓰기는 save 함수에 맡긴다.

- 화면이 바뀌면 누르고 있던 키를 잊는다: 싸우며 누르고 있던 키는 다음 화면의 입력이 아니고(화면은 새로 누른 키만
  받는다), 앞 화면에서 누르고 있던 키는 다음 겨루기에 남지 않는다.
- 결과·우승 화면은 RESULT_DELAY틱 동안, 대진 소개는 SKIP_AFTER틱 동안 단추를 받지 않는다(마지막 타격에 이어
  누른 단추가 다음 화면을 건너뛰지 않게).
- 저장은 바뀐 것이 있을 때만 save를 부른다. 실패하면 게임은 이어지고 다음 저장 시점에 다시 부른다.
- 팀 안의 사람은 자리 번호로 가른다(같은 캐릭터가 둘 든 팀이 있다).
- 멈춤 메뉴는 Esc로 멈춘 동안 누르고 있던 방향을 계속하기에서 이어 준다. 창이 초점을 잃으면 모두 잊는다.
- 연습 방은 끝나지 않는 판(match practice)과 연습 상대(controllers.Dummy)다. 자유 대전(free_match)은 개발
  미리보기 전용 1대1이다(배포 창은 늘 제목에서 시작한다).
- 엔딩(엔딩 설계 7절): 보스 회전이 있는 대회를 우승하면 우승 화면 앞에 엔딩(약 65초)이 나온다. 본 엔딩(주장)은 겨루기가
  정해진 틱에 저장한다. 건너뛰기는 Esc만, ENDING_SKIP_GUARD틱부터다(마지막 타격의 공격 키로 넘어가지 않게). 보스가 처음
  열리면 알림(unlock_notice)을 저장해 두고 우승 화면 다음, 또는 다음 오프닝 다음에 한 번 보인다.
"""
from dataclasses import dataclass, field, replace
import logging

from ministry_fighter import evolution, inputs, labels, progress as progress_store, tournament
from ministry_fighter.controllers import KINDS, Dummy, make_opponent
from ministry_fighter.cpu import LEVELS, Cpu, SecretDice
from ministry_fighter.match import Match
from ministry_fighter.progress import Progress
from ministry_fighter.team import TEAM_SIZE, TeamBout

_logger = logging.getLogger("app_error")

VERSUS_TICKS = 180      # 대진 소개(3초) 뒤 겨루기가 시작된다
SKIP_AFTER = 30         # 대진 소개를 Z로 건너뛸 수 있게 되는 틱
RESULT_DELAY = 45       # 결과·우승 화면이 단추를 받기 시작하는 틱
AGAIN_DELAY = 45        # 자유 대전: 판이 끝난 뒤 이만큼(틱) 지나야 Z로 다시 시작한다
PICK_COLUMNS = 5        # 선택판의 열 수(위아래로 옮기면 이만큼 간다)
GALLERY_CELLS = 20      # 엔딩 모음 칸 수(5×4, 스무 부처)
SKIP_GUARD = 10         # 오프닝·진화 장면이 시작된 뒤 이만큼(틱) 지나야 건너뛰기를 받는다(앞 화면의 키로 건너뛰지 않게)
IDLE_REPLAY = 3600      # 제목 화면에서 키 없이 이만큼(틱, 60초) 지나면 오프닝을 다시 튼다(오프닝 설계 7.3)
ENDING_SKIP_GUARD = 60  # 엔딩은 이만큼(틱) 지나야 Esc로 건너뛴다
SKIP_HINT_TICKS = 120   # 엔딩에서 Esc 아닌 키를 누르면 이만큼(틱) 'Esc: 건너뛰기'를 보인다
TITLE_GUARD_TICKS = 12  # 다른 화면에서 제목으로 오면 이만큼(틱) 확인 키를 버린다(빨리 두 번 눌러 새 대회로 들어가지 않게)
HINT_AFTER = 2          # 보통·어려움에서 같은 보스 회전에 이만큼 지면(비기면) 결과 화면에 난이도 낮추기를 권한다(2026-11-17)
_CONFIRM = ("main_light", "confirm")
_BACK = ("main_heavy", "menu")
_DIRECTIONS = ("up", "down", "left", "right")
_FIGHTING = ("fight", "paused", "movelist")


def _grid_move(cursor: int, size: int, action: str) -> int:
    """PICK_COLUMNS열 칸에서: 좌우는 한 칸씩(끝에서 반대쪽 끝으로 돈다), 위아래는 한 줄씩(그 칸이 없으면 그대로)."""
    if action in ("left", "right"):
        return (cursor + (1 if action == "right" else -1)) % size
    if action in ("up", "down"):
        target = cursor + (PICK_COLUMNS if action == "down" else -PICK_COLUMNS)
        if 0 <= target < size:
            return target
    return cursor


@dataclass
class Pick:
    """선택판: 팀 짜기(캐릭터 셋)·순서 바꾸기(내 팀 세 자리)·연습(캐릭터 하나)."""
    purpose: str                 # "team"·"order"·"practice"
    entries: tuple               # 칸마다 캐릭터 식별자
    count: int                   # 고를 수
    consume: bool                # 고른 칸을 다시 고를 수 없다
    cursor: int = 0
    chosen: list = field(default_factory=list)       # 고른 칸 번호(고른 순서)

    @property
    def full(self) -> bool:
        return len(self.chosen) >= self.count

    def move(self, action: str) -> None:
        last = len(self.entries) - 1
        if self.purpose == "home" and action == "down" and self.cursor < last <= self.cursor + PICK_COLUMNS:
            self.cursor = last                   # 우리 기관 고르기: 마지막 줄 어디서든 아래로 가면 맨 아래 `고르지 않음`
            return
        self.cursor = _grid_move(self.cursor, len(self.entries), action)

    def add(self) -> None:
        if not self.full and not (self.consume and self.cursor in self.chosen):
            self.chosen.append(self.cursor)


class Game:
    def __init__(self, edition, progress: Progress | None = None, *, dice=None, save=None,
                 notice: str | None = None, on_fresh=None, autoplay=None, opening=None, play_opening: bool = False,
                 ending=None):
        """edition이 None이면(자료를 읽지 못한 창) notice가 있어야 하고 그 화면에 머문다.

        save(data) -> bool은 progress.to_dict 내용을 쓴다(없으면 저장하지 않는다). on_fresh() -> bool은 읽지 못한 저장을
        옮기고 새로 시작해도 되는가. autoplay는 개발 도구·시험용 조종기로, 있으면 대전에서 내 쪽 입력을 낸다.
        opening은 오프닝 자료(opening.Opening, 없으면 None)이고, play_opening이면 창이 보일 때(show) 오프닝 규칙을
        쓴다(오프닝 설계 7절). play_opening이 거짓이면 지금과 똑같다(시험·개발 미리보기의 title·match 시작).
        ending은 엔딩 자료(ending.Ending, 없으면 None: 우승하면 바로 우승 화면)다.
        """
        if edition is None and notice is None:
            raise ValueError("게임 자료가 없으면 안내 글이 있어야 합니다")
        self.edition = edition
        self.progress = progress if progress is not None else Progress()
        self._dice = dice if dice is not None else SecretDice()
        self._save, self._on_fresh, self._autoplay = save, on_fresh, autoplay
        self._saved = self._content()            # 저장돼 있다고 보는 내용(읽은 저장, 또는 아직 쓸 것이 없는 새 진행)
        self.notice = notice
        self.keys = inputs.KeyState()
        self.mode = "notice" if notice is not None else "title"
        self.kind: str | None = None             # 지금 하고 있는 것: "tour"·"practice"·"free"·None
        self.bout: TeamBout | None = None
        self.opponent = None                     # 오른쪽 조종기
        self.pick: Pick | None = None
        self.menu_index = 0
        self.clock = 0                           # 지금 화면이 된 뒤의 틱
        self.result: str | None = None           # 마지막 겨루기 결과 "win"·"loss"·"draw"
        self.champion_team: tuple | None = None  # 방금 우승한 팀(우승 화면이 그린다. 대회는 비운 뒤다)
        self.last_frame = inputs.InputFrame()    # 이번 틱 내 입력
        self._single: Match | None = None        # 연습 방·자유 대전의 판(대회는 bout.match)
        self._free: tuple | None = None          # 자유 대전 (왼쪽, 오른쪽, 상대 조종기 종류)
        self._free_level = "normal"              # 자유 대전 컴퓨터 난이도(저장하지 않는다)
        self._over = 0                           # 자유 대전: 판이 끝난 뒤 지난 틱
        self._held: dict = {}                    # 지금 누르고 있는 키(누른 순서). 멈춤에서 돌아올 때 방향을 잇는다
        self._after_bout: str | None = None      # 정해진 겨루기가 끝난 뒤 갈 화면(정해지기 전에는 None)
        self._practice_arena: str | None = None  # 연습 방 무대(멈춤 메뉴에서 바꾼다)
        self._free_arena: str | None = None      # 자유 대전 무대
        self._bout_arena: str | None = None      # 지금 겨루기의 무대(겨루기가 정해진 뒤 2초 동안에도 그대로)
        self.opening = opening if edition is not None else None
        self._play_opening = play_opening
        self._fresh_show = True                  # 다음 show가 '숨김 뒤 처음 보이는 것'인가(맨 처음 포함)
        self._motion = True                      # 마지막 show의 Windows '애니메이션 효과'
        self._idle = 0                           # 제목 화면에서 키 없이 지난 틱
        self.ending = ending if edition is not None else None
        self.ending_captain: str | None = None   # 지금(마지막으로) 튼 엔딩의 주장
        self._hint_until = 0                     # 엔딩에서 이 틱 전까지 건너뛰기 안내를 보인다
        self._replay = False                     # 지금 엔딩은 엔딩 모음에서 다시 보는 것(끝나면 엔딩 모음으로)
        self.gallery_cursor = 0                  # 엔딩 모음의 커서(칸 번호)
        self.evolving: str | None = None         # 진화 장면(mode evolve)의 보스. 다른 화면에서는 None
        self.boss_losses = 0                     # 지금 보스 회전에서 진(비긴) 수. 메모리 전용(창을 다시 열면 0)
        self._home_then_team = False             # 우리 기관을 정한 뒤 팀 짜기로 갈까(새 대회에서 물었을 때)
        self._title_guard = 0                    # 제목이 확인 키를 받기 시작하는 틱(처음 연 제목은 0)

    # ── 보기 ──
    @property
    def match(self):
        return self.bout.match if self.bout is not None else self._single

    @property
    def arena(self) -> str | None:
        """지금 판의 무대 식별자(무대 설계 9절): 대회는 회전의 무대, 연습 방·자유 대전은 고른 무대. 그 밖은 None."""
        if self.edition is None:
            return None
        if self.kind == "tour":
            if self._bout_arena is not None:             # 정해진 겨루기는 대회를 바로 다음 회전으로 저장한다
                return self._bout_arena
            if self.progress.tournament is not None:
                return tournament.arena_of(self.progress.tournament, self.edition.regular_arenas,
                                           self.edition.final_arena)
            return None
        if self.kind == "practice":
            return self._practice_arena
        if self.kind == "free":
            return self._free_arena
        return None

    def _first_arena(self) -> str | None:
        """연습 방·자유 대전의 처음 무대: 메뉴 무대, 없으면 첫 regular 무대."""
        cycle = self._arena_cycle()
        return self.edition.menu_arena if self.edition.menu_arena in cycle else (cycle[0] if cycle else None)

    def _arena_cycle(self) -> tuple:
        """연습 방에서 무대를 바꾸는 차례: regular 다음 결승 무대(겹치지 않게, 자료가 있는 것만)."""
        order = [*self.edition.regular_arenas, self.edition.final_arena, self.edition.menu_arena]
        return tuple(ident for ident in dict.fromkeys(order) if ident is not None and ident in self.edition.arenas)

    @property
    def animating(self) -> bool:
        return self.mode not in ("paused", "movelist", "notice")

    def menu_labels(self) -> list:
        if self.mode == "paused":
            if self.kind == "tour":
                middle, last = [self._level_line()], labels.MENU_QUIT
            elif self.kind == "practice":
                middle, last = [f"{labels.MENU_DUMMY} {labels.DUMMY_NAMES[self.opponent.kind]}"], labels.MENU_TO_TITLE
                if self._practice_arena is not None:
                    middle.append(f"{labels.MENU_ARENA} {self.edition.arenas[self._practice_arena].name}")
            else:
                cpu = isinstance(self.opponent, Cpu)
                middle, last = [self._level_line(self._free_level)] if cpu else [], labels.MENU_RESTART
            return [labels.MENU_RESUME, labels.MENU_MOVES, *middle, self._music_line(), last]
        if self.mode == "title":
            return self.title_lines()
        if self.mode == "confirm_new":
            return [labels.ASK_NO, labels.ASK_YES]
        if self.mode == "result" and self.result != "win":
            lower = self.easier_level()
            easier = [f"{labels.RESULT_EASIER} · {labels.LEVEL_NAMES[lower]}"] if lower is not None else []
            return [labels.RESULT_RETRY, *easier, labels.RESULT_REORDER, labels.RESULT_QUIT]
        return []

    def title_lines(self) -> list:
        """제목 메뉴의 줄(대회가 있으면 '이어 하기 · <대진 이름>'이 맨 위, 엔딩 자료가 있으면 `연습` 다음에 엔딩 모음).
        묻는 화면도 이 줄 위에 그린다."""
        lines = [labels.TITLE_NEW, labels.TITLE_PRACTICE, *([labels.TITLE_ENDINGS] if self.ending else []),
                 self._home_line(), self._level_line()]
        saved = self.progress.tournament
        if saved is not None:
            lines.insert(0, f"{labels.TITLE_CONTINUE} · {self.stage_name(saved)}")
        return lines

    def gallery_entries(self) -> tuple:
        """엔딩 모음의 스무 칸: 명단 차례의 식별자, 남은 칸은 None(아직 명단에 없는 부처)."""
        roster = tuple(self.edition.characters)[:GALLERY_CELLS]
        return roster + (None,) * (GALLERY_CELLS - len(roster))

    def seen_endings(self) -> tuple:
        """저장의 본 엔딩 가운데 지금 명단·엔딩 자료에 있는 것(본 차례)."""
        if self.ending is None:
            return ()
        return tuple(ident for ident in self.progress.endings
                     if ident in self.edition.characters and ident in self.ending.captains)

    def stage_name(self, saved: tournament.Tournament) -> str:
        return labels.stage_name(saved.stage)

    def hud_marks(self) -> tuple | None:
        """겨루기 중이면 양쪽 자리마다 아직 나갈 수 있는가(상태 표시의 팀 표)."""
        if self.kind == "tour" and self.bout is not None and self.mode in _FIGHTING:
            return self.bout.marks(0), self.bout.marks(1)
        return None

    def _home_line(self) -> str:
        home = self.progress.home
        if home is None:
            name = labels.HOME_UNSET
        elif home in self.edition.characters:
            name = self.edition.characters[home].short_name
        else:
            name = labels.HOME_NONE_NAME
        return f"{labels.TITLE_HOME} · {name}"

    def _home_cursor(self, entries: tuple) -> int:
        """선택판에서 커서가 먼저 놓이는 칸: 우리 기관 칸(없으면 첫 칸)."""
        home = self.progress.home
        return entries.index(home) if home is not None and home in entries else 0

    def easier_level(self) -> str | None:
        """보스 회전에서 보통 이상으로 HINT_AFTER번 이상 졌으면(비김 포함) 한 단계 아래 난이도, 아니면 None."""
        saved = self.progress.tournament
        if saved is None or not saved.is_boss or self.boss_losses < HINT_AFTER:
            return None
        order = list(LEVELS)
        index = order.index(self.progress.level)
        return order[index - 1] if index > 0 else None

    def _music_line(self) -> str:
        return f"{labels.MENU_MUSIC} {labels.MUSIC_STATES[self.progress.music]}"

    def toggle_music(self) -> None:
        """음악 켬·끔을 바꾸고 저장한다(M 키·멈춤 메뉴, 음악 설계 8절). 소리는 창이 progress.music을 보고 낸다."""
        self.progress = replace(self.progress, music=not self.progress.music)
        self.save_now()

    def _level_line(self, level: str | None = None) -> str:
        return f"{labels.MENU_LEVEL} {labels.LEVEL_NAMES[level or self.progress.level]}"

    @property
    def skip_hint(self) -> bool:
        """엔딩에서 Esc 아닌 키를 누른 뒤 SKIP_HINT_TICKS틱 동안 참('Esc: 건너뛰기')."""
        return self.mode == "ending" and self.clock < self._hint_until

    @property
    def motion(self) -> bool:
        """마지막 show의 Windows '애니메이션 효과'(끄면 진화 장면은 멈춘 화면)."""
        return self._motion

    def move_list_lines(self) -> list:
        """지금 화면에 나와 있는 내 사람의 기술표."""
        match = self.match
        return labels.move_list_lines(match.fighters[0].character) if match is not None else []

    # ── 창이 보이고 숨기 ──
    def show(self, motion: bool) -> None:
        """창이 보였다(오프닝 설계 7.1). 숨김 뒤 처음 보이면(맨 처음 포함) 오프닝(움직임 끔·자료 없음이면 제목)이다.
        숨길 때 겨루던 창(hidden이 기억하지 않은 창)과 이미 보이는 창은 그대로 둔다."""
        self._motion = motion
        if not (self._play_opening and self._fresh_show):
            return
        self._fresh_show = False
        if self.opening is not None and motion:
            self._start_opening()
        else:
            self._end_opening()                  # 오프닝 없이: 남은 안내가 있으면 안내, 아니면 제목

    def hidden(self) -> None:
        """창이 숨겨졌다(닫기·잠금·트레이). 겨루던 중(멈춤·기술표 포함)이 아니면 다음 show에 오프닝부터."""
        if self._play_opening and self.mode not in _FIGHTING:
            self._fresh_show = True

    def click(self) -> None:
        """게임 화면을 눌렀다: 오프닝에서만 건너뛴다."""
        if self.mode == "opening" and self.clock >= SKIP_GUARD:
            self._end_opening()

    def _start_opening(self) -> None:
        self.kind, self.bout, self.opponent, self.pick, self._single = None, None, None, None, None
        self._go("opening")

    def _end_opening(self) -> None:
        """오프닝이 끝났다: 안내가 남았으면 안내, 보스 열림 알림이 남았으면 알림, 아니면 제목."""
        if self.notice is not None:
            self._go("notice")
        elif self.progress.unlock_notice:
            self.kind, self.bout, self.opponent, self.pick, self._single = None, None, None, None, None
            self._go("unlocked")
        else:
            self._title()

    # ── 입력 ──
    def key_down(self, action: str) -> None:
        if action == "music":                    # M: 어느 화면에서나 음악만 켜고 끈다(누름으로 남기지 않는다)
            self.toggle_music()
            return
        self._held.pop(action, None)
        self._held[action] = None
        self._idle = 0
        handler = getattr(self, f"_key_{self.mode}", None)
        if handler is not None:
            handler(action)

    def key_up(self, action: str) -> None:
        self._held.pop(action, None)
        if action in inputs.KEYS:
            self.keys.release(action)

    def lose_focus(self) -> None:
        """창이 초점을 잃었다: 누른 키를 모두 잊는다(그새 뗀 키가 오지 않는다). 겨루는 중이면 멈춘다.

        대회는 판 사이 2초에도 멈춘다(다시 보이면 멈춤 메뉴). 1대1은 판이 끝난 뒤 멈추지 않는다.
        """
        self._held.clear()
        self.keys.clear()
        if self.mode == "fight" and self.match is not None and (self.kind == "tour" or self.match.phase != "over"):
            self._go("paused")

    def _menu_key(self, action: str) -> str | None:
        """위아래로 줄을 옮긴다. 확인이면 고른 줄을 돌려준다."""
        lines = self.menu_labels()
        if not lines:
            return None
        if action in ("up", "down"):
            self.menu_index = (self.menu_index + (1 if action == "down" else -1)) % len(lines)
        elif action in _CONFIRM:
            return lines[self.menu_index]
        return None

    def _key_opening(self, action: str) -> None:
        if self.clock >= SKIP_GUARD:
            self._end_opening()                  # 누른 키는 다음 화면에 넘기지 않는다(_go가 잊는다)

    def _key_ending(self, action: str) -> None:
        if action == "menu":
            if self.clock >= ENDING_SKIP_GUARD:
                self._after_ending()
        else:
            self._hint_until = self.clock + SKIP_HINT_TICKS

    def _key_endings(self, action: str) -> None:
        entries = self.gallery_entries()
        if action in _DIRECTIONS:
            self.gallery_cursor = _grid_move(self.gallery_cursor, len(entries), action)
        elif action in _CONFIRM:
            ident = entries[self.gallery_cursor]
            if ident in self.seen_endings():                     # 못 본 칸·빈 칸은 아무 일 없음
                self.ending_captain, self._replay = ident, True
                self._go("ending")
        elif action in _BACK:
            self._title()

    def _key_evolve(self, action: str) -> None:
        if self.clock >= SKIP_GUARD:
            self._versus()                       # 누른 키는 대진 소개에 넘기지 않는다(_go가 잊는다)

    def _key_title(self, action: str) -> None:
        if action in _CONFIRM and self.clock < self._title_guard:
            return
        line = self._menu_key(action)
        if line is None:
            return
        if line.startswith(labels.TITLE_CONTINUE):
            self._versus()
        elif line == labels.TITLE_NEW:
            if self.progress.tournament is not None:
                self._go("confirm_new")
            else:
                self._pick_team()
        elif line == labels.TITLE_ENDINGS:
            self._go("endings")
        elif line == labels.TITLE_PRACTICE:
            bosses = tuple(self.edition.bosses) if self.progress.bosses_open else ()    # 열린 보스는 연습에서만
            entries = tuple(self.edition.characters) + bosses
            self.pick = Pick("practice", entries, 1, False, cursor=self._home_cursor(entries))
            self._go("pick")
        elif line.startswith(labels.TITLE_HOME):
            self._pick_home(then_team=False)
        elif line.startswith(labels.MENU_LEVEL):
            self._next_level()

    def _key_confirm_new(self, action: str) -> None:
        if action in _DIRECTIONS:
            self.menu_index = 1 - self.menu_index
        elif action in _CONFIRM and self.menu_index == 1:
            self._pick_team()                    # 지금 대회는 새 팀을 확정할 때 바뀐다(그 전에 나가면 그대로)
        elif action in _CONFIRM or action in _BACK:
            self._go("title")

    def _key_pick(self, action: str) -> None:
        pick = self.pick
        if pick.purpose == "home" and action in _CONFIRM:          # 한 번 누르면 정한다
            pick.chosen = [pick.cursor]
            self._picked(pick)
            return
        if action in _DIRECTIONS:
            pick.move(action)
        elif action in _CONFIRM:
            if pick.full:
                self._picked(pick)
            else:
                pick.add()
        elif action in _BACK:
            if pick.chosen:
                pick.chosen.pop()
            elif pick.purpose == "order":           # '순서 바꾸기' 줄로 돌아온다(난이도 낮추기 줄이 끼면 자리가 밀린다)
                self._go("result", clock=RESULT_DELAY)
                self.menu_index = self.menu_labels().index(labels.RESULT_REORDER)
            else:
                self._title()

    def _key_versus(self, action: str) -> None:
        if action in _CONFIRM and self.clock >= SKIP_AFTER:
            self._fight()

    def _key_fight(self, action: str) -> None:
        if action == "menu":
            self._go("paused")                   # 누르고 있던 방향은 _held에 남아 계속하기에서 이어진다
        elif self.kind == "free" and self.match.phase == "over":
            if action in _CONFIRM and self._over >= AGAIN_DELAY:
                self.restart()
        elif action in inputs.KEYS:
            self.keys.press(action)

    def _key_paused(self, action: str) -> None:
        line = self._menu_key(action)
        if line is None:
            if action in _BACK:
                self._resume()
            return
        if line == labels.MENU_RESUME:
            self._resume()
        elif line == labels.MENU_MOVES:
            self.mode = "movelist"
        elif line.startswith(labels.MENU_LEVEL):
            self._next_level()
        elif line.startswith(labels.MENU_MUSIC):
            self.toggle_music()
        elif line.startswith(labels.MENU_DUMMY):
            self.opponent = Dummy(KINDS[(KINDS.index(self.opponent.kind) + 1) % len(KINDS)])
        elif line.startswith(labels.MENU_ARENA):
            cycle = self._arena_cycle()                  # 판은 그대로 두고 무대만 바꾼다
            self._practice_arena = cycle[(cycle.index(self._practice_arena) + 1) % len(cycle)]
        elif line in (labels.MENU_QUIT, labels.MENU_TO_TITLE):
            self._title()                        # 대회는 그대로 남는다(다음에 그 상대 팀의 남은 사람부터)
        elif line == labels.MENU_RESTART:
            self.restart()

    def _key_movelist(self, action: str) -> None:
        if action in _CONFIRM or action in _BACK:
            self.mode = "paused"

    def _resume(self) -> None:
        """멈춘 동안 계속 누르고 있던 방향키를 이어 간다(단추는 다시 눌러야 한다)."""
        self._go("fight")
        for action in self._held:
            if action in _DIRECTIONS:
                self.keys.press(action)

    def _key_result(self, action: str) -> None:
        if self.clock < RESULT_DELAY:
            return
        if self.result == "win":
            if action in _CONFIRM:
                self._next_round()
            return
        line = self._menu_key(action)
        if line == labels.RESULT_RETRY:
            self._versus()
        elif line is not None and line.startswith(labels.RESULT_EASIER):
            self.progress = replace(self.progress, level=self.easier_level())
            self.boss_losses = 0
            self.save_now()
            self._versus()
        elif line == labels.RESULT_REORDER:
            self.pick = Pick("order", tuple(self.progress.tournament.team), TEAM_SIZE, True)
            self._go("pick")
        elif line == labels.RESULT_QUIT:
            self._title()

    def _key_champion(self, action: str) -> None:
        if action in _CONFIRM and self.clock >= RESULT_DELAY:
            if self.progress.unlock_notice:
                self._go("unlocked")
            else:
                self._title()

    def _key_unlocked(self, action: str) -> None:
        if action in _CONFIRM and self.clock >= RESULT_DELAY:
            self.progress = replace(self.progress, unlock_notice=False)
            self.save_now()
            self._title()

    def _key_notice(self, action: str) -> None:
        if action not in _CONFIRM or self._on_fresh is None or self.edition is None:
            return
        if self._on_fresh():
            self.progress, self.notice, self._on_fresh = Progress(music=self.progress.music), None, None   # 끈 음악은 그대로
            self._saved = self._content()
            self._title()
        else:
            self.notice, self._on_fresh = labels.NOTICE_KEEP_FAILED, None

    # ── 시간 ──
    def tick(self) -> None:
        if not self.animating:
            return
        self.clock += 1
        if self.mode == "opening":
            if self.clock >= self.opening.length:
                self._end_opening()
        elif self.mode == "title":
            self._idle += 1
            if self._idle >= IDLE_REPLAY and self._play_opening and self.opening is not None and self._motion:
                self._start_opening()
        elif self.mode == "evolve":
            if self.clock >= (evolution.LENGTH if self._motion else evolution.STILL):
                self._versus()
        elif self.mode == "ending":
            if self.clock >= self.ending.length:
                self._after_ending()
        elif self.mode == "versus" and self.clock >= VERSUS_TICKS:
            self._fight()
        elif self.mode == "fight" and self.bout is not None:
            self._step_bout()
        elif self.mode == "fight":
            self._step_single()

    def _my_frame(self, match: Match) -> inputs.InputFrame:
        if self._autoplay is not None:
            frame = self._autoplay.frame(match, 0)
        else:
            frame = self.keys.frame(match.facing_next(0))
        self.last_frame = frame
        return frame

    def _step_bout(self) -> None:
        match = self.bout.match
        self.bout.step(self._my_frame(match), self.opponent.frame(match, 1))
        if self.bout.decided is not None and self._after_bout is None:
            self._settle(self.bout.decided)          # 정해진 틱에 대회에 넣고 저장한다(판 사이 2초에 닫아도 남게)
        if self.bout.finished:
            self._go(self._after_bout)

    def _step_single(self) -> None:
        match = self._single
        match.step(self._my_frame(match), self.opponent.frame(match, 1))
        if match.phase == "over":
            self._over += 1

    # ── 화면 옮기기 ──
    def _go(self, mode: str, *, clock: int = 0, menu_index: int = 0) -> None:
        self.keys.clear()
        self.mode, self.clock, self.menu_index = mode, clock, menu_index
        self._idle = 0
        self._hint_until = 0                     # 시계가 0부터 다시 돈다: 앞 엔딩의 안내를 다음 엔딩에 남기지 않는다
        if mode != "evolve":
            self.evolving = None

    def _title(self) -> None:
        self.kind, self.bout, self.opponent, self.pick, self._single = None, None, None, None, None
        self._title_guard = TITLE_GUARD_TICKS
        self._go("title")

    def _pick_team(self) -> None:
        if self.progress.home is None:           # 처음 새 대회: 팀 짜기 앞에 우리 기관을 한 번 묻는다(설계 3절 2번)
            self._pick_home(then_team=True)
            return
        roster = tuple(self.edition.characters)
        self.pick = Pick("team", roster, TEAM_SIZE, not tournament.repeats_allowed(roster),
                         cursor=self._home_cursor(roster))
        self._go("pick")

    def _pick_home(self, *, then_team: bool) -> None:
        entries = tuple(self.edition.characters) + (progress_store.HOME_NONE,)
        self._home_then_team = then_team
        self.pick = Pick("home", entries, 1, False, cursor=self._home_cursor(entries))
        self._go("pick")

    def _picked(self, pick: Pick) -> None:
        if pick.purpose == "home":
            self.progress = replace(self.progress, home=pick.entries[pick.chosen[0]])
            self.save_now()
            if self._home_then_team:
                self._pick_team()
            else:
                self._title()
                self.menu_index = self.title_lines().index(self._home_line())
            return
        if pick.purpose == "practice":
            self._practice(pick.entries[pick.chosen[0]])
            return
        if pick.purpose == "team":
            team = tuple(pick.entries[index] for index in pick.chosen)
            fresh = tournament.new_tournament(tuple(self.edition.characters), team, self._dice,
                                              bosses=tuple(self.edition.bosses), arenas=self.edition.regular_arenas,
                                              boss_arena=self.edition.final_arena)
            self.progress = replace(self.progress, tournament=fresh)
            self.boss_losses = 0
        else:
            self.progress = replace(self.progress, tournament=self.progress.tournament.reordered(tuple(pick.chosen)))
        self.save_now()
        self._versus()

    def _after_ending(self) -> None:
        """엔딩이 끝났거나 건너뛰었다: 엔딩 모음에서 본 것이면 엔딩 모음(커서 그대로), 아니면 우승 화면."""
        if self._replay:
            self._replay = False
            self._go("endings")
        else:
            self._go("champion")

    def _next_round(self) -> None:
        """이긴 결과 화면 다음: 보스 회전에 막 들어섰으면 진화 장면, 아니면 대진 소개(진화 보스 설계 8절). 보스에게 진 뒤
        다시 겨루거나 저장에서 이어 하면 진화 장면 없이 대진 소개다(_versus를 바로 부른다)."""
        saved = self.progress.tournament
        if saved.is_boss:
            self.kind, self.bout, self.opponent, self.pick, self._single = "tour", None, None, None, None
            self._bout_arena = None
            self._go("evolve")
            self.evolving = saved.opponent[0]
        else:
            self._versus()

    def _versus(self) -> None:
        self.kind, self.bout, self.opponent, self.pick, self._single = "tour", None, None, None, None
        self._bout_arena = None
        self._go("versus")

    def _practice(self, ident: str) -> None:
        """같은 캐릭터가 가만히 선 연습 방."""
        character = self.edition.fighters[ident]
        self.kind, self.bout, self.pick = "practice", None, None
        self._single = Match(character, character, practice=True)
        self.opponent = Dummy("stand")
        self._practice_arena = self._first_arena()
        self._go("fight")

    def free_match(self, player: str, rival: str, opponent: str = "stand", level: str = "normal",
                   arena: str | None = None) -> None:
        """개발 미리보기 전용 1대1(연습 상대 또는 컴퓨터). 명단에 없는 캐릭터면 안내 화면. arena가 없거나 모르는
        무대면 연습 방과 같은 처음 무대."""
        characters = self.edition.characters if self.edition is not None else {}
        if player not in characters or rival not in characters:
            _logger.error("정부대전 캐릭터가 명단에 없습니다")
            self.kind, self.bout, self._single, self.opponent, self.pick = None, None, None, None, None
            self.notice, self._on_fresh = labels.NOTICE_CONTENT, None
            self._go("notice")
            return
        self._free, self._free_level = (player, rival, opponent), level
        self._free_arena = arena if arena in self.edition.arenas else self._first_arena()
        self.kind = "free"
        self.restart()

    def preview_ending(self, captain: str) -> None:
        """개발 미리보기 전용: 그 주장의 엔딩을 엔딩 모음에서 다시 보듯 튼다(끝나면 엔딩 모음, 본 엔딩으로 적지
        않는다). 엔딩 자료가 없거나 엔딩 주장이 아니면 아무 일 없음."""
        if self.ending is None or captain not in self.ending.captains:
            return
        self.ending_captain, self._replay = captain, True
        self._go("ending")

    def restart(self) -> None:
        """자유 대전을 등장 장면부터 다시(지난 판의 계획을 잇지 않는 새 상대 조종기로)."""
        if self.kind != "free" or self._free is None:
            return
        player, rival, kind = self._free
        characters = self.edition.characters
        self._single = Match(characters[player], characters[rival])
        self.opponent = make_opponent(kind, self._free_level, self._dice)
        self._over = 0
        self._go("fight")

    def _fight(self) -> None:
        saved = self.progress.tournament
        self._bout_arena = tournament.arena_of(saved, self.edition.regular_arenas, self.edition.final_arena)
        # 보스 회전(3:1): 보스는 판을 이겨도 체력을 되찾지 않고, 컴퓨터는 결승 보정을 쓴다(진화 보스 설계 5·7절)
        self.bout = TeamBout(self.edition.fighters, (saved.team, saved.opponent), start=(0, saved.beaten),
                             recover=(True, not saved.is_boss))
        self.opponent = Cpu(self.progress.level, self._dice, final=saved.is_boss)
        self._after_bout = None                      # 겨루기가 정해지면 끝난 뒤 갈 화면("result"·"champion")
        self._go("fight")

    def _settle(self, outcome: str) -> None:
        """정해진 겨루기를 대회에 넣고 저장한다. 화면은 판 사이 2초 뒤(bout.finished)에 바꾼다.

        지거나 비기면 쓰러뜨린 상대를 남긴다(다시 겨룰 때 남은 사람부터, 진 겨루기 이어 하기).
        """
        self.result = {"left": "win", "right": "loss"}.get(outcome, "draw")
        self._after_bout = "result"
        boss_round = self.progress.tournament.is_boss
        self.boss_losses = self.boss_losses + 1 if boss_round and self.result != "win" else 0
        if self.result == "win":
            advanced = self.progress.tournament.won()
            if advanced.finished:
                self.champion_team = advanced.team
                bossed = advanced.stages > tournament.TEAM_STAGES
                # 보스 회전이 있는 대회를 처음 이기면 보스가 열린다(진화 보스 설계 9절, 난이도 무관). 알림은 보일 때까지 남긴다
                if bossed and not self.progress.bosses_open:
                    self.progress = replace(self.progress, bosses_open=True, unlock_notice=True)
                captain = advanced.team[0]
                if bossed and self.ending is not None and captain in self.ending.captains:     # 엔딩 설계 7.1·7.2
                    self.progress = progress_store.with_ending(self.progress, captain)
                    self.ending_captain, self._replay, after = captain, False, "ending"
                else:
                    self.ending_captain, after = None, "champion"
                advanced, self._after_bout = None, after
        else:
            advanced = self.progress.tournament.lost(self.bout.knocked_out(1))
        self.progress = replace(self.progress, tournament=advanced)
        self.save_now()

    def _next_level(self) -> None:
        """쉬움→보통→어려움 차례로. 겨루는 중이면 지금 컴퓨터에 바로 적용한다(결승 보정은 Cpu가 이어 씌운다)."""
        order = list(LEVELS)
        if self.kind == "free":
            self._free_level = order[(order.index(self._free_level) + 1) % len(order)]
            level = self._free_level
        else:
            level = order[(order.index(self.progress.level) + 1) % len(order)]
            self.progress = replace(self.progress, level=level)
        if isinstance(self.opponent, Cpu):
            self.opponent.level = level
        self.save_now()

    # ── 저장 ──
    def _content(self) -> dict | None:
        return None if self.edition is None else progress_store.to_dict(self.progress, self.edition.year)

    def save_now(self) -> bool:
        """바뀐 것이 있으면 save를 부른다. 저장돼 있으면 참(저장 함수가 없으면 거짓).

        안내 화면(읽지 못한 저장·더 새로운 판·잠김·옮기지 못함, 그 앞 오프닝 포함)이 떠 있는 동안은 쓰지 않는다: 사용자가
        새로 시작을 확인하기 전에 쓰면 읽지 못한 저장과 보관본을 덮는다(음악 M 키가 연 길, 최종 검토 C1 2026-11-18)."""
        if self._save is None or self.edition is None:
            return False
        data = self._content()
        if data == self._saved:
            return True
        if self.notice is not None:
            return False
        if not self._save(data):
            return False
        self._saved = data
        return True

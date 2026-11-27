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
- 엔딩(엔딩 설계 7절): 보스 회전이 있는 대회를 우승하면 우승 화면 앞에 엔딩(약 96.5초, 크레딧 중간 2027 예고 21.5초 포함)이 나온다. 본 엔딩(주장)은 겨루기가
  정해진 틱에 저장한다. 건너뛰기는 Esc만, ENDING_SKIP_GUARD틱부터다(마지막 타격의 공격 키로 넘어가지 않게). 보스가 처음
  열리면 알림(unlock_notice)을 저장해 두고 우승 화면 다음, 또는 다음 오프닝 다음에 한 번 보인다.
- 첫판 이야기(4판 대회·첫판 이야기 설계 2026-11-26 6절): 팀 짜기에서 새 대회를 확정하면(대회를 먼저 저장한 뒤) 1회전 대진
  소개 앞에 주장의 이야기(prologue.LENGTH틱)가 한 번 나온다. 처음 PROLOGUE_GUARD틱은 키를 받지 않고(팀을 확정한 Z가
  첫 줄을 넘기지 않게), 그 뒤 확인 키는 다음 줄, Esc는 확인 없이 전체 건너뛰기, 다른 키는 안내다. 이어 하기·다시 겨루기·
  순서 바꾸기에서는 나오지 않고, 자료가 없거나 그 주장의 이야기가 없으면 곧바로 대진 소개다.
"""
from dataclasses import dataclass, field, replace
import logging

from ministry_fighter import evolution, inputs, keymap, labels, movelist, opening as opening_data, progress as progress_store, tournament
from ministry_fighter import prologue as prologue_data
from ministry_fighter.controllers import KINDS, Dummy, make_opponent
from ministry_fighter.cpu import LEVELS, Cpu, SecretDice
from ministry_fighter.fighter import MAX_METER
from ministry_fighter.match import Match
from ministry_fighter.progress import Progress
from ministry_fighter.team import TEAM_SIZE, TeamBout

_logger = logging.getLogger("app_error")

TICK_RATE = 60          # 화면 흐름·연출의 틱/초(오프닝·메뉴·대진 소개·진화 장면·엔딩)
FIGHT_TICK_RATE = 48    # 겨루는 화면의 틱/초: 0.8배(사용자 2026-11-18 '조작이 너무 빨라서 기술을 제대로 쓸 수 없다')
SKILL_BUTTON = "main_heavy"   # 휴대폰 [기술]·[초필살]이 누르는 단추(강판, 빠르기·휴대폰 단추 설계 3.2)
VERSUS_TICKS = 180      # 대진 소개(3초) 뒤 겨루기가 시작된다
SKIP_AFTER = 30         # 대진 소개를 Z로 건너뛸 수 있게 되는 틱
RESULT_DELAY = 45       # 결과·우승 화면이 단추를 받기 시작하는 틱
AGAIN_DELAY = 45        # 자유 대전: 판이 끝난 뒤 이만큼(틱) 지나야 Z로 다시 시작한다
PICK_COLUMNS = 5        # 선택판의 열 수(위아래로 옮기면 이만큼 간다)
GALLERY_CELLS = 20      # 엔딩 모음 칸 수(5×4, 스무 부처)
SKIP_GUARD = 10         # 오프닝·진화 장면이 시작된 뒤 이만큼(틱) 지나야 건너뛰기를 받는다(앞 화면의 키로 건너뛰지 않게)
IDLE_REPLAY = 3600      # 제목 화면에서 키 없이 이만큼(틱, 60초) 지나면 오프닝을 다시 튼다(오프닝 설계 7.3)
ENDING_SKIP_GUARD = 60  # 엔딩은 이만큼(틱) 지나야 Esc로 건너뛴다
SKIP_HINT_TICKS = 120   # 엔딩·첫판 이야기에서 건너뛰는 키가 아닌 키를 누르면 이만큼(틱) 안내를 보인다
PROLOGUE_GUARD = 60     # 첫판 이야기는 이만큼(틱, 1초) 지나야 키를 받는다(팀을 확정한 Z로 첫 줄이 넘어가지 않게)
TITLE_GUARD_TICKS = 12  # 다른 화면에서 제목으로 오면 이만큼(틱) 확인 키를 버린다(빨리 두 번 눌러 새 대회로 들어가지 않게)
HINT_AFTER = 2          # 보통·어려움에서 같은 보스 회전에 이만큼 지면(비기면) 결과 화면에 난이도 낮추기를 권한다(2026-11-17)
_CONFIRM = ("main_light", "confirm")
_BACK = ("main_heavy", "menu")
_DIRECTIONS = ("up", "down", "left", "right")
_TITLE_MODES = ("title", "confirm_new")          # 제목 시계(title_ticks)가 가는 화면
KEY_REFUSED_TICKS = 90                           # '쓸 수 없는 키입니다'를 보이는 틱(1.5초)
_FIGHTING = ("fight", "paused", "movelist")
SOUND_KEEP = 16                         # 꺼내지 않은 효과음은 최근 이만큼만 남긴다(효과음 설계 4.4절)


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
    """선택판: 팀 짜기(캐릭터 셋)·순서 바꾸기(내 팀 세 자리)·연습(캐릭터 하나). 우리 기관 고르기는 2026-11-18에 없앴다."""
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
        self.cursor = _grid_move(self.cursor, len(self.entries), action)

    def add(self) -> None:
        if not self.full and not (self.consume and self.cursor in self.chosen):
            self.chosen.append(self.cursor)


class Game:
    def __init__(self, edition, progress: Progress | None = None, *, dice=None, save=None,
                 notice: str | None = None, on_fresh=None, autoplay=None, opening=None, play_opening: bool = False,
                 ending=None, prologue=None, keyboard: bool = True):
        """edition이 None이면(자료를 읽지 못한 창) notice가 있어야 하고 그 화면에 머문다.

        save(data) -> bool은 progress.to_dict 내용을 쓴다(없으면 저장하지 않는다). on_fresh() -> bool은 읽지 못한 저장을
        옮기고 새로 시작해도 되는가. autoplay는 개발 도구·시험용 조종기로, 있으면 대전에서 내 쪽 입력을 낸다.
        opening은 오프닝 자료(opening.Opening, 없으면 None)이고, play_opening이면 창이 보일 때(show) 오프닝 규칙을
        쓴다(오프닝 설계 7절). play_opening이 거짓이면 지금과 똑같다(시험·개발 미리보기의 title·match 시작).
        ending은 엔딩 자료(ending.Ending, 없으면 None: 우승하면 바로 우승 화면)다. prologue는 첫판 이야기 자료
        (prologue.Prologue, 없으면 None: 새 대회는 바로 1회전 대진 소개)다.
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
        self.settings_open = False               # 제목·멈춤 메뉴 위에 설정(음악·효과음 켬끔)을 열었다(효과음 설계 4.2절)
        self._sounds: list = []                  # 진행한 판이 적은 효과음 이름(take_sounds가 꺼낸다)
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
        self.menu_turn = (0, 0, 0, False)        # (줄을 옮긴 틱, 방향 ±1, 옮긴 뒤 줄, 설정 중): 제목 회전식 메뉴(저장 안 함)
        self.keyboard = keyboard                 # 키보드가 있는가(휴대폰 체험판은 거짓: 설정에 조작키 줄이 없다)
        self.keys_open = False                   # 설정 위에 조작키 화면(조작키 바꾸기 설계 2026-11-27 4절)
        self.key_cursor = 0                      # 0~7 동작(두 열 네 줄, keymap.ACTIONS 차례), 8 기본값으로, 9 돌아가기
        self.binding: str | None = None          # 새 키를 기다리는 동작
        self.key_refused_until = 0               # 이 틱까지 '쓸 수 없는 키입니다'
        self.title_ticks = 0                     # 제목 시계: 제목·'새 대회 확인'에서만 가고 다른 화면에서 제목으로 올 때 0(띠가 흐른다)
        self._idle = 0                           # 제목 화면에서 키 없이 지난 틱
        self.ending = ending if edition is not None else None
        self.ending_captain: str | None = None   # 지금(마지막으로) 튼 엔딩의 주장
        self.prologue = prologue if edition is not None else None
        self.prologue_captain: str | None = None  # 지금(마지막으로) 튼 첫판 이야기의 주장
        self._hint_until = 0                     # 엔딩에서 이 틱 전까지 건너뛰기 안내를 보인다
        self._replay = False                     # 지금 엔딩은 엔딩 모음에서 다시 보는 것(끝나면 엔딩 모음으로)
        self.ending_asking = False               # 엔딩에서 Esc로 '건너뛸까요?'를 묻는 중(menu_index 0 계속 보기·1 건너뛰기)
        self.gallery_cursor = 0                  # 엔딩 모음의 커서(칸 번호)
        self.evolving: str | None = None         # 진화 장면(mode evolve)의 보스. 다른 화면에서는 None
        self._evolve_next: str | None = None     # 진화 장면을 거쳐 온 보스(첫 판 무대 변신, 손질 다섯 7.1). 진화·대진·겨루기 밖에서 지운다
        self.movelist_cursor = 0                 # 기술표 커서: 0 = 기본 조작, i ≥ 1 = move_list()[i − 1](기술표 C안)
        self.movelist_clock = 0                  # 기술표 시범 시계(들어올 때·줄을 바꿀 때·다시 보일 때 0)
        self.boss_losses = 0                     # 지금 보스 회전에서 진(비긴) 수. 메모리 전용(창을 다시 열면 0)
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
        """창 타이머가 돌 화면인가. 기술표는 애니메이션 효과가 켜져 있으면 시범 칸만 돈다(판은 멈춘 채)."""
        return self.mode not in ("paused", "notice") and (self.mode != "movelist" or self._motion)

    @property
    def tick_rate(self) -> int:
        """창·체험판이 1초에 진행할 틱 수. 겨루는 화면(등장·겨루기·판 끝, 연습·자유 대전 포함)과 기술표 시범만 FIGHT_TICK_RATE이고
        나머지는 TICK_RATE다(오프닝·엔딩 시각표와 음악을 그대로 둔다). 판 시계는 게임 초로 센다(빠르기 설계 3.1)."""
        return FIGHT_TICK_RATE if self.mode in ("fight", "movelist") else TICK_RATE     # 기술표 시범은 대전 빠르기

    def menu_labels(self) -> list:
        if self.settings_open:
            return self.settings_lines()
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
            return [labels.MENU_RESUME, labels.MENU_MOVES, *middle, labels.MENU_SETTINGS, last]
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
                 self._level_line(), labels.MENU_SETTINGS]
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
        return labels.stage_name(saved.stage, saved.team_stages)

    def hud_marks(self) -> tuple | None:
        """겨루기 중이면 양쪽 자리마다 (캐릭터, 'now'·'wait'·'out')(상태 표시의 팀 얼굴 칸, 2026-11-20). 아니면 None."""
        if self.kind == "tour" and self.bout is not None and self.mode in _FIGHTING:
            return self.bout.lineup(0), self.bout.lineup(1)
        return None

    def easier_level(self) -> str | None:
        """보스 회전에서 보통 이상으로 HINT_AFTER번 이상 졌으면(비김 포함) 한 단계 아래 난이도, 아니면 None."""
        saved = self.progress.tournament
        if saved is None or not saved.is_boss or self.boss_losses < HINT_AFTER:
            return None
        order = list(LEVELS)
        index = order.index(self.progress.level)
        return order[index - 1] if index > 0 else None

    def settings_lines(self) -> list:
        """설정의 세 줄(효과음 설계 4.2절): 음악·효과음 켬끔과 돌아가기."""
        states = labels.MUSIC_STATES
        keys = [labels.MENU_KEYS] if self.keyboard else []          # 조작키(조작키 설계 4절, 휴대폰 체험판에는 없다)
        return [f"{labels.MENU_MUSIC} {states[self.progress.music]}", f"{labels.MENU_SFX} {states[self.progress.sfx]}",
                *keys, labels.MENU_BACK]

    def toggle_music(self) -> None:
        """음악 켬·끔을 바꾸고 저장한다(M 키·설정, 음악 설계 8절). 소리는 창이 progress.music을 보고 낸다."""
        self.progress = replace(self.progress, music=not self.progress.music)
        self.save_now()

    def toggle_sfx(self) -> None:
        """효과음 켬·끔을 바꾸고 저장한다(설정, 효과음 설계 4.2절). 소리는 창이 progress.sfx를 보고 낸다."""
        self.progress = replace(self.progress, sfx=not self.progress.sfx)
        self.save_now()

    def _open_settings(self) -> None:
        self.settings_open, self.menu_index = True, 0

    def _close_settings(self) -> None:
        """설정을 닫고 원래 메뉴의 설정 줄로 커서를 둔다."""
        self.settings_open = False
        self.menu_index = self.menu_labels().index(labels.MENU_SETTINGS)

    def _key_settings(self, action: str) -> None:
        """↑↓ 고르기, Z는 켬끔 바꾸기(돌아가기 줄은 닫기), X·Esc 닫기. 멈춤 메뉴에서 열었어도 겨루기로 돌아가지 않는다."""
        line = self._menu_key(action)
        if line is None:
            if action in _BACK:
                self._close_settings()
        elif line.startswith(labels.MENU_MUSIC):
            self.toggle_music()
        elif line.startswith(labels.MENU_SFX):
            self.toggle_sfx()
        elif line == labels.MENU_KEYS:
            self.keys_open, self.key_cursor, self.binding = True, 0, None
        elif line == labels.MENU_BACK:
            self._close_settings()

    # ── 조작키(조작키 바꾸기 설계 2026-11-27) ──
    def key_text(self, template: str) -> str:
        """문구 틀의 키 자리를 지금 키 이름으로(labels의 틀, 기본 배치면 바꾸기 전 글 그대로)."""
        return keymap.fill(template, self.progress.keys)

    def key_name(self, action: str) -> str:
        return keymap.key_name(keymap.key_of(self.progress.keys, action))

    def _close_keys(self) -> None:
        """조작키 화면을 닫고 설정의 조작키 줄에 커서."""
        self.keys_open, self.binding = False, None
        self.menu_index = self.menu_labels().index(labels.MENU_KEYS)

    def _key_keys(self, action: str) -> None:
        """조작키 화면: 두 열 다섯 줄 격자(넷째 줄 밑은 기본값으로·돌아가기). 확인이면 동작 칸은 새 키를 기다리고, 뒤로는 닫는다.
        새 키를 기다리는 동안 키보드 키는 창이 capture_key로 보낸다. 여기로 오는 메뉴 동작(⏸·Esc)은 그만두기다."""
        if self.binding is not None:
            if action == "menu":
                self.binding = None
            return
        row, column = divmod(self.key_cursor, 2)
        if action in ("up", "down"):
            row = min(4, max(0, row + (1 if action == "down" else -1)))
            self.key_cursor = row * 2 + column
        elif action in ("left", "right"):
            self.key_cursor = row * 2 + (1 - column)
        elif action in _CONFIRM:
            if self.key_cursor < len(keymap.ACTIONS):
                self.binding, self.key_refused_until = keymap.ACTIONS[self.key_cursor], 0
            elif self.key_cursor == len(keymap.ACTIONS):
                self.progress = replace(self.progress, keys=keymap.DEFAULT)
                self.save_now()
            else:
                self._close_keys()
        elif action in _BACK:
            self._close_keys()

    def capture_key(self, vk: int) -> bool:
        """새 키를 기다리면 vk를 받는다(참): Esc는 그만두기, 쓸 수 있는 키면 그 동작의 키(겹치면 서로 바꿈)로 바로 저장, 그 밖은
        잠깐 '쓸 수 없는 키입니다'. 기다리지 않으면 거짓(창이 보통 키로 처리한다)."""
        if self.binding is None:
            return False
        if vk == keymap.ESC:
            self.binding = None
        elif vk in keymap.ALLOWED:
            self.progress = replace(self.progress, keys=keymap.assign(self.progress.keys, self.binding, vk))
            self.binding = None
            self.save_now()
        else:
            self.key_refused_until = self.clock + KEY_REFUSED_TICKS
        return True

    def _level_line(self, level: str | None = None) -> str:
        return f"{labels.MENU_LEVEL} {labels.LEVEL_NAMES[level or self.progress.level]}"

    @property
    def skip_hint(self) -> bool:
        """엔딩·첫판 이야기에서 건너뛰는 키가 아닌 키를 누른 뒤 SKIP_HINT_TICKS틱 동안 참(안내 글)."""
        return self.mode in ("ending", "prologue") and self.clock < self._hint_until

    @property
    def motion(self) -> bool:
        """마지막 show의 Windows '애니메이션 효과'(끄면 진화 장면은 멈춘 화면)."""
        return self._motion

    def move_list(self) -> tuple:
        """지금 화면에 나와 있는 내 사람의 기술표 줄(movelist.Entry, 기술표 C안)."""
        match = self.match
        return movelist.entries(match.fighters[0].character) if match is not None else ()

    # ── 창이 보이고 숨기 ──
    def show(self, motion: bool) -> None:
        """창이 보였다(오프닝 설계 7.1). 숨김 뒤 처음 보이면(맨 처음 포함) 오프닝(움직임 끔·자료 없음이면 제목)이다.
        숨길 때 겨루던 창(hidden이 기억하지 않은 창)과 이미 보이는 창은 그대로 둔다."""
        self._motion = motion
        if self.mode == "movelist":
            self.movelist_clock = 0              # 숨겼다 보이면 시범을 처음부터(커서는 그대로)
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
        """게임 화면을 눌렀다: 오프닝에서만 건너뛴다('아무 키나 누르세요'에서는 로고가 제목 자리로 간 뒤)."""
        if self.mode == "opening":
            self._key_opening("confirm")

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
        handler = (self._key_keys if self.keys_open else self._key_settings if self.settings_open
                   else getattr(self, f"_key_{self.mode}", None))
        if handler is not None:
            handler(action)

    def skill(self, kind: str) -> None:
        """휴대폰 체험판 [기술]("special")·[초필살]("super") 단추(2026-11-18 빠르기·휴대폰 단추 설계 3.2). 겨루는 화면에서만
        내 쪽(왼쪽)의 다음 장에 장비 강 단추를 그 커맨드로 누른다. [기술]은 지금 레버 방향으로 고른다: 아래(↙·↓·↘) →
        솟구치는 기술(charge_up, 키보드로는 →↓→ + 약), 뒤(←·↖) → ↓↙← 기술, 그 밖 → ↓↘→ 기술. [초필살]은 기력이 가득일 때만(아니면 아무것도 하지 않는다)."""
        match = self.match
        if self.mode != "fight" or match is None or self._autoplay is not None:
            return
        if kind == "super":
            if match.fighters[0].meter < MAX_METER:
                return
            command = "super"
        elif kind == "special":
            direction = self.keys.direction(match.facing_next(0))
            command = "charge_up" if direction in (1, 2, 3) else "qcb" if direction in (4, 7) else "qcf"
        else:
            return
        self._idle = 0
        self.keys.shortcut(command, SKILL_BUTTON)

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
        if self.keys_open:                       # 새 키를 기다리던 중이면 바꾸지 않고 조작키 화면을 닫는다
            self._close_keys()
        if self.mode == "fight" and self.match is not None and (self.kind == "tour" or self.match.phase != "over"):
            self._go("paused")

    def _menu_key(self, action: str) -> str | None:
        """위아래로 줄을 옮긴다. 확인이면 고른 줄을 돌려준다."""
        lines = self.menu_labels()
        if not lines:
            return None
        if action in ("up", "down"):
            step = 1 if action == "down" else -1
            moved = self.menu_index + step
            self.menu_index = moved % len(lines)
            self.menu_turn = (self.clock, step if 0 <= moved < len(lines) else 0,    # 끝에서 넘어가면 옮겨 가지 않는다
                              self.menu_index, self.settings_open)
        elif action in _CONFIRM:
            return lines[self.menu_index]
        return None

    def _key_opening(self, action: str) -> None:
        """중간에 누르면 바로 건너뛰고, '아무 키나 누르세요'를 기다리는 동안 누르면 로고가 제목 자리로 간 뒤 끝난다."""
        if self.clock < SKIP_GUARD:
            return
        waiting, _ = opening_data.prompt_loop(self.opening)
        leave = opening_data.leave_start(self.opening)
        if waiting <= self.clock < leave:
            self.clock = leave
        else:
            self._end_opening()                  # 누른 키는 다음 화면에 넘기지 않는다(_go가 잊는다)

    def _key_ending(self, action: str) -> None:
        """Esc는 바로 건너뛰지 않고 묻는다(손질 다섯 설계 10절): 묻는 동안 엔딩 시계가 멈추고, 기본 커서는 계속 보기,
        Esc·뒤로를 한 번 더 누르면 계속 본다(Esc 두 번으로는 나가지 않는다)."""
        if self.ending_asking:
            if action in _DIRECTIONS:
                self.menu_index = 1 - self.menu_index
            elif action in _CONFIRM and self.menu_index == 1:
                self._after_ending()
            elif action in _CONFIRM or action in _BACK:
                self.ending_asking = False
        elif action == "menu":
            if self.clock >= ENDING_SKIP_GUARD:
                self.ending_asking, self.menu_index = True, 0
        else:
            self._hint_until = self.clock + SKIP_HINT_TICKS

    def _key_prologue(self, action: str) -> None:
        """첫 PROLOGUE_GUARD틱은 받지 않는다. 확인 키는 다음 줄(마지막 줄이면 끝), Esc는 확인 없이 전체 건너뛰기, 다른 키는 안내."""
        if self.clock < PROLOGUE_GUARD:
            return
        if action == "menu":
            self._versus()
        elif action in _CONFIRM:
            target = prologue_data.skip_to(self.clock)
            if target >= prologue_data.LENGTH:
                self._versus()
            else:
                self.clock = target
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
            self.pick = Pick("practice", entries, 1, False)
            self._go("pick")
        elif line.startswith(labels.MENU_LEVEL):
            self._next_level()
        elif line == labels.MENU_SETTINGS:
            self._open_settings()

    def _key_confirm_new(self, action: str) -> None:
        if action in _DIRECTIONS:
            self.menu_index = 1 - self.menu_index
        elif action in _CONFIRM and self.menu_index == 1:
            self._pick_team()                    # 지금 대회는 새 팀을 확정할 때 바뀐다(그 전에 나가면 그대로)
        elif action in _CONFIRM or action in _BACK:
            self._go("title")

    def _key_pick(self, action: str) -> None:
        pick = self.pick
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
            self.movelist_cursor, self.movelist_clock = (1 if self.move_list() else 0), 0
        elif line.startswith(labels.MENU_LEVEL):
            self._next_level()
        elif line == labels.MENU_SETTINGS:
            self._open_settings()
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
        """↑↓ 고르기(끝에서 반대쪽으로), Z·X·Esc 멈춤으로. 그 밖의 키는 버린다."""
        if action in _CONFIRM or action in _BACK:
            self.mode = "paused"
        elif action in ("up", "down"):
            rows = len(self.move_list()) + 1
            self.movelist_cursor = (self.movelist_cursor + (1 if action == "down" else -1)) % rows
            self.movelist_clock = 0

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
            self.progress, self.notice, self._on_fresh = Progress(music=self.progress.music, sfx=self.progress.sfx), None, None   # 끈 음악·효과음은 그대로
            self._saved = self._content()
            self._title()
        else:
            self.notice, self._on_fresh = labels.NOTICE_KEEP_FAILED, None

    # ── 시간 ──
    def tick(self) -> None:
        if not self.animating:
            return
        if self.mode == "movelist":
            self.movelist_clock += 1             # 시범 칸만 돈다(판 시계·화면 시계는 그대로)
            return
        if self.mode == "ending" and self.ending_asking:
            return                               # 묻는 동안 엔딩(크레딧·예고)이 멈춘다
        self.clock += 1
        if self.mode in _TITLE_MODES:
            self.title_ticks += 1
        if self.mode == "opening":
            waiting, again = opening_data.prompt_loop(self.opening)
            if self.clock == again:              # '아무 키나 누르세요'에서 키를 기다린다(되감아 깜빡임을 이어 간다)
                self.clock = waiting
            if waiting <= self.clock < opening_data.leave_start(self.opening):
                self._idle += 1                  # 기다리는 화면도 제목처럼 1분 동안 키가 없으면 처음부터
                if self._idle >= IDLE_REPLAY:
                    self._start_opening()
                    return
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
        elif self.mode == "prologue":
            if self.clock >= prologue_data.LENGTH:
                self._versus()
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

    def take_sounds(self) -> list:
        """진행한 판이 적은 효과음 이름을 꺼내고 비운다(창·체험판이 화면을 갱신할 때 부른다)."""
        sounds, self._sounds = self._sounds, []
        return sounds

    def _collect(self, match: Match) -> None:
        self._sounds = (self._sounds + match.sounds)[-SOUND_KEEP:]

    def _step_bout(self) -> None:
        match = self.bout.match
        self.bout.step(self._my_frame(match), self.opponent.frame(match, 1))
        self._collect(match)
        if self.bout.decided is not None and self._after_bout is None:
            self._settle(self.bout.decided)          # 정해진 틱에 대회에 넣고 저장한다(판 사이 2초에 닫아도 남게)
        if self.bout.finished:
            self._go(self._after_bout)

    def _step_single(self) -> None:
        match = self._single
        match.step(self._my_frame(match), self.opponent.frame(match, 1))
        self._collect(match)
        if match.phase == "over":
            self._over += 1

    # ── 화면 옮기기 ──
    def _go(self, mode: str, *, clock: int = 0, menu_index: int = 0) -> None:
        self.keys.clear()
        if mode in _TITLE_MODES and self.mode not in _TITLE_MODES:
            self.title_ticks = 0                 # 확인 창을 오갈 때는 띠가 이어서 흐른다
        self.mode, self.clock, self.menu_index = mode, clock, menu_index
        self.menu_turn = (0, 0, 0, False)        # 화면을 옮기면 메뉴가 옮겨 가던 것을 잊는다(돌아와서 저절로 돌지 않게)
        self.settings_open = False               # 다른 화면으로 가면 설정은 닫힌다
        self.keys_open, self.binding = False, None   # 조작키 화면도
        self.ending_asking = False               # 엔딩을 떠나면(건너뛰기·숨김 뒤 오프닝) 묻는 창도 닫힌다
        self._idle = 0
        self._hint_until = 0                     # 시계가 0부터 다시 돈다: 앞 엔딩의 안내를 다음 엔딩에 남기지 않는다
        if mode != "evolve":
            self.evolving = None
        if mode not in ("evolve", "versus", "fight"):
            self._evolve_next = None             # 진화 장면 → 대진 소개 → 겨루기 길에서 벗어나면(제목·오프닝·결과) 무대 변신 없음

    def _title(self) -> None:
        self.kind, self.bout, self.opponent, self.pick, self._single = None, None, None, None, None
        self._title_guard = TITLE_GUARD_TICKS
        self._go("title")

    def _pick_team(self) -> None:
        """새 대회는 바로 팀 짜기다(사용자 2026-11-18 '일반 격투 게임처럼 처음부터 캐릭터를 고르게'). 커서는 첫 칸에서
        시작한다(우리 기관 고르기는 2026-11-18에 없앴다: 하는 일이 첫 커서 자리와 작은 표시뿐이었다)."""
        roster = tuple(self.edition.characters)
        self.pick = Pick("team", roster, TEAM_SIZE, not tournament.repeats_allowed(roster))
        self._go("pick")

    def _picked(self, pick: Pick) -> None:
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
        captain = self.progress.tournament.team[0]
        if pick.purpose == "team" and self.prologue is not None and captain in self.prologue.lines:
            self.prologue_captain = captain
            self._go("prologue")                 # 첫판 이야기 뒤 1회전 대진 소개(설계 6.1)
            return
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
            self.evolving = self._evolve_next = saved.opponent[0]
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
        boss = self._evolve_next if saved.is_boss and saved.opponent[0] == self._evolve_next else None
        self._evolve_next = None
        base = self.edition.characters.get(self.edition.boss_bases.get(boss)) if boss is not None else None
        self.bout = TeamBout(self.edition.fighters, (saved.team, saved.opponent), start=(0, saved.beaten),
                             recover=(True, not saved.is_boss), rivals=self.edition.rivals, evolve=base,
                             talk=self._boss_talk(saved))
        self.opponent = Cpu(self.progress.level, self._dice, final=saved.is_boss)
        self._after_bout = None                      # 겨루기가 정해지면 끝난 뒤 갈 화면("result"·"champion")
        self._go("fight")

    def _boss_talk(self, saved) -> tuple:
        """보스 회전 첫 판의 말풍선(보스 말풍선 설계 5절): 보스(오른쪽)가 진화 장면의 대사, 우리 편 첫 사람(겨루기는 늘
        0번 자리부터)이 그 보스에게 하는 받아치기. 받아치기 자료가 없으면 보스만. 보스 회전이 아니면 ()."""
        boss = saved.opponent[0] if saved.is_boss else None
        line = self.edition.boss_lines.get(boss)
        if line is None:
            return ()
        reply = self.edition.boss_replies.get(boss, {}).get(saved.team[0])
        return ((1, line), (0, reply)) if reply else ((1, line),)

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
                bossed = advanced.stages > advanced.team_stages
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

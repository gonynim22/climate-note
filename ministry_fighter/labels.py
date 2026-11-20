"""단추의 화면 이름, 기술표, 동작 이름. Qt를 쓰지 않는다(게임 창과 브라우저 확인판이 같이 쓴다).

단추 넷은 두 줄이다: 장비형은 장비·몸, 맨몸형은 손·발. 줄마다 약·강이 있다.
"""
from ministry_fighter.content import NORMALS, Character

ROWS = {"equipped": ("장비", "몸"), "bare": ("손", "발")}             # 자세 벌 → (main 줄, sub 줄)
STRENGTHS = {"light": "약", "heavy": "강"}
VERSIONS = {"light": "약", "heavy": "강", "ex": "강화"}
POSTURES = {"stand": "서서", "crouch": "앉아", "jump": "점프"}
KEY_NAMES = {"main_light": "Z", "main_heavy": "X", "sub_light": "A", "sub_heavy": "S"}
MOTION_GLYPHS = {"qcf": "↓↘→", "qcb": "↓↙←", "charge_up": "↓ 모았다 ↑", "super": "↓↘→ ↓↘→"}
KEYS_HINT = "방향키 이동 · A S Z X 공격 · Esc 멈춤"
LEVEL_NAMES = {"easy": "쉬움", "normal": "보통", "hard": "어려움"}     # 컴퓨터 상대 난이도(cpu.LEVELS 순서)


BOSS_STAGES = ("중간 보스", "최종 보스 · 예산 심의")      # 6·7회전(진화 보스 설계 5절. '예산 심의'는 최종 보스전으로)
HIDDEN_RIVAL = "???"                                       # 진화 장면 전에는 보스를 밝히지 않는다(다음 상대)
UNLOCKED, UNLOCKED_HINT = "숨은 캐릭터가 열렸습니다", "연습에서 고를 수 있습니다"    # 첫 우승 뒤 한 번(진화 보스 설계 9절)

# ── 화면 흐름(flow.Game)과 화면 배치의 글 ──
TITLE_CONTINUE, TITLE_NEW, TITLE_PRACTICE = "이어 하기", "새 대회", "연습"
# 우리 기관 고르기(제목 줄·선택판 표시)는 2026-11-18에 없앴다(사용자: 혜택 없이 메뉴만 늘었다). 저장의 home 값은 지우지 않는다
MENU_LEVEL = "난이도"                      # 제목·멈춤 메뉴의 난이도 줄. 고르면 쉬움→보통→어려움 차례로
SUBTITLE = "범정부 친선 무술 대회"
CONFIRM_NEW = "지금 대회를 지우고 새로 시작할까요?"
ASK_NO, ASK_YES = "아니오", "예"
PICK_TEAM = "세 명을 고르세요 · 첫째가 주장"
PICK_ORDER = "나가는 순서를 고르세요"
PICK_PRACTICE = "연습할 캐릭터를 고르세요"
CAPTAIN = "주장"
RESULT_NEXT = "Z: 다음 상대"                # 이김·짐·무승부 글은 hud.TEXT_WIN·TEXT_LOSE·TEXT_DRAW를 쓴다
RESULT_RETRY, RESULT_REORDER, RESULT_QUIT = "다시 겨루기", "순서 바꾸기", "그만두기"
# 보스에게 지면 난이도를 낮추라는 안내(사용자 결정 2026-11-17). 줄은 `난이도 낮추기 · 쉬움`처럼 한 단계 아래 이름을 붙인다
RESULT_EASIER = "난이도 낮추기"
HINT_EASIER = "보스가 버거우면 난이도를 한 단계 낮춰 보세요"
CHAMPION = "우승!"
TO_TITLE = "Z: 제목으로"
NOTICE_NEWER = "더 새로운 기후노트에서 저장한 대회라 열 수 없습니다."
NOTICE_UNREADABLE = "저장한 대회를 읽지 못했습니다. Z: 새로 시작(읽지 못한 저장은 이름을 바꿔 남깁니다)"
NOTICE_KEEP_FAILED = "읽지 못한 저장을 옮기지 못해 시작할 수 없습니다."
NOTICE_LOCKED = "다른 프로그램이 저장 파일을 쓰고 있어 읽지 못했습니다. Z: 이번에는 저장하지 않고 하기"
STATUS_SAVE_FAILED = "저장하지 못했습니다"     # 창 아래 띠(쓰기가 실패해도 게임은 이어지고 다음 저장 시점에 다시 쓴다)

# ── 멈춤 메뉴·기술표·안내(창에서 옮겼다. 글은 그대로) ──
MENU_TITLE, MENU_RESUME, MENU_MOVES, MENU_RESTART = "멈춤", "계속하기", "기술표", "다시 겨루기"
MENU_HINT = "↑↓ 고르기 · Z 확인 · Esc 계속"
MOVES_HINT = "Z · X · Esc 돌아가기"
NOTICE_CONTENT = "게임 자료를 읽지 못했습니다."
MENU_DUMMY, MENU_TO_TITLE, MENU_QUIT = "상대", "제목으로", "그만두기"     # 연습 방의 상대 줄·대회 겨루기를 그만두기
MENU_ARENA = "무대"                        # 연습 방의 무대 줄. 고르면 무대가 차례로 바뀐다(무대 설계 9절)
MENU_MUSIC, MUSIC_STATES = "음악", {True: "켬", False: "끔"}   # 멈춤 메뉴의 음악 줄. 고르거나 M 키로 바꾼다(음악 설계 8절)
DUMMY_NAMES = {"stand": "가만히", "crouch": "앉기", "block": "막기", "jump": "점프", "attack": "번갈아 치기"}
MOVES_FACING = "(오른쪽을 볼 때)"            # 기술표 제목 뒤
COUNTER_HELP = "받아넘기기 — 몸이 빛날 때 닿은 타격을 되받아친다"   # 받아넘기기가 있는 캐릭터만(2026-11-19 표시 설계)

# ── 기술표 C안(2026-11-20 설계): 종류 딱지·막는 법 딱지·설명. movelist가 자료로 고른다 ──
KIND_NAMES = {"shot": "날리기", "rush": "돌진", "hit": "치기", "grab": "붙잡기", "counter": "받아넘기기"}
KIND_TEXT = {"shot": "멀리 날려 맞힌다 · 화면에 하나만", "arc": "포물선으로 던져 멀리서 맞힌다",
             "rush": "앞으로 달려들며 친다", "hit": "그 자리에서 크게 친다", "grab": "붙어서 잡아 던진다 · 막을 수 없다",
             "counter": "빛나는 동안 닿은 타격을 되받아친다"}      # 오른쪽 판 글 폭(118도트)에 5도트 한 줄로 든다
TAG_LOW, TAG_HIGH, TAG_MIXED = "앉아 막기", "서서 막기", "아래·위 섞임"
TAG_GRAB, TAG_COUNTER, TAG_INVINCIBLE, TAG_SUPER = "못 막음", "탄은 못 받음", "무적", "기력 가득"
GUARD_TEXT = {TAG_LOW: "앉아서만 막힌다", TAG_HIGH: "서서만 막힌다", TAG_MIXED: "아래·위를 섞어 친다"}
SUPER_NAME, SUPER_TEXT = "초필살기", "기력이 가득일 때만"
DEMO_STANCE, DEMO_CAUGHT = "받는 자세", "닿으면 되받아침"     # 받아넘기기 시범 칸 오른쪽 위

# ── 화면 배치(screens, A안 '층진 금속 틀')의 글 ──
GAME_NAME = "정부대전"                       # 제목 판(연도는 연도판에서 붙인다)
HINT_MENU = "↑↓ 고르기 · Z 확인"
HINT_TITLE = "↑↓ 고르기 · Z 확인 · M 음악"     # 제목 화면 아래(제목 메뉴에는 음악 줄을 두지 않는다, 사용자 2026-11-18 '가')
PICK_HEADINGS = {"team": "팀 짜기", "order": "순서 바꾸기", "practice": "연습"}
PICK_HINT = "방향키 고르기 · Z 넣기 · X 빼기"
PICK_HINT_FULL = "Z 확정 · X 빼기"
STANCE_NAMES = {"equipped": "장비형", "bare": "맨몸형"}
EMPTY_SEAT = "?"
VERSUS = "VS"
OUR_TEAM, THEIR_TEAM = "우리 팀", "상대 팀"
CLEARED = "통과"                             # 이긴 결과: '1회전 통과'
NEXT_OPPONENT = "다음 상대"
LOST_TO, DREW_WITH = "팀에게", "팀과"         # 진·비긴 결과: '1회전 · 국방부 팀에게'
BOSS_CAPTION = "보스"                         # 보스 회전(3:1) 대진 소개의 상대 칸 제목('상대 팀' 대신)
RIVALS_LEFT = "남은 상대"                    # 진 겨루기 이어 하기: 대진 소개의 상대 판 제목, 진 결과의 '남은 상대: …'

# ── 엔딩 모음·엔딩(엔딩 설계 7.3·7.5) ──
TITLE_ENDINGS = "엔딩 모음"                   # 제목 메뉴(엔딩 자료가 있을 때 `연습` 다음)와 엔딩 모음 화면 제목
ENDINGS_SEEN = "본 엔딩"                      # '본 엔딩 3/20'
ENDING_PARTNER = "함께한 부처"                # 본 칸 아래 띠: '기후부 · 함께한 부처: 산업부'
ENDING_UNSEEN = "아직 보지 못한 엔딩"
ENDING_SKIP_TEXT = "Esc: 건너뛰기"                 # 엔딩에서 Esc 아닌 키를 누르면 오른쪽 아래에
GALLERY_HINT = "방향키 고르기 · Z 보기 · X 돌아가기"


def fighter_name(character) -> str:
    """화면의 캐릭터 이름: 진화 보스는 `약칭 · 딱지`(진화 보스 설계 6.1), 그 밖은 약칭."""
    return f"{character.short_name} · {character.tag}" if character.tag else character.short_name


def bout_with(name: str, *, drawn: bool, alone: bool) -> str:
    """진·비긴 결과의 상대: 팀이면 '국방부 팀에게'·'국방부 팀과', 혼자인 보스면 이름에 바로 '에게'·'과/와'(받침)."""
    if not alone:
        return f"{name} {DREW_WITH if drawn else LOST_TO}"
    if not drawn:
        return f"{name}에게"
    last = name[-1]
    batchim = "가" <= last <= "힣" and (ord(last) - ord("가")) % 28 != 0
    return f"{name}{'과' if batchim else '와'}"


def stage_name(stage: int) -> str:
    """대진 이름: 1회전~5회전, 중간 보스, 최종 보스 · 예산 심의."""
    from ministry_fighter import tournament      # 회전 수는 대회 쪽이 정한다(문구 쪽에 따로 두지 않는다)
    teams = tournament.TEAM_STAGES
    return f"{stage + 1}회전" if stage < teams else BOSS_STAGES[min(stage - teams, 1)]


def button_label(stance: str, button: str) -> str:
    row, strength = button.split("_")
    return f"{ROWS[stance][0 if row == 'main' else 1]} {STRENGTHS[strength]}"


def short_label(stance: str, button: str) -> str:
    """입력 표시용 두 글자(줄 이름 첫 글자 + 약·강)."""
    row, strength = button_label(stance, button).split(" ")
    return row[0] + strength


def display_name(character: Character, move_name: str) -> str:
    """동작의 화면 이름. 모르는 동작은 이름 그대로 돌려준다."""
    if move_name in NORMALS:
        posture, button = move_name.split("_", 1)
        return f"{POSTURES[posture]} {button_label(character.stance, button)}"
    if move_name in ("throw", "throw_toss"):
        return "잡기"
    for motion, versions in character.commands.items():
        for version, target in versions.items():
            if target == move_name:
                name = character.command_names[motion]
                return name if motion == "super" else f"{name}({VERSIONS[version]})"
    return move_name


def _use(character: Character, motion: str) -> str:
    """기술표 줄 끝의 쓰임 꼬리표: 받아넘기기·붙잡기(4단계 새 규칙)는 약 판의 자료로 가른다."""
    move = character.moves[character.commands[motion]["light"]]
    if move.counter is not None:
        return " (받아넘기기)"
    return " (붙잡기)" if move.throw else ""


def _has_counter(character: Character) -> bool:
    """특수기 셋·필살기 가운데 약 판이 받는 자세인 것이 있는가(_use와 같이 약 판 자료로 가른다)."""
    return any(character.moves[versions["light"]].counter is not None for versions in character.commands.values())


def move_list_lines(character: Character) -> list[str]:
    """기술표의 줄. 방향은 오른쪽을 볼 때 기준이다."""
    stance = character.stance

    def key(button: str) -> str:
        return f"{button_label(stance, button)} {KEY_NAMES[button]}"

    lines = [
        f"{key('main_light')}   {key('main_heavy')}",
        f"{key('sub_light')}   {key('sub_heavy')}",
        "앉아서·공중에서도 단추마다 다른 기본기",
        "달리기 → →   뒤로 빠지기 ← ←",
        f"잡기 붙어서 → + {button_label(stance, 'main_heavy')}   막기 ← 또는 ↙",
    ]
    lines += [f"{character.command_names[motion]} — {MOTION_GLYPHS[motion]} + 약·강{_use(character, motion)}"
              for motion in ("qcf", "qcb", "charge_up") if motion in character.commands]
    if _has_counter(character):
        lines.append(COUNTER_HELP)
    lines += ["강화판 — 같은 커맨드 + 같은 줄 약·강 함께 (기력 절반)", "이어 넣기 — 기본기가 닿은 순간 커맨드"]
    if "super" in character.commands:
        use = _use(character, "super").strip(" ()")          # 받아넘기기·붙잡기 필살기(5묶음 계획 과제 3, 4묶음 사소 2)
        lines.append(f"{character.command_names['super']} — {MOTION_GLYPHS['super']} + 단추 (기력 가득"
                     f"{'·' + use if use else ''})")
    return lines

"""단추의 화면 이름, 기술표, 동작 이름. Qt를 쓰지 않는다(게임 창과 브라우저 확인판이 같이 쓴다).

단추 넷은 두 줄이다: 장비형은 장비·몸, 맨몸형은 손·발. 줄마다 약·강이 있다.
"""
from ministry_fighter.content import NORMALS, Character

ROWS = {"equipped": ("장비", "몸"), "bare": ("손", "발")}             # 자세 벌 → (main 줄, sub 줄)
STRENGTHS = {"light": "약", "heavy": "강"}
VERSIONS = {"light": "약", "heavy": "강", "ex": "강화"}
POSTURES = {"stand": "서서", "crouch": "앉아", "jump": "점프"}
# 키 이름이 든 문구는 틀이다(조작키 바꾸기 설계 2026-11-27 4절): Game.key_text가 {up}…{sub_heavy}·{dirs}를 지금 키 이름으로
# 채운다(keymap.fill). 기본 배치에서는 바꾸기 전 글과 글자 하나 다르지 않다.
KEYS_HINT = "{dirs} 이동 · {sub_light} {sub_heavy} {main_light} {main_heavy} 공격 · Esc 멈춤"
LEVEL_NAMES = {"easy": "쉬움", "normal": "보통", "hard": "어려움"}     # 컴퓨터 상대 난이도(cpu.LEVELS 순서)


BOSS_STAGES = ("중간 보스", "최종 보스 · 예산 심의")      # 세 명 팀 회전 뒤 보스 회전(진화 보스 설계 5절. '예산 심의'는 최종 보스전으로)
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
RESULT_NEXT = "{main_light}: 다음 상대"                # 이김·짐·무승부 글은 hud.TEXT_WIN·TEXT_LOSE·TEXT_DRAW를 쓴다
RESULT_RETRY, RESULT_REORDER, RESULT_QUIT = "다시 겨루기", "순서 바꾸기", "그만두기"
# 보스에게 지면 난이도를 낮추라는 안내(사용자 결정 2026-11-17). 줄은 `난이도 낮추기 · 쉬움`처럼 한 단계 아래 이름을 붙인다
RESULT_EASIER = "난이도 낮추기"
HINT_EASIER = "보스가 버거우면 난이도를 한 단계 낮춰 보세요"
CHAMPION = "우승!"
TO_TITLE = "{main_light}: 제목으로"
NOTICE_NEWER = "더 새로운 기후노트에서 저장한 대회라 열 수 없습니다."
NOTICE_UNREADABLE = "저장한 대회를 읽지 못했습니다. {main_light}: 새로 시작(읽지 못한 저장은 이름을 바꿔 남깁니다)"
NOTICE_KEEP_FAILED = "읽지 못한 저장을 옮기지 못해 시작할 수 없습니다."
NOTICE_LOCKED = "다른 프로그램이 저장 파일을 쓰고 있어 읽지 못했습니다. {main_light}: 이번에는 저장하지 않고 하기"
STATUS_SAVE_FAILED = "저장하지 못했습니다"     # 창 아래 띠(쓰기가 실패해도 게임은 이어지고 다음 저장 시점에 다시 쓴다)

# ── 멈춤 메뉴·기술표·안내(창에서 옮겼다. 글은 그대로) ──
MENU_TITLE, MENU_RESUME, MENU_MOVES, MENU_RESTART = "멈춤", "계속하기", "기술표", "다시 겨루기"
MENU_HINT = "{up}{down} 고르기 · {main_light} 확인 · Esc 계속"
MOVES_HINT = "{main_light} · {main_heavy} · Esc 돌아가기"
NOTICE_CONTENT = "게임 자료를 읽지 못했습니다."
MENU_DUMMY, MENU_TO_TITLE, MENU_QUIT = "상대", "제목으로", "그만두기"     # 연습 방의 상대 줄·대회 겨루기를 그만두기
MENU_ARENA = "무대"                        # 연습 방의 무대 줄. 고르면 무대가 차례로 바뀐다(무대 설계 9절)
MENU_MUSIC, MUSIC_STATES = "음악", {True: "켬", False: "끔"}   # 설정의 음악 줄. 고르거나 M 키로 바꾼다(음악 설계 8절)
# 설정(효과음 설계 4.2절, 2026-11-20 사용자 "M 키 모르는 사람 있을 수도 있으니 설정에서"): 제목 메뉴 끝·멈춤 메뉴의 줄,
# 열면 메뉴 자리에 음악·효과음·돌아가기 세 줄. 멈춤 쪽 머리글도 MENU_SETTINGS다
MENU_SETTINGS, MENU_SFX, MENU_BACK = "설정", "효과음", "돌아가기"
# 조작키 화면(조작키 바꾸기 설계 2026-11-27 4절). 설정 줄 `조작키`(돌아가기 앞, 휴대폰 체험판에는 없다)
MENU_KEYS, KEYS_TITLE, KEY_DEFAULTS = "조작키", "조작키 바꾸기", "기본값으로"
KEY_ACTION_NAMES = {"up": "위", "down": "아래", "left": "왼쪽", "right": "오른쪽", "main_light": "장비 약",
                    "main_heavy": "장비 강", "sub_light": "몸 약", "sub_heavy": "몸 강"}
KEYS_HINT_SCREEN = "방향키 고르기 · Enter 바꾸기 · Esc 돌아가기"     # 조작키 화면은 방향키·Enter·Esc가 언제나 먹는다
KEYS_WAITING, KEYS_REFUSED = "새 키를 누르세요 · Esc 그만두기", "쓸 수 없는 키입니다"
HINT_SETTINGS = "{up}{down} 고르기 · {main_light} 바꾸기 · {main_heavy} 돌아가기"
DUMMY_NAMES = {"stand": "가만히", "crouch": "앉기", "block": "막기", "jump": "점프", "attack": "번갈아 치기"}
MOVES_FACING = "오른쪽 볼 때"                # 기술표 왼쪽 판 제목 줄 오른쪽(방향은 오른쪽을 볼 때 기준)
MOVES_BASICS, MOVES_PICK = "기본 조작", "고르기"     # 기술표 첫 줄·↑↓ 키 옆 안내
BASIC_BLOCK, BASIC_RUN, BASIC_BACK, BASIC_THROW, BASIC_NEAR = "막기", "달리기", "빠지기", "잡기", "붙어서"
BASIC_RUN_JUMP = "달려 점프"       # 달리다 ↗(2026-11-28 설계, "달리기 점프"는 36도트라 키 칸(32도트) 앞을 넘어 줄였다)
BASIC_EX, BASIC_EX_TEXT = "강화판", "약·강 함께 · 기력 절반"
BASIC_LINK, BASIC_LINK_TEXT = "이어 넣기", "기본기 닿을 때 커맨드"
BASIC_POSTURES = "앉아서·점프해서 누르면 다른 기본기"
BUTTON_STRENGTHS, BUTTON_ANY, TIMES_TWO = "약·강", "단추", "×2"   # 커맨드 키 뒤의 단추 칸, 초필살기는 ↓↘→ ×2

# ── 기술표 C안(2026-11-20 설계): 종류 딱지·막는 법 딱지·설명. movelist가 자료로 고른다 ──
KIND_NAMES = {"shot": "날리기", "rush": "돌진", "hit": "치기", "grab": "붙잡기", "counter": "받아넘기기"}
KIND_TEXT = {"shot": "멀리 날려 맞힌다 · 화면에 하나만", "arc": "포물선으로 던져 멀리서 맞힌다",
             "rush": "앞으로 달려들며 친다", "hit": "그 자리에서 크게 친다", "grab": "붙어서 잡아 던진다 · 막을 수 없다",
             "counter": "빛나는 동안 닿은 타격을 되받아친다",      # 오른쪽 판 글 폭(118도트)에 5도트 한 줄로 든다
             "rush_counter": "달려들며 치고 닿으면 받아친다"}       # 치면서 받는 돌진(법 앞에 평등, 2026-11-22)
TAG_LOW, TAG_HIGH, TAG_MIXED = "앉아 막기", "서서 막기", "아래·위 섞임"
TAG_GRAB, TAG_COUNTER, TAG_INVINCIBLE, TAG_SUPER = "못 막음", "탄은 못 받음", "무적", "기력 가득"
GUARD_TEXT = {TAG_LOW: "앉아서만 막힌다", TAG_HIGH: "서서만 막힌다", TAG_MIXED: "아래·위를 섞어 친다"}
SUPER_NAME, SUPER_TEXT = "초필살기", "기력이 가득일 때만"
# 올려치기(콤보 설계 6.2·11.5절): 솟구치는 기술과 같은 →↓→ 의 강. 기술표 줄의 딱지·설명
TAG_LAUNCH, LAUNCH_TEXT = "띄우기", "띄운 뒤 떨어질 때 더 친다"
DEMO_STANCE, DEMO_CAUGHT = "받는 자세", "닿으면 되받아침"     # 받아넘기기 시범 칸 오른쪽 위

# ── 화면 배치(screens, A안 '층진 금속 틀')의 글 ──
GAME_NAME = "정부대전"                       # 제목 판(연도는 연도판에서 붙인다)
HINT_MENU = "{up}{down} 고르기 · {main_light} 확인"
HINT_TITLE = "{up}{down} 고르기 · {main_light} 확인 · M 음악"     # 제목 화면 아래(제목 메뉴에는 음악 줄을 두지 않는다, 사용자 2026-11-18 '가')
PICK_HEADINGS = {"team": "팀 짜기", "order": "순서 바꾸기", "practice": "연습"}
PICK_HINT = "{dirs} 고르기 · {main_light} 넣기 · {main_heavy} 빼기"
PICK_HINT_FULL = "{main_light} 확정 · {main_heavy} 빼기"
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
# 제목 회전식 메뉴에서 고른 줄 밑의 설명(제목 명단 띠 설계 2026-11-27 4절). 열쇠는 screens.title_note가 줄에서 가른다.
TITLE_NOTES = {"continue": "하던 대회를 이어서", "new": "주장을 고르고 네 팀과 겨룬 뒤 보스 둘에게 도전",
               "practice": "상대와 무대를 골라 기술 연습", "endings": "본 엔딩을 다시 보기",
               "level": "확인 키로 쉬움 · 보통 · 어려움", "settings": "음악 · 효과음 켜고 끄기"}
ENDINGS_SEEN = "본 엔딩"                      # '본 엔딩 3/20'
ENDING_PARTNER = "함께한 부처"                # 본 칸 아래 띠: '기후부 · 함께한 부처: 산업부'
ENDING_UNSEEN = "아직 보지 못한 엔딩"
ENDING_SKIP_TEXT = "Esc: 건너뛰기"                 # 엔딩에서 Esc 아닌 키를 누르면 오른쪽 아래에
PROLOGUE_TAG = "대회 전날 밤"                     # 첫판 이야기 위 왼쪽 판(`대회 전날 밤 · 기후부`, 4판 대회·첫판 이야기 설계 6.2)
PROLOGUE_SKIP_TEXT = "{main_light}: 다음 · Esc: 건너뛰기"     # 첫판 이야기에서 Z·Esc 아닌 키를 누르면 오른쪽 아래에(설계 6.3)
ENDING_ASK = "엔딩을 건너뛸까요?"                   # 엔딩에서 Esc를 누르면 묻는 창(손질 다섯 설계 10절)
ENDING_KEEP, ENDING_LEAVE = "계속 보기", "건너뛰기"
GALLERY_HINT = "{dirs} 고르기 · {main_light} 보기 · {main_heavy} 돌아가기"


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


def stage_name(stage: int, teams: int) -> str:
    """대진 이름: 1회전~{teams}회전, 중간 보스, 최종 보스 · 예산 심의. teams는 그 대회의 세 명 팀 회전 수
    (Tournament.team_stages: 새 대회 넷, 2026-11-26 전 저장 다섯)."""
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

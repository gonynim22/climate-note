"""「정부대전」 시험용 합성 캐릭터: 실제 자료의 사본에서 동작 하나만 바꿔 새 규칙을 시험한다(4단계).

자료 검사(content)를 거치지 않으므로 그림 장 수는 맞추지 않는다. 규칙·컴퓨터 시험에만 쓰고 그리기 시험에는 쓰지 않는다.
식별자에 `_variant`를 붙인다(컴퓨터 상대는 캐릭터 식별자로 쓰임을 기억해 둔다).
"""
from dataclasses import replace

from ministry_fighter.content import Character, Counter, Hit, Move

GRAB_DAMAGE, GRAB_HOLD = 22, 16
COUNTER_WINDOW, COUNTER_DAMAGE, COUNTER_HOLD = (2, 15), 16, 14


def with_move(base: Character, move: Move) -> Character:
    """base의 사본에서 move.name 동작만 move로 바꾼다."""
    moves = dict(base.moves)
    moves[move.name] = move
    return replace(base, id=f"{base.id}_variant", moves=moves)


def grabber(base: Character) -> Character:
    """국방부의 5분 대기(↓↘→) 약 판을 붙잡기 특수기로 바꾼 사본. 3틱부터 앞 22도트 안을 잡는다."""
    grab = Move("special_rush_light", "special_rush", (3, 3, 14),
                hits=(Hit((3, 5), (0, 6, 22, 30), GRAB_DAMAGE, 0, "none", 0, 0, 0, True),),
                throw=True, toss="throw_toss", hold=GRAB_HOLD)
    return with_move(base, grab)


def counterer(base: Character) -> Character:
    """기후부의 자원 순환(↓↙←) 약 판을 받는 자세로 바꾼 사본. 2~15틱에 닿는 타격을 받는다."""
    stance = Move("special_spin_light", "special_spin", (2, 14, 12),
                  counter=Counter(COUNTER_WINDOW, COUNTER_DAMAGE, "throw_toss", COUNTER_HOLD))
    return with_move(base, stance)


LOB_RISE, LOB_DROP = 56, 4


def lobber(base: Character) -> Character:
    """기후부 바람도 출근한다(↓↘→)의 탄을 약·강·강화판 모두 포물선으로 던지는 사본(재정경제부 동전의 시험용)."""
    moves = dict(base.moves)
    for name in ("special_breeze_light", "special_breeze_heavy", "special_breeze_ex"):
        move = moves[name]
        moves[name] = replace(move, projectile=replace(move.projectile, rise=LOB_RISE, drop=LOB_DROP))
    return replace(base, id=f"{base.id}_variant", moves=moves)


BOSS_HEALTH = 600
BOSS_LINES = {"boss_finance": "여기까지 오셨군요. 이제 제대로 셈해 봅시다.", "boss_budget": "이 대회의 마지막 결재는 제가 합니다."}


def with_bosses(edition):
    """진화 보스 둘을 붙인 연도판(파일 없이 메모리에서): 재경부·기획처를 식별자 boss_finance·boss_budget, 딱지 `진화`,
    체력 600으로 바꾼 사본. 대회·흐름 시험이 보스 자료(진화 보스 과제 6) 전에도 일곱 판을 돌게 한다."""
    bosses = {}
    for ident, base in (("boss_finance", "finance"), ("boss_budget", "budget")):
        source = edition.characters[base]
        bosses[ident] = replace(source, id=ident, tag="진화",
                                stats=replace(source.stats, health=BOSS_HEALTH))
    return replace(edition, bosses=bosses, boss_lines=dict(BOSS_LINES),
                   boss_bases={"boss_finance": "finance", "boss_budget": "budget"})

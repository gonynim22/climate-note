"""「정부대전」 시험용 합성 캐릭터: 실제 자료의 사본에서 동작 하나만 바꿔 새 규칙을 시험한다(4단계).

자료 검사(content)를 거치지 않으므로 그림 장 수는 맞추지 않는다. 규칙·컴퓨터 시험에만 쓰고 그리기 시험에는 쓰지 않는다.
식별자에 `_variant`를 붙인다(컴퓨터 상대는 캐릭터 식별자로 쓰임을 기억해 둔다).
"""
from dataclasses import replace

from ministry_fighter.content import Character, Hit, Move

GRAB_DAMAGE, GRAB_HOLD = 22, 16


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

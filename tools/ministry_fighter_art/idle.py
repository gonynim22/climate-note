"""캐릭터마다 다른 대기 동작(idle 16장)의 몸짓 크기 상한(몸 다양화 설계 5.5, 사용자 결정 '중간' 2026-11-14).

서 있는 자세는 캐릭터마다 다르다(사용자 결정 2026-11-15: 다리 폭·무릎 굽힘·윗몸·손과 장비 높이). 대기 첫 장이 그 캐릭터의
서 있는 자세이고, 몸짓은 그 자세에서 벗어난 거리(키 100 단위)를 장마다 재어 다음을 지킨다. 걷기·기본기·막기는 자세 벌의
공통 자세에서 시작하므로 대기에서 넘어갈 때 자세가 바로 바뀐다(대전 격투 게임의 보통 방식).
게임은 입력이 들어온 그 틱에 대기를 끊는다(`ministry_fighter.fighter._frame`이 대기 장을 `state_tick // 5 % 16`으로 고른다).

- 16장 모두 손(장비를 쥔 손 또는 주먹, 봉에서 뗀 손이면 그 자리)과 장비의 두 끝: hand 이하.
- 그 가운데 big을 넘는 장: big_frames장 이하(큰 몸짓은 짧은 구간에 모은다).
- 발: foot 이하. 윗몸·머리 이동: upper 이하.
- 첫 장(대기는 늘 여기서 시작한다)과 끝 장(되풀이 이음매)은 손·장비 끝·발 모두 first_last 이하.
"""
import math

from tools.ministry_fighter_art import rig

LIMITS = {"hand": 10, "big": 6, "big_frames": 4, "foot": 4, "upper": 6, "first_last": 4}


def _distance(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _hands(pose: rig.Pose) -> tuple:
    return (pose.bh if pose.freeb is None else pose.freeb), (pose.fh if pose.free is None else pose.free)


def reaches_of(animation, stance: rig.Pose, equipped: bool) -> list[dict]:
    """장마다 {"hand", "staff"(장비 두 끝, 맨몸은 0), "foot", "upper"}: 서 있는 자리에서 벗어난 거리."""
    keys = list(animation.keys)
    stance_hands, stance_staff = _hands(stance), rig.staff_of(stance)
    out = []
    for t in range(animation.frames):
        pose = rig.interpolate(keys, t)
        staff = max(_distance(a, b) for a, b in zip(rig.staff_of(pose), stance_staff)) if equipped else 0.0
        out.append({
            "hand": max(_distance(a, b) for a, b in zip(_hands(pose), stance_hands)),
            "staff": staff,
            "foot": max(math.hypot(pose.bfx - stance.bfx, pose.bfl - stance.bfl),
                        math.hypot(pose.ffx - stance.ffx, pose.ffl - stance.ffl)),
            "upper": max(math.hypot(pose.ux - stance.ux, pose.uy - stance.uy),
                         math.hypot(pose.ux + pose.hx - stance.ux - stance.hx, pose.uy + pose.hy - stance.uy - stance.hy)),
        })
    return out


def problems_of(reaches: list[dict]) -> list[str]:
    """상한을 넘는 것마다 한 줄(없으면 빈 목록)."""
    lines = []
    swing = [max(reach["hand"], reach["staff"]) for reach in reaches]
    over = [t for t, value in enumerate(swing) if value > LIMITS["hand"]]
    if over:
        lines.append(f"손·장비가 {LIMITS['hand']}을 넘는 장: {over}")
    big = [t for t, value in enumerate(swing) if value > LIMITS["big"]]
    if len(big) > LIMITS["big_frames"]:
        lines.append(f"{LIMITS['big']}을 넘는 장이 {len(big)}장({LIMITS['big_frames']}장 이하여야 한다): {big}")
    for key, name in (("foot", "발이"), ("upper", "윗몸·머리가")):
        wide = [t for t, reach in enumerate(reaches) if reach[key] > LIMITS[key]]
        if wide:
            lines.append(f"{name} {LIMITS[key]}을 넘는 장: {wide}")
    for name, t in (("첫 장", 0), ("끝 장", len(reaches) - 1)):
        reach = reaches[t]
        if max(reach["hand"], reach["staff"], reach["foot"]) > LIMITS["first_last"]:
            lines.append(f"{name}의 손·장비·발이 {LIMITS['first_last']}을 넘는다")
    return lines


def standing(animation) -> rig.Pose:
    """그 대기 동작의 서 있는 자세(첫 장)."""
    return animation.keys[0][1]


def problems_in(animation, equipped: bool) -> list[str]:
    """대기 동작 하나가 제 서 있는 자세에서 상한을 넘는 것마다 한 줄."""
    return problems_of(reaches_of(animation, standing(animation), equipped))


def reaches(character_id: str) -> list[dict]:
    from tools.ministry_fighter_art import sheet                 # sheet가 겉모습을 모두 불러오므로 쓸 때만

    source = sheet.CHARACTERS[character_id]
    animation = sheet.animations(character_id)["idle"]
    return reaches_of(animation, standing(animation), source.stance == "equipped")


def problems(character_id: str) -> list[str]:
    return problems_of(reaches(character_id))


def peak(character_id: str) -> int:
    """손·장비가 가장 크게 벗어난 대기 장(같으면 앞 장). 줄 세운 영상의 '몸짓 도중 끊기는 장면'에 쓴다."""
    swing = [max(reach["hand"], reach["staff"]) for reach in reaches(character_id)]
    return swing.index(max(swing))

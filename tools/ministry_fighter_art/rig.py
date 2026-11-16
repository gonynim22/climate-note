"""뼈대 자세. 좌표는 키 100 단위이고 캐릭터는 오른쪽을 본다(x는 앞, y는 아래로 큰 값, 발바닥이 99.5쯤).

- 자세(Pose)는 손·발 위치와 윗몸 이동이고, 팔꿈치·무릎은 뼈 길이로 계산한다(ik).
- 윗몸(머리·몸통)은 도트 한 칸 단위로만 움직인다. 얼굴이 흔들려 보이지 않게 하려는 것이다.
- 동작은 자세 몇 개(키프레임)와 그 사이 보간(smoothstep)이다.
"""
from dataclasses import dataclass, field, fields, replace
import math

TAU = math.pi * 2
BOB = (0, 0, 1, 1, 1, 1, 0, 0)          # 숨 고르기: 8장 주기로 윗몸이 한 칸 내려간다
THIGH, SHIN, UPPER_ARM, FOREARM = 16, 12.5, 9.5, 8
FLOOR_Y = 94                             # 무릎이 이보다 내려가면 땅에 묻힌다


def js_round(value: float) -> int:
    """시안(JavaScript)의 Math.round: .5는 올린다."""
    return math.floor(value + 0.5)


@dataclass(frozen=True)
class Pose:
    """기본값은 장비 자세의 서 있는 모습(시안의 K0)이다."""
    ux: float = 0                        # 윗몸 가로 이동
    uy: float = 0                        # 윗몸 세로 이동(아래로 +)
    bh: tuple = (-12, 64)                # 뒷손
    fh: tuple = (21, 50)                 # 앞손
    ffx: float = 17                      # 앞발 x
    ffl: float = 0                       # 앞발 들기
    bfx: float = -20                     # 뒷발 x
    bfl: float = 0                       # 뒷발 들기
    spin: float = TAU / 16               # 바람개비가 한 장에 도는 각
    amp: float = 1                       # 머리끈·묶은 머리 흔들림 크기
    bob: float = 1                       # 숨 고르기(0.5 넘으면 켬)
    tilt: float = 0                      # 엉덩이를 중심으로 온몸을 기울인다(라디안, 앞으로 +). 넘어지기용
    face: str = "open"                   # 표정: open·shut·happy·tired
    sit: float = 0                       # 0.5 넘으면 무릎을 위로 세운다(바닥에 앉은 자세)
    hx: float = 0                        # 머리만 따로 움직이는 양(윗몸 기준)
    hy: float = 0
    free: tuple | None = None            # 앞손을 봉에서 뗀 자리(없으면 봉을 잡은 fh)
    freeb: tuple | None = None           # 뒷손을 봉에서 뗀 자리(없으면 봉을 잡은 bh)
    boost: float = 0                     # 뒤꿈치 로켓 불꽃 크기 0~1(중기부만 그린다, 4묶음 계획 과제 2)
    cast: float = 0                      # 노 끝에 펼친 그물 크기 0~1(해수부만 그린다, 4묶음 계획 과제 4)
    sack: float = 0                      # 0.5 넘으면 쌀 포대를 등에서 내려 뗀 뒷손에 쥔다(농식품부만 그린다, 5묶음 계획 과제 2)

    def but(self, **changes) -> "Pose":
        return replace(self, **{key: tuple(value) if isinstance(value, list) else value
                                for key, value in changes.items()})


# 맨몸 자세의 서 있는 모습: 앞 주먹은 턱 아래 앞에, 뒷 주먹은 가슴 앞에 둔다(손이 얼굴을 가리지 않게).
BARE_STANCE = Pose(bh=(4, 51), fh=(22, 48), spin=0)


def _mix(a, b, u: float):
    if isinstance(a, str):
        return a if u < 0.5 else b       # 낱말은 가까운 키의 것
    if isinstance(a, tuple):
        return tuple(x + (y - x) * u for x, y in zip(a, b))
    return a + (b - a) * u


_FREE_HANDS = {"free": "fh", "freeb": "bh"}


def _blend(a: "Pose", b: "Pose", u: float) -> "Pose":
    values = {}
    for f in fields(Pose):
        x, y = getattr(a, f.name), getattr(b, f.name)
        grip = _FREE_HANDS.get(f.name)
        if grip is not None:             # 뗀 손은 봉을 잡은 자리에서 출발하고 그 자리로 돌아온다
            if x is None and y is None:
                values[f.name] = None
                continue
            x = getattr(a, grip) if x is None else x
            y = getattr(b, grip) if y is None else y
        values[f.name] = _mix(x, y, u)
    return Pose(**values)


def interpolate(keys: list, t: float) -> Pose:
    """keys는 [(장 번호, Pose), ...]. 두 키 사이는 smoothstep으로 잇는다."""
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            u = 0 if t1 == t0 else (t - t0) / (t1 - t0)
            u = u * u * (3 - 2 * u)
            return _blend(a, b, u)
    return keys[0][1] if t < keys[0][0] else keys[-1][1]


def ik(root, end, length1: float, length2: float, pick):
    """두 뼈의 가운데 관절. 두 답 가운데 pick(p1, p2)가 참이면 p1을 고른다."""
    dx, dy = end[0] - root[0], end[1] - root[1]
    d = max(0.01, math.hypot(dx, dy))
    dd = min(d, length1 + length2 - 0.01)
    a = (length1 * length1 - length2 * length2 + dd * dd) / (2 * dd)
    h = math.sqrt(max(0, length1 * length1 - a * a))
    ux, uy = dx / d, dy / d
    kx, ky = root[0] + ux * a, root[1] + uy * a
    p1, p2 = (kx - uy * h, ky + ux * h), (kx + uy * h, ky - ux * h)
    return p1 if pick(p1, p2) else p2


def _forward(a, b):
    return a[0] >= b[0]


def _down(a, b):
    return a[1] >= b[1]


def _back(a, b):
    return a[0] <= b[0]


def _up(a, b):
    return a[1] <= b[1]


def _knee_above_ground(a, b):
    """무릎은 앞으로 굽힌다. 다만 깊이 앉아 그 무릎이 땅 밑으로 가면 위쪽 답을 고른다."""
    front, other = (a, b) if a[0] >= b[0] else (b, a)
    return (front if front[1] <= FLOOR_Y or other[1] > front[1] else other) is a


def staff_of(pose: Pose):
    """두 손을 지나는 봉의 뒤 끝과 앞 끝."""
    dx, dy = pose.fh[0] - pose.bh[0], pose.fh[1] - pose.bh[1]
    d = max(0.01, math.hypot(dx, dy))                # 맨몸 자세는 두 손이 한 자리에 올 수 있다
    dx, dy = dx / d, dy / d
    return (pose.bh[0] - dx * 24, pose.bh[1] - dy * 24), (pose.fh[0] + dx * 28, pose.fh[1] + dy * 28)


@dataclass
class Skeleton:
    s: float
    ux_px: int
    uy_px: int
    ux: float
    uy: float
    bh: tuple
    fh: tuple
    ang: float
    sw: float
    fl: float
    sh_b: tuple
    sh_f: tuple
    hip_b: tuple
    hip_f: tuple
    an_b: tuple
    an_f: tuple
    kn_b: tuple
    kn_f: tuple
    el_b: tuple
    el_f: tuple
    tail: tuple
    tip: tuple
    shadow_x: float
    hx: float = 0                        # 머리 무리(머리·묶은 머리·머리끈·새싹)의 이동. 윗몸 이동을 포함한다
    hy: float = 0
    hx_px: int = 0
    hy_px: int = 0
    tilt: float = 0
    pivot: tuple = (0, 70)
    face: str = "open"
    fx: dict = field(default_factory=dict)      # 효과 부위가 쓰는 값(회오리·별)
    boost: float = 0                     # 뒤꿈치 로켓 불꽃 크기(Pose.boost)
    cast: float = 0                      # 노 끝에 펼친 그물 크기(Pose.cast)
    sack: float = 0                      # 쌀 포대를 손에 쥐었나(Pose.sack)


def solve(pose: Pose, *, n: int, tick: int, vel: float, angle: float) -> Skeleton:
    """자세 → 뼈대. tick은 숨·흔들림의 박자, vel은 앞 장에서 윗몸이 움직인 양, angle은 바람개비 각."""
    s = n / 100
    bob_px = BOB[tick % 8] if pose.bob > 0.5 else 0
    ux_px, uy_px = js_round(pose.ux * s), bob_px + js_round(pose.uy * s)
    ux, uy = ux_px / s, uy_px / s
    hx_px, hy_px = ux_px + js_round(pose.hx * s), uy_px + js_round(pose.hy * s)
    sh_b, sh_f = (-9 + ux, 50 + uy), (9 + ux, 50 + uy)
    hip_b, hip_f = (-5 + ux * 0.6, 70 + uy), (5 + ux * 0.6, 70 + uy)
    an_b, an_f = (pose.bfx, 93 - pose.bfl), (pose.ffx, 93 - pose.ffl)
    tail, tip = staff_of(pose)
    knee = _up if pose.sit > 0.5 else _knee_above_ground
    back_hand = pose.bh if pose.freeb is None else pose.freeb
    front_hand = pose.fh if pose.free is None else pose.free
    return Skeleton(
        s=s, ux_px=ux_px, uy_px=uy_px, ux=ux, uy=uy, bh=back_hand, fh=front_hand, ang=angle,
        hx=hx_px / s, hy=hy_px / s, hx_px=hx_px, hy_px=hy_px,
        tilt=pose.tilt, pivot=(ux * 0.6, 70 + uy), face=pose.face,
        sw=math.sin(tick / 16 * TAU) * 2.4 * pose.amp - vel * 1.4,
        fl=math.sin(tick / 8 * TAU + 1) * 2.2 * pose.amp - vel * 1.2,
        sh_b=sh_b, sh_f=sh_f, hip_b=hip_b, hip_f=hip_f, an_b=an_b, an_f=an_f,
        kn_b=ik(hip_b, an_b, THIGH, SHIN, knee), kn_f=ik(hip_f, an_f, THIGH, SHIN, knee),
        el_b=ik(sh_b, back_hand, UPPER_ARM, FOREARM, _back), el_f=ik(sh_f, front_hand, UPPER_ARM, FOREARM, _down),
        tail=tail, tip=tip, shadow_x=ux * 0.6, boost=pose.boost, cast=pose.cast, sack=pose.sack,
    )


def animate(keys: list, count: int, *, n: int = 36, loop: bool = True) -> tuple[list[Skeleton], list[Pose]]:
    """키프레임 → count장의 뼈대와 보간된 자세. loop면 끝이 처음으로 이어지고 바람개비가 온 바퀴로 맞는다."""
    poses = [interpolate(keys, t) for t in range(count)]
    angles = [0.0]
    for pose in poses:
        angles.append(angles[-1] + pose.spin)
    if loop and angles[-1]:
        turns = max(1, js_round(angles[-1] / TAU))
        angles = [angle * turns * TAU / angles[-1] for angle in angles]
    skeletons = []
    for t, pose in enumerate(poses):
        before = poses[t - 1] if (t or loop) else pose
        skeletons.append(solve(pose, n=n, tick=t, vel=pose.ux - before.ux, angle=angles[t]))
    return skeletons, poses

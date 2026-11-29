"""1대1 한 판. Qt를 쓰지 않는다.

틱마다 step(왼쪽 입력, 오른쪽 입력)을 한 번 부른다. 입력은 각자 바라보는 쪽 기준의 InputFrame이다.
같은 입력 기록이면 같은 결과가 나온다(시계·난수를 쓰지 않는다).

- 두 사람은 서로 겹치지 않고, 무대 끝과 한 화면 폭(MAX_SPREAD) 밖으로 나가지 못한다.
- 같은 틱의 타격은 양쪽 모두 판정한 뒤에 한꺼번에 적용한다(서로 때리면 둘 다 맞는다).
- 체력이 다하거나 시간이 끝나면 phase가 "over"가 되고 그 뒤에는 입력이 먹지 않는다.
- 초필살기(컷인 설계 2026-11-18): 시작한 사람·틱·멈춤 길이(super_from)와 마지막 타격(그 전에 KO면 KO시킨 타격)이 맞은
  틱·자리(super_finish)를 적는다. 그리기(hud 컷인·마무리)만 쓰고 규칙에는 쓰지 않는다. 초필살기(그 탄 포함)가 맞힌 타격은 큰 별(super_star)이다.
- 받아넘기기(표시 설계 2026-11-19): 받은 순간의 틱·받은 사람·자리(caught)를 적는다. 그리기(hud '회수!')만 쓴다.
- 치면서 받는 동작(2026-11-22 법 앞에 평등): 받는 창이 있는 동작의 타격이 막히지 않고 맞으면 받아넘김과 같은 마무리(_toss)로
  넘긴다(caught는 적지 않는다). 서로의 받는 창에 치면 둘 다 풀리고, 받는 창 전에 서로 때리면 둘 다 보통 타격이다.
- 효과음(효과음 설계 4.4절, 2026-11-20): 틱마다 sounds를 비우고 그 틱의 사건(맞음·막음·잡기·받아넘기기·탄·멈춤 기술·
  넘어져 눕기·KO·시간 끝)을 소리 이름(sfx.NAMES)으로 적는다. 흐름(flow.Game)이 모아 창·체험판에 넘긴다. 규칙·snapshot에는 쓰지 않는다.
- 콤보(콤보 설계 4.3~4.5절, 2026-11-20): 공격자마다 이어 맞힌 수(combos)를 센다. 맞는 쪽이 직전 타격 뒤로 한 번도
  움직일 수 없었으면(맞은 경직·뜬 상태·붙들림) 이어진 것이고, 그렇지 않으면 1부터다. 콤보의 몇 번째 동작(탄)인지로
  피해를 줄인다(combo_damage, 기력도 줄인 피해로 번다. 한 동작의 여러 타격은 같은 번째라 초필살기 혼자는 줄지 않는다). combo_marks는 (수, 마지막으로 맞힌 틱)이고 그리기(hud 'N HIT')만 쓴다.
  뜬 상대(launched)는 몸이 부딪히지 않고, 받아치기 상한을 채우면 새 동작·새 탄에 맞지 않는다(Fighter.accepts).
- 연습 판(practice)은 끝나지 않는다: 시간이 없고 체력은 1 밑으로 내려가지 않으며, 두 사람이 움직일 수 있는 자세로
  마지막으로 체력이 깎인 뒤 PRACTICE_REFILL틱이 지나면 두 사람 체력과 왼쪽(나) 기력이 가득 찬다.
"""
from dataclasses import dataclass, replace

from ministry_fighter.content import Character
from ministry_fighter.fighter import HELD_TICKS, MAX_METER, Fighter
from ministry_fighter import prelude as prelude_rules, throws
from ministry_fighter.inputs import InputFrame
from ministry_fighter.prelude import Prelude
from ministry_fighter.view_math import STAGE_W, SUB

START_GAP = 70          # 시작할 때 두 사람 사이(도트)
WALL = 18               # 무대 끝에서 이만큼(도트) 안쪽까지만 간다. 끝에 서도 몸이 화면에 다 보인다
MAX_SPREAD = 188        # 두 사람이 벌어질 수 있는 거리(도트). 화면 224에서 양쪽 18씩 남는다
JUMP_OVER = 20          # 높이가 이만큼(도트) 다르면 몸이 부딪히지 않는다
SETTLE_STEP = 3         # 넘어지는 동안 겹친 몸이 땅에 닿은 뒤 한 틱에 벌어지는 거리(도트, 둘 합). 한 번에 튕기지 않게(5단계 ①)
HIT_PAUSE, BLOCK_PAUSE = 4, 2       # 닿은 순간 잠깐 멈추는 틱(타격감)
HEAVY_DAMAGE = 9        # 이 피해 이상이거나 넘어뜨리는 타격은 센 타격 소리(hit_heavy, 효과음 설계 4.4절)
EFFECT_TICKS = 12
SPARK_HEIGHT = 18       # 강화판 효과를 띄우는 높이(도트, 가슴께)
SUPER = "super"         # 초필살기 동작 이름(모든 캐릭터 같다)
SUPER_LIVE = 20         # 초필살기 멈춤 가운데 끝쪽 이만큼(틱)만 입력을 기억한다(컷인 전 멈춤 길이). 그 앞은 연출 시간
TICKS_PER_SECOND = 60
ROUND_TICKS = 2700       # 한 판의 시간(틱, 45초). 60초에서 줄였다(사용자 결정 2026-11-17, 5단계 ① 과제 4: 대회 길이)
PRACTICE_REFILL = 60    # 연습 판: 마지막으로 체력이 깎인 뒤 이만큼(틱) 지나면 가득 찬다
_STUNNED =("block_stand", "block_crouch", "hit_high", "hit_low")
_NEUTRAL = InputFrame()
# 콤보의 1·2·…번째 동작(탄)의 피해(%). 그 뒤는 COMBO_FLOOR. 일곱째부터를 더 깎은 것은 찾아 둔 가장 센 콤보(국방부
# 9타 여덟 동작, 73/144)가 최대 체력의 절반을 넘지 않게 하려는 것이다(검토 2026-11-20. 여섯 동작 보기 콤보는 그대로)
COMBO_SCALE = (100, 100, 85, 75, 65, 55, 45)
COMBO_FLOOR = 40
_COMBO_STATES = ("hit_high", "hit_low", "launched", "held")     # 맞는 쪽이 움직일 수 없어 콤보가 이어지는 상태
_AIRBORNE = ("fall", "launched")            # 몸이 부딪히지 않고, 땅에 닿으면 먼지·쿵이 나는 상태
CARRY_STEP = 6          # 붙든 뜬 상대를 공격자 앞으로 데려갈 때 한 틱에 옮기는 거리(도트)


def combo_damage(damage: int, nth: int) -> int:
    """콤보의 nth번째(1부터) 동작·탄의 타격이 주는 피해(정수 내림, 최소 1). 한 동작의 여러 타격은 같은 번째다."""
    share = COMBO_SCALE[nth - 1] if nth <= len(COMBO_SCALE) else COMBO_FLOOR
    return max(1, damage * share // 100)


@dataclass
class Shot:
    """날아가는 탄."""
    owner: int
    spec: object                         # content.Projectile
    x: int                               # 1/16 도트
    y: int
    direction: int
    hits_left: int
    cooldown: int = 0
    age: int = 0
    vy: int = 0                          # 올라가는 속도(포물선 탄, 1/16 도트/틱)
    strong: bool = False                 # 초필살기가 낸 탄(맞히면 큰 별, 마지막 타격이 마무리)
    serial: int = 0                      # 탄마다 다른 번호(뜬 상대가 '같은 탄의 다음 타격'을 알아본다)

    def box(self) -> tuple:
        x1, y1, x2, y2 = (value * SUB for value in self.spec.box)
        return self.x + x1, self.y + y1, self.x + x2, self.y + y2


@dataclass
class Effect:
    """별·바람 고리·먼지. 자리는 도트."""
    name: str
    x: int
    y: int
    age: int = 0


def _side(value: int) -> int:
    return (value > 0) - (value < 0)


def _parting(a, b) -> int:
    """지금도 움직이기 전에도 같은 자리일 때 b가 갈 쪽. 자리를 맞바꿔도(거울) 결과가 같게 정한다.

    보는 쪽이 다르면 서로 마주 본 대로(a가 오른쪽을 보면 b가 오른쪽). 같으면(벽에서 위로 넘다 내려온 경우)
    높이 뜬 쪽이 무대 가운데 쪽으로 간다. 그것도 같으면 왼쪽 자리의 보는 쪽을 쓴다(거울 판에서 생길 수 없다).
    """
    if a.facing != b.facing:
        return 1 if a.facing > 0 else -1
    middle = 1 if a.x < STAGE_W * SUB // 2 else -1
    if a.y != b.y:
        return middle if b.y > a.y else -middle
    return 1 if a.facing > 0 else -1


def _is_super(fighter: Fighter) -> bool:
    return fighter.move is not None and fighter.move.name == SUPER


def _hit_sound(hit, *, blocked: bool = False, strong: bool = False, grab: bool = False) -> str:
    """닿은 타격의 소리 이름: 막음 → 초필살기 → 잡기 → 센·약한 타격 차례로 고른다."""
    if blocked:
        return "block"
    if strong:
        return "crash"
    if grab:
        return "throw"
    return "hit_heavy" if hit.knockdown or hit.damage >= HEAVY_DAMAGE else "hit_light"


def _overlap(a: tuple, b: tuple) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _guarded(stance: str | None, guard: str) -> bool:
    if stance is None or guard == "none":
        return False
    return guard == "any" or (guard == "low" and stance == "crouch") or (guard == "high" and stance == "stand")


class Match:
    def __init__(self, left: Character, right: Character, *, round_ticks: int | None = None, intro=True,
                 health: tuple = (None, None), meter: tuple = (0, 0), practice: bool = False,
                 prelude: Prelude | None = None):
        """intro는 둘 다(참·거짓) 또는 (왼쪽, 오른쪽) 짝이다. 3대3에서는 새로 나온 사람만 등장 동작을 하고
        health·meter로 이어 싸우는 사람의 체력·기력을 넘긴다. practice면 끝나지 않는 연습 판이다. prelude가 있으면 등장 앞에
        겨루기 앞 연출(맞수·무대 변신, prelude 모듈)을 돌린다: 그동안 시계가 가지 않고 누구도 움직이거나 맞지 않는다."""
        middle = STAGE_W * SUB // 2
        half = START_GAP * SUB // 2
        intros = tuple(intro) if isinstance(intro, tuple) else (intro, intro)
        self.fighters = (Fighter(left, middle - half, 1, intro=intros[0], health=health[0], meter=meter[0]),
                         Fighter(right, middle + half, -1, intro=intros[1], health=health[1], meter=meter[1]))
        self.projectiles: list[Shot] = []
        self.effects: list[Effect] = []
        self.round_ticks = ROUND_TICKS if round_ticks is None else round_ticks
        self._was_falling = False        # 지난 틱에 누가 넘어지는 중이었는가(_keep_apart)
        self._settling = False           # 넘어지며 겹친 몸을 천천히 떼는 중
        self._carries: dict = {}         # 잡힌 쪽 자리 → [잡은 동작의 표, 붙든 틱, 잡힌 순간 (x, y), 붙드는 틱, 휘돌림]
        self.tick = 0                    # 지나간 모든 틱
        self.clock = 0                   # 겨룬 틱(등장·멈춤은 세지 않는다)
        self.phase = "intro" if any(intros) else "fight"
        self.has_intro = any(intros)     # 등장이 있던 판인가(상태 표시의 READY·FIGHT!)
        self.prelude = prelude           # 겨루기 앞 연출(없으면 None)
        self.prelude_tick = 0            # 앞 연출 안의 틱
        self.prelude_end = 0             # 앞 연출이 끝난 tick(없으면 0, 상태 표시의 READY가 여기서 센다)
        if prelude is not None:
            self.phase = "prelude"
            self._dress()
        self.over_tick: int | None = None   # phase가 "over"가 된 틱(상태 표시의 도장이 이 틱부터 센다)
        self.result: str | None = None   # "left"·"right"·"draw"
        self.reason: str | None = None   # "ko"·"time"
        self.freeze = 0                  # 화면이 멈춘 남은 틱(필살기·타격 순간)
        self.flash = 0                   # 필살기 번쩍임이 남은 틱(그리기용)
        self.super_from: tuple | None = None     # (사람 번호, 시작 틱, 멈춤 틱): 초필살기 컷인(그리기용)
        self.super_finish: tuple | None = None   # (틱, x, y 도트): 초필살기 마지막 타격이 맞은 순간(그리기용)
        self.caught: tuple | None = None         # (틱, 받은 사람 번호, x 도트): 마지막 받아넘기기(그리기용)
        self.practice = practice
        self._calm = 0                   # 연습 판: 마지막으로 체력이 깎인 뒤 지난 틱
        self._seen_health = tuple(fighter.health for fighter in self.fighters)
        self.sounds: list[str] = []      # 이번 틱의 효과음 이름(step 맨 앞에서 비운다, 소리용)
        self.combos = [0, 0]             # 공격자 자리마다 지금 이어지는 콤보 수(피해 보정에 쓴다: 규칙 상태)
        self.combo_marks: list = [None, None]    # 공격자 자리마다 (콤보 수, 마지막으로 맞힌 틱)(그리기용)
        self._combo_moves = [0, 0]       # 그 콤보에 든 동작·탄의 수(피해 보정은 동작 단위로 센다)
        self._combo_source: list = [None, None]  # 그 콤보에서 마지막으로 맞힌 동작·탄의 표
        self._shot_serial = 0

    # ── 틱 ──
    def step(self, left_frame: InputFrame, right_frame: InputFrame) -> None:
        self.sounds = []
        self.tick += 1
        self._age_effects()
        if self.freeze > 0:
            cinematic = self.cinematic
            self.freeze -= 1
            self.flash = max(0, self.flash - 1)
            if self.phase == "fight" and not cinematic:      # 멈춘 사이의 입력은 기억해 둔다(컷인 연출 시간은 빼고)
                for fighter, frame in zip(self.fighters, (left_frame, right_frame)):
                    fighter.remember(frame)
            return
        if self.phase == "prelude":
            self._step_prelude()
            return
        if self.phase == "intro":
            for fighter in self.fighters:
                fighter.step(_NEUTRAL)
            if all(fighter.state != "intro" for fighter in self.fighters):
                self.phase = "fight"
            return
        if self.phase == "over":
            before = [fighter.state for fighter in self.fighters]
            for fighter in self.fighters:
                fighter.step(_NEUTRAL)
            for was, fighter in zip(before, self.fighters):
                self._note_landing(was, fighter)       # KO로 넘어지던 사람도 끝난 뒤에 쿵
            self._carry_held()                         # 판을 끝낸 잡기도 붙들어 던진다(최종 검토 I1)
            self._keep_apart()
            for fighter in self.fighters:
                fighter.settle_trail()
            return
        self._fight(left_frame, right_frame)

    def _step_prelude(self) -> None:
        """앞 연출 한 틱: 누구도 step하지 않는다(입력·판정·시계 없음). 길이에 닿으면 등장(없으면 겨루기)으로."""
        self.prelude_tick += 1
        if self.prelude_tick >= self.prelude.length:
            for fighter in self.fighters:
                fighter.look = fighter.pose = None
            self.phase = "intro" if self.has_intro else "fight"
            self.prelude_end = self.tick
            return
        self._dress()
        self.sounds.extend(prelude_rules.sounds(self.prelude, self.prelude_tick))

    def _dress(self) -> None:
        """지금 앞 연출 틱의 그릴 캐릭터·장을 두 사람에게 매긴다."""
        for side, fighter in enumerate(self.fighters):
            fighter.look = prelude_rules.look(self.prelude, side, self.prelude_tick)
            fighter.pose = prelude_rules.pose(self.prelude, side, self.prelude_tick)

    def _fight(self, left_frame: InputFrame, right_frame: InputFrame) -> None:
        a, b = self.fighters
        for index, me in enumerate(self.fighters):
            me.facing = self._turned(index)
        before = [fighter.state for fighter in self.fighters]
        places = (a.x, b.x)
        # 잡을 거리와 탄은 누구도 움직이기 전에 본다(먼저 움직이는 쪽에 유리함이 없게)
        ready = [(self._throwable(me, other), all(shot.owner != index for shot in self.projectiles))
                 for index, (me, other) in enumerate(((a, b), (b, a)))]
        for (me, frame), (throwable, free) in zip(((a, left_frame), (b, right_frame)), ready):
            me.step(frame, throwable=throwable, projectile_free=free)
        for index, fighter in enumerate(self.fighters):
            shot = fighter.take_projectile()
            if shot is not None:
                self._shot_serial += 1
                self.projectiles.append(Shot(index, shot, fighter.x + fighter.facing * shot.x * SUB,
                                             shot.y * SUB, fighter.facing, shot.hits, vy=shot.rise,
                                             strong=_is_super(fighter), serial=self._shot_serial))
                self.sounds.append("shot")
            spark = fighter.take_spark()
            if spark is not None:
                self.effects.append(Effect(spark, fighter.x // SUB, SPARK_HEIGHT))
            pause = fighter.take_freeze()
            if pause:
                self.freeze = self.flash = pause
                self.sounds.append("special")
                if _is_super(fighter):
                    self.super_from = (index, self.tick, pause)
            if before[index] in ("air", *_AIRBORNE) and fighter.state in ("land", "down", "exhausted"):
                self.effects.append(Effect("dust", fighter.x // SUB, 0))
            self._note_landing(before[index], fighter)
        for side in (0, 1):                      # 맞는 쪽이 움직일 수 있게 됐으면(또는 무적으로 갔으면) 그 콤보는 끝났다
            if self.fighters[1 - side].state not in _COMBO_STATES:
                self.combos[side] = 0
        self._carry()
        self._carry_held()
        self._keep_apart(places)
        for fighter in self.fighters:
            fighter.settle_trail()                # 잔상 자리는 밀려난 뒤의 최종 자리(달리기 점프 최종 검토 I2)
        self._resolve_hits()
        self._move_shots()
        self.clock += 1
        self._judge()

    def _note_landing(self, was: str, fighter: Fighter) -> None:
        """넘어지던(fall)·떠 있던(launched) 사람이 땅에 누웠다(down, KO면 exhausted): 쿵."""
        if was in _AIRBORNE and fighter.state in ("down", "exhausted"):
            self.sounds.append("down")

    @property
    def cinematic(self) -> bool:
        """이번 틱이 초필살기 컷인의 연출 시간인가: 멈춤 가운데 끝쪽 SUPER_LIVE틱 앞(2026-11-18, 멈춤 20 → 36틱).
        이 틱의 입력은 기억하지 않고 컴퓨터 상대도 생각을 멈춘다. 그래서 끝쪽 SUPER_LIVE틱은 예전 멈춤과 똑같이 흐르고
        멈춤 길이가 승률을 바꾸지 않는다. 사람은 컷인이 끝나 갈 때 누른 단추가 그대로 남는다."""
        return self.phase == "fight" and self.flash > SUPER_LIVE

    def _turned(self, index: int) -> int:
        me, other = self.fighters[index], self.fighters[1 - index]
        if me.can_turn() and me.x != other.x:
            return 1 if other.x > me.x else -1
        return me.facing

    def facing_next(self, index: int) -> int:
        """다음 step에서 index번 사람이 볼 쪽. 키의 좌우를 앞·뒤로 바꿀 때 이 쪽을 기준으로 한다.

        지금 보는 쪽으로 바꾸면 상대 밑을 지나 돌아서는 틱에 앞·뒤가 한 틱 뒤집힌다.
        """
        if self.phase == "fight" and self.freeze == 0:
            return self._turned(index)
        return self.fighters[index].facing

    def _throwable(self, me: Fighter, other: Fighter) -> bool:
        return (other.grounded() and other.hurtbox() is not None and other.state not in _STUNNED
                and not other.grab_safe() and abs(other.x - me.x) <= me.stats.throw_range * SUB
                and (other.x - me.x) * me.facing > 0)

    # ── 자리 ──
    def _keep_apart(self, before: tuple | None = None) -> None:
        """무대 안에 두고, 겹치면 밀어내고, 한 화면 폭보다 벌어지지 않게 한다. before는 이 틱에 움직이기 전의 x."""
        a, b = self.fighters
        low, high = WALL * SUB, (STAGE_W - WALL) * SUB
        a.x, b.x = min(max(a.x, low), high), min(max(b.x, low), high)
        falling = any(fighter.state in _AIRBORNE for fighter in self.fighters)
        solid = (abs(a.y - b.y) < JUMP_OVER * SUB
                 and all(fighter.state not in ("held", *_AIRBORNE) for fighter in self.fighters))
        need = (a.stats.width + b.stats.width) * SUB // 2
        overlapping = solid and abs(b.x - a.x) < need
        # 넘어지는 동안은 몸이 부딪히지 않아 겹칠 수 있다: 땅에 닿은 뒤에는 한 번에 튕기지 않고 SETTLE_STEP씩 뗀다(4묶음 사소 ①)
        self._settling = overlapping and (self._settling or self._was_falling)
        self._was_falling = falling
        if overlapping:
            side = _side(b.x - a.x) or (_side(before[1] - before[0]) if before else 0) or _parting(a, b)
            # b가 있는 쪽. 같은 자리면 움직이기 전의 순서로, 그것도 같으면 _parting으로
            gap = abs(b.x - a.x)
            shove = min(need - gap, SETTLE_STEP * SUB) if self._settling else need - gap     # 이 틱에 벌릴 거리
            half = (shove + 1) // 2                                              # 홀수면 올려서 양쪽에 똑같이
            a.x -= side * half
            b.x += side * half
            if a.x < low or a.x > high:                                          # 벽에 막힌 쪽 대신 다른 쪽이 물러난다
                a.x = min(max(a.x, low), high)
                b.x = a.x + side * (gap + shove)
            elif b.x < low or b.x > high:
                b.x = min(max(b.x, low), high)
                a.x = b.x - side * (gap + shove)
        spread = abs(b.x - a.x) - MAX_SPREAD * SUB
        if spread > 0:                                                           # 멀어진 쪽을 되돌린다
            side = 1 if b.x > a.x else -1
            went_a = max(0, (before[0] - a.x) * side) if before else 0
            went_b = max(0, (b.x - before[1]) * side) if before else 0
            total = went_a + went_b
            if total:                                                            # 멀어진 만큼 나눠 되돌린다(올림)
                back_a, back_b = -(-spread * went_a // total), -(-spread * went_b // total)
            else:
                back_a = back_b = (spread + 1) // 2
            a.x += side * back_a
            b.x -= side * back_b

    def _at_wall(self, fighter: Fighter, toward: int) -> bool:
        return fighter.x <= WALL * SUB if toward < 0 else fighter.x >= (STAGE_W - WALL) * SUB

    # ── 판정 ──
    def _resolve_hits(self) -> None:
        a, b = self.fighters
        landed, caught = [], []
        for attacker, defender in ((a, b), (b, a)):
            body = defender.hurtbox()
            if body is None:
                continue
            for index, box, hit in attacker.active_hits():
                if not _overlap(box, body):
                    continue
                grab = attacker.move.throw
                if not grab and defender.catching():             # 받는 창에 닿은 타격: 받아넘긴다(잡기는 받지 못한다)
                    caught.append((attacker, defender, index, box, body))
                    break
                if grab and not (defender.grounded() and defender.state not in _STUNNED and not defender.grab_safe()):
                    continue
                if not defender.accepts(self._move_source(attacker)):    # 받아치기 상한을 채운 뜬 상대: 새 동작은 지나간다
                    continue
                landed.append((attacker, defender, index, box, body, hit, grab))
                break
        if len(caught) == 2 and caught[0][0] is caught[1][1]:   # 서로의 받는 창에 치면 둘 다 풀린다(서로 잡기와 같다)
            for attacker, _defender, index, _box, _body in caught:
                attacker.connected.add(index)                    # 치면서 받는 동작은 닿았으니 받는 창도 닫힌다
                attacker.shove(8 * SUB, -attacker.facing)
            return
        for attacker, defender, index, box, body in caught:     # 받음은 그 틱의 다른 판정보다 먼저다
            self._catch(attacker, defender, index, box, body)
        if caught:                       # 받은·받힌 사람이 낀 같은 틱의 다른 타격은 없던 일이다(치면서 받는 동작이 두 번 넘기지 않게)
            involved = [fighter for item in caught for fighter in item[:2]]
            landed = [item for item in landed if not any(item[0] is fighter or item[1] is fighter for fighter in involved)]
        if len(landed) == 2 and landed[0][6] != landed[1][6]:        # 같은 틱의 잡기 대 타격: 타격이 이긴다
            landed = [item for item in landed if not item[6]]
        if len(landed) == 2 and all(item[6] for item in landed):     # 서로 잡으면 둘 다 풀린다
            for attacker, _defender, index, _box, _body, _hit, _grab in landed:
                attacker.connected.add(index)
                attacker.shove(8 * SUB, -attacker.facing)
            return
        # 막았는지는 아무도 맞기 전의 자세로 정한다(서로 때리면 둘 다 맞는다)
        blocks = [_guarded(defender.blocking(), hit.guard) for _a, defender, _i, _b, _body, hit, _g in landed]
        standing = [attacker.grounded() for attacker, *_rest in landed]      # 되밀림도 맞기 전의 자세로 정한다
        # 초필살기 타격인지·마지막 타격인지도 맞기 전에 본다(서로 때리면 먼저 맞은 쪽의 동작이 지워진다)
        kinds = [(_is_super(attacker), index == len(attacker.move.hits) - 1) for attacker, _d, index, *_rest in landed]
        # 치면서 받는 동작의 타격이고 이 틱에 저도 맞지 않는가(서로 때리면 좌우와 상관없이 둘 다 보통 타격으로 맞는다)
        catches = [attacker.move.counter is not None and not any(item[1] is attacker for item in landed)
                   for attacker, *_rest in landed]
        rebounds = []                    # 벽 앞 되밀림은 모두 맞은 뒤에 더한다(서로 때렸을 때 처리 순서와 무관하게)
        for (attacker, defender, index, box, body, hit, grab), blocked, grounded, (strong, last), catcher in zip(
                landed, blocks, standing, kinds, catches):
            attacker.landed(index)
            toward = attacker.facing if defender.x == attacker.x else (1 if defender.x > attacker.x else -1)
            side = self.fighters.index(attacker)
            dealt = hit.damage
            x = (max(box[0], body[0]) + min(box[2], body[2])) // (2 * SUB)
            y = (max(box[1], body[1]) + min(box[3], body[3])) // (2 * SUB)
            if grab:
                self._count(side, self._move_source(attacker), start=True)    # 잡기는 콤보의 첫 타격이다(보정 없음)
                held = attacker.move.hold or HELD_TICKS
                defender.take_throw(hit.damage, toward=attacker.facing, hold=held)
                attacker.begin_toss()
                self._begin_carry(attacker, defender, held)
            elif catcher and not blocked:
                # 치면서 받는 동작(법 앞에 평등, 2026-11-22): 맞으면 받아넘김과 같은 마무리. 이어 넣었으면 콤보 보정을 받는다
                dealt = combo_damage(hit.damage, self._count(side, self._move_source(attacker)))
                self._toss(attacker, defender, dealt)
                self._reward(attacker, defender, dealt, False)
                self.sounds.append("counter")
                if strong:                                           # 초필살기(법 앞에 평등)만 마무리 연출·소리
                    self.sounds.append("crash")
                self._impact(x, y, False, strong=strong, last=True)
                continue
            else:
                if blocked:
                    self.combos[side] = 0
                else:
                    dealt = combo_damage(hit.damage, self._count(side, self._move_source(attacker)))
                defender.take_hit(hit, blocked=blocked, toward=toward, damage=dealt,
                                  source=self._move_source(attacker), final=last)
                # 뜬 상대는 벽에서 공격자를 밀어내지 않는다(구석 받아치기가 타격마다 멀어지지 않게)
                if self._at_wall(defender, toward) and grounded and defender.state != "launched":
                    rebounds.append((attacker, hit.push * SUB, -toward))
            last = last or (strong and not blocked and defender.health <= 0)    # 마지막 타격 전에 KO여도 마무리
            self._reward(attacker, defender, dealt, blocked)
            self._impact(x, y, blocked, strong=strong, last=last)
            self.sounds.append(_hit_sound(hit, blocked=blocked, strong=strong, grab=grab))
        for attacker, distance, toward in rebounds:
            attacker.add_shove(distance, toward)

    def _carry(self) -> None:
        """여러 번 치는 동작이 뜬 상대를 붙든 동안, 상대를 공격자 앞(몸이 맞닿는 거리)으로 데리고 간다.

        뜬 몸은 부딪히지 않아, 달려들며 치는 동작이 밑으로 지나쳐 남은 타격이 헛친다(땅에서는 몸이 막아 준다).
        한 틱에 CARRY_STEP까지만 옮긴다(순간 이동처럼 보이지 않게). 탄이 붙든 경우는 옮기지 않는다.
        """
        for side, attacker in enumerate(self.fighters):
            defender = self.fighters[1 - side]
            if attacker.state != "attack" or defender.held_by() != self._move_source(attacker):
                continue
            target = attacker.x + attacker.facing * (attacker.stats.width + defender.stats.width) * SUB // 2
            step = max(-CARRY_STEP * SUB, min(CARRY_STEP * SUB, target - defender.x))
            defender.x += step

    def _begin_carry(self, attacker: Fighter, defender: Fighter, hold: int) -> None:
        """잡기·받아넘기기가 들어갔다(attacker는 이미 넘기는 동작): 놓을 때까지 defender를 손 앞에 붙든다."""
        self._carries[self.fighters.index(defender)] = [self._move_source(attacker), 0, (defender.x, defender.y),
                                                         hold, attacker.move.swing]

    def _carry_held(self) -> None:
        """붙든 상대를 잡은 쪽 손 앞(throws.carry_point)으로 옮긴다(잡기가 진짜 붙잡아 던지게, 2026-11-27).

        잡은 쪽이 넘기는 동작을 그만두면(맞거나 끊기면) 따라가기를 멈춘다: 상대는 그 자리에서 남은 틱을 채우고 지금 규칙대로
        넘어진다. 휘돌림이 아니면 공중에서 받힌 쪽의 높이는 한 틱에 CARRY_DROP까지만 내린다. 무대 밖으로는 옮기지 않는다.
        """
        for side, record in list(self._carries.items()):
            defender, attacker = self.fighters[side], self.fighters[1 - side]
            source, ticks, start, hold, swing = record
            if (defender.state != "held" or attacker.state != "attack"
                    or self._move_source(attacker) != source):
                defender.lofted = False
                del self._carries[side]
                continue
            record[1] = ticks = ticks + 1
            head = attacker.stats.hurt_stand[3] * SUB
            grip = (attacker.x + attacker.facing * throws.grip_distance(attacker.stats.width, defender.stats.width),
                    throws.CARRY_LIFT)
            x, y = throws.carry_point(ticks, hold, start, grip, center=attacker.x, swing=swing,
                                      top=head + throws.SWING_TOP, back=-attacker.facing * 6 * SUB)
            if not swing and y < defender.y:
                y = max(y, defender.y - throws.CARRY_DROP)
            defender.x = min(max(x, WALL * SUB), (STAGE_W - WALL) * SUB)
            defender.y = y
            defender.lofted = y > head

    def _move_source(self, attacker: Fighter) -> tuple:
        """attacker가 지금 하는 동작의 표(뜬 상대가 같은 동작의 다음 타격을 알아본다)."""
        return "move", self.fighters.index(attacker), attacker.serial

    def _count(self, side: int, source: tuple, *, start: bool = False) -> int:
        """side 쪽이 source(동작·탄의 표)로 막히지 않은 타격을 하나 맞혔다: 콤보 수를 올리고(start면 1부터) 표시를 남긴다.

        이 콤보의 몇 번째 동작인지 돌려준다(피해 보정용). 한 동작·한 탄의 여러 타격은 같은 번째다: 여러 번 치는
        초필살기가 혼자서 제 타격끼리 보정되지 않는다.
        """
        if start or self.combos[side] == 0:
            self.combos[side], self._combo_moves[side], self._combo_source[side] = 0, 0, None
        self.combos[side] += 1
        if source != self._combo_source[side]:
            self._combo_moves[side] += 1
            self._combo_source[side] = source
        self.combo_marks[side] = (self.combos[side], self.tick)
        return self._combo_moves[side]

    def _catch(self, attacker: Fighter, defender: Fighter, index: int, box: tuple, body: tuple) -> None:
        """defender가 받는 창에서 attacker의 타격을 받았다: 공격자를 잡기처럼 붙들고 되받아친다(설계 4절).

        공격자의 그 동작은 끝난다(남은 타격은 받은 쪽을 때리지 않는다). 피해는 받은 순간 한 번이고, 기력은 받은 쪽이
        맞힌 것처럼 번다. 받힌 공격자는 땅이든 공중이든 그 자리에서 붙들렸다가 받은 쪽이 보는 쪽으로 넘어진다.
        등 뒤의 타격(뛰어넘어 친 상대)을 받으면 받은 쪽이 먼저 공격자 쪽으로 돌아선다(몸을 뚫고 넘기지 않게, 4단계 M2).
        """
        counter = defender.move.counter
        strong = _is_super(defender)                             # 붙드는 동작으로 바뀌기 전에 본다
        if (attacker.x - defender.x) * defender.facing < 0:
            defender.facing = -defender.facing
        self.caught = (self.tick, self.fighters.index(defender), defender.x // SUB)
        attacker.connected.add(index)
        self._count(self.fighters.index(defender), self._move_source(defender), start=True)  # 받은 쪽 콤보의 첫 타격
        self._toss(defender, attacker, counter.damage)
        self._reward(defender, attacker, counter.damage, False)
        self.sounds.append("counter")
        if strong:
            self.sounds.append("crash")                          # 받아넘기기 초필살기: 받은 순간이 마무리다
        x = (max(box[0], body[0]) + min(box[2], body[2])) // (2 * SUB)
        y = (max(box[1], body[1]) + min(box[3], body[3])) // (2 * SUB)
        if strong:                                               # 받아넘기기 초필살기: 받은 순간이 마무리다
            self._impact(x, y, False, strong=True, last=True)
        else:
            self.effects.append(Effect("block_puff", x, y))
            self.freeze = max(self.freeze, HIT_PAUSE)

    def _toss(self, catcher: Fighter, caught: Fighter, damage: int) -> None:
        """catcher의 받는 동작(counter)대로 caught를 붙들어 넘긴다. 받아넘김과 치면서 받는 동작의 타격이 함께 쓴다."""
        counter = catcher.move.counter
        held = counter.hold or HELD_TICKS
        caught.take_throw(damage, toward=catcher.facing, hold=held)
        catcher.begin_toss(counter.toss)
        self._begin_carry(catcher, caught, held)

    def _reward(self, attacker: Fighter, defender: Fighter, damage: int, blocked: bool) -> None:
        """기력은 맞은 쪽 최대 체력에 대한 피해의 비율로 번다: 맞히면 ×1.5, 막히면 ×0.5, 맞은 쪽은 ×1(체력 100이면 피해 그대로)."""
        health = defender.stats.health
        attacker.gain_share(damage * (50 if blocked else 150), health)
        if not blocked:
            defender.gain_share(damage * 100, health)

    def _impact(self, x: int, y: int, blocked: bool, *, strong: bool = False, last: bool = False) -> None:
        """닿은 자리의 효과와 멈춤. strong은 초필살기 타격(큰 별), 막히지 않은 마지막 타격이면 마무리로 적는다."""
        name = "block_puff" if blocked else ("super_star" if strong else "hit_star")
        self.effects.append(Effect(name, x, y))
        self.freeze = max(self.freeze, BLOCK_PAUSE if blocked else HIT_PAUSE)
        if strong and last and not blocked:
            self.super_finish = (self.tick, x, y)

    def _move_shots(self) -> None:
        for shot in self.projectiles:
            if shot.cooldown:                                     # 여러 번 맞는 탄은 맞히는 동안 그 자리에 머문다
                shot.cooldown -= 1
            else:
                shot.x += shot.direction * shot.spec.speed
                if shot.spec.drop:                                # 포물선 탄: 올랐다가 떨어지고, 땅에 닿으면 사라진다
                    shot.y += shot.vy
                    shot.vy -= shot.spec.drop
                    if shot.y < 0 and shot.hits_left > 0:
                        shot.hits_left = 0
                        self.effects.append(Effect("dust", shot.x // SUB, 0))
            shot.age += 1
        for index, shot in enumerate(self.projectiles):          # 서로 만난 탄은 한 번씩 깎인다
            for other in self.projectiles[index + 1:]:
                if (shot.owner != other.owner and shot.hits_left > 0 and other.hits_left > 0
                        and _overlap(shot.box(), other.box())):
                    shot.hits_left -= 1
                    other.hits_left -= 1
                    self.effects.append(Effect("block_puff", (shot.x + other.x) // (2 * SUB), shot.y // SUB))
                    self.sounds.append("block")
        for shot in self.projectiles:
            defender = self.fighters[1 - shot.owner]
            body = defender.hurtbox()
            if shot.hits_left <= 0 or shot.cooldown or body is None or not _overlap(shot.box(), body):
                continue
            if shot.spec.drop and shot.vy >= 0:                   # 포물선 탄은 내려오는 동안만 몸에 맞는다(바로 앞 상대는 넘는다)
                continue
            source = ("shot", shot.serial)
            if not defender.accepts(source):                      # 받아치기 상한을 채운 뜬 상대: 새 탄은 지나간다
                continue
            last = shot.hits_left == 1
            blow = shot.spec if last else replace(shot.spec, knockdown=False)
            blocked = _guarded(defender.blocking(), blow.guard)
            dealt = blow.damage
            if blocked:
                self.combos[shot.owner] = 0
            else:
                dealt = combo_damage(blow.damage, self._count(shot.owner, source))
            defender.take_hit(blow, blocked=blocked, toward=shot.direction, damage=dealt, source=source, final=last)
            self._reward(self.fighters[shot.owner], defender, dealt, blocked)
            self._impact(shot.x // SUB, shot.y // SUB, blocked, strong=shot.strong, last=last or defender.health <= 0)
            self.sounds.append(_hit_sound(blow, blocked=blocked, strong=shot.strong))
            shot.hits_left -= 1
            shot.cooldown = shot.spec.gap
        self.projectiles = [shot for shot in self.projectiles
                            if shot.hits_left > 0 and shot.age < shot.spec.life
                            and -16 * SUB < shot.x < (STAGE_W + 16) * SUB]

    def _judge(self) -> None:
        if self.practice:
            self._practice_rules()
            return
        a, b = self.fighters
        if a.health <= 0 or b.health <= 0:
            self._finish("draw" if a.health <= 0 and b.health <= 0 else ("right" if a.health <= 0 else "left"), "ko")
        elif self.clock >= self.round_ticks:
            # 남은 체력의 비율로 가린다(진화 보스 설계 7절: 보스 체력이 커도 공평하게). 정수로 견준다
            mine, theirs = a.health * b.stats.health, b.health * a.stats.health
            self._finish("draw" if mine == theirs else ("left" if mine > theirs else "right"), "time")

    def _practice_rules(self) -> None:
        """연습 판: 1 밑으로 내려가지 않게 하고, 조용한 PRACTICE_REFILL틱 뒤 가득 채운다."""
        dropped = any(fighter.health < seen for fighter, seen in zip(self.fighters, self._seen_health))
        for fighter in self.fighters:
            fighter.health = max(1, fighter.health)
        self._calm = 0 if dropped else self._calm + 1
        if self._calm >= PRACTICE_REFILL and all(fighter.actionable() for fighter in self.fighters):
            for fighter in self.fighters:
                fighter.health = fighter.stats.health
            self.fighters[0].meter = MAX_METER
        self._seen_health = tuple(fighter.health for fighter in self.fighters)

    def _finish(self, result: str, reason: str) -> None:
        self.phase, self.result, self.reason = "over", result, reason
        self.over_tick = self.tick
        self.sounds.append("crash" if reason == "ko" else "bell")
        self.projectiles = []
        for index, fighter in enumerate(self.fighters):
            won = result == ("left", "right")[index]
            if won:
                fighter.celebrate()
            elif reason == "ko" or result != "draw":
                fighter.exhaust()            # 진 쪽은 쓰러지지 않고 지쳐 주저앉는다

    def _age_effects(self) -> None:
        for effect in self.effects:
            effect.age += 1
        self.effects = [effect for effect in self.effects if effect.age < EFFECT_TICKS]

    # ── 보기 ──
    def seconds_left(self) -> int | None:
        """남은 초(올림). 연습 판은 시간이 없어 None."""
        if self.practice:
            return None
        return -(-max(0, self.round_ticks - self.clock) // TICKS_PER_SECOND)

    def snapshot(self) -> tuple:
        """비교·재현용: 같은 입력이면 틱마다 같다."""
        fighters = tuple((f.x, f.y, f.facing, f.health, f.meter, f.state, f.state_tick,
                          f.move.name if f.move is not None else None, f.move_tick) for f in self.fighters)
        shots = tuple((s.owner, s.x, s.y, s.hits_left) for s in self.projectiles)
        return self.tick, self.clock, self.phase, self.result, fighters, shots

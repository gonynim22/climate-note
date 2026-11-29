"""캐릭터 한 명의 상태 기계. Qt를 쓰지 않는다.

틱마다 step(입력)을 한 번 부른다. 서로 부딪히는 일(맞기·막기·잡기·밀치기)은 match가 판정해 take_hit 등을 부른다.
좌표는 1/16 도트 정수다. x는 무대의 가로, y는 땅에서의 높이, facing은 보는 쪽(+1 오른쪽, -1 왼쪽).

상태: intro, idle, walk_f, walk_b, crouch, prejump, air, land, attack, block_stand, block_crouch, hit_high, hit_low,
held(잡힘), fall(넘어지는 중), launched(올려치기에 맞아 뜸: 다시 맞을 수 있다), down(앉아 있음), getup,
exhausted(지쳐 주저앉음), win.

사슬(콤보 설계 2026-11-20): 닿은 땅 약 기본기는 이어 넣기 창 동안 다른 약·강 기본기로도 넘어간다(커맨드 기술이 먼저).
"""
from ministry_fighter.content import CROUCH_NORMALS, LAUNCH, NORMALS, STATE_FRAMES, Character, Move
from ministry_fighter.inputs import BUTTON_BUFFER, BUTTONS, EX_GAP, PARTNER, STRENGTH, History, InputFrame
from ministry_fighter.view_math import SUB

NEUTRAL = ("idle", "walk_f", "walk_b", "crouch", "run")
LOCKED = ("intro", "held", "launched", "exhausted", "win")           # 입력을 받지 않는 상태
UNTOUCHABLE = ("intro", "held", "fall", "down", "getup", "exhausted", "win")
LAND_TICKS, ATTACK_LAND_TICKS = 3, 4
PUSH_TICKS = 8          # 맞거나 막은 뒤 밀려나는 틱
HELD_TICKS = 8          # 잡혀 있는 틱
BACKSTEP_RECOVERY = 4   # 뒤로 빠지기 끝의 멈춰 있는 틱
RUN_FRAME_TICKS = 4     # 달리기 그림 한 장의 틱
RUN_JUMP_NUM, RUN_JUMP_DEN = 6, 5    # 달리다 ↗ 달리기 점프의 가로 속도 배율 1.2(사용자 2026-11-28, 높이·떠 있는 틱은 그대로)
TRAIL_KEEP = 10         # 달리기 점프 동안 기억하는 지난 위치 수(잔상은 hud.run_jump_ghosts가 3·6·9틱 전을 고른다)
FALL_TICKS, FALL_RISE, FALL_SPEED = 30, 14 * SUB, 28
THROW_RISE = 22 * SUB   # 던져진 넘어지기가 솟는 높이(잡기가 진짜 붙잡아 던지게 2026-11-27). 떨어지는 x·틱은 보통과 같다
DOWN_TICKS, GETUP_TICKS = 30, 20
GRAB_GUARD_TICKS = 8    # 경직(맞음·막음)·일어서기가 끝난 뒤 잡히지 않는 틱(설계 4절 '직후', 4묶음 최종 검토 I1)
SPECIAL_METER = 4       # 특수기를 쓰면 차는 기력(최대 체력 100일 때. 최대 체력에 대한 비율로 번다)
MAX_METER = 100
# 뜬 상태(콤보 설계 4.3·4.4절): 올려치기에 맞으면 타격의 launch 속도로 뜨고, 받아칠 때마다 덜 뜬다. 숫자는 시작값이다
LAUNCH_GRAVITY = 3      # 틱마다 줄어드는 올라가는 속도(1/16 도트/틱²). 올려치기 속도 56이면 꼭대기 약 34도트·38틱
LAUNCH_DRIFT = 2        # 뜬 동안 맞은 반대쪽으로 흐르는 속도(1/16 도트/틱)
JUGGLE_POP = (45, 40, 35, 30, 25)    # 받아치기 횟수(동작 단위)마다 다시 뜨는 속도: 올려치기 속도의 %
JUGGLE_MAX = len(JUGGLE_POP)         # 이 횟수째 받아치기의 마지막 타격 뒤에는 fall(무적)로 떨어진다
JUGGLE_HOLD = 8         # 여러 번 치는 동작의 앞 타격이 뜬 상대를 그 자리에 붙드는 틱(다음 타격이 올 때까지 떨어지지 않게)
_DOWN, _UP = (1, 2, 3), (7, 8, 9)
RISING = "charge_up"    # 솟구치는 기술의 커맨드 이름(옛 입력 ↓ 모았다 ↑ 에서 온 이름. 지금은 올려치기와 같은 →↓→ 묶음이다)
_ORDER = ("main_heavy", "sub_heavy", "main_light", "sub_light")      # 같은 틱에 여러 단추면 앞의 것부터 본다
assert set(_ORDER) == set(BUTTONS)


class Fighter:
    def __init__(self, character: Character, x: int, facing: int, *, intro: bool = False, health: int | None = None,
                 meter: int = 0):
        """health·meter는 3대3에서 이어 싸울 때의 시작 값(없으면 최대 체력, 기력 0)."""
        self.character = character
        self.look: Character | None = None       # 겨루기 앞 연출에서 대신 그릴 캐릭터(prelude.look, 그리기·상태 표시가 따른다)
        self.pose: tuple | None = None           # 겨루기 앞 연출에서 그릴 (동작, 장)(prelude.pose)
        self.stats = character.stats
        self.x, self.y, self.facing = x, 0, facing
        self.health = self.stats.health if health is None else health
        self.meter = meter
        self._meter_part = 0                     # 비율로 번 기력의 나머지(gain_share)
        self.state = "idle"
        self.state_tick = 0
        self.move: Move | None = None
        self.move_tick = 0
        self.direction = 5
        self.history = History()
        self.connected: set[int] = set()         # 이번 동작에서 이미 닿은 타격 번호
        self._specials = {name for buttons in character.commands.values() for name in buttons.values()}
        self._enhanced = {buttons["ex"] for buttons in character.commands.values() if "ex" in buttons}
        self._button = "main_light"              # 지금 동작을 낸 단추
        self._stun = 0
        self._push_left = self._push_ticks = self._push_dir = 0
        self._air_tick = self._air_vx = 0
        self._air_attacked = False
        self._jump_dir = 0
        self._run_jump = False                   # 이번 점프가 달리다 ↗로 낸 달리기 점프인가
        self.trail: list[tuple[int, int, str, int, int]] = []   # 달리기 점프 동안 틱마다 (x, y, 동작, 장, 보는 쪽), 새것이 끝
        self._land_left = 0
        self._cancel_left = 0                    # 닿은 기본기를 특수기로 이어 넣을 수 있는 남은 틱
        self._chain: set[str] = set()            # 이 사슬에서 쓴 기본기 이름(같은 기본기는 한 번만, 콤보 설계 4.1절)
        self._chained = False
        self.serial = 0                          # 시작한 동작의 번호(match가 '어느 동작이 때렸나'의 표로 쓴다)
        self._upgrade: str | None = None         # 지금 특수기의 강화판(짝 단추가 조금 늦게 와도 바꿔 준다)
        self._meter_before = 0                   # 지금 동작을 내기 전의 기력
        self._spark: str | None = None
        self._late_dash: str | None = None       # 화면이 멈춘 틱에 끝난 두 번 누르기(멈춤이 풀린 첫 틱에 쓴다)
        self._held_left = 0
        self._grab_guard = 0                     # 경직·일어서기 직후 잡히지 않는 남은 틱(grab_safe)
        self._fall_tick = self._fall_from = self._fall_dir = 0
        self._fall_x0 = 0
        self._fall_land: int | None = None       # 던져진 넘어지기: 떨어지는 x(없으면 FALL_SPEED씩)
        self._fall_rise = FALL_RISE
        self.thrown_from = 0                     # 잡힌 순간의 x(떨어지는 x를 지금 규칙대로 정한다)
        self.lofted = False                      # 붙든 채 잡은 쪽 머리 위로 들림(match가 정한다, 그림이 공중 자세)
        self._vy = self._launch_speed = self._float_dir = 0     # 뜬 상태: 위아래 속도, 띄운 속도, 흐르는 쪽
        self._hover = 0                          # 뜬 채 그 자리에 붙들린 남은 틱(여러 번 치는 동작의 앞 타격)
        self.juggles = 0                         # 이번에 뜬 뒤 받아치기 수(동작 단위)
        self._juggle_source = None               # 지금 맞고 있는 동작·탄의 표(같은 표의 다음 타격은 같은 받아치기다)
        self._projectile = None
        self._freeze = 0
        self._ko = False
        self._celebrating = False
        if intro:
            self.state, self.move = "intro", character.moves["intro"]

    # ── 틱 ──
    def step(self, frame: InputFrame, *, throwable: bool = False, projectile_free: bool = True) -> None:
        """한 틱. throwable은 잡을 수 있는 거리에 상대가 서 있는가, projectile_free는 내 탄이 화면에 없는가."""
        if self.state in LOCKED:
            frame = InputFrame()
        self.history.push(frame)
        self.direction = frame.direction
        if self._grab_guard:
            self._grab_guard -= 1
        handler = getattr(self, f"_in_{self.state}", None) or self._in_neutral
        handler(frame, throwable, projectile_free)
        self._late_dash = None
        self._slide()
        if self.run_jumping():
            self.trail.append((self.x, self.y, self.anim, self.anim_frame, self.facing))
            del self.trail[:-TRAIL_KEEP]
        else:
            self.trail.clear()

    def remember(self, frame: InputFrame) -> None:
        """화면이 멈춘 틱: 움직이지 않고 입력만 기억한다(멈춘 사이에 누른 단추·방향이 사라지지 않게)."""
        if self.state in LOCKED:
            frame = InputFrame()
        self.history.push(frame)
        self.direction = frame.direction
        self._late_dash = self.history.dash() or self._late_dash     # 멈춘 틱에 끝난 두 번 누르기

    def _enter(self, state: str) -> None:
        if self.state == state:
            self.state_tick += 1
        else:
            self.state, self.state_tick = state, 0

    def _in_neutral(self, frame, throwable, projectile_free) -> None:
        if self._celebrating:
            self._enter("win")
            return
        if self._try_attack(frame, throwable, projectile_free, normals=True):
            return
        direction = frame.direction
        dash = (self.history.dash() or self._late_dash) if direction in (4, 6) else None
        if dash != {6: "forward", 4: "back"}.get(direction):          # 멈춘 사이에 다른 쪽으로 바꿨다
            dash = None
        if dash == "forward":
            self.state, self.state_tick = "run", 0
            self.x += self.facing * self.stats.run_speed
        elif dash == "back":
            self.state, self.state_tick = "backstep", 0
            self.x -= self.facing * self.stats.backstep_speed
        elif direction in _UP:
            self._jump_dir = {7: -1, 8: 0, 9: 1}[direction]
            self._run_jump = self.state == "run" and direction == 9     # 이 줄에서 state는 아직 직전 상태다
            self._enter("prejump")
        elif direction in _DOWN:
            self._enter("crouch")
        elif direction == 6:
            self._enter("walk_f")
            self.x += self.facing * self.stats.walk_forward
        elif direction == 4:
            self._enter("walk_b")
            self.x -= self.facing * self.stats.walk_back
        else:
            self._enter("idle")

    def _back_to_neutral(self, frame, throwable, projectile_free) -> None:
        self.move = None
        self.state, self.state_tick = "idle", 0
        self._in_neutral(frame, throwable, projectile_free)

    def _in_run(self, frame, throwable, projectile_free) -> None:
        """앞을 누르고 있는 동안 달린다. 다른 방향이면 그 틱에 걷기·서기·앉기·점프로 돌아간다."""
        if self._celebrating or frame.direction != 6:
            self._in_neutral(frame, throwable, projectile_free)
        elif not self._try_attack(frame, throwable, projectile_free, normals=True):
            self.state_tick += 1
            self.x += self.facing * self.stats.run_speed

    def _in_backstep(self, frame, throwable, projectile_free) -> None:
        """정해진 틱 동안 물러난다. 그동안 입력을 받지 않고 막지 못한다."""
        self.state_tick += 1
        if self.state_tick >= self.stats.backstep_ticks:
            self._back_to_neutral(frame, throwable, projectile_free)
        elif self.state_tick < self.stats.backstep_ticks - BACKSTEP_RECOVERY:
            self.x -= self.facing * self.stats.backstep_speed

    def _in_prejump(self, frame, throwable, projectile_free) -> None:
        if self._try_attack(frame, throwable, projectile_free, normals=False):   # 점프 준비 중에는 특수기가 점프를 대신한다
            self._run_jump = False
            return
        self.state_tick += 1
        if self.state_tick >= self.stats.prejump:
            self.state, self.state_tick = "air", 0
            self._air_tick, self._air_attacked = 0, False
            speed = self.stats.jump_speed
            if self._run_jump:
                speed = speed * RUN_JUMP_NUM // RUN_JUMP_DEN
            self._air_vx = self._jump_dir * self.facing * speed
            self._fly()

    def _in_air(self, frame, throwable, projectile_free) -> None:
        if self.move is not None:
            self.move_tick += 1
            if self.move_tick >= self.move.total:        # 공중 기본기가 끝났다: 점프 그림으로 돌아간다
                self.move = None
        elif not self._air_attacked:
            for button in _ORDER:
                if self.history.pressed(button) and not self.history.shortcut_press(button):   # 휴대폰 단추는 공중 기본기가 아니다
                    self._begin(f"jump_{button}", button)
                    self.state, self._air_attacked = "air", True
                    break
        self.state_tick += 1
        self._fly()

    def _fly(self) -> None:
        total, peak = self.stats.air_ticks, self.stats.jump_height * SUB
        self._air_tick += 1
        self.x += self._air_vx
        self.y = 4 * peak * self._air_tick * (total - self._air_tick) // (total * total)
        if self._air_tick >= total:
            self.y = 0
            self._land_left = ATTACK_LAND_TICKS if self.move is not None else LAND_TICKS
            self.move = None
            self.state, self.state_tick = "land", 0

    def _in_land(self, frame, throwable, projectile_free) -> None:
        self._land_left -= 1
        if self._land_left <= 0:
            self._back_to_neutral(frame, throwable, projectile_free)
        else:
            self.state_tick += 1

    def _in_intro(self, frame, throwable, projectile_free) -> None:
        self.move_tick += 1
        if self.move_tick >= self.move.total:
            self.move = None
            self.state, self.state_tick = "idle", 0

    def _in_attack(self, frame, throwable, projectile_free) -> None:
        move = self.move
        if self._upgrade is not None and self.move_tick < EX_GAP and self._try_upgrade(projectile_free):
            return
        if self._cancel_left > 0:                # 닿은 기본기: 회복을 끊고 특수기·필살기로 잇는다
            self._cancel_left -= 1
            for button in _ORDER:
                special = self._special_for(button, projectile_free) if self.history.pressed(button) else None
                if special is not None:
                    self._begin(special, button)
                    return
            if self._chain_next(frame):          # 커맨드 기술이 없으면: 닿은 약 기본기 → 다른 기본기(사슬)
                return
        if move.name in NORMALS and not self.connected and self.move_tick + 1 < BUTTON_BUFFER:
            # 단추를 먼저 누르고 커맨드를 바로 뒤에 마쳤다: 나가던 기본기를 특수기로 바꾼다
            special = self._special_for(self._button, projectile_free, reuse=True, lenient=self._chained)
            if special is not None:
                self._begin(special, self._button)
                return
        self.move_tick += 1
        if self.move_tick >= move.total:
            self._back_to_neutral(frame, throwable, projectile_free)
            return
        for first, last, speed in move.advance:
            if first <= self.move_tick <= last:
                self.x += self.facing * speed
        if move.projectile is not None and self.move_tick == move.projectile.at:
            self._projectile = move.projectile

    def _in_stun(self, frame, throwable, projectile_free) -> None:
        self._stun -= 1
        if self._stun <= 0:
            self._grab_guard = GRAB_GUARD_TICKS
            self._back_to_neutral(frame, throwable, projectile_free)
        else:
            self.state_tick += 1

    _in_block_stand = _in_block_crouch = _in_hit_high = _in_hit_low = _in_stun

    def _in_held(self, frame, throwable, projectile_free) -> None:
        self._held_left -= 1
        if self._held_left <= 0:
            self.lofted = False
            self._launch(self._fall_dir, land=self.thrown_from + self._fall_dir * FALL_TICKS * FALL_SPEED,
                         rise=THROW_RISE)
        else:
            self.state_tick += 1

    def _in_fall(self, frame, throwable, projectile_free) -> None:
        self._fall_tick += 1
        left = FALL_TICKS - self._fall_tick
        if self._fall_land is None:
            self.x += self._fall_dir * FALL_SPEED
        else:                                    # 던져진 넘어지기: 놓은 자리에서 떨어지는 x까지 고르게(좌우 대칭으로 내림)
            span = self._fall_land - self._fall_x0
            self.x = self._fall_x0 + (1 if span >= 0 else -1) * (abs(span) * self._fall_tick // FALL_TICKS)
        self.y = (self._fall_from * left // FALL_TICKS
                  + 4 * self._fall_rise * self._fall_tick * left // (FALL_TICKS * FALL_TICKS))
        self.state_tick += 1
        if left <= 0:
            self.y = 0
            self.state, self.state_tick = ("exhausted" if self._ko else "down"), 0

    def _in_launched(self, frame, throwable, projectile_free) -> None:
        """뜬 상태: 속도와 중력으로 오르내리고 맞은 반대쪽으로 조금 흐른다. 땅에 닿으면 눕는다(KO면 주저앉는다)."""
        self.state_tick += 1
        if self._hover > 0:                      # 여러 번 치는 동작의 다음 타격을 기다리며 그 자리에 붙들려 있다
            self._hover -= 1
            return
        self.y += self._vy
        self._vy -= LAUNCH_GRAVITY
        self.x += self._float_dir * LAUNCH_DRIFT
        if self.y <= 0:
            self.y = 0
            self.state, self.state_tick = ("exhausted" if self._ko else "down"), 0

    def _in_down(self, frame, throwable, projectile_free) -> None:
        self.state_tick += 1
        if self.state_tick >= DOWN_TICKS:
            self.state, self.state_tick = "getup", 0

    def _in_getup(self, frame, throwable, projectile_free) -> None:
        self.state_tick += 1
        if self.state_tick >= GETUP_TICKS:
            self.state, self.state_tick = "idle", 0
            self._grab_guard = GRAB_GUARD_TICKS

    def _in_exhausted(self, frame, throwable, projectile_free) -> None:
        self.state_tick += 1

    _in_win = _in_exhausted

    def _slide(self) -> None:
        """맞거나 막은 뒤 밀려나는 거리를 몇 틱에 나눠 옮긴다."""
        if self._push_ticks > 0:
            amount = -(-self._push_left // self._push_ticks)
            self.x += self._push_dir * amount
            self._push_left -= amount
            self._push_ticks -= 1

    # ── 공격 고르기 ──
    def _try_attack(self, frame, throwable, projectile_free, *, normals: bool) -> bool:
        for button in _ORDER:
            if not self.history.pressed(button):
                continue
            name = self._special_for(button, projectile_free)
            if name is None and self.history.shortcut_press(button):
                self.history.consume(button)     # 휴대폰 [기술]·[초필살]: 낼 수 없으면 강 공격으로 새지 않고 버린다(검토 2026-11-18)
                continue
            if name is None and normals:
                if frame.direction in _DOWN:
                    name = f"crouch_{button}"
                elif button == "main_heavy" and frame.direction == 6 and throwable:
                    name = "throw"
                else:
                    name = f"stand_{button}"
            if name is not None:
                self._begin(name, button)
                return True
        return False

    def _chain_next(self, frame) -> bool:
        """사슬(콤보 설계 4.1절): 닿은 땅 약 기본기의 이어 넣기 창에서 새로 누른 단추의 기본기로 넘어간다.

        다른 약 기본기와 강 기본기로만 가고, 한 사슬에서 같은 기본기는 한 번만 쓴다. 강 기본기에서는 넘어가지 않는다.
        자세는 그 틱의 방향으로 정한다(아래 = 앉아). 잡기는 나가지 않고, 바로 기술 누름(휴대폰)은 사슬이 되지 않는다.
        """
        name = self.move.name
        if not name.startswith(("stand_", "crouch_")) or STRENGTH.get(name.split("_", 1)[1]) != "light":
            return False
        posture = "crouch" if frame.direction in _DOWN else "stand"
        for button in _ORDER:
            if not self.history.pressed(button) or self.history.shortcut_press(button):
                continue
            target = f"{posture}_{button}"
            if target not in self._chain:
                self._begin(target, button, chained=True)
                return True
        return False

    def special_next(self, history, projectile_free: bool) -> str | None:
        """history(이 싸움꾼의 입력 기록 사본에 다음 장을 더한 것)로 다음 틱에 시작될 특수기·필살기 동작(없으면 None).
        엔진이 특수기를 내는 세 길과 같다: 움직일 수 있을 때 누른 단추(기억한 단추 포함), 닿은 기본기의 이어 넣기, 기본기를
        막 낸 뒤 커맨드를 마저 넣은 다시 읽기(누르는 장이면 기본기가 나간 다음 틱에 다시 읽힐 것도). 컴퓨터가 고르지 않은
        커맨드가 나갈 판인지 미리 본다(cpu._no_stray_command)."""
        pressed = [button for button in _ORDER if history.pressed(button)]
        if self.state in NEUTRAL or (self.state == "attack" and self._cancel_left > 0):
            for button in pressed:
                name = self._special_for(button, projectile_free, history=history)
                if name is not None:
                    return name
        if self.state in NEUTRAL:
            for button in pressed:
                name = self._special_for(button, projectile_free, reuse=True, history=history)
                if name is not None:
                    return name
        if self.rereading():
            return self._special_for(self._button, projectile_free, reuse=True, history=history,
                                     lenient=self._chained)
        return None

    def rereading(self) -> bool:
        """막 낸 기본기가 아직 닿지 않았고, 커맨드를 마저 넣으면 특수기로 바뀔 수 있는 틱인가(다시 읽기)."""
        move = self.move
        return (self.state == "attack" and move is not None and move.name in NORMALS and not self.connected
                and self.move_tick + 1 < BUTTON_BUFFER)

    def buffered(self) -> bool:
        """아직 쓰지 않은 누름을 기억하고 있는가(움직일 수 있게 되면 그 누름으로 공격을 고른다)."""
        return any(self.history.pressed(button) for button in _ORDER)

    def _special_for(self, button: str, projectile_free: bool, *, reuse: bool = False, history=None,
                     lenient: bool = False) -> str | None:
        """단추에 붙은 커맨드의 동작. 같은 줄의 약·강을 함께 눌렀고 기력이 되면 강화판을 먼저 고른다.

        →↓→ 묶음(콤보 설계 11절)은 올려치기(launch)와 솟구치는 기술(charge_up)이 같은 입력이다: 강 = 올려치기, 약 =
        솟구치는 기술, 약·강 함께 = 솟구치는 기술 강화판(기력이 안 되면 올려치기). 올려치기가 있는 캐릭터는 솟구치는
        기술의 강 판을 커맨드로 내지 못한다(휴대폰 바로 기술 누름은 낸다). 올려치기가 없으면 강 = 솟구치는 기술 강 판.
        """
        history = self.history if history is None else history
        together = not reuse and history.together(button)
        commands = self.character.commands
        rising = commands.get(RISING, {})
        typed = LAUNCH in commands and not history.shortcut_press(button)       # 커맨드로 넣은 →↓→이고 올려치기가 있다
        for motion in history.commands(button, reuse=reuse, lenient=lenient):
            if motion == LAUNCH and together and self._usable(rising.get("ex"), self.meter, projectile_free):
                continue                                 # 약·강 함께 + 기력: 올려치기 대신 강화판(다음의 charge_up에서 고른다)
            versions = commands.get(motion, {})
            for version in (("ex", STRENGTH[button]) if together else (STRENGTH[button],)):
                if motion == RISING and version == "heavy" and typed:
                    continue                             # 강은 올려치기의 자리다
                if self._usable(versions.get(version), self.meter, projectile_free):
                    return versions[version]
        return None

    def _usable(self, name: str | None, meter: int, projectile_free: bool) -> bool:
        move = self.character.moves.get(name)
        return move is not None and move.cost <= meter and (move.projectile is None or projectile_free)

    def _try_upgrade(self, projectile_free: bool) -> bool:
        """특수기를 낸 직후 짝 단추가 왔다: 기력이 되면 강화판으로 바꾼다. 기력은 특수기를 내기 전 값에서 센다."""
        button = self._button
        if not (self.history.pressed(PARTNER[button]) and self.history.together(button)
                and self._usable(self._upgrade, self._meter_before, projectile_free)):
            return False
        self.meter = self._meter_before
        self._begin(self._upgrade, button)
        return True

    def _begin(self, name: str, button: str, *, chained: bool = False) -> None:
        move = self.character.moves[name]
        self.serial += 1
        self._chained = chained                  # 사슬로 나간 기본기인가(다시 읽기를 넉넉한 판정으로 본다)
        if not chained:
            self._chain = set()
        if name in NORMALS:
            self._chain.add(name)
        self.move, self.move_tick = move, 0
        self.state, self.state_tick = "attack", 0
        self.connected = set()
        self._cancel_left = 0
        self._button = button
        self._projectile = None
        self.history.consume(button)
        self._meter_before, self._spark, self._upgrade = self.meter, move.spark, None
        if name in self._enhanced:
            self.history.consume(PARTNER[button])            # 함께 누른 짝 단추가 다른 동작을 내지 않게
        if move.cost:
            self.meter -= move.cost
        elif name in self._specials:
            self.gain_share(SPECIAL_METER * 100, self.stats.health)
            self._upgrade = next((versions["ex"] for versions in self.character.commands.values()
                                  if "ex" in versions and name in (versions.get("light"), versions.get("heavy"))), None)
            if name == LAUNCH:                   # 강을 먼저 누르고 약이 조금 늦게 왔다: 솟구치는 기술 강화판으로 바꿔 준다
                self._upgrade = self.character.commands.get(RISING, {}).get("ex")
        self._freeze = move.freeze

    def landed(self, index: int) -> None:
        """이번 동작의 index번 타격이 닿았다(맞았거나 막혔다). 이어 넣기를 받기 시작한다."""
        self.connected.add(index)
        if self.move is not None and self.move.cancel:
            self._cancel_left = self.move.cancel

    def begin_toss(self, name: str | None = None) -> None:
        """잡기가 들어갔다: 넘기는 동작으로 이어 간다. name이 없으면 지금 잡기 동작의 toss(받아넘기기는 이름을 준다)."""
        name = name or self.move.toss
        self.serial += 1
        self.move, self.move_tick = self.character.moves[name], 0
        self.state, self.state_tick = "attack", 0
        self.connected = set()
        self._upgrade, self._cancel_left = None, 0   # 잡은 특수기의 강화판 바꾸기·이어 넣기가 넘기는 동작에 옮지 않게

    # ── 판정에 쓰는 것 ──
    def actionable(self) -> bool:
        return self.state in NEUTRAL

    def grab_safe(self) -> bool:
        """경직·일어서기가 막 끝나 잡히지 않는가(설계 4절: 이어 넣은 잡기가 경직이 풀리는 틱에 들어가지 않게)."""
        return self._grab_guard > 0

    def settle_trail(self) -> None:
        """이번 틱 step이 담은 마지막 지난 자리를 match가 자리를 고친(붙들기·밀어내기) 뒤의 최종 자리로 바로잡는다.
        안 그러면 상대에 막혀 밀려난 틱의 잔상이 몸 앞에 그려진다(달리기 점프 최종 검토 I2)."""
        if self.trail and self.run_jumping():
            self.trail[-1] = (self.x, self.y, self.anim, self.anim_frame, self.facing)

    def run_jumping(self) -> bool:
        """달리다 ↗로 낸 달리기 점프로 떠 있는가(공중 기본기 중 포함). 맞거나 잡혀 air를 벗어나면 거짓."""
        return self.state == "air" and self._run_jump

    def catching(self) -> bool:
        """받는 자세의 창 안인가(받아넘기기). 이때 닿는 상대 타격은 받는다(match가 판정한다).
        치면서 받는 동작은 제 타격이 한 번 닿으면(맞았든 막혔든) 창이 닫힌다."""
        if self.state != "attack" or self.move is None or self.move.counter is None or self.connected:
            return False
        first, last = self.move.counter.window
        return first <= self.move_tick <= last

    def can_turn(self) -> bool:
        return self.state in NEUTRAL or self.state == "land"

    def grounded(self) -> bool:
        return self.y == 0 and self.state not in ("air", "fall", "launched")

    def held_by(self):
        """뜬 채 붙들려 있으면 붙든 동작·탄의 표, 아니면 None(match가 달려드는 공격자 앞에 데리고 간다)."""
        return self._juggle_source if self.state == "launched" and self._hover > 0 else None

    def accepts(self, source) -> bool:
        """이 표(동작·탄)의 타격을 지금 맞을 수 있는가. 뜬 채 받아치기 상한을 채웠으면 지금 맞고 있는 표의 남은 타격만 맞는다."""
        if self.state != "launched" or self.juggles < JUGGLE_MAX:
            return True
        return source is not None and source == self._juggle_source

    def blocking(self) -> str | None:
        """지금 막고 있는가: 'stand'(서서)·'crouch'(앉아서)·None."""
        if self.state in ("block_stand", "block_crouch"):
            return "crouch" if self.direction in _DOWN else "stand"
        if self.state in NEUTRAL or self.state == "land":
            return {4: "stand", 1: "crouch"}.get(self.direction)
        return None

    def _crouching(self) -> bool:
        return (self.state in ("crouch", "block_crouch", "hit_low")
                or (self.state == "attack" and self.move.name in CROUCH_NORMALS))

    def _world(self, box: tuple) -> tuple:
        x1, y1, x2, y2 = (value * SUB for value in box)
        if self.facing < 0:
            x1, x2 = -x2, -x1
        return self.x + x1, self.y + y1, self.x + x2, self.y + y2

    def hurtbox(self) -> tuple | None:
        """맞을 수 있는 몸 상자 (왼쪽, 아래, 오른쪽, 위). 무적이면 None."""
        if self.state in UNTOUCHABLE:
            return None
        if self.move is not None and self.move.invulnerable is not None:
            first, last = self.move.invulnerable
            if first <= self.move_tick <= last:
                return None
        if self.state in ("air", "launched"):
            return self._world(self.stats.hurt_air)
        return self._world(self.stats.hurt_crouch if self._crouching() else self.stats.hurt_stand)

    def active_hits(self) -> list:
        """이 틱에 살아 있고 아직 닿지 않은 타격: [(번호, 상자, Hit), ...]."""
        if self.move is None or self.state not in ("attack", "air"):
            return []
        return [(index, self._world(hit.box), hit) for index, hit in enumerate(self.move.hits)
                if index not in self.connected and hit.active[0] <= self.move_tick <= hit.active[1]]

    def hitbox(self) -> tuple | None:
        hits = self.active_hits()
        return hits[0][1] if hits else None

    def take_projectile(self):
        """이 틱에 내보낼 탄(Projectile)을 한 번만 꺼낸다."""
        shot, self._projectile = self._projectile, None
        return shot

    def take_spark(self) -> str | None:
        """이번에 시작한 동작이 몸에 띄우는 효과 이름을 한 번만 꺼낸다."""
        spark, self._spark = self._spark, None
        return spark

    def take_freeze(self) -> int:
        """이번에 시작한 동작이 화면을 멈추는 틱을 한 번만 꺼낸다."""
        ticks, self._freeze = self._freeze, 0
        return ticks

    def gain(self, amount: int) -> None:
        self.meter = min(MAX_METER, self.meter + amount)

    def gain_share(self, amount: int, per: int) -> None:
        """amount / per만큼 기력을 번다. 나머지는 버리지 않고 다음에 이어 센다(작은 타격도 모이면 같은 양).

        per는 최대 체력이다(20명이 같다). 체력 100이면 amount // 100 = 지금까지와 같은 양이다.
        """
        whole, self._meter_part = divmod(self._meter_part + amount, per)
        self.gain(whole)

    def shove(self, distance: int, toward: int) -> None:
        """distance(1/16 도트)만큼 toward 쪽으로 밀려난다."""
        self._push_left, self._push_ticks, self._push_dir = distance, PUSH_TICKS, toward

    def add_shove(self, distance: int, toward: int) -> None:
        """남은 밀림에 방향을 붙여 더한다(한 틱에 밀림이 둘 와도 순서와 무관하게 합이 같다)."""
        left = self._push_left * self._push_dir if self._push_ticks > 0 else 0
        total = left + distance * toward
        self._push_left, self._push_dir = abs(total), (1 if total >= 0 else -1)
        self._push_ticks = PUSH_TICKS if total else 0

    # ── 맞기 ──
    def take_hit(self, hit, *, blocked: bool, toward: int, damage: int | None = None, source=None,
                 final: bool = True) -> None:
        """hit는 Hit 또는 Projectile. toward는 밀려나는 쪽(+1 오른쪽).

        damage는 콤보 보정을 거친 피해(없으면 hit.damage), source는 때린 동작·탄의 표, final은 그 동작·탄의 마지막
        타격인가(match가 넘긴다). 뜬 채 맞으면 받아치기다(_juggle).
        """
        crouching = self._crouching()
        airborne = self.y > 0 or self.state == "air"
        floating = self.state == "launched"
        self.move, self._projectile = None, None
        if blocked:
            if hit.chip:
                self.health = max(1, self.health - hit.chip)         # 막은 피해로는 지지 않는다
            self.state = "block_crouch" if self.direction in _DOWN else "block_stand"
            self.state_tick, self._stun = 0, hit.blockstun
            self.shove(hit.push * SUB, toward)
            return
        self.health = max(0, self.health - (hit.damage if damage is None else damage))
        if floating:
            self._juggle(hit, toward, source, final)
            return
        lift = getattr(hit, "launch", 0)         # 탄에는 launch가 없다
        if lift > 0:                             # 올려치기: 땅에서든 공중에서든 뜬다(다시 맞을 수 있다)
            self.state, self.state_tick = "launched", 0
            self._vy = self._launch_speed = lift
            self.juggles, self._juggle_source, self._float_dir, self._hover = 0, None, toward, 0
            self._push_ticks = 0
            return
        if airborne or hit.knockdown:
            self._launch(toward)
            return
        self.state = "hit_low" if crouching else "hit_high"
        self.state_tick, self._stun = 0, hit.hitstun
        self.shove(hit.push * SUB, toward)

    def take_throw(self, damage: int, *, toward: int, hold: int = HELD_TICKS) -> None:
        """잡혔다(받아넘기기에 받힌 것도 같다): damage를 입고 hold틱 붙들렸다가 toward 쪽으로 넘어진다."""
        self.health = max(0, self.health - damage)
        self.move, self._projectile = None, None
        self.state, self.state_tick = "held", 0
        self._held_left, self._fall_dir = hold, toward
        self.thrown_from, self.lofted = self.x, False
        self._push_ticks = 0

    def _juggle(self, hit, toward: int, source, final: bool) -> None:
        """뜬 채 맞았다(받아치기, 콤보 설계 4.4절). 넘어뜨리는 타격은 마무리라 fall로 날아간다.

        받아치기는 동작(표) 단위로 센다. 한 동작의 마지막 타격에서만 횟수에 맞는 속도로 다시 뜨고, 그 앞 타격은 그
        자리에 붙든다(속도 0). 상한째 받아치기의 마지막 타격 뒤에는 fall(무적)로 떨어진다.
        """
        if hit.knockdown:
            self._launch(toward)
            return
        if source is None or source != self._juggle_source:
            self.juggles += 1
            self._juggle_source = source
        self._float_dir = toward
        self._hover = 0
        if not final:
            self._vy, self._hover = 0, JUGGLE_HOLD
        elif self.juggles >= JUGGLE_MAX:
            self._launch(toward)
        else:
            self._vy = self._launch_speed * JUGGLE_POP[self.juggles - 1] // 100

    def _launch(self, toward: int, *, land: int | None = None, rise: int = FALL_RISE) -> None:
        """넘어지는 중(fall)으로 보낸다. 다시 맞지 않는다(뜬 상태 launched와 다르다). land를 주면(던져진 넘어지기) x가
        지금 자리에서 land까지 FALL_TICKS틱에 고르게 가고, 높이는 rise만큼 솟는다."""
        self.state, self.state_tick = "fall", 0
        self._fall_tick, self._fall_from, self._fall_dir = 0, self.y, toward
        self._fall_x0, self._fall_land, self._fall_rise = self.x, land, rise
        self._push_ticks = 0

    def exhaust(self) -> None:
        """체력이 다했다. 공중이면 떨어진 뒤에, 아니면 바로 지쳐 주저앉는다."""
        self._ko = True
        self.move, self._projectile = None, None
        if self.state in ("fall", "held", "launched"):
            return
        if self.y > 0 or self.state == "air":
            self._launch(-self.facing)
        else:
            self.state, self.state_tick = "exhausted", 0
            self._push_ticks = 0

    def celebrate(self) -> None:
        """이겼다. 하던 동작을 마치고 땅에 서면 기뻐한다."""
        self._celebrating = True

    # ── 그릴 장 ──
    @property
    def anim(self) -> str:
        return self._frame()[0]

    @property
    def anim_frame(self) -> int:
        return self._frame()[1]

    @property
    def shown(self) -> Character:
        """그릴 캐릭터: 앞 연출의 look이 있으면 그것, 아니면 제 캐릭터(규칙은 늘 character로 돈다)."""
        return self.look if self.look is not None else self.character

    def _frame(self) -> tuple:
        if self.pose is not None:
            return self.pose
        state, tick = self.state, self.state_tick
        if state in ("attack", "intro") or (state == "air" and self.move is not None):
            return self.move.anim, self.move.frame_at(self.move_tick)
        if state in ("idle", "walk_f", "walk_b", "crouch", "win"):
            return state, tick // 5 % STATE_FRAMES[state]
        if state == "run":
            return "run", tick // RUN_FRAME_TICKS % len(self.character.sheet.animations["run"])
        if state == "backstep":
            frames = len(self.character.sheet.animations["backstep"])
            return "backstep", min(frames - 1, tick * frames // self.stats.backstep_ticks)
        if state == "prejump":
            return "jump", 0
        if state == "air":                       # 점프 5장: 웅크림, 오름·꼭대기·내려옴, 내려앉음
            third = self.stats.air_ticks // 3
            return "jump", 1 + min(STATE_FRAMES["jump"] - 3, self._air_tick // third)
        if state == "land":
            return "jump", STATE_FRAMES["jump"] - 1
        if state in ("block_stand", "block_crouch"):
            return state, min(STATE_FRAMES[state] - 1, tick // 4)
        if state in ("hit_high", "hit_low"):
            return state, min(STATE_FRAMES[state] - 1, tick // 5)
        if state == "held":                      # 머리 위로 들리면 공중 자세
            return ("fall", 0) if self.lofted else ("hit_high", 1)
        if state == "launched":                  # 뜬 상태: 넘어지는 그림 두 장(오를 때·내려올 때)
            return "fall", 0 if self._vy > 0 else 1
        if state == "fall":                      # 넘어지는 2장 뒤 앉아 있는 3장
            return "fall", 0 if self._fall_tick < 10 else 1
        if state == "down":
            return "fall", min(STATE_FRAMES["fall"] - 1, 2 + tick // 6)
        if state == "getup":
            return "getup", min(STATE_FRAMES["getup"] - 1, tick // 5)
        if state == "exhausted":                 # 주저앉는 4장 뒤 숨 고르는 4장을 되풀이
            half = STATE_FRAMES["exhausted"] // 2
            return "exhausted", tick // 6 if tick < 6 * half else half + (tick - 6 * half) // 10 % half
        return "idle", 0

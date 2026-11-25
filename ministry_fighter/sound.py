"""정부대전 음악 재생(음악 설계 7·8절): 곡을 작업 스레드에서 굽고 Windows winmm(waveOut)으로 튼다. Qt를 쓰지 않는다.

- Music은 창이 화면이 바뀔 때마다 부르는 follow(지금 곡, 켬, 들림, 멈춤 메뉴, 다음 곡)로 움직인다. 같은 곡이 이어지면 다시
  시작하지 않는다. 한 번 트는 곡은 끝나면 곡이 바뀔 때까지 조용하다. 켬이 거짓이면 장치를 닫고, 들림이 거짓(창이 초점을
  잃음)이거나 멈춤 메뉴·기술표면 일시정지했다가 이어 듣는다. stop(숨김)은 장치를 닫고 다음 follow에서 지금 곡을 처음부터,
  close(닫기·폐기)는 끝이다.
- 덮는 곡(follow의 cover, 엔딩 2027 예고 2026-11-19): 지금 곡이 멈춘(ducked) 동안 두 번째 재생기로 한 번 튼다. 멈춤이
  풀리거나 cover가 없어지면 닫고 지금 곡을 이어 간다. 창이 들리지 않으면 같이 일시정지하고, 숨김·끔·지금 곡 장치 오류면
  같이 닫는다. 덮는 곡 장치 오류는 덮는 곡만 끄고(한 번 기록) 지금 곡은 그대로다. 숨겼다 보이거나 M으로 껐다 켜면 한 번
  더 시도한다(검토 2026-11-19).
- 소리 크기(VOLUME)는 구울 때 표본에 곱한다. waveOutSetVolume은 곡이 아니라 Windows 볼륨 믹서의 앱 소리 크기를 바꾸고 그
  값이 남으므로 쓰지 않는다(최종 검토 I1, 2026-11-18).
- 굽기만 작업 스레드(ThreadPoolExecutor 하나)에서 하고, waveOut 호출은 모두 follow·update·stop을 부르는 스레드(Qt 주
  스레드)에서 한다. 늦게 끝난 앞 곡의 굽기는 틀지 않는다. 구운 곡은 지금 곡·다음 곡·덮는 곡만 남긴다.
- 소리 장치를 열지 못하거나 쓰다 오류가 나면(SoundError), numpy가 없으면(SynthError) 한 번 기록하고 이 창의 음악을 끈다.
  장치 오류로 꺼진 것은 숨겼다 보이거나(stop) M으로 껐다 켜면 한 번 더 시도한다(나중에 이어폰을 꽂는 PC, 최종 검토 I3).
  곡 파일이 없거나 깨졌으면 그 곡만 조용하고 한 번 기록한다. 게임은 언제나 그대로 논다.
- 시험은 실제 장치를 열지 않는다(tests/conftest.py가 make_player를 SilentPlayer로 바꾼다).
- 효과음(Effects, 효과음 설계 4.5절, 2026-11-20): 음악과 따로 waveOut 장치 하나. 창을 만들 때 작업 스레드에서 효과음 전부(sfx.NAMES)를 굽고
  (효과음을 꺼도), 화면을 갱신할 때마다 play(모은 소리, 켬, 들림)로 우선이 가장 높은 하나를 튼다. 울리는 소리가 더 높은
  우선이고 아직 끝나지 않았으면 건너뛴다(같거나 높으면 끊고 튼다). 장치 오류는 한 번 기록하고 효과음만 끄며, 숨김(stop)이나
  끔을 거치면 한 번 더 시도한다. numpy가 없으면 다시 시도하지 않는다.
"""
from concurrent.futures import ThreadPoolExecutor
import ctypes
from ctypes import wintypes
import logging
from pathlib import Path
import sys
import time

from ministry_fighter import cues, midi, sfx, synth

_logger = logging.getLogger("app_error")

VOLUME = 0.55                   # 표본에 곱하는 소리 크기(곡 최고 크기 synth.PEAK × 이 값)
STAGE_SHARE = 0.5               # 무대 곡(겨루는 동안)은 이만큼 더 작게(효과음 설계 4.3절, 2026-11-20 사용자 "결투 중 음악 줄여")
CHECK_TRACK = "lose"            # 시작 점검에서 굽기만 해 보는 작은 곡(211바이트)
SFX_VOLUME = VOLUME             # 효과음 크기(무대 곡을 줄이기 전 음악과 비슷하게, 효과음 설계 4.4절)


class SoundError(RuntimeError):
    """소리 장치를 열거나 쓰지 못했다."""


class SilentPlayer:
    """소리를 내지 않는 재생기: 부른 차례를 calls에 남긴다(시험, 그리고 Windows가 아닐 때)."""
    def __init__(self):
        self.calls: list = []
        self.done = False
        self.pcm = None                  # 마지막으로 받은 곡(시험이 표본을 본다)

    def play(self, pcm) -> None:
        self.calls.append(("play",))
        self.pcm, self.done = pcm, False

    def pause(self) -> None:
        self.calls.append(("pause",))

    def resume(self) -> None:
        self.calls.append(("resume",))

    def stop(self) -> None:
        self.calls.append(("stop",))


# ── winmm waveOut ──
_WAVE_MAPPER = 0xFFFFFFFF
_WHDR_DONE, _WHDR_BEGINLOOP, _WHDR_ENDLOOP = 0x01, 0x04, 0x08
_FOREVER = 0xFFFFFFFF


class _Format(ctypes.Structure):
    _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD), ("nSamplesPerSec", wintypes.DWORD),
                ("nAvgBytesPerSec", wintypes.DWORD), ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD),
                ("cbSize", wintypes.WORD)]


class _Header(ctypes.Structure):
    pass


_Header._fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
                    ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_size_t), ("dwFlags", wintypes.DWORD),
                    ("dwLoops", wintypes.DWORD), ("lpNext", ctypes.POINTER(_Header)), ("reserved", ctypes.c_size_t)]


def _winmm():
    lib = ctypes.WinDLL("winmm")
    handle, header = ctypes.c_void_p, ctypes.POINTER(_Header)
    size = wintypes.UINT
    for name, args in (("waveOutOpen", (ctypes.POINTER(handle), wintypes.UINT, ctypes.POINTER(_Format),
                                        ctypes.c_size_t, ctypes.c_size_t, wintypes.DWORD)),
                       ("waveOutPrepareHeader", (handle, header, size)), ("waveOutUnprepareHeader", (handle, header, size)),
                       ("waveOutWrite", (handle, header, size)), ("waveOutPause", (handle,)),
                       ("waveOutRestart", (handle,)), ("waveOutReset", (handle,)), ("waveOutClose", (handle,))):
        function = getattr(lib, name)
        function.argtypes, function.restype = args, wintypes.UINT
    return lib


class WaveOutPlayer:
    """waveOut 재생기: play는 지금 소리를 바꾼다(앞부분 한 번 + 되풀이 부분 끝없이). 장치는 처음 play에서 연다."""
    def __init__(self):
        self._lib = None
        self._device = None
        self._buffers: list = []         # (버퍼, 헤더): waveOutUnprepareHeader까지 붙잡는다

    def _call(self, name: str, *args) -> None:
        code = getattr(self._lib, name)(*args)
        if code != 0:
            raise SoundError(f"{name} 실패({code})")

    def _open(self, rate: int) -> None:
        try:
            self._lib = self._lib or _winmm()
        except OSError as error:
            raise SoundError("winmm를 읽지 못했습니다") from error
        form = _Format(1, 1, rate, rate * 2, 2, 16, 0)
        device = ctypes.c_void_p()
        self._call("waveOutOpen", ctypes.byref(device), _WAVE_MAPPER, ctypes.byref(form), 0, 0, 0)
        self._device = device

    def _release(self) -> None:
        if self._device is None:
            return
        self._call("waveOutReset", self._device)
        for _buffer, header in self._buffers:
            self._call("waveOutUnprepareHeader", self._device, ctypes.byref(header), ctypes.sizeof(_Header))
        self._buffers.clear()

    def _queue(self, data: bytes, loop: bool) -> None:
        buffer = ctypes.create_string_buffer(data, len(data))
        header = _Header(ctypes.cast(buffer, ctypes.c_void_p), len(data), 0, 0, 0, 0, None, 0)
        self._buffers.append((buffer, header))
        self._call("waveOutPrepareHeader", self._device, ctypes.byref(header), ctypes.sizeof(_Header))
        if loop:                                       # 준비한 뒤에 되풀이 표시(준비 전 dwFlags는 0이어야 한다)
            header.dwFlags |= _WHDR_BEGINLOOP | _WHDR_ENDLOOP
            header.dwLoops = _FOREVER
        self._call("waveOutWrite", self._device, ctypes.byref(header), ctypes.sizeof(_Header))

    def play(self, pcm) -> None:
        if self._device is None:
            self._open(pcm.rate)
        else:
            self._release()
            self._call("waveOutRestart", self._device)
        self._queue(pcm.intro, False)
        if pcm.loop:
            self._queue(pcm.loop, True)

    @property
    def done(self) -> bool:
        return bool(self._buffers) and bool(self._buffers[-1][1].dwFlags & _WHDR_DONE)

    def pause(self) -> None:
        if self._device is not None:
            self._call("waveOutPause", self._device)

    def resume(self) -> None:
        if self._device is not None:
            self._call("waveOutRestart", self._device)

    def stop(self) -> None:
        if self._device is None:
            return
        try:
            self._release()
        finally:
            device, self._device = self._device, None
            self._buffers.clear()
            self._call("waveOutClose", device)


def make_player():
    """실제 재생기(Windows가 아니면 소리 없는 재생기)."""
    return WaveOutPlayer() if sys.platform == "win32" else SilentPlayer()


def volume_for(ident: str) -> float:
    """곡 id의 소리 크기: 무대 곡(stage_*)은 VOLUME × STAGE_SHARE, 나머지는 VOLUME(체험판 music_web.py도 쓴다)."""
    return VOLUME * STAGE_SHARE if ident.startswith("stage_") else VOLUME


def _bake(path: Path):
    with open(path, "rb") as handle:
        data = handle.read()
    return synth.render(midi.read(data), volume_for(path.stem))


def _check_bake(path: Path) -> None:
    """시작 점검(작업 스레드): 곡 하나를 굽기만 한다. EXE 안의 numpy·미디 읽기·합성을 실제로 거친다."""
    try:
        _bake(path)
    except Exception as error:  # 점검이라 어떤 실패든(numpy·합성·읽기) 기록만 한다. 게임은 그대로 논다
        _logger.error("정부대전 음악: 시작 점검에서 곡을 굽지 못했습니다: %s (%s)", path.name, type(error).__name__)


class Music:
    def __init__(self, folder: Path, player_factory=None, *, executor=None):
        self._folder = Path(folder)
        self._factory = player_factory
        self._executor = executor
        self._own_executor = executor is None
        self._player = None
        self._playing: str | None = None     # 재생기에 넣은 곡
        self._want: str | None = None        # 지금 화면의 곡
        self._upcoming: str | None = None
        self._ready: dict = {}               # 구운 곡 id → synth.Pcm
        self._jobs: dict = {}                # 굽는 곡 id → Future
        self._failed: set = set()            # 읽지 못한 곡(한 번만 기록)
        self._audible = False
        self._menu = False                   # 멈춤 메뉴·기술표(일시정지)
        self._paused = False
        self._device_off = False             # 소리 장치 오류로 껐다(숨김·켬 전환 때 다시 시도)
        self._numpy_off = False              # numpy가 없어 껐다(다시 시도하지 않는다)
        self._closed = False
        self._cover: str | None = None       # 덮는 곡(지금 곡이 멈춘 동안 따로 트는 곡)
        self._cover_player = None
        self._covering: str | None = None    # 두 번째 재생기에 넣은 덮는 곡
        self._cover_paused = False
        self._cover_off = False              # 덮는 곡 장치 오류로 덮는 곡만 껐다(숨김·켬 전환 때 다시 시도)

    # ── 보기 ──
    @property
    def player(self):
        return self._player

    @property
    def playing(self) -> str | None:
        return self._playing

    @property
    def covering(self) -> str | None:
        return self._covering

    @property
    def rendered(self) -> tuple:
        return tuple(self._ready)

    @property
    def off(self) -> bool:
        """장치·numpy 오류로 이 창의 음악을 껐다."""
        return self._device_off or self._numpy_off

    @property
    def busy(self) -> bool:
        return any(not job.done() for job in self._jobs.values())

    # ── 창이 부른다 ──
    def follow(self, track: str | None, *, enabled: bool, audible: bool, ducked: bool,
               upcoming: str | None = None, cover: str | None = None) -> None:
        if self._closed:
            return
        self._collect()
        if not enabled:
            self._device_off = self._cover_off = False       # 껐다 켜면 장치를 한 번 더 시도한다
        if not enabled or self.off:
            self._want, self._upcoming, self._audible, self._cover = track, None, False, None
            self._close_player()
            self._close_cover()
            return
        self._want, self._upcoming, self._audible, self._menu = track, upcoming, audible, ducked
        self._cover = cover
        for ident in (track, upcoming, cover):
            self._request(ident)
        self._collect()                                      # 이미 끝난 굽기(작은 곡)는 바로 거둔다
        self._apply()
        self._trim()                                         # 곡을 바꾼 뒤에 버린다(앞 곡은 이제 틀지 않는다)

    def update(self) -> None:
        """다 구운 곡을 거둬 지금 곡이면 튼다(창의 짧은 타이머가 부른다)."""
        if self._closed:
            return
        self._collect()
        if not self.off:
            self._apply()
        self._trim()

    def stop(self) -> None:
        """숨김: 장치를 닫는다. 다음 follow에서 지금 곡을 처음부터(장치 오류로 꺼졌으면 다시 시도)."""
        self._audible = False
        self._device_off = self._cover_off = False
        self._close_player()
        self._close_cover()

    def close(self) -> None:
        """닫기·폐기: 장치를 닫고 굽기를 버린다. 다시 쓰지 않는다."""
        if self._closed:
            return
        self._closed = True
        self._close_player()
        self._close_cover()
        for job in self._jobs.values():
            job.cancel()
        self._jobs.clear()
        self._ready.clear()
        if self._own_executor and self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)

    def startup_check(self) -> None:
        """곡 파일 열넷이 있는지 보고, 작은 곡 하나를 작업 스레드에서 굽기만 한다(재생하지 않는다). 실패는 기록만 한다
        (EXE 시나리오가 오류 기록으로 본다, 음악 설계 11절·최종 검토 I2)."""
        missing = [ident for ident in cues.TRACKS if not (self._folder / f"{ident}.mid").is_file()]
        if missing:
            _logger.error("정부대전 음악: 곡 파일이 없습니다: %s", ", ".join(missing))
        if CHECK_TRACK not in missing and not self._closed:
            self._pool().submit(_check_bake, self._folder / f"{CHECK_TRACK}.mid")

    # ── 안쪽 ──
    def _request(self, ident: str | None) -> None:
        if ident is None or ident in self._ready or ident in self._jobs or ident in self._failed:
            return
        self._jobs[ident] = self._pool().submit(_bake, self._folder / f"{ident}.mid")

    def _pool(self):
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ministry-fighter-music")
        return self._executor

    def _collect(self) -> None:
        for ident, job in list(self._jobs.items()):
            if not job.done():
                continue
            del self._jobs[ident]
            if job.cancelled():
                continue
            error = job.exception()
            if error is None:
                self._ready[ident] = job.result()
            elif isinstance(error, synth.SynthError):
                if not self._numpy_off:
                    _logger.error("정부대전 음악: numpy를 읽지 못해 음악을 껐습니다 (%s)", error)
                self._numpy_off = True
                self._close_player()
            elif isinstance(error, (OSError, midi.MidiError)):
                self._failed.add(ident)
                _logger.error("정부대전 음악: 곡을 읽지 못했습니다: %s (%s)", ident, type(error).__name__)
            else:
                self._failed.add(ident)
                _logger.error("정부대전 음악: 곡을 굽지 못했습니다: %s (%s)", ident, type(error).__name__)

    def _trim(self) -> None:
        keep = {self._want, self._upcoming, self._playing, self._cover, self._covering}
        for ident in [ident for ident in self._ready if ident not in keep]:
            del self._ready[ident]

    def _apply(self) -> None:
        self._apply_track()
        if not self.off:
            self._apply_cover()

    def _apply_track(self) -> None:
        if not self._audible or self._menu:
            if self._player is not None and self._playing is not None and not self._paused:
                self._safely(self._player.pause)
                self._paused = True
            if self._playing != self._want:
                self._close_player()
            return
        if self._playing != self._want:
            if self._want is None or self._want in self._failed:
                self._close_player()
                return
            pcm = self._ready.get(self._want)
            if pcm is None:
                return                                      # 굽는 중: update가 다시 부른다
            if self._player is None:
                factory = self._factory or make_player       # 기본은 부를 때의 make_player(시험의 바꿔 끼우기가 먹게)
                self._player = factory()
            if self._safely(self._player.play, pcm):
                self._playing, self._paused = self._want, False
            return
        if self._player is not None and self._paused and self._safely(self._player.resume):
            self._paused = False

    def _apply_cover(self) -> None:
        """덮는 곡: 지금 곡이 멈춘 동안만, 두 번째 재생기로 처음부터 한 번(창이 들리지 않으면 일시정지)."""
        want = self._cover if self._menu else None
        if self._covering is not None and self._covering != want:
            self._close_cover()
        if want is None or want in self._failed or self._cover_off:
            return
        if not self._audible:
            if self._cover_player is not None and not self._cover_paused and self._cover_safely(self._cover_player.pause):
                self._cover_paused = True
            return
        if self._covering is None:
            pcm = self._ready.get(want)
            if pcm is None:
                return                                      # 굽는 중: update가 다시 부른다
            self._cover_player = (self._factory or make_player)()
            if self._cover_safely(self._cover_player.play, pcm):
                self._covering, self._cover_paused = want, False
            return
        if self._cover_paused and self._cover_safely(self._cover_player.resume):
            self._cover_paused = False

    def _cover_safely(self, action, *args) -> bool:
        """덮는 곡 재생기 호출: 장치 오류면 덮는 곡만 끄고 한 번 기록한다(지금 곡은 그대로)."""
        try:
            action(*args)
        except SoundError as error:
            _logger.error("정부대전 음악: 덮는 곡 장치를 쓰지 못해 덮는 곡만 껐습니다 (%s)", error)
            self._cover_off = True
            self._close_cover()
            return False
        return True

    def _safely(self, action, *args) -> bool:
        try:
            action(*args)
        except SoundError as error:
            if not self._device_off:
                _logger.error("정부대전 음악: 소리 장치를 쓰지 못해 음악을 껐습니다 (%s)", error)
            self._device_off = True
            self._close_player()
            self._close_cover()
            return False
        return True

    def _close_player(self) -> None:
        player, self._player = self._player, None
        self._playing, self._paused = None, False
        if player is not None:
            try:
                player.stop()
            except SoundError as error:
                _logger.error("정부대전 음악: 소리 장치를 닫지 못했습니다 (%s)", error)

    def _close_cover(self) -> None:
        player, self._cover_player = self._cover_player, None
        self._covering, self._cover_paused = None, False
        if player is not None:
            try:
                player.stop()
            except SoundError as error:
                _logger.error("정부대전 음악: 덮는 곡 장치를 닫지 못했습니다 (%s)", error)


class Effects:
    """효과음 재생(효과음 설계 4.5절). 창이 start(만들 때)·play(화면 갱신마다)·stop(숨김·닫기)·close(끝)를 부른다."""
    def __init__(self, player_factory=None, *, executor=None, clock=time.monotonic):
        self._factory = player_factory
        self._executor = executor
        self._own_executor = executor is None
        self._clock = clock
        self._job = None
        self._baked: dict | None = None      # 이름 → synth.Pcm
        self._player = None
        self._playing: str | None = None
        self._until = 0.0                    # 울리는 소리가 끝나는 시각(clock)
        self._device_off = False             # 소리 장치 오류로 껐다(숨김·끔을 거치면 다시 시도)
        self._bake_off = False               # numpy가 없거나 굽지 못해 껐다(다시 시도하지 않는다)
        self._closed = False

    # ── 보기 ──
    @property
    def ready(self) -> bool:
        self._collect()
        return self._baked is not None

    @property
    def player(self):
        return self._player

    @property
    def playing(self) -> str | None:
        return self._playing

    @property
    def off(self) -> bool:
        return self._device_off or self._bake_off

    # ── 창이 부른다 ──
    def start(self) -> None:
        """효과음 전부(sfx.NAMES)를 작업 스레드에서 굽는다(한 번만, 효과음을 꺼도)."""
        if self._closed or self._job is not None or self._baked is not None or self._bake_off:
            return
        self._job = self._pool().submit(sfx.render_all, SFX_VOLUME)
        self._collect()

    def play(self, names, *, enabled: bool, audible: bool) -> None:
        if self._closed:
            return
        self._collect()
        if not enabled:
            self._device_off = False                          # 껐다 켜면 장치를 한 번 더 시도한다
            self._close_player()
            return
        if not audible or not names or self.off or self._baked is None:
            return
        top = max(names, key=lambda name: sfx.PRIORITY.get(name, 0))      # 같으면 앞의 것
        pcm = self._baked.get(top)
        if pcm is None:
            return
        if (self._playing is not None and self._clock() < self._until
                and sfx.PRIORITY[self._playing] > sfx.PRIORITY[top]):
            return                                            # 더 큰 소리가 아직 울린다
        if self._player is None:
            self._player = (self._factory or make_player)()
        try:
            self._player.play(pcm)
        except SoundError as error:
            if not self._device_off:
                _logger.error("정부대전 효과음: 소리 장치를 쓰지 못해 효과음을 껐습니다 (%s)", error)
            self._device_off = True
            self._close_player()
            return
        self._playing, self._until = top, self._clock() + sfx.seconds(pcm)

    def stop(self) -> None:
        """숨김·창 닫기: 장치를 닫는다(장치 오류로 꺼졌으면 다음에 다시 시도)."""
        self._device_off = False
        self._close_player()

    def close(self) -> None:
        """앱 종료·초기화 성공: 장치를 닫고 굽기를 버린다. 다시 쓰지 않는다."""
        if self._closed:
            return
        self._closed = True
        self._close_player()
        if self._job is not None:
            self._job.cancel()
            self._job = None
        if self._own_executor and self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)

    # ── 안쪽 ──
    def _pool(self):
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ministry-fighter-sfx")
        return self._executor

    def _collect(self) -> None:
        job = self._job
        if job is None or not job.done():
            return
        self._job = None
        if job.cancelled():
            return
        error = job.exception()
        if error is None:
            self._baked = job.result()
            return
        self._bake_off = True
        if isinstance(error, synth.SynthError):
            _logger.error("정부대전 효과음: numpy를 읽지 못해 효과음을 껐습니다 (%s)", error)
        else:
            _logger.error("정부대전 효과음: 효과음을 굽지 못했습니다 (%s)", type(error).__name__)

    def _close_player(self) -> None:
        player, self._player = self._player, None
        self._playing = None
        if player is not None:
            try:
                player.stop()
            except SoundError as error:
                _logger.error("정부대전 효과음: 소리 장치를 닫지 못했습니다 (%s)", error)

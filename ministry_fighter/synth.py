"""정부대전 음악 합성(음악 설계 7절): 미디 곡(midi.Song)을 옛 게임기 소리로 굽는다. Qt를 쓰지 않는다(웹 체험판·효과음에도 쓸 수 있게).

- 채널이 곧 악기다: 1 네모파 25%(주선율, 늘어지면 살짝 떨림), 2 네모파 50%(화음), 3 삼각파(베이스), 4 네모파 12.5%(장식),
  10 북(큰북은 내려가는 삼각파, 나머지는 잡음). 그 밖의 채널·북 번호는 소리 내지 않는다.
- 음마다 짧은 어택·릴리스를 붙여 딸깍 소리를 없앤다. 합친 소리는 tanh로 부드럽게 눌러 PEAK(−6dBFS)를 넘지 않는다.
- 되풀이 곡은 둘로 굽는다: intro = 처음 한 번(앞부분 + 첫 되풀이, 앞부분 음의 꼬리가 첫 되풀이에만 들린다), loop = 그 뒤
  끝없이 되풀이할 부분(되풀이 구간의 음만, 끝을 넘어 울린 꼬리는 처음에 겹쳐 이음매를 잇는다).
- 잡음은 표본 번호를 정수 섞기(해시)로 흩어 만든다. 북 종류마다 정해진 씨앗이라 같은 곡은 언제나 같은 바이트다. numpy.random은
  쓰지 않는다(EXE에 숨은 의존을 늘리지 않는다, 최종 검토 I2).
- numpy는 render 안에서 읽는다. 읽지 못하면 SynthError(게임은 음악만 끈다).
"""
from dataclasses import dataclass

from ministry_fighter.midi import Song, seconds_at

RATE = 32000                    # 표본율(Hz), 모노 16비트
PEAK = 0.5                      # 최고 크기(−6dBFS)
ATTACK = 0.004                  # 음 시작 어택(초)
RELEASE = 0.02                  # 음 끝 릴리스(초)
VOICES = {0: ("pulse", 0.25), 1: ("pulse", 0.5), 2: ("triangle", None), 3: ("pulse", 0.125)}
DRUM_CHANNEL = 9
DRUMS = {36: "kick", 38: "snare", 42: "hat", 46: "open_hat", 49: "crash"}
_LEVELS = {0: 0.16, 1: 0.11, 2: 0.24, 3: 0.08}          # 목소리 크기(셈여림 127일 때)
_DRUM_LEVELS = {"kick": 0.34, "snare": 0.20, "hat": 0.07, "open_hat": 0.07, "crash": 0.10}
_DRUM_SECONDS = {"kick": 0.25, "snare": 0.12, "hat": 0.03, "open_hat": 0.15, "crash": 0.6}
_SUSTAIN, _DECAY = 0.65, 0.25   # 네모파는 이 크기까지 이 시간 상수로 줄어든다(삼각파는 그대로)
_VIBRATO_AFTER, _VIBRATO_RATE, _VIBRATO_DEPTH = 0.25, 5.5, 0.003   # 주선율이 이만큼 늘어지면 떨림


class SynthError(RuntimeError):
    """합성할 수 없다(numpy가 없다)."""


@dataclass(frozen=True)
class Pcm:
    intro: bytes         # 처음 한 번 트는 부분(모노 16비트 리틀엔디언)
    loop: bytes | None   # 그 뒤 끝없이 되풀이하는 부분, None이면 한 번만
    rate: int


def _frequency(pitch: int) -> float:
    return 440.0 * 2 ** ((pitch - 69) / 12)


def _tone(np, channel: int, pitch: int, velocity: int, length: int):
    """음 하나: length 표본 동안 울리고 RELEASE만큼 사라진다."""
    kind, duty = VOICES[channel]
    tail = round(RELEASE * RATE)
    t = np.arange(length + tail) / RATE
    frequency = _frequency(pitch)
    if channel == 0:
        wobble = np.where(t > _VIBRATO_AFTER, _VIBRATO_DEPTH * np.sin(2 * np.pi * _VIBRATO_RATE * (t - _VIBRATO_AFTER)), 0)
        phase = np.cumsum(frequency * (1 + wobble)) / RATE
        phase -= phase[0]
    else:
        phase = frequency * t
    phase %= 1.0
    if kind == "pulse":
        wave = np.where(phase < duty, 1.0, -1.0) - (2 * duty - 1)          # 직류를 빼서 0을 가운데로
        level = _SUSTAIN + (1 - _SUSTAIN) * np.exp(-t / _DECAY)
    else:
        wave = 2 * np.abs(2 * phase - 1) - 1
        level = np.ones_like(t)
    envelope = np.minimum(1.0, np.arange(len(t)) / max(1, round(ATTACK * RATE))) * level
    end_level = envelope[length - 1] if length > 0 else 0.0
    envelope[length:] = end_level * np.linspace(1, 0, tail, endpoint=False)
    return wave * envelope * _LEVELS[channel] * velocity / 127


def _noise(np, count: int, seed: int):
    """[-1, 1)에 고르게 흩어진 잡음 count개(같은 씨앗이면 같은 값)."""
    x = np.arange(count, dtype=np.uint32) + np.uint32(seed * 2654435761 % 2**32)
    x ^= x >> np.uint32(16)
    x *= np.uint32(0x7FEB352D)
    x ^= x >> np.uint32(15)
    x *= np.uint32(0x846CA68B)
    x ^= x >> np.uint32(16)
    return x.astype(np.float64) / 2**31 - 1.0


def _drum(np, kind: str, velocity: int, seed: int):
    count = round(_DRUM_SECONDS[kind] * RATE)
    t = np.arange(count) / RATE
    noise = _noise(np, count, seed)
    if kind == "kick":
        phase = np.cumsum(50 + 100 * np.exp(-t / 0.03)) / RATE
        wave = (2 * np.abs(2 * (phase % 1.0) - 1) - 1) * np.exp(-t / 0.08)
    elif kind == "snare":
        tone = 2 * np.abs(2 * ((185 * t) % 1.0) - 1) - 1
        wave = noise * np.exp(-t / 0.05) + 0.3 * tone * np.exp(-t / 0.04)
    else:
        bright = np.diff(noise, prepend=0.0) / 2                          # 높은 소리만(심벌)
        wave = bright * np.exp(-t / {"hat": 0.01, "open_hat": 0.06, "crash": 0.25}[kind])
    fade = min(count, round(RELEASE * RATE))
    wave[:2] = 0.0
    wave[count - fade:] *= np.linspace(1, 0, fade)
    return wave * _DRUM_LEVELS[kind] * velocity / 127


def _pieces(np, song: Song, notes) -> list:
    """(음 시작 틱, 시작 표본, 소리) 목록. 모르는 채널·북은 빠진다. 같은 음(채널·높이·셈여림·길이)과 같은 북은 한 번만
    만든다(곡은 같은 음을 되풀이한다. 북 잡음은 종류마다 같은 씨앗이라 칠 때마다 같은 소리다)."""
    out, made = [], {}
    for note in notes:
        start = round(seconds_at(song, note.start) * RATE)
        if note.channel == DRUM_CHANNEL:
            kind = DRUMS.get(note.pitch)
            if kind is None:
                continue
            key = (kind, note.velocity)
            if key not in made:
                made[key] = _drum(np, kind, note.velocity, note.pitch)
        elif note.channel in VOICES:
            length = max(1, round(seconds_at(song, note.start + note.length) * RATE) - start)
            key = (note.channel, note.pitch, note.velocity, length)
            if key not in made:
                made[key] = _tone(np, note.channel, note.pitch, note.velocity, length)
        else:
            continue
        out.append((note.start, start, made[key]))
    return out


def _mix(np, pieces: list, origin: int, length: int):
    """origin 표본부터 length 표본(넘친 꼬리도 담는다)."""
    reach = max([length] + [start - origin + len(wave) for _tick, start, wave in pieces])
    buffer = np.zeros(reach)
    for _tick, start, wave in pieces:
        buffer[start - origin: start - origin + len(wave)] += wave
    return buffer


def _bytes(np, buffer, gain: float) -> bytes:
    pressed = PEAK * np.tanh(buffer / PEAK) * gain
    return np.round(pressed * 32767).astype("<i2").tobytes()


def render(song: Song, gain: float = 1.0) -> Pcm:
    """곡 → Pcm. gain은 눌러 담은 뒤 곱하는 소리 크기(게임은 sound.VOLUME, 들어 보기는 1). numpy를 읽지 못하면 SynthError."""
    try:
        import numpy as np
    except ImportError as error:
        raise SynthError("numpy를 읽지 못해 음악을 합성할 수 없습니다") from error
    if song.loop is None:
        pieces = _pieces(np, song, song.notes)
        return Pcm(_bytes(np, _mix(np, pieces, 0, round(seconds_at(song, song.end) * RATE)), gain), None, RATE)
    begin, end = (round(seconds_at(song, tick) * RATE) for tick in song.loop)
    pieces = _pieces(np, song, [n for n in song.notes if n.start < song.loop[1]])
    first = _mix(np, pieces, 0, end)[:end]
    steady = _mix(np, [piece for piece in pieces if piece[0] >= song.loop[0]], begin, end - begin)
    span = end - begin
    loop = steady[:span].copy()
    for at in range(span, len(steady), span):                             # 끝을 넘은 꼬리를 처음부터 겹친다
        piece = steady[at:at + span]
        loop[:len(piece)] += piece
    return Pcm(_bytes(np, first, gain), _bytes(np, loop, gain), RATE)

"""정부대전 효과음 합성(효과음 설계 4.4절, 2026-11-20): 짧은 소리(NAMES 전부)를 옛 게임기 소리(네모파·삼각파·잡음)로 굽는다.
Qt를 쓰지 않는다(앱 sound.Effects와 웹 체험판 music_web.py가 같이 쓴다).

- 이름·우선은 설계 표 그대로다. 판(match.Match.sounds)이 이 이름을 적고, 앱은 우선이 높은 하나를, 체험판은 겹쳐 튼다.
- 32kHz 모노 16비트(synth.RATE), 한 번만 트는 소리(Pcm.loop None), 0.8초 이하. 0에서 시작해 0으로 사라진다(딸깍 없음).
- 합친 소리는 synth와 같이 tanh로 눌러 synth.PEAK × gain을 넘지 않는다. 잡음은 synth._noise(정해진 씨앗)라 같은 이름은
  언제나 같은 바이트다. numpy.random은 쓰지 않는다.
- numpy는 render 안에서 읽는다. 읽지 못하면 synth.SynthError(게임은 효과음만 끈다).
"""
from ministry_fighter.synth import RATE, Pcm, SynthError, _bytes, _noise

NAMES = ("hit_light", "hit_heavy", "block", "throw", "down", "counter", "shot", "special", "crash", "bell",
         "taunt", "transform", "speak")    # 끝 셋은 겨루기 앞 연출(맞수 말풍선·무대 변신, 손질 다섯 2026-11-25,
                                           # 보스 말풍선 2026-11-27)
PRIORITY = {"hit_light": 2, "hit_heavy": 3, "block": 1, "throw": 3, "down": 2, "counter": 4, "shot": 1,
            "special": 4, "crash": 5, "bell": 5, "taunt": 2, "transform": 4, "speak": 2}
_ATTACK, _FADE = 48, 320                 # 앞 어택·끝 사라짐(표본): 1.5ms, 10ms


def _time(np, length: float):
    return np.arange(round(length * RATE)) / RATE


def _sweep(np, t, start: float, end: float):
    """start Hz에서 end Hz로 지수로 미끄러지는 위상(0~1 되풀이)."""
    frequency = start * (end / start) ** (t / t[-1])
    return np.cumsum(frequency) / RATE % 1.0


def _square(np, phase, duty: float):
    return np.where(phase < duty, 1.0, -1.0) - (2 * duty - 1)


def _triangle(np, phase):
    return 2 * np.abs(2 * phase - 1) - 1


def _thud(np, t, seed: int, width: int):
    """낮은 쪽만 남긴 잡음(이동 평균, width 표본)."""
    noise = _noise(np, len(t), seed)
    return np.convolve(noise, np.ones(width) / width, mode="same") * (width ** 0.5)


def _bright(np, t, seed: int):
    noise = _noise(np, len(t), seed)
    return np.diff(noise, prepend=0.0) / 2


def _hit_light(np):
    t = _time(np, 0.12)
    return 0.55 * _thud(np, t, 11, 6) * np.exp(-t / 0.025) + 0.45 * _triangle(np, _sweep(np, t, 150, 70)) * np.exp(-t / 0.04)


def _hit_heavy(np):
    t = _time(np, 0.24)
    body = 0.6 * _triangle(np, _sweep(np, t, 120, 42)) * np.exp(-t / 0.08)
    return 0.7 * _thud(np, t, 12, 10) * np.exp(-t / 0.05) + body


def _block(np):
    t = _time(np, 0.07)
    return 0.7 * _bright(np, t, 13) * np.exp(-t / 0.012) + 0.25 * _square(np, 1100 * t % 1.0, 0.5) * np.exp(-t / 0.01)


def _throw(np):
    t = _time(np, 0.16)
    return 0.55 * _triangle(np, _sweep(np, t, 200, 90)) * np.exp(-t / 0.05) + 0.4 * _thud(np, t, 14, 8) * np.exp(-t / 0.02)


def _down(np):
    t = _time(np, 0.32)
    return 0.65 * _triangle(np, _sweep(np, t, 95, 38)) * np.exp(-t / 0.1) + 0.35 * _thud(np, t, 15, 16) * np.exp(-t / 0.06)


def _counter(np):
    t = _time(np, 0.45)
    ring = _square(np, 1320 * t % 1.0, 0.25) + _square(np, 1760 * 1.006 * t % 1.0, 0.25)
    return 0.22 * ring * np.exp(-t / 0.12) + 0.4 * _bright(np, t, 16) * np.exp(-t / 0.008)


def _shot(np):
    t = _time(np, 0.2)
    rise = np.minimum(1.0, t / 0.03)
    return 0.32 * _square(np, _sweep(np, t, 300, 900), 0.5) * rise * np.exp(-t / 0.09)


def _special(np):
    t = _time(np, 0.5)
    wobble = 1 + 0.01 * np.sin(2 * np.pi * 9 * t)
    phase = np.cumsum(200 * (6 ** (t / t[-1])) * wobble) / RATE % 1.0
    return 0.3 * _square(np, phase, 0.125) * np.minimum(1.0, t / 0.05) * np.exp(-t / 0.3)


def _crash(np):
    t = _time(np, 0.7)
    boom = 0.6 * _triangle(np, _sweep(np, t, 85, 30)) * np.exp(-t / 0.2)
    return 0.75 * _thud(np, t, 17, 4) * np.exp(-t / 0.18) + boom


def _bell(np):
    t = _time(np, 0.75)
    ring = _triangle(np, 880 * t % 1.0) + 0.5 * _triangle(np, 1760 * t % 1.0) + 0.25 * _triangle(np, 2640 * t % 1.0)
    return 0.32 * ring * np.exp(-t / 0.25)


def _taunt(np):
    """맞수 말풍선(설계 6.4): 번개 '지지직'(끊어 터지는 밝은 잡음 넷) 위에 짧고 가벼운 두 음 '톡톡'(높은 네모파,
    두 번째가 반음 위)."""
    t = _time(np, 0.35)
    bursts = sum(np.exp(-np.maximum(0.0, t - start) / 0.03) * (t >= start) for start in (0.0, 0.05, 0.11, 0.18))
    crackle = _bright(np, t, 21) * bursts * np.exp(-t / 0.12)
    first = _square(np, 1175 * t % 1.0, 0.25) * np.exp(-t / 0.02)
    late = np.maximum(0.0, t - 0.08)
    second = _square(np, 1245 * late % 1.0, 0.25) * np.exp(-late / 0.025) * (t >= 0.08)
    return 0.5 * crackle + 0.3 * (first + second)


def _speak(np):
    """보스 말풍선(보스 말풍선 설계 5.3): 맞수 소리의 '톡톡' 두 음만(번개 잡음 없음)."""
    t = _time(np, 0.2)
    first = _square(np, 1175 * t % 1.0, 0.25) * np.exp(-t / 0.02)
    late = np.maximum(0.0, t - 0.08)
    second = _square(np, 1245 * late % 1.0, 0.25) * np.exp(-late / 0.025) * (t >= 0.08)
    return 0.3 * (first + second)


def _transform(np):
    """무대 변신: 낮은 곳에서 높은 곳으로 쓸어 올리는 소리와 끝의 반짝임."""
    t = _time(np, 0.6)
    sweep = _triangle(np, np.cumsum(140 * (8 ** (t / t[-1]))) / RATE % 1.0)
    ring = _square(np, 1760 * t % 1.0, 0.125) * np.clip((t - 0.38) / 0.04, 0.0, 1.0)
    return (0.45 * sweep * np.minimum(1.0, t / 0.05) + 0.12 * ring) * np.exp(-np.maximum(0.0, t - 0.4) / 0.08)


_RECIPES = {"hit_light": _hit_light, "hit_heavy": _hit_heavy, "block": _block, "throw": _throw, "down": _down,
            "counter": _counter, "shot": _shot, "special": _special, "crash": _crash, "bell": _bell,
            "taunt": _taunt, "transform": _transform, "speak": _speak}


def render(name: str, gain: float = 1.0) -> Pcm:
    """이름 → 한 번 트는 Pcm. 모르는 이름이면 KeyError, numpy를 읽지 못하면 SynthError."""
    recipe = _RECIPES[name]
    try:
        import numpy as np
    except ImportError as error:
        raise SynthError("numpy를 읽지 못해 효과음을 합성할 수 없습니다") from error
    wave = recipe(np)
    wave[:_ATTACK] *= np.linspace(0.0, 1.0, _ATTACK)
    wave[-_FADE:] *= np.linspace(1.0, 0.0, _FADE)
    return Pcm(_bytes(np, wave, gain), None, RATE)


def render_all(gain: float = 1.0) -> dict:
    """모두({이름: Pcm}, NAMES 전부)."""
    return {name: render(name, gain) for name in NAMES}


def seconds(pcm: Pcm) -> float:
    return len(pcm.intro) / 2 / pcm.rate

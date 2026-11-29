"""「정부대전」 조작키 표(조작키 바꾸기 설계 2026-11-27): 키는 Windows 가상 키 코드, Qt 없음."""
import pytest

from ministry_fighter import keymap

WASD = {"up": 0x57, "left": 0x41, "down": 0x53, "right": 0x44}


def _rebound(**keys) -> tuple:
    bindings = keymap.DEFAULT
    for action, vk in keys.items():
        bindings = keymap.assign(bindings, action, vk)
    return bindings


def test_default_layout_is_today():
    assert keymap.as_dict(keymap.DEFAULT) == {"up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
                                              "main_light": 0x5A, "main_heavy": 0x58, "sub_light": 0x41,
                                              "sub_heavy": 0x53}
    assert [keymap.key_name(vk) for _, vk in keymap.DEFAULT] == ["↑", "↓", "←", "→", "Z", "X", "A", "S"]
    assert tuple(action for action, _ in keymap.DEFAULT) == keymap.ACTIONS
    assert keymap.key_name(0x20) == "Space" and keymap.key_name(0x37) == "7"


def test_allowed_keys():
    assert keymap.MUSIC not in keymap.ALLOWED and keymap.ENTER not in keymap.ALLOWED and keymap.ESC not in keymap.ALLOWED
    assert {0x41, 0x5A, 0x30, 0x39, 0x20, 0x25, 0x28} <= keymap.ALLOWED and 0x70 not in keymap.ALLOWED
    assert len(keymap.ALLOWED) == 25 + 10 + 4 + 1


def test_assign_swaps_a_key_in_use():
    swapped = keymap.assign(keymap.DEFAULT, "main_light", 0x58)              # Z 자리에 X → 장비 강이 Z
    assert keymap.key_of(swapped, "main_light") == 0x58 and keymap.key_of(swapped, "main_heavy") == 0x5A
    moved = keymap.assign(keymap.DEFAULT, "main_light", 0x4A)                # 쓰지 않던 J
    assert keymap.key_of(moved, "main_light") == 0x4A and keymap.action_for(moved, 0x5A) is None


@pytest.mark.parametrize("vk", [keymap.ENTER, keymap.ESC, keymap.MUSIC, 0x70, 0x10, -1, 999])
def test_assign_ignores_keys_outside_the_set(vk):
    assert keymap.assign(keymap.DEFAULT, "up", vk) == keymap.DEFAULT


def test_fixed_keys():
    assert [keymap.fixed_action(vk) for vk in (keymap.ESC, keymap.ENTER, keymap.MUSIC, 0x5A)] == [
        "menu", "confirm", "music", None]


def test_resolve_puts_fixed_keys_then_the_keys_screen_arrows_then_the_bindings():
    wasd = _rebound(**WASD)
    assert [keymap.resolve(vk, wasd) for vk in (keymap.ESC, keymap.ENTER, keymap.MUSIC, 0x57, keymap.UP)] == [
        "menu", "confirm", "music", "up", None]
    assert keymap.resolve(keymap.UP, wasd, keys_screen=True) == "up"


def test_action_for_follows_the_bindings():
    wasd = _rebound(**WASD)
    assert keymap.action_for(wasd, 0x57) == "up" and keymap.action_for(wasd, 0x26) is None
    assert keymap.action_for(keymap.DEFAULT, 0x26) == "up"


def test_fill_names_and_directions():
    template = "{dirs} 고르기 · {up}{down} · {main_light} 확인 · {main_heavy} · {sub_light} {sub_heavy}"
    assert keymap.fill(template, keymap.DEFAULT) == "방향키 고르기 · ↑↓ · Z 확인 · X · A S"
    wasd = _rebound(**WASD, main_light=0x4A, main_heavy=0x4B, sub_light=0x55, sub_heavy=0x49)
    assert keymap.fill(template, wasd) == "W A S D 고르기 · WS · J 확인 · K · U I"
    assert keymap.fill("Esc 멈춤", wasd) == "Esc 멈춤"


@pytest.mark.parametrize("raw", [
    None, [], "keys", {},
    {"up": 0x26},                                                            # 빠진 동작
    {**keymap.as_dict(keymap.DEFAULT), "up": "38"},                          # 수가 아님
    {**keymap.as_dict(keymap.DEFAULT), "up": True},                          # 참·거짓은 수로 보지 않는다
    {**keymap.as_dict(keymap.DEFAULT), "up": 0x70},                          # 허용 밖
    {**keymap.as_dict(keymap.DEFAULT), "up": 0x5A},                          # 겹침(Z가 둘)
    {**keymap.as_dict(keymap.DEFAULT), "jump": 0x4A},                        # 모르는 동작
])
def test_normalize_rejects_bad_saves(raw):
    assert keymap.normalize(raw) == keymap.DEFAULT


def test_normalize_keeps_a_good_layout():
    wasd = _rebound(**WASD)
    assert keymap.normalize(keymap.as_dict(wasd)) == wasd


def test_progress_saves_and_reads_the_keys():
    """저장 왕복: 바꾼 배치가 남는다. keys가 없는 옛 저장·틀린 keys는 기본 배치이고 나머지 진행은 그대로."""
    from ministry_fighter import progress
    from ministry_fighter.progress import Progress
    wasd = _rebound(**WASD)
    raw = progress.to_dict(Progress(level="hard", music=False, keys=wasd), 2026)
    assert raw["keys"] == keymap.as_dict(wasd)
    loaded, _ = progress.from_dict(raw, ("climate",), 2026)
    assert loaded.keys == wasd and loaded.level == "hard" and loaded.music is False
    old = {key: value for key, value in raw.items() if key != "keys"}
    loaded, _ = progress.from_dict(old, ("climate",), 2026)
    assert loaded.keys == keymap.DEFAULT and loaded.level == "hard" and loaded.music is False
    broken, _ = progress.from_dict({**raw, "keys": {"up": "W"}}, ("climate",), 2026)
    assert broken.keys == keymap.DEFAULT and broken.level == "hard"
    assert Progress().keys == keymap.DEFAULT

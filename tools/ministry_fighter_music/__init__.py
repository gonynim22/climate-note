"""정부대전 곡 정의(곡마다 한 모듈, `song() -> midi.Song`). 곡 짓는 도구 `tools/dev_ministry_fighter_music.py`가 쓴다.

곡 id는 ministry_fighter.cues.TRACKS와 같다(tests/test_ministry_fighter_music_data.py가 맞춰 본다).
"""
from tools.ministry_fighter_music import (ending, evolve, lose, pick, stage_assembly, stage_cyber, stage_gym,
                                          stage_parade, stage_river, stage_sejong, teaser, title, versus, win)

SONGS = {
    "title": title.song,
    "pick": pick.song,
    "versus": versus.song,
    "evolve": evolve.song,
    "stage_assembly": stage_assembly.song,
    "stage_sejong": stage_sejong.song,
    "stage_parade": stage_parade.song,
    "stage_river": stage_river.song,
    "stage_gym": stage_gym.song,
    "stage_cyber": stage_cyber.song,
    "win": win.song,
    "lose": lose.song,
    "ending": ending.song,
    "teaser": teaser.song,
}

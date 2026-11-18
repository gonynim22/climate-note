"""정부대전 곡 정의(곡마다 한 모듈, `song() -> midi.Song`). 곡 짓는 도구 `tools/dev_ministry_fighter_music.py`가 쓴다."""
from tools.ministry_fighter_music import stage_sejong, title

SONGS = {
    "title": title.song,
    "stage_sejong": stage_sejong.song,
}

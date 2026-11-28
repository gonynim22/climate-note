# tests/test_sticky_panel_heights.py - 크게 미니 패널 노트별 높이 설정(v5.0) 왕복

import json

import database as db


def test_missing_key_means_default_height(app_dir):
    assert db.get_setting(db.SETTING_STICKY_PANEL_HEIGHTS, "missing") == "missing"  # 마이그레이션에 넣지 않는다
    assert db.get_sticky_panel_heights() == {}
    assert db.STICKY_PANEL_HEIGHT_DEFAULT == 200


def test_save_and_read_round_trip(app_dir):
    a = db.create_sticky_note("memo")
    b = db.create_sticky_note("memo")
    assert db.save_sticky_panel_height(a, 150) == 150
    assert db.save_sticky_panel_height(b, 320) == 320
    assert db.get_sticky_panel_heights() == {a: 150, b: 320}
    assert db.save_sticky_panel_height(a, 90) == 90  # 같은 노트는 덮어쓴다
    assert db.get_sticky_panel_heights() == {a: 90, b: 320}


def test_saving_clamps_to_range(app_dir):
    a = db.create_sticky_note("memo")
    assert db.save_sticky_panel_height(a, 5) == db.STICKY_PANEL_HEIGHT_MIN
    assert db.save_sticky_panel_height(a, 99999) == db.STICKY_PANEL_HEIGHT_MAX
    assert db.get_sticky_panel_heights() == {a: db.STICKY_PANEL_HEIGHT_MAX}


def test_broken_values_fall_back_without_losing_good_entries(app_dir):
    db.save_setting(db.SETTING_STICKY_PANEL_HEIGHTS, "{not json")
    assert db.get_sticky_panel_heights() == {}
    db.save_setting(db.SETTING_STICKY_PANEL_HEIGHTS, "[1, 2]")
    assert db.get_sticky_panel_heights() == {}
    db.save_setting(db.SETTING_STICKY_PANEL_HEIGHTS, json.dumps(
        {"3": 140, "x": 100, "4": "tall", "5": True, "6": None, "7": 10, "8": 5000.0}))
    assert db.get_sticky_panel_heights() == {
        3: 140, 7: db.STICKY_PANEL_HEIGHT_MIN, 8: db.STICKY_PANEL_HEIGHT_MAX}


def test_save_keeps_trashed_notes_and_drops_purged_ones(app_dir):
    kept = db.create_sticky_note("memo")
    trashed = db.create_sticky_note("memo")
    purged = db.create_sticky_note("memo")
    for note_id in (kept, trashed, purged):
        db.save_sticky_panel_height(note_id, 120)
    db.trash_sticky_note(trashed)   # 휴지통에서 되살릴 수 있으니 높이를 남긴다
    db.trash_sticky_note(purged)
    db.purge_sticky_note(purged)    # 아주 지운 노트는 다음 저장 때 정리한다
    db.save_sticky_panel_height(kept, 130)
    assert db.get_sticky_panel_heights() == {kept: 130, trashed: 120}


def test_heights_do_not_touch_floating_sticky_size_or_content(app_dir):
    a = db.create_sticky_note("memo")
    db.update_sticky_note(a, content="원본 메모")
    before = next(n for n in db.get_open_sticky_notes() if n["id"] == a)
    db.save_sticky_panel_height(a, 333)
    after = next(n for n in db.get_open_sticky_notes() if n["id"] == a)
    assert (after["width"], after["height"], after["content"]) == (
        before["width"], before["height"], before["content"])


def test_heights_stay_on_this_pc_on_export_and_import(app_dir):
    a = db.create_sticky_note("memo")
    db.save_sticky_panel_height(a, 150)
    exported = json.loads(db.export_all_data())
    assert db.SETTING_STICKY_PANEL_HEIGHTS not in exported["settings"]  # 노트 ID가 가져오기 때 바뀐다
    exported["settings"][db.SETTING_STICKY_PANEL_HEIGHTS] = json.dumps({str(a): 400})
    db.import_all_data(json.dumps(exported))  # 손으로 고친 파일이어도 받지 않는다
    assert db.get_sticky_panel_heights() == {a: 150}

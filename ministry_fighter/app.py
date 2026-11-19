"""「정부대전 2026」 주머니 등록 정보(선택형 미니앱). 계약과 걷어내기는 docs/MINISTRY_FIGHTER.md를 따른다.

패키지 __init__이 아니라 여기에 두어, 게임 규칙 모듈(Qt 없음)과 개발 도구가 기후노트 화면 모듈을 불러오지 않게 한다.
"""
import logging
from pathlib import Path

import holidays
from app_paths import resource_root
from ministry_fighter import playtime
from ui_mini_apps import MiniAppSpec

_logger = logging.getLogger("app_error")


def play_status() -> playtime.PlayStatus:
    """지금 정부대전을 할 수 있는가(PC 시계와 앱 공휴일 자료, 근무시간 잠금 설계 1절)."""
    return playtime.status(playtime.now(), holidays.is_holiday)


def closed_notice() -> str | None:
    """근무시간이면 주머니 안내 글, 아니면 None(주머니·메인 창이 창을 만들기 전에 묻는다)."""
    return playtime.notice(play_status())


def _create_window(parent):
    from ministry_fighter.window import MinistryFighterWindow  # 타일을 눌렀을 때만 창 모듈을 불러온다
    return MinistryFighterWindow(parent, work_hours=play_status)  # 점심에 연 창은 스스로 13시에 닫는다


def clear_data() -> None:
    """데이터 초기화가 성공한 뒤 게임 저장(직전 세대·읽지 못해 남긴 것 포함)을 지운다(설계 9절). 실패는 종류만 남긴다."""
    import security
    from ministry_fighter import savefile
    try:
        savefile.erase(Path(security.APP_DIR) / savefile.SUBFOLDER)
    except OSError as error:
        _logger.error("정부대전 초기화 때 게임 저장을 지우지 못했습니다: %s", type(error).__name__)


APP = MiniAppSpec(
    app_id="ministry_fighter",
    title="정부대전\n2026",
    accessible_name="정부대전 2026 실행",
    description="부처 대항 2D 격투 미니게임",
    icon_path=resource_root() / "ministry_fighter" / "icon.png",
    create_window=_create_window,
    clear_data=clear_data,
    reset_note="정부대전 2026 진행",
    closed_notice=closed_notice,
)

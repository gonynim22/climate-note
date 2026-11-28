"""개인정보 가림 미니앱 (걷어낼 수 있는 선택형 앱). 계약은 docs/REDACTION.md를 따른다."""
from app_paths import resource_root
from ui_mini_apps import MiniAppSpec


def _create_window(parent):
    from redaction.window import RedactionWindow  # 타일을 눌렀을 때만 창·모델 모듈을 불러온다
    return RedactionWindow(parent)


APP = MiniAppSpec(
    app_id="redaction",
    title="개인정보\n가림",
    accessible_name="개인정보 가림 실행",
    description="사진·PDF의 개인정보와 얼굴을 찾아 가림",
    icon_path=resource_root() / "redaction" / "icon.svg",
    create_window=_create_window,
)

"""걷어낼 수 있는 선택형 미니앱 등록부.

앱을 빼려면 그 앱의 폴더와 아래 등록 줄을 지운다(절차: docs/SCREEN_TEXT.md·
docs/REDACTION.md·docs/MINISTRY_FIGHTER.md의 "걷어내기"). 기존 미니앱 4개는 여기에 두지 않는다. 메인 창은 이 목록을
주머니 타일과 10개 수명 지점에 공용으로 연결한다.
"""
from screen_text import APP as SCREEN_TEXT_APP  # 화면 글자 따기 (걷어낼 때 이 줄을 지운다)
from redaction import APP as REDACTION_APP  # 개인정보 가림 (걷어낼 때 이 줄을 지운다. 글자 따기 엔진을 빌려 쓰므로 글자 따기를 걷어내면 함께 걷어낸다)
from ministry_fighter.app import APP as MINISTRY_FIGHTER_APP  # 정부대전 2026 (걷어낼 때 이 줄을 지운다)

OPTIONAL_MINI_APPS = (SCREEN_TEXT_APP, REDACTION_APP, MINISTRY_FIGHTER_APP)  # 걷어낼 때 그 앱을 뺀다(모두면 ())

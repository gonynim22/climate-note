"""화면 크기·도트 배율·카메라 계산. Qt를 쓰지 않는다.

게임 화면은 224×126 도트이고 도트 하나를 기기 픽셀 정수배로 키운다. 무대는 화면보다 넓어(320 도트)
화면이 두 사람의 가운데를 따라간다. 대전 좌표는 1/16 도트 정수(SUB)다.
"""
import math

VIEW_W, VIEW_H = 224, 126
GROUND_Y = 104          # 발이 닿는 화면 y(도트)
STAGE_W = 320           # 무대 폭(도트)
SUB = 16                # 도트 하나를 나눈 수(대전 좌표 단위)
ART_PX_PER_DOT = 19     # 선택 화면 일러스트 파일에서 대전 도트 한 칸의 화소 수(배율 6에서도 키우지 않고 줄여 그린다)


def dot_scale(dpr: float, max_w_px: int, max_h_px: int) -> int:
    """도트 하나의 기기 픽셀 수. 100%에서 3, 화면이 좁으면 들어갈 때까지 줄인다(최소 1)."""
    k = max(1, math.floor(3 * dpr + 0.5))
    while k > 1 and (VIEW_W * k > max_w_px or VIEW_H * k > max_h_px):
        k -= 1
    return k


def camera_x(a_x: int, b_x: int) -> int:
    """두 사람의 x(1/16 도트) → 화면 왼쪽 끝의 무대 x(도트). 무대 밖을 보이지 않는다."""
    middle = (a_x + b_x) // (2 * SUB)
    return max(0, min(middle - VIEW_W // 2, STAGE_W - VIEW_W))

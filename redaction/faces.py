"""얼굴 찾기: YuNet(2023mar, float)을 onnxruntime만으로 돌린다.

모델 입력은 640×640 고정이다. 긴 변을 640으로 줄여 한 번 보고, 큰 그림은 원래 크기의 640 조각(128 겹침)으로도 본다.
줄여 보면 강당 뒤쪽 같은 작은 얼굴을 놓치고(실험: 12개 중 2개), 조각으로 보면 다 잡는다(문턱 0.6).
"""
import numpy as np
import onnxruntime as ort

from screen_text.engine import resize_bilinear

SIZE = 640            # 모델 입력 한 변
OVERLAP = 128         # 조각끼리 겹치는 폭(이보다 작은 얼굴은 어느 한 조각에 통째로 든다)
CELL_MINIMUM = 0.3    # 칸 점수 하한(디코딩 때)
THRESHOLD = 0.6       # 얼굴로 받는 점수
IOU_LIMIT = 0.3       # 이보다 많이 겹치면 같은 얼굴


def decode(outputs: dict, scale: float = 1.0, offset: tuple = (0, 0), minimum: float = CELL_MINIMUM) -> list:
    """모델 출력(cls·obj·bbox × stride 8·16·32)을 (x, y, w, h, 점수) 목록으로. 좌표는 scale로 나누고 offset을 더한다."""
    found = []
    for stride in (8, 16, 32):
        columns = SIZE // stride
        cls = np.clip(outputs[f"cls_{stride}"][0, :, 0], 0, 1)
        obj = np.clip(outputs[f"obj_{stride}"][0, :, 0], 0, 1)
        score = np.sqrt(cls * obj)
        box = outputs[f"bbox_{stride}"][0]
        for index in np.nonzero(score > minimum)[0]:
            row, column = divmod(int(index), columns)
            center_x, center_y = (column + box[index, 0]) * stride, (row + box[index, 1]) * stride
            width, height = np.exp(box[index, 2]) * stride, np.exp(box[index, 3]) * stride
            found.append((float((center_x - width / 2) / scale + offset[0]), float((center_y - height / 2) / scale + offset[1]),
                          float(width / scale), float(height / scale), float(score[index])))
    return found


def tile_origins(width: int, height: int) -> list:
    """원래 크기로 볼 640 조각의 왼쪽 위 자리. 한 변이 640 이하인 그림은 줄여 보기만으로 충분하다."""
    if max(width, height) <= SIZE:
        return []
    step = SIZE - OVERLAP
    return [(x0, y0) for y0 in range(0, max(1, height - OVERLAP), step) for x0 in range(0, max(1, width - OVERLAP), step)]


def _iou(a, b):
    inter_w = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    inter_h = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    inter = inter_w * inter_h
    return inter / (a[2] * a[3] + b[2] * b[3] - inter + 1e-9)


def merge_hits(hits: list, threshold: float = THRESHOLD, iou: float = IOU_LIMIT) -> list:
    """문턱을 넘은 것만, 겹친 것은 점수 높은 하나만 남겨 (x0, y0, x1, y1) 목록으로."""
    kept = []
    for hit in sorted((h for h in hits if h[4] >= threshold), key=lambda h: -h[4]):
        if all(_iou(hit, other) < iou for other in kept):
            kept.append(hit)
    return [(x, y, x + w, y + h) for x, y, w, h, _ in kept]


class FaceFinder:
    def __init__(self, path):
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self._session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        self._names = [output.name for output in self._session.get_outputs()]

    def _run(self, rgb):
        """640×640 이하 RGB 조각을 모델에 넣는다(BGR, 0~255 실수, 남는 자리는 0)."""
        height, width = rgb.shape[:2]
        canvas = np.zeros((SIZE, SIZE, 3), np.float32)
        canvas[:height, :width] = rgb[:, :, ::-1]
        return dict(zip(self._names, self._session.run(None, {"input": canvas.transpose(2, 0, 1)[None]})))

    def find(self, rgb: np.ndarray) -> list:
        """RGB 배열(H, W, 3)의 얼굴 상자 (x0, y0, x1, y1) 목록(화소)."""
        height, width = rgb.shape[:2]
        scale = min(1.0, SIZE / max(height, width))
        small = rgb if scale == 1.0 else resize_bilinear(rgb, max(1, round(width * scale)), max(1, round(height * scale)))
        hits = decode(self._run(small), scale)
        for x0, y0 in tile_origins(width, height):
            hits += decode(self._run(rgb[y0:y0 + SIZE, x0:x0 + SIZE]), 1.0, (x0, y0))
        return merge_hits(hits)

"""본체와 가림 worker가 이름 있는 파이프로 주고받는 틀. Qt를 쓰지 않는다.

한 틀 = 4바이트 big-endian 머리 길이 + UTF-8 JSON 머리 + 바이트 덩어리(쪽 그림). 머리의 "bytes"가 덩어리 길이다.
가리기 전의 쪽 그림과 읽은 글자는 이 길로만 오가고 디스크에 쓰지 않는다.
"""
import json
import struct

MAX_HEADER = 8 << 20          # 머리(JSON) 상한: 한 쪽의 글자표가 들어간다(글자당 약 30바이트, 빽빽한 쪽도 1MB 안팎)
MAX_PAYLOAD = 256 << 20       # 덩어리 상한: 쪽 그림 한 장


def pack(header: dict, payload: bytes = b"") -> bytes:
    body = json.dumps({**header, "bytes": len(payload)}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_HEADER or len(payload) > MAX_PAYLOAD:
        raise ValueError("틀이 너무 큽니다")
    return struct.pack(">I", len(body)) + body + payload


class Reader:
    """조각나 들어오는 바이트에서 완성된 틀만 꺼낸다. 틀이 어긋나면 ValueError(상대를 믿지 않고 끊는다)."""

    def __init__(self):
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list:
        self._buffer += data
        frames = []
        while len(self._buffer) >= 4:
            size = struct.unpack_from(">I", self._buffer)[0]
            if size > MAX_HEADER:
                raise ValueError("머리가 너무 큽니다")
            if len(self._buffer) < 4 + size:
                break
            try:
                header = json.loads(bytes(self._buffer[4:4 + size]).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError("머리를 읽을 수 없습니다") from error
            length = header.get("bytes", 0) if isinstance(header, dict) else None
            if not isinstance(length, int) or isinstance(length, bool) or not 0 <= length <= MAX_PAYLOAD:
                raise ValueError("덩어리 길이가 맞지 않습니다")
            if len(self._buffer) < 4 + size + length:
                break
            frames.append((header, bytes(self._buffer[4 + size:4 + size + length])))
            del self._buffer[:4 + size + length]
        return frames

"""개인정보 가림: 본체와 worker가 주고받는 틀(머리 길이 + JSON 머리 + 바이트)."""
import struct

import pytest

from redaction import protocol


def test_pack_and_feed_round_trip_in_fragments():
    data = protocol.pack({"ev": "page", "index": 2}, b"\x89PNG..") + protocol.pack({"ev": "read_done"})
    reader, out = protocol.Reader(), []
    for start in range(0, len(data), 7):
        out += reader.feed(data[start:start + 7])
    assert [header["ev"] for header, _ in out] == ["page", "read_done"]
    assert out[0][0]["index"] == 2 and out[0][1] == b"\x89PNG.." and out[1][1] == b""


def test_header_carries_payload_length_and_korean():
    data = protocol.pack({"ev": "failed", "message": "파일이 바뀌었어요"}, b"abc")
    (header, payload), = protocol.Reader().feed(data)
    assert header == {"ev": "failed", "message": "파일이 바뀌었어요", "bytes": 3} and payload == b"abc"


def test_reader_keeps_partial_frame_until_complete():
    data = protocol.pack({"ev": "page"}, b"x" * 100)
    reader = protocol.Reader()
    assert reader.feed(data[:-1]) == []
    assert reader.feed(data[-1:])[0][1] == b"x" * 100


def test_reader_rejects_oversized_header():
    with pytest.raises(ValueError):
        protocol.Reader().feed(struct.pack(">I", protocol.MAX_HEADER + 1) + b"{}")


def test_reader_rejects_oversized_payload_and_bad_json():
    with pytest.raises(ValueError):
        protocol.Reader().feed(protocol.pack({"ev": "page"})[:4] + b'{"ev":"page","bytes":%d}' % (protocol.MAX_PAYLOAD + 1))
    bad = b"not json"
    with pytest.raises(ValueError):
        protocol.Reader().feed(struct.pack(">I", len(bad)) + bad)

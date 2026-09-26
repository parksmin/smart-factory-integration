"""JPEG 구조 확인 (docs/spec/04-contract.md 7절)."""

import pytest

from sf_integration.jpeg import JpegError, jpeg_size

SOI = b"\xff\xd8"
EOI = b"\xff\xd9"
APP0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
SOS = b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00"
SCAN = b"\x12\x34\xff\x00\x56"  # 엔트로피 데이터(FF 00 스터핑 포함)


def sof(marker=0xC0, width=640, height=640):
    body = b"\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x03" + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    return bytes([0xFF, marker]) + (len(body) + 2).to_bytes(2, "big") + body


def minimal(marker=0xC0, width=640, height=640):
    return SOI + APP0 + sof(marker, width, height) + SOS + SCAN + EOI


def test_minimal_jpeg_size():
    assert jpeg_size(minimal()) == (640, 640)
    assert jpeg_size(minimal(0xC2)) == (640, 640)
    assert jpeg_size(minimal(width=320, height=240)) == (320, 240)
    # 채움 바이트(FF FF)와 길이 없는 마커(RST)를 건너뛴다
    assert jpeg_size(SOI + b"\xff\xff" + APP0[1:] + b"\xff\xd0" + sof() + SOS + SCAN + EOI) == (640, 640)


@pytest.mark.parametrize("data, why", [
    (minimal()[2:], "SOI"),
    (minimal()[:-2], "EOI"),
    (SOI + APP0 + SOS + SCAN + EOI, "SOS before"),
    (SOI + APP0 + sof(0xC1) + SOS + SCAN + EOI, "SOS before"),
    (SOI + b"\xff\xe0\x7f\xff" + b"\x00" * 10 + EOI, "exceeds"),
    (SOI + APP0 + b"\xff\xc0\x00\x05\x08\x02\x80" + EOI, "too short"),
    (SOI + EOI, "EOI before"),
    (SOI + APP0 + b"\x00\x00" + EOI, "expected a marker"),
    (b"", "SOI"),
    (b"GIF89a", "SOI"),
])
def test_malformed_jpeg_fails(data, why):
    with pytest.raises(JpegError, match=why):
        jpeg_size(data)

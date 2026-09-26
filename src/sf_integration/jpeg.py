"""JPEG 구조 확인 (docs/spec/04-contract.md 7절, DECISIONS D-22).

Pillow 없이 바이트로 확인한다: SOI(FF D8)로 시작하고 EOI(FF D9)로 끝나며, 마커를 따라가다 SOS(FF DA)
전에 SOF0(FF C0) 또는 SOF2(FF C2)를 만나 높이·너비를 읽는다. 세그먼트 길이가 파일을 넘으면 실패.
"""

SOI = b"\xff\xd8"
EOI = b"\xff\xd9"
SOF_MARKERS = (0xC0, 0xC2)
SOS = 0xDA
# 길이 필드가 없는 마커: TEM, RST0~7, SOI, EOI
STANDALONE = {0x01, 0xD8, 0xD9} | set(range(0xD0, 0xD8))


class JpegError(ValueError):
    pass


def jpeg_size(data):
    """(width, height). 구조가 틀리면 JpegError."""
    data = bytes(data)
    if data[:2] != SOI:
        raise JpegError("missing SOI (FF D8)")
    if len(data) < 4 or data[-2:] != EOI:
        raise JpegError("missing EOI (FF D9) at the end")
    i = 2
    n = len(data)
    while i < n:
        if data[i] != 0xFF:
            raise JpegError("expected a marker at offset %d, got 0x%02X" % (i, data[i]))
        while i < n and data[i] == 0xFF:  # 채움 바이트
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker == SOS:
            raise JpegError("SOS before SOF0/SOF2")
        if marker == 0xD9:
            raise JpegError("EOI before SOF0/SOF2")
        if marker in STANDALONE:
            continue
        if i + 2 > n:
            raise JpegError("segment length of marker 0x%02X exceeds the file" % marker)
        length = int.from_bytes(data[i:i + 2], "big")
        if length < 2 or i + length > n:
            raise JpegError("segment length %d of marker 0x%02X at offset %d exceeds the file" % (length, marker, i - 2))
        if marker in SOF_MARKERS:
            if length < 7:
                raise JpegError("SOF segment too short (%d)" % length)
            height = int.from_bytes(data[i + 3:i + 5], "big")
            width = int.from_bytes(data[i + 5:i + 7], "big")
            return width, height
        i += length
    raise JpegError("no SOF0/SOF2 marker")

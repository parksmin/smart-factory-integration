import pytest

from sf_integration.timefmt import TIMESTAMP_RE, is_timestamp, iso_ms, parse_ms


def test_timestamp_pattern():
    assert is_timestamp("2026-09-09T05:20:13.425Z")
    assert TIMESTAMP_RE.match("1970-01-01T00:00:00.000Z")
    for bad in (
        "2026-09-09T05:20:13Z",          # 밀리초 없음
        "2026-09-09T05:20:13.4Z",        # 밀리초 한 자리
        "2026-09-09T05:20:13.4250Z",     # 네 자리
        "2026-09-09T05:20:13.425+00:00", # Z 대신 오프셋
        "2026-09-09 05:20:13.425Z",      # T 없음
        "2026-09-09T05:20:13.425z",      # 소문자 z
        "2026-09-09T05:20:13.425Z\n",    # 끝 줄바꿈
        "２026-09-09T05:20:13.425Z",     # 전각 숫자
        "",
        None,
        1757395213425,
    ):
        assert not is_timestamp(bad), bad
        with pytest.raises(ValueError):
            parse_ms(bad)


def test_parse_and_format_roundtrip():
    assert parse_ms("1970-01-01T00:00:00.000Z") == 0
    assert parse_ms("2026-09-09T05:20:13.425Z") == 1788931213425
    assert iso_ms(1788931213425) == "2026-09-09T05:20:13.425Z"
    for s in ("2026-09-09T05:20:13.425Z", "2024-02-29T23:59:59.999Z", "2000-01-01T00:00:00.001Z"):
        assert iso_ms(parse_ms(s)) == s
    for ms in (0, 1, 999, 1000, 1788931213425):
        assert parse_ms(iso_ms(ms)) == ms


def test_sub_millisecond_is_truncated():
    assert iso_ms(1788931213425.9) == "2026-09-09T05:20:13.425Z"
    assert iso_ms(1788931213425.0001) == "2026-09-09T05:20:13.425Z"
    assert iso_ms(999.999) == "1970-01-01T00:00:00.999Z"


def test_invalid_calendar_date_rejected():
    with pytest.raises(ValueError):
        parse_ms("2026-02-30T00:00:00.000Z")
    with pytest.raises(ValueError):
        parse_ms("2026-13-01T00:00:00.000Z")

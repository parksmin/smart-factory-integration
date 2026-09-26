from dataclasses import asdict

from sf_integration.report import Check


def test_check_fields():
    c = Check("R-1", "fetch and build", True)
    assert asdict(c) == {"id": "R-1", "name": "fetch and build", "passed": True, "detail": "", "measured": {}}
    a, b = Check("K-01", "topic", False, "x"), Check("K-02", "json", False, "y")
    a.measured["n"] = 1
    assert b.measured == {}

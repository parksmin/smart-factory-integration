"""검사 결과 타입 (docs/spec/03-harness.md 3절).

결과 파일, VALIDATION 절, record는 INT-6A가 이 모듈에 더한다.
"""

from dataclasses import dataclass, field


@dataclass
class Check:
    """검사 하나의 결과. id는 K-xx, E1.x, E2.x, E3.x, EE.x, P-x, R-x."""

    id: str
    name: str
    passed: bool
    detail: str = ""
    measured: dict = field(default_factory=dict)

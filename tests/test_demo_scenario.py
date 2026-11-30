"""demo_scenario: Fault Level 순서, Interlock 정지 대기, 재가동, 실패 시 Fault Level 복구."""

import pytest

from sf_integration import demo_scenario


class FakeLine:
    """simulator와 Operations를 흉내 낸다. Fault Level 9가 되면 몇 번 조회 뒤 Interlock으로 멈춘다."""

    def __init__(self, renderer=True, interlock=True, conveyor="RUNNING"):
        self.renderer = renderer
        self.interlock = interlock
        self.conveyor = conveyor
        self.fault = 0
        self.faults = []
        self.starts = 0
        self.polls_at_9 = 0

    def state(self):
        if self.fault == 9 and self.interlock:
            self.polls_at_9 += 1
            if self.polls_at_9 >= 3:
                self.conveyor = "STOPPED"
        return {"renderer_visible": self.renderer, "conveyor": self.conveyor}

    def set_fault(self, level):
        self.fault = level
        self.faults.append(level)

    def snapshot(self):
        return {"pdm": {"state": "WARNING", "health_index": 48}, "production": {"inspected": 10, "defects": 2}}

    def start(self):
        self.starts += 1
        self.conveyor = "RUNNING"


class Clock:
    def __init__(self):
        self.t = 0.0

    def sleep(self, s):
        self.t += s

    def __call__(self):
        return self.t


def play(line, **kw):
    clock, said = Clock(), []
    demo_scenario.run(line, say=said.append, sleep=clock.sleep, clock=clock, **kw)
    return said, clock


def test_full_flow_raises_fault_waits_for_interlock_and_restarts():
    line = FakeLine()
    said, clock = play(line)
    assert [f for f in line.faults if f] == [3, 6, 9]
    assert line.faults[-1] == 0 and line.conveyor == "RUNNING" and line.starts == 1
    assert clock.t >= 40 + 30 + 80
    assert any("Interlock STOP" in s for s in said)
    assert any("PdM WARNING(HI 48)" in s for s in said)  # 구간 끝 요약


def test_warning_hold_extends_only_fault_level_6():
    _, clock = play(FakeLine(), warning_hold=200)
    assert 40 + 30 + 200 <= clock.t < 40 + 30 + 200 + 40


def test_stopped_line_is_started_first_and_no_restart_leaves_it_stopped():
    line = FakeLine(conveyor="STOPPED")
    said, _ = play(line, restart=False)
    assert line.starts == 1  # 시작할 때만
    assert line.conveyor == "STOPPED" and line.fault == 0
    assert "Dashboard START" in said[-1]


def test_speed_shortens_holds():
    _, clock = play(FakeLine(), speed=10)
    assert clock.t < 40


def test_missing_interlock_fails_and_resets_fault():
    line = FakeLine(interlock=False)
    with pytest.raises(demo_scenario.ScenarioError, match="Interlock"):
        play(line)
    assert line.fault == 0


def test_closed_simulator_page_fails_before_changing_fault():
    line = FakeLine(renderer=False)
    with pytest.raises(demo_scenario.ScenarioError, match="simulator 화면"):
        play(line)
    assert [f for f in line.faults if f] == []

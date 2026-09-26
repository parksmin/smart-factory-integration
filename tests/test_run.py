"""run 실행 순서 (docs/spec/03-harness.md 4절, 05-scenarios.md 1절, D-26). stack·관찰기·HTTP·시계는 가짜로 주입한다."""

import json

from sf_integration import composition, run, scenarios
from sf_integration.observer import Msg
from sf_integration.probes import HttpResult
from sf_integration.report import Check

REV = "a" * 40
SHARED = {"repository": "o/shared", "contract_ref": "b" * 40}
COMP = {"shared_contract": {"repository": "o/shared", "revision": "b" * 40},
        "components": [{"name": n, "repository": r, "revision": REV} for n, r, _ in composition.COMPONENTS]}


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += max(0.0, s)


class FakeOps:
    def __init__(self, fail_up=False, busy=()):
        self.calls = []
        self.fail_up = fail_up
        self.busy = list(busy)

    def __getattr__(self, name):
        def call(*a, **kw):
            self.calls.append(name)
            if name == "up" and self.fail_up:
                raise run.stack.StackError("docker compose up --wait failed (exit 1): container exited")
            return {"busy_ports": self.busy, "ps": [
                {"ID": "c%d" % i, "Name": "sf-e2e-%s-1" % n, "Service": n, "State": "running",
                 "Image": "%s:%s" % (n, REV)} for i, n in enumerate(run.SERVICES)],
                    "wait_ports_released": [], "images": {}, "infra": {}, "environment": {}, "stats": {}, "config": None,
                    "save_logs": []}.get(name)
        return call


class FakeObserver:
    """rx_mono가 현재 시계 이하인 메시지만 보인다."""

    def __init__(self, clock, msgs):
        self.clock = clock
        self.all = msgs
        self.closed = False
        self.summarize_max_s = 0.0
        self.summarize_count = 0

    def connect(self):
        pass

    def messages(self):
        return [m for m in self.all if m.rx_mono <= self.clock.t]

    def wait_for(self, pred, timeout, sleep=None, interval=0.05):
        deadline = self.clock.t + timeout
        while True:
            value = pred(self.messages())
            if value:
                return value
            if self.clock.t >= deadline:
                return None
            self.clock.sleep(interval)

    def connection_check(self):
        return Check("R-7", "observer connection", True, "ok")

    def close(self):
        self.closed = True


class FakePoller:
    def __init__(self, **kw):
        self.stopped = False

    def start(self):
        pass

    def stop(self):
        self.stopped = True

    def records(self):
        return []


class FakeHttp:
    def __init__(self, clock):
        self.clock = clock
        self.calls = []

    def _res(self, method, status, body=None):
        return HttpResult(method, "u", status, json.dumps(body), body, self.clock.t, self.clock.t)

    def wait_ready(self):
        return self._res("GET", 200, {"status": "ok"})

    def healthz(self):
        return self._res("GET", 200, {"status": "ok", "commit": REV})

    def fault(self, level):
        self.calls.append(("fault", level))
        return self._res("PUT", 200, {"value": level})

    def conveyor(self, command):
        self.calls.append(("conveyor", command))
        return self._res("POST", 202, {"command_id": "x"})

    def snapshot(self, clock=None):
        return self._res("GET", 200, {})


class FakeProbe:
    def __init__(self):
        self.calls = []

    def db_query(self, sql):
        self.calls.append("db")
        return []

    def read_file(self, path):
        return None

    def fake_renderer(self, count, timeout):
        self.calls.append("fake_renderer")
        raise AssertionError("fake renderer must not run")

    def pdm_latency_report(self):
        return {"count": 0, "max_ms": 0.0, "over_100ms": 0, "rc_nonzero": 0}


def stable_msgs():
    ls = {"schema_version": 1, "online": True, "timestamp": "2026-09-27T00:00:00.000Z", "conveyor": "RUNNING",
          "fault_level": 0, "motor_rpm": 1800.0, "sensor_id": "motor01", "last_command": None}
    pr = {"schema_version": 1, "sensor_id": "motor01", "timestamp": "2026-09-27T00:00:01.000Z",
          "window_start": "2026-09-27T00:00:00.000Z", "state": "NORMAL", "health_index": 100, "anomaly_score": 0.1}
    return [Msg(1, 99.5, 0.0, "factory/line/status", 1, True, b"", ls, None),
            Msg(2, 99.5, 0.0, "factory/pdm/result", 1, False, b"", pr, None)]


def make_runner(tmp_path, clock, ops=None, msgs=None, sleep=None, keep=False, probe=None):
    (tmp_path / "c.json").write_text(json.dumps(COMP))
    obs = FakeObserver(clock, stable_msgs() if msgs is None else msgs)
    out = []
    runner = run.Runner(tmp_path, "functional", tmp_path / "c.json", keep=keep, ops=ops or FakeOps(),
                        probe=probe or FakeProbe(), http=FakeHttp(clock), observer_factory=lambda: obs,
                        poller_factory=FakePoller, retained=lambda: [], clock=clock, wall=lambda: 1790000000.0,
                        sleep=sleep or clock.sleep, out=lambda *a, **kw: out.append(" ".join(map(str, a))),
                        state=lambda root: (REV, False), shared_config=SHARED)
    return runner, obs, out


def result_of(tmp_path):
    [path] = list((tmp_path / ".work" / "runs").glob("*/result.json"))
    return json.loads(path.read_text())


def test_teardown_always_runs(tmp_path):
    # 준비 실패(R-2): 구간은 실행하지 않고, 처음 정리와 마지막 정리로 down이 두 번 불린다
    clock = Clock()
    ops = FakeOps(fail_up=True)
    (tmp_path / "a").mkdir()
    runner, obs, _ = make_runner(tmp_path / "a", clock, ops=ops)
    assert runner.execute() == run.EXIT_FAIL
    assert ops.calls.count("down") == 2 and ops.calls.index("write_env") < ops.calls.index("down")
    assert ops.calls[-1] == "wait_ports_released"
    r = result_of(tmp_path / "a")
    by_id = {c["id"]: c for c in r["checks"]}
    assert not by_id["R-2"]["passed"] and "container exited" in by_id["R-2"]["detail"]
    assert by_id["R-3"]["measured"] == {"not_run": True} and by_id["R-7"]["measured"] == {"not_run": True}
    assert all(by_id[sid]["measured"].get("not_run") for ph in "ABCD" for sid, _ in scenarios.STEPS[ph])

    # 구간 도중 예외: 결과 파일(aborted)을 쓰고 스택을 내린다, 관찰기도 닫는다
    clock = Clock()
    ops = FakeOps()

    class Boom(FakeProbe):
        def db_query(self, sql):
            raise RuntimeError("psql exploded")
    (tmp_path / "b").mkdir()
    runner, obs, _ = make_runner(tmp_path / "b", clock, ops=ops, msgs=stable_msgs() + sensor_msgs(), probe=Boom())
    assert runner.execute() == run.EXIT_FAIL
    assert ops.calls.count("down") == 2 and obs.closed
    r = result_of(tmp_path / "b")
    assert r["result"] == "fail" and "psql exploded" in r["aborted"]
    assert (tmp_path / "b" / ".work" / "runs" / r["run_id"] / "traceback.txt").is_file()

    # --keep이면 마지막 정리를 하지 않는다
    clock = Clock()
    ops = FakeOps(fail_up=True)
    (tmp_path / "c").mkdir()
    runner, _, _ = make_runner(tmp_path / "c", clock, ops=ops, keep=True)
    runner.execute()
    assert ops.calls.count("down") == 1


def sensor_msgs():
    """구간 A 동안 E1.1~E1.3이 통과하도록 센서 0.1초, PR·Spectrum을 흉내 낸다(E1.4에서 DB 조회로 넘어가게)."""
    out = []
    base_ms = 1790000000000
    seq = 10
    for i in range(200):
        t = 100.05 + i * 0.1
        ts = "2026-09-27T00:%02d:%02d.%03dZ" % ((i // 10) // 60, (i // 10) % 60, (i % 10) * 100)
        out.append(Msg(seq, t, 0.0, "factory/sensor/motor01/vibration", 0, False, None,
                       {"sensor_id": "motor01", "timestamp": ts, "seq": i}, None))
        seq += 1
    for i in range(40):
        t = 100.3 + i * 0.5
        start = i * 500
        ws = "2026-09-27T01:%02d:%02d.%03dZ" % (start // 60000, (start // 1000) % 60, start % 1000)
        end = start + 1000
        ts = "2026-09-27T01:%02d:%02d.%03dZ" % (end // 60000, (end // 1000) % 60, end % 1000)
        out.append(Msg(seq, t, 0.0, "factory/pdm/result", 1, False, b"",
                       {"sensor_id": "motor01", "timestamp": ts, "window_start": ws, "state": "NORMAL"}, None))
        seq += 1
    for i in range(20):
        out.append(Msg(seq, 100.5 + i, 0.0, "factory/pdm/spectrum", 0, False, None, {"sensor_id": "motor01"}, None))
        seq += 1
    return out


def test_abort_writes_failed_result(tmp_path):
    clock = Clock()
    ops = FakeOps()

    def sleep(s):
        if s == scenarios.PHASE_A_S:
            raise KeyboardInterrupt
        clock.sleep(s)
    runner, obs, out = make_runner(tmp_path, clock, ops=ops, sleep=sleep)
    assert runner.execute() == run.EXIT_FAIL
    r = result_of(tmp_path)
    assert r["result"] == "fail" and r["aborted"] == "interrupted (KeyboardInterrupt)"
    assert r["mode"] == "functional" and r["composition"] == COMP and r["integration_commit"] == REV
    passed = {c["id"] for c in r["checks"] if c["passed"]}
    assert {"R-1", "R-2", "R-3", "R-4", "R-5", "R-6"} <= passed
    assert ops.calls.count("down") == 2 and "save_logs" in ops.calls and obs.closed
    assert any("aborted: interrupted" in line for line in out)


def test_stops_after_failed_phase(tmp_path):
    # 준비는 통과, 구간 A에 센서가 없으니 E1.1 실패 → 뒤 단계와 구간 B~D는 실행 안 됨, 자극도 주지 않는다
    clock = Clock()
    ops = FakeOps()
    probe = FakeProbe()
    runner, obs, _ = make_runner(tmp_path, clock, ops=ops, probe=probe)
    assert runner.execute() == run.EXIT_FAIL
    assert runner.http.calls == [] and "fake_renderer" not in probe.calls and "db" not in probe.calls
    r = result_of(tmp_path)
    by_id = {c["id"]: c for c in r["checks"]}
    assert not by_id["E1.1"]["passed"] and not by_id["E1.1"]["measured"].get("not_run")
    later = [sid for ph in "ABCD" for sid, _ in scenarios.STEPS[ph] if sid != "E1.1"]
    assert all(by_id[sid]["measured"] == {"not_run": True} and "E1.1" in by_id[sid]["detail"] for sid in later)
    # 수집은 한다: K 전체, P-1~P-3, R-7, 로그
    need = {"K-%02d" % i for i in range(1, 14)} | {"P-1", "P-2", "P-3", "R-7"}
    assert need <= set(by_id) and "save_logs" in ops.calls
    assert [p["name"] for p in r["phases"]] == ["A"]
    assert r["aborted"] is None and ops.calls.count("down") == 2


def test_prep_errors_start_nothing(tmp_path):
    clock = Clock()
    ops = FakeOps(busy=[28000])
    runner, _, out = make_runner(tmp_path, clock, ops=ops)
    assert runner.execute() == run.EXIT_PREP
    assert "fetch" not in ops.calls and "up" not in ops.calls and ops.calls.count("down") == 1
    assert any("28000" in line for line in out)
    # 잘못된 조합: 아무 docker 호출도 없다
    bad = dict(COMP, components=COMP["components"][:3])
    (tmp_path / "bad.json").write_text(json.dumps(bad))
    ops = FakeOps()
    runner, _, _ = make_runner(tmp_path, clock, ops=ops)
    runner.composition_path = tmp_path / "bad.json"
    assert runner.execute() == run.EXIT_PREP and ops.calls == []


class Done:
    """동기 spawn: 호출 즉시 fn을 실행한다(가짜 시계를 움직이지 않는다)."""

    def __init__(self, fn):
        self.error = None
        self.result = fn()

    def join(self, timeout):
        pass

    def alive(self):
        return False


class Hung(Done):
    def __init__(self, fn):
        self.error = None
        self.result = None

    def join(self, timeout):
        self.waited = timeout

    def alive(self):
        return True


def ls_msg(seq, t, level):
    return Msg(seq, t, 0.0, "factory/line/status", 1, True, b"",
               {"online": True, "conveyor": "RUNNING", "fault_level": level, "sensor_id": "motor01",
                "timestamp": "2026-09-27T00:00:00.000Z", "last_command": None}, None)


def phase_e_runner(tmp_path, clock, render_s=300.0, spawn=Done):
    from sf_integration.probes import FakeRendererResult

    t_e0 = clock.t
    renders = []

    class Probe(FakeProbe):
        def fake_renderer(self, count, timeout):
            renders.append((clock.t, count, timeout))
            ids = ["P-%08d" % i for i in range(1, count + 1)]
            return FakeRendererResult(0, ids, "", clock.t, clock.t + render_s)

    msgs = [ls_msg(1, t_e0 + 100.2, 3), ls_msg(2, t_e0 + 200.2, 6)]
    runner, obs, _ = make_runner(tmp_path, clock, msgs=msgs, probe=Probe())
    runner.mode = "full"
    runner.spawn = spawn
    runner.obs = obs
    faults = []
    orig = runner.http.fault

    def fault(level):
        faults.append((clock.t - t_e0, level))
        return orig(level)
    runner.http.fault = fault
    return runner, t_e0, renders, faults


def test_full_mode_schedule(tmp_path):
    clock = Clock()
    runner, t_e0, renders, faults = phase_e_runner(tmp_path, clock)
    assert [n for n, _ in runner.phase_plan()] == ["A", "B", "C", "D", "E"]
    runner.phase_e()
    by_id = {c.id: c for c in runner.chain.checks}
    # fake renderer는 t_E0에 150개·330초, Fault Level은 +100초에 3, +200초에 6
    assert renders == [(t_e0, 150, 330.0)]
    assert faults == [(100.0, 3), (200.0, 6)]
    assert all(by_id[i].passed for i in ("EE.1", "EE.2", "EE.3", "EE.4")), [by_id[i].detail for i in by_id]
    # 측정 구간 300초 끝의 경계 LS를 받을 때까지 열고, 332초 안에 닫는다
    start, end = runner.phase_e_span
    assert start == t_e0 and t_e0 + 300 < end <= t_e0 + 332
    assert runner.t_e0 == t_e0 and runner.phases[-1]["name"] == "E" and runner.phases[-1]["fault_levels"] == [0, 3, 6]

    # 흐름이 330초를 넘으면 EE.3 실패, EE.4는 실행 안 됨
    clock = Clock()
    (tmp_path / "late").mkdir()
    runner, t_e0, _, _ = phase_e_runner(tmp_path / "late", clock, render_s=331.0)
    runner.phase_e()
    by_id = {c.id: c for c in runner.chain.checks}
    assert not by_id["EE.3"].passed and by_id["EE.4"].measured == {"not_run": True}

    # fake renderer가 끝나지 않으면 t_E0 + 332초까지만 기다리고 닫는다
    clock = Clock()
    (tmp_path / "hung").mkdir()
    runner, t_e0, _, _ = phase_e_runner(tmp_path / "hung", clock, spawn=Hung)
    runner.phase_e()
    by_id = {c.id: c for c in runner.chain.checks}
    assert not by_id["EE.3"].passed and "332" in by_id["EE.3"].detail
    assert runner.phase_e_span[1] <= t_e0 + 332

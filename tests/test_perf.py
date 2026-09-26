"""과제 성능 P-1~P-3, 참고값 P-4, 스냅숏 폴러 (docs/spec/06-verification.md 3절, 2절 test_perf.py 행).

tests/fixtures/pdm/metrics.json은 predictive-maintenance main 81f9569의 models/v1/report/metrics.json(PdM 05 7절 형식) 사본이다.
"""

import copy
import json
import math

from conftest import FIXTURES, make_msg
from sf_integration import perf, timefmt
from sf_integration.perf import Snapshot
from sf_integration.probes import HttpResult

T0 = timefmt.parse_ms("2026-09-25T05:20:00.000Z")


def iso(ms):
    return timefmt.iso_ms(T0 + ms)


class TL:
    def __init__(self):
        self.msgs = []

    def add(self, t, topic, payload):
        m = make_msg(len(self.msgs) + 1, topic, payload, rx_mono=t)
        self.msgs.append(m)
        return m

    def pr(self, t, ts_ms, model_version="v1", sensor_id="motor01"):
        return self.add(t, "factory/pdm/result", {
            "schema_version": 1, "sensor_id": sensor_id, "timestamp": iso(ts_ms), "window_start": iso(ts_ms - 1000),
            "anomaly_score": 0.05, "health_index": 95, "state": "NORMAL", "model_version": model_version})

    def ls(self, t, ts_ms, fault_level=0, last_command=None):
        return self.add(t, "factory/line/status", {
            "schema_version": 1, "online": True, "timestamp": iso(ts_ms), "conveyor": "RUNNING", "fault_level": fault_level,
            "motor_rpm": 1800.0, "sensor_id": "motor01", "production_active": True,
            "products": {"spawned": 0, "created": 0, "expired": 0, "in_flight": 0, "last_product_id": None},
            "last_command": last_command})

    def sensor(self, t, ts_ms, seq=1):
        return self.add(t, "factory/sensor/motor01/vibration", {
            "schema_version": 1, "sensor_id": "motor01", "timestamp": iso(ts_ms), "seq": seq})

    def spectrum(self, t, ts_ms):
        return self.add(t, "factory/pdm/spectrum", {"schema_version": 1, "sensor_id": "motor01", "timestamp": iso(ts_ms)})

    def vr(self, t, pid):
        return self.add(t, "factory/vision/result", {"schema_version": 1, "product_id": pid})

    def pc(self, t, pid):
        return self.add(t, "factory/product/created", {"schema_version": 1, "product_id": pid})

    def alarm(self, t, aid):
        return self.add(t, "factory/alarm/event", {"schema_version": 1, "alarm_id": aid, "sensor_id": "motor01"})


REPORT = {"count": 40, "p50_ms": 12.0, "p95_ms": 20.0, "max_ms": 100.0, "over_100ms": 0, "rc_nonzero": 0}


def forty_results():
    tl = TL()
    for i in range(40):
        tl.pr(10 + 0.5 * i, 1000 + 500 * i)
    return tl


def test_p1_latency_judgement():
    tl = forty_results()
    c = perf.p1(REPORT, tl.msgs, "functional")
    assert c.passed and c.id == "P-1" and c.measured["observed_results"] == 40
    assert c.measured["report"] == REPORT
    # 최댓값 100.0 통과, 100.001 실패
    assert not perf.p1(dict(REPORT, max_ms=100.001), tl.msgs, "functional").passed
    assert not perf.p1(dict(REPORT, over_100ms=1), tl.msgs, "functional").passed
    assert not perf.p1(dict(REPORT, rc_nonzero=1), tl.msgs, "functional").passed
    # 측정 줄 수가 받은 PR 수보다 적음
    c = perf.p1(dict(REPORT, count=39), tl.msgs, "functional")
    assert not c.passed and "count 39" in c.detail
    # QoS 1 중복 PR은 한 번만 센다
    tl.msgs.append(make_msg(99, tl.msgs[0].topic, None, raw=tl.msgs[0].payload, rx_mono=40))
    assert perf.p1(REPORT, tl.msgs, "functional").passed
    # 수집 실패
    assert not perf.p1(None, tl.msgs, "functional").passed


def phase_e(n_results, t_e0=1000.0):
    """t_E0 뒤 첫 LS(ts 100000)와 t_E0 + 300초 뒤 첫 LS(ts 400000) 사이에 PR n개."""
    tl = TL()
    tl.ls(t_e0 - 0.5, 99000)
    tl.ls(t_e0 + 0.4, 100000)
    for i in range(n_results):
        tl.pr(t_e0 + 1 + 0.5 * i, 100000 + 500 * i)
    tl.ls(t_e0 + 299.9, 399900)
    tl.ls(t_e0 + 300.2, 400000)
    return tl


def test_p1_segment_e_count():
    tl = phase_e(590)
    report = dict(REPORT, count=590)
    c = perf.p1(report, tl.msgs, "full", t_e0=1000.0)
    assert c.passed, c.detail
    seg = c.measured["segment_e"]
    assert (seg["from"], seg["to"], seg["results"], seg["expected"], seg["missing"]) == (iso(100000), iso(400000), 590, 600, 10)
    tl = phase_e(589)
    c = perf.p1(dict(REPORT, count=589), tl.msgs, "full", t_e0=1000.0)
    assert not c.passed and "589" in c.detail
    # 경계 LS가 없으면 실패, functional은 구간 E를 보지 않는다
    assert not perf.p1(report, phase_e(590).msgs[:1] + phase_e(590).msgs[2:-2], "full", t_e0=1000.0).passed
    assert perf.p1(dict(REPORT, count=589), phase_e(589).msgs, "functional").passed
    assert not perf.p1(report, tl.msgs, "full").passed  # t_E0 없음


def test_p2_metrics_file(tmp_path):
    metrics, path = perf.load_metrics(FIXTURES / "pdm" / ".." / "pdm_root_missing")
    assert metrics is None
    root = tmp_path / "pdm"
    (root / "models" / "v1" / "report").mkdir(parents=True)
    src = json.loads((FIXTURES / "pdm" / "metrics.json").read_text(encoding="utf-8"))
    (root / "models" / "v1" / "report" / "metrics.json").write_text(json.dumps(src), encoding="utf-8")
    metrics, path = perf.load_metrics(root)
    assert metrics == src and path == root / "models/v1/report/metrics.json"
    tl = forty_results()
    c = perf.p2(metrics, tl.msgs, path, "81f9569")
    assert c.passed, c.detail
    assert c.measured["binary"]["f1"] == 1.0 and c.measured["macro_f1"] == 1.0 and c.measured["commit"] == "81f9569"
    assert c.measured["test_dataset"]["windows"] == 2629
    # 0.80 경계
    edge = copy.deepcopy(metrics)
    edge["binary"]["f1"] = 0.80
    assert perf.p2(edge, tl.msgs).passed
    edge["binary"]["f1"] = 0.7999
    assert not perf.p2(edge, tl.msgs).passed
    wrong = copy.deepcopy(metrics)
    wrong["binary"]["positive"] = "fault_level >= 4"
    assert not perf.p2(wrong, tl.msgs).passed
    # model_version 불일치: 파일과 다른 값, 받은 PR끼리 다른 값
    other = copy.deepcopy(metrics)
    other["model_version"] = "v2"
    c = perf.p2(other, tl.msgs)
    assert not c.passed and "model_version" in c.detail
    tl.pr(40, 99000, model_version="v0")
    assert not perf.p2(metrics, tl.msgs).passed
    assert not perf.p2(None, tl.msgs, path).passed
    assert not perf.p2(metrics, []).passed


# ---------------------------------------------------------------- P-3

def snap(t_start, t_end, line=None, pdm=None, spectrum=None, vibration=None, inspections=(), inspected=None,
         alarms=(), controls=()):
    body = {"line": {"timestamp": iso(line)} if line is not None else {"status": "NONE"},
            "pdm": {"timestamp": iso(pdm)} if pdm is not None else {"status": "NONE"},
            "spectrum": {"timestamp": iso(spectrum)} if spectrum is not None else {"status": "NONE"},
            "vibration": {"timestamp": iso(vibration)} if vibration is not None else {"status": "NONE"},
            "production": None if inspected is None else {"inspected": inspected},
            "inspections": [{"product_id": p} for p in inspections],
            "alarms": [{"alarm_id": a} for a in alarms],
            "controls": [dict(c) for c in controls]}
    return Snapshot(t_start, t_end, 200, body)


def test_p3_reflection_delay():
    tl = TL()
    tl.ls(9.0, 0, fault_level=0)                 # 첫 LS: 직전 값이 없어 이벤트 아님
    tl.ls(10.0, 1000, fault_level=6)             # fault_level 변경 → 이벤트
    tl.ls(10.5, 1500, fault_level=6)             # 같은 값 → 이벤트 아님
    tl.pr(10.2, 1200)
    tl.spectrum(10.3, 1200)
    tl.sensor(10.1, 1100)
    tl.pc(10.0, "P-00000001")
    tl.vr(10.4, "P-00000001")
    tl.alarm(10.6, "a-1")
    tl.ls(10.7, 1700, fault_level=6, last_command={"command_id": "c-1", "result": "APPLIED"})
    snaps = [
        snap(9.8, 9.9, line=0, inspected=3),
        snap(10.0, 10.05, line=900, pdm=1000, spectrum=1000, vibration=1000, inspected=3),
        snap(10.5, 10.6, line=1000, pdm=1200, spectrum=1200, vibration=1100, inspections=["P-00000001"], inspected=3),
        snap(11.0, 11.1, line=1700, pdm=1200, spectrum=1200, vibration=1100, inspections=["P-00000001"], inspected=4,
             alarms=["a-1"], controls=[{"command_id": "c-1", "result": None}]),
        snap(12.0, 12.3, line=1700, pdm=1200, spectrum=1200, vibration=1100, inspections=["P-00000001"], inspected=4,
             alarms=["a-1"], controls=[{"command_id": "c-1", "result": "APPLIED"}]),
    ]
    c = perf.p3(tl.msgs, snaps, 9.5, 11.0)
    assert c.passed, c.detail
    m = c.measured
    assert m["r_max_s"] == 0.3 and m["snapshots"] == 5
    by = m["by_kind"]
    assert {k: v["count"] for k, v in by.items()} == {"line_fault_level": 1, "pdm_result": 1, "pdm_spectrum": 1,
                                                        "sensor_vibration": 1, "vision_result": 1, "alarm_event": 1,
                                                        "command_result": 1}
    # D = t_seen − t_rx + P(1.0) + r_max(0.3) + R(0.2)
    assert by["line_fault_level"]["max_s"] == round(10.6 - 10.0 + 1.5, 3)
    # Vision: 목록에 있고 inspected가 E 직전 스냅숏(10.05, 3)보다 커야 한다 → 11.1
    assert by["vision_result"]["max_s"] == round(11.1 - 10.4 + 1.5, 3)
    # 명령 결과: result가 null이 아닌 첫 스냅숏 12.3
    assert by["command_result"]["max_s"] == round(12.3 - 10.7 + 1.5, 3) == m["max_d_s"]
    assert m["worst"][0]["label"] == "command c-1"
    # r_max 0.5 경계
    snaps_r = snaps + [Snapshot(13.0, 13.5, 200, snaps[-1].body)]
    assert perf.p3(tl.msgs, snaps_r, 9.5, 11.0).passed
    snaps_r = snaps + [Snapshot(13.0, 13.501, 200, snaps[-1].body)]
    c = perf.p3(tl.msgs, snaps_r, 9.5, 11.0)
    assert not c.passed and "r_max" in c.detail
    # D 5.0 경계: r_max 0.3, t_seen − t_rx = 3.5 → D = 5.0 통과, 3.501 → 실패
    tl2 = TL()
    tl2.pr(20.0, 5000)
    ok = [snap(20.0, 20.1), snap(23.2, 23.3, pdm=5000)]
    assert perf.p3(tl2.msgs, ok, 19, 21).measured["max_d_s"] == 4.6
    edge = [Snapshot(20.0, 20.3, 200, snap(0, 0).body), Snapshot(23.2, 23.5, 200, snap(0, 0, pdm=5000).body)]
    c = perf.p3(tl2.msgs, edge, 19, 21)
    assert c.passed and c.measured["max_d_s"] == 5.0
    late = [Snapshot(20.0, 20.3, 200, snap(0, 0).body), Snapshot(23.201, 23.501, 200, snap(0, 0, pdm=5000).body)]
    assert not perf.p3(tl2.msgs, late, 19, 21).passed
    # t_rx보다 먼저 받은 응답은 t_seen이 아니다(D-29)
    early = [snap(19.0, 19.9, pdm=5000), snap(20.0, 20.1, pdm=5000)]
    assert perf.p3(tl2.msgs, early, 19, 21).measured["max_d_s"] == round(0.1 + 1.0 + 0.9 + 0.2, 3)
    # 대상 구간 밖 이벤트는 세지 않는다
    assert perf.p3(tl2.msgs, ok, 21, 30).measured["events"] == 0


def test_p3_unreflected_event_fails():
    tl = TL()
    tl.pr(20.0, 5000)
    tl.alarm(20.0, "a-9")
    snaps = [snap(20.0 + 0.2 * i, 20.1 + 0.2 * i, pdm=5000) for i in range(60)]   # 32초까지, alarm은 없음
    c = perf.p3(tl.msgs, snaps, 19, 21)
    assert not c.passed and c.measured["unreflected"] == 1 and c.measured["max_d_s"] == math.inf and "a-9" in c.detail
    # 10초 뒤에야 반영 → 미반영
    snaps2 = [snap(20.0, 20.1, pdm=5000)] + [snap(30.2, 30.3, pdm=5000, alarms=["a-9"])]
    assert not perf.p3(tl.msgs, snaps2, 19, 21).passed
    snaps3 = [snap(20.0, 20.1, pdm=5000)] + [snap(29.9, 30.0, pdm=5000, alarms=["a-9"])]
    c = perf.p3(tl.msgs, snaps3, 19, 21)
    assert c.measured["unreflected"] == 0 and not c.passed  # 반영은 됐지만 D = 9.9 + 1.0 + 0.1 + 0.2 > 5
    # 스냅숏이 없으면 실패
    assert not perf.p3(tl.msgs, [], 19, 21).passed
    # p3_pending: 폴러를 더 돌려야 하는 이벤트 수(D-29)
    assert perf.p3_pending(tl.msgs, [snap(20.0, 20.1, pdm=5000)], 19, 21) == 1
    assert perf.p3_pending(tl.msgs, snaps3, 19, 21) == 0
    assert perf.p3_pending(tl.msgs, snaps, 19, 21) == 0  # 10초가 지났다


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_snapshot_poller_interval():
    clock = FakeClock()
    durations = iter([0.05, 0.3, 0.05, 0.05])

    def get(clock=None):
        t0 = clock()
        clock.sleep(next(durations))  # 응답 시간
        return HttpResult("GET", "u", 200, "{}", {"line": {}}, t0, clock())

    poller = perf.SnapshotPoller(get=get, clock=clock, sleep=clock.sleep)
    poller.run(until=0.8)
    starts = [round(s.t_start, 3) for s in poller.records()]
    # 요청 시작 기준 0.2초, 이전 요청이 0.3초 걸리면 끝나자마자 다음
    assert starts == [0.0, 0.2, 0.5, 0.7]
    assert [round(s.r, 3) for s in poller.records()] == [0.05, 0.3, 0.05, 0.05]
    assert all(s.body == {"line": {}} for s in poller.records())


def test_p4_percentiles():
    assert perf.nearest_rank([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 50) == 5
    assert perf.nearest_rank([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert perf.nearest_rank(list(range(1, 21)), 95) == 19
    assert perf.nearest_rank([7], 50) == 7 and perf.nearest_rank([], 50) is None
    assert perf.distribution_ms([0.0123, 0.0456, 0.00001]) == {"count": 3, "p50_ms": 12.3, "p95_ms": 45.6, "max_ms": 45.6}
    tl = TL()
    for i in range(10):
        tl.sensor(100 + 0.1 * i, 900 + 100 * i, seq=i)
    r1 = tl.pr(101.0 + 0.012, 1900)       # chunk 1800 @100.9 → 112 ms
    tl.pr(99.0, 1000)                     # 구간 E 밖
    tl.pc(100.0, "P-00000001")
    tl.vr(100.25, "P-00000001")
    tl.pc(101.0, "P-00000002")
    tl.vr(100.9, "P-00000002")            # 먼저 옴 → 0
    s = tl.add(102.0, "factory/control/conveyor", {"schema_version": 1, "command_id": "s"})
    lss = tl.ls(102.4, 2000)
    out = perf.p4(tl.msgs, phase_e=(100.5, 200), interlock=(r1, s, lss))
    assert out["pdm_integration"] == {"count": 1, "p50_ms": 112.0, "p95_ms": 112.0, "max_ms": 112.0}
    assert out["vision"] == {"count": 2, "p50_ms": 0.0, "p95_ms": 250.0, "max_ms": 250.0}
    assert out["interlock_critical_to_stop"]["max_ms"] == 988.0
    assert out["interlock_stop_to_stopped"]["p50_ms"] == 400.0
    # functional: PdM 통합 지연 없음, Interlock 없으면 count 0
    out = perf.p4(tl.msgs)
    assert out["pdm_integration"] is None and out["interlock_critical_to_stop"]["count"] == 0

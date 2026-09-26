"""과제 성능 판정 P-1~P-3과 참고값 P-4, 스냅숏 폴러 (docs/spec/06-verification.md 3절).

판정 함수는 PdM latency_report 출력, PdM 평가 파일, 관찰기 기록(observer.Msg), 스냅숏 기록만 받는 순수 함수다.
`t(X)`는 관찰기 단조 시각(Msg.rx_mono), Payload timestamp는 timefmt.parse_ms로 비교한다.
"""

import bisect
import json
import math
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from sf_integration import contract, probes, scenarios, timefmt
from sf_integration.report import Check

# P-1 (Shared 2절, PdM A-05)
P1_LIMIT_MS = 100.0
P1_SEGMENT_S = 300.0
P1_SEGMENT_MIN = 590
PR_HOP_MS = 500

# P-2 (PdM 05 7절, 조율 C-13)
P2_METRICS = Path("models/v1/report/metrics.json")
P2_MIN_F1 = 0.80
P2_POSITIVE = "fault_level >= 5"

# P-3 (operations 08 4.1절, D-16)
P3_INTERVAL_S = 0.2
P3_POLL_S = 1.0          # P: 브라우저 polling 간격
P3_RENDER_S = 0.2        # R: 렌더링 예산(사람 확인 M-07)
P3_LIMIT_S = 5.0
P3_R_MAX_S = 0.5
P3_UNREFLECTED_S = 10.0

LS_FAULT = "line_fault_level"
PDM = "pdm_result"
SPECTRUM = "pdm_spectrum"
VIBRATION = "sensor_vibration"
VISION = "vision_result"
ALARM = "alarm_event"
COMMAND = "command_result"
EVENT_KINDS = (LS_FAULT, PDM, SPECTRUM, VIBRATION, VISION, ALARM, COMMAND)


def _ts(value):
    try:
        return timefmt.parse_ms(value)
    except (ValueError, TypeError):
        return None


def nearest_rank(values, p):
    """정렬 뒤 ceil(p/100·n)번째(1부터). 빈 목록이면 None."""
    s = sorted(values)
    if not s:
        return None
    return s[max(0, math.ceil(p * len(s) / 100) - 1)]


def distribution_ms(values_s):
    """초 단위 값 → {count, p50_ms, p95_ms, max_ms}(nearest-rank, ms, 소수 1자리). 없으면 count 0과 None."""
    ms = [v * 1000 for v in values_s]
    if not ms:
        return {"count": 0, "p50_ms": None, "p95_ms": None, "max_ms": None}
    return {"count": len(ms), "p50_ms": round(nearest_rank(ms, 50), 1), "p95_ms": round(nearest_rank(ms, 95), 1),
            "max_ms": round(max(ms), 1)}


# ---------------------------------------------------------------- P-1

def distinct_results(msgs):
    """관찰기가 받은 서로 다른 PdM Result (sensor_id, timestamp)."""
    keys = set()
    for m in msgs:
        if isinstance(m.parsed, dict) and contract.interface_of(m.topic) == contract.PDM_RESULT:
            keys.add((m.parsed.get("sensor_id"), m.parsed.get("timestamp")))
    return keys


def segment_e_bounds(msgs, t_e0, segment_s=P1_SEGMENT_S):
    """구간 E 측정 구간의 Payload 시각(ms): t_E0 뒤 첫 LS의 timestamp ~ t_E0 + 300초 뒤 첫 LS의 timestamp. 없으면 None."""
    statuses = sorted(scenarios.line_statuses(msgs), key=lambda m: m.rx_mono)
    first = next((m for m in statuses if m.rx_mono >= t_e0), None)
    last = next((m for m in statuses if m.rx_mono >= t_e0 + segment_s), None)
    if first is None or last is None:
        return None
    a, b = _ts(first.parsed.get("timestamp")), _ts(last.parsed.get("timestamp"))
    return (a, b) if a is not None and b is not None and a <= b else None


def p1(report, msgs, mode, t_e0=None):
    """P-1: PdM latency_ms 최댓값 ≤ 100 ms, over_100ms 0, rc_nonzero 0, count ≥ 받은 PR 수, (full) 구간 E PR ≥ 590."""
    measured = {"report": report, "observed_results": len(distinct_results(msgs))}
    if not isinstance(report, dict):
        return Check("P-1", "PdM inference 100 ms", False, "latency_report output not available", measured)
    problems = []
    max_ms, over, rc, count = (report.get(k) for k in ("max_ms", "over_100ms", "rc_nonzero", "count"))
    if not (contract.is_num(max_ms) and max_ms <= P1_LIMIT_MS):
        problems.append("max_ms %r > %.1f" % (max_ms, P1_LIMIT_MS))
    if over != 0:
        problems.append("over_100ms %r" % (over,))
    if rc != 0:
        problems.append("rc_nonzero %r" % (rc,))
    if not (contract.is_int(count) and count >= measured["observed_results"]):
        problems.append("count %r < %d observed PdM Results" % (count, measured["observed_results"]))
    if mode == "full":
        bounds = segment_e_bounds(msgs, t_e0) if t_e0 is not None else None
        if bounds is None:
            problems.append("phase E measurement bounds not found (Line Status after t_E0 and t_E0 + 300 s)")
        else:
            a, b = bounds
            n = sum(1 for _, ts in distinct_results(msgs) if _ts(ts) is not None and a <= _ts(ts) <= b)
            expected = (b - a) // PR_HOP_MS
            measured.update(segment_e={"from": timefmt.iso_ms(a), "to": timefmt.iso_ms(b), "results": n,
                                       "expected": expected, "missing": max(0, expected - n)})
            if n < P1_SEGMENT_MIN:
                problems.append("phase E has %d PdM Results (need >= %d)" % (n, P1_SEGMENT_MIN))
    detail = "; ".join(problems) or "max %.3f ms over %d results" % (max_ms, count)
    return Check("P-1", "PdM inference 100 ms", not problems, detail, measured)


# ---------------------------------------------------------------- P-2

def load_metrics(pdm_root):
    """조합에 고정한 PdM checkout의 평가 파일. (dict 또는 None, 경로)."""
    path = Path(pdm_root) / P2_METRICS
    try:
        return json.loads(path.read_text(encoding="utf-8")), path
    except (OSError, ValueError):
        return None, path


def p2(metrics, msgs, path=None, commit=None):
    """P-2: binary.f1 ≥ 0.80, binary.positive == "fault_level >= 5", model_version이 받은 모든 PR의 값과 같다."""
    measured = {"path": None if path is None else str(path), "commit": commit}
    if not isinstance(metrics, dict):
        return Check("P-2", "PdM F1 0.80", False, "metrics file not available: %s" % path, measured)
    binary = metrics.get("binary") if isinstance(metrics.get("binary"), dict) else {}
    measured.update(binary={k: binary.get(k) for k in ("tp", "fp", "fn", "tn", "precision", "recall", "f1")},
                    macro_f1=(metrics.get("four_class") or {}).get("macro_f1"), test_dataset=metrics.get("test_dataset"),
                    model_version=metrics.get("model_version"))
    problems = []
    f1 = binary.get("f1")
    if not (contract.is_num(f1) and f1 >= P2_MIN_F1):
        problems.append("binary.f1 %r < %.2f" % (f1, P2_MIN_F1))
    if binary.get("positive") != P2_POSITIVE:
        problems.append("binary.positive %r (need %r)" % (binary.get("positive"), P2_POSITIVE))
    seen = sorted({str(m.parsed.get("model_version")) for m in msgs if isinstance(m.parsed, dict)
                   and contract.interface_of(m.topic) == contract.PDM_RESULT})
    measured["observed_model_versions"] = seen
    if not seen:
        problems.append("no PdM Result to compare model_version")
    elif seen != [str(metrics.get("model_version"))]:
        problems.append("PdM Result model_version %s differs from metrics model_version %r" % (seen, metrics.get("model_version")))
    return Check("P-2", "PdM F1 0.80", not problems, "; ".join(problems) or "F1 %s, model_version %s" % (f1, seen[0]),
                 measured)


# ---------------------------------------------------------------- P-3 스냅숏 폴러

@dataclass
class Snapshot:
    """스냅숏 요청 하나: 요청 시작·응답 끝 단조 시각, 상태, 본문(JSON 객체 또는 None)."""

    t_start: float
    t_end: float
    status: int
    body: dict

    @property
    def r(self):
        return self.t_end - self.t_start


class SnapshotPoller:
    """`GET /api/snapshot`을 요청 시작 기준 0.2초 간격으로, 이전 요청이 끝난 뒤에 부른다. 모든 응답을 기록한다."""

    def __init__(self, get=probes.get_snapshot, clock=time.monotonic, sleep=time.sleep, interval=P3_INTERVAL_S):
        self._get = get
        self._clock = clock
        self._sleep = sleep
        self.interval = interval
        self.snapshots = []
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    def poll_once(self):
        t_start = self._clock()
        res = self._get(clock=self._clock)
        t_end = self._clock()
        body = res.body if res.status == 200 and isinstance(res.body, dict) else None
        snap = Snapshot(t_start, t_end, res.status, body)
        with self._lock:
            self.snapshots.append(snap)
        return snap

    def run(self, until=None):
        """stop()이나 until(단조 시각)까지 반복."""
        while not self._stop.is_set() and (until is None or self._clock() < until):
            snap = self.poll_once()
            wait = snap.t_start + self.interval - self._clock()
            if wait > 0:
                self._sleep(wait)

    def start(self):
        self._thread = threading.Thread(target=self.run, name="snapshot-poller", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def records(self):
        with self._lock:
            return list(self.snapshots)


# ---------------------------------------------------------------- P-3 판정

@dataclass
class Event:
    kind: str
    t_rx: float
    key: object         # timestamp(ms), product_id, alarm_id, command_id
    label: str
    baseline: object = None  # Vision: E를 받기 직전 스냅숏의 production.inspected


def _inspected(body):
    prod = body.get("production") if isinstance(body, dict) else None
    v = prod.get("inspected") if isinstance(prod, dict) else None
    return v if contract.is_num(v) else None


def events(msgs, snapshots, start, end):
    """[start, end]에 받은 P-3 이벤트 목록(06 3.3절 표)."""
    out = []
    ordered = sorted(msgs, key=lambda m: m.rx_mono)
    prev_level, seen_cmd = None, set()
    snaps = sorted(snapshots, key=lambda s: s.t_end)
    ends = [s.t_end for s in snaps]
    for m in ordered:
        if not isinstance(m.parsed, dict):
            continue
        iface = contract.interface_of(m.topic)
        d = m.parsed
        inside = start <= m.rx_mono <= end
        if iface == contract.LINE and d.get("online") is True:
            level = d.get("fault_level")
            if inside and prev_level is not None and level != prev_level and _ts(d.get("timestamp")) is not None:
                out.append(Event(LS_FAULT, m.rx_mono, _ts(d["timestamp"]), "LS fault_level %s @%s" % (level, d["timestamp"])))
            prev_level = level
            lc = d.get("last_command")
            cid = lc.get("command_id") if isinstance(lc, dict) else None
            if cid is not None and cid not in seen_cmd:
                seen_cmd.add(cid)
                if inside and lc.get("result") is not None:
                    out.append(Event(COMMAND, m.rx_mono, cid, "command %s" % cid))
            continue
        if not inside:
            continue
        simple = {contract.PDM_RESULT: PDM, contract.SPECTRUM: SPECTRUM, contract.SENSOR: VIBRATION}
        if iface in simple and _ts(d.get("timestamp")) is not None:
            out.append(Event(simple[iface], m.rx_mono, _ts(d["timestamp"]), "%s @%s" % (simple[iface], d["timestamp"])))
        elif iface == contract.VISION and isinstance(d.get("product_id"), str):
            i = bisect.bisect_left(ends, m.rx_mono)
            before = next((s for s in reversed(snaps[:i]) if s.body is not None), None)
            base = _inspected(before.body) if before is not None else None
            out.append(Event(VISION, m.rx_mono, d["product_id"], "vision %s" % d["product_id"], base))
        elif iface == contract.ALARM and isinstance(d.get("alarm_id"), str):
            out.append(Event(ALARM, m.rx_mono, d["alarm_id"], "alarm %s" % d["alarm_id"]))
    return _dedupe_events(out)


def _dedupe_events(evs):
    seen, out = set(), []
    for e in evs:
        if (e.kind, e.key) not in seen:
            seen.add((e.kind, e.key))
            out.append(e)
    return out


def reflected(event, body):
    """스냅숏 본문이 이벤트를 반영했는지(06 3.3절 반영 조건)."""
    if not isinstance(body, dict):
        return False
    section = {LS_FAULT: "line", PDM: "pdm", SPECTRUM: "spectrum", VIBRATION: "vibration"}
    if event.kind in section:
        part = body.get(section[event.kind])
        ts = _ts(part.get("timestamp")) if isinstance(part, dict) else None
        return ts is not None and ts >= event.key
    if event.kind == VISION:
        listed = any(isinstance(x, dict) and x.get("product_id") == event.key for x in body.get("inspections") or [])
        inspected = _inspected(body)
        return listed and inspected is not None and (event.baseline is None or inspected > event.baseline)
    if event.kind == ALARM:
        return any(isinstance(x, dict) and x.get("alarm_id") == event.key for x in body.get("alarms") or [])
    if event.kind == COMMAND:
        return any(isinstance(x, dict) and x.get("command_id") == event.key and x.get("result") is not None
                   for x in body.get("controls") or [])
    return False


def p3(msgs, snapshots, start, end):
    """P-3: 모든 이벤트 max D ≤ 5.0초, r_max ≤ 0.5초, t_rx 뒤 10초 안에 반영되지 않은 이벤트 없음.

    t_seen(E)는 t_rx(E) 이후 응답을 받은 스냅숏 중 반영 조건이 처음 참인 것의 응답 시각이다.
    """
    snaps = sorted(snapshots, key=lambda s: s.t_end)
    r_max = max((s.r for s in snaps), default=None)
    evs = events(msgs, snaps, start, end)
    per_kind = {k: [] for k in EVENT_KINDS}
    unreflected, worst = [], []
    ends = [s.t_end for s in snaps]
    for e in evs:
        seen = _first_reflecting(e, snaps, ends, e.t_rx + P3_UNREFLECTED_S)
        if seen is None:
            unreflected.append(e)
            continue
        d = seen.t_end - e.t_rx + P3_POLL_S + (r_max or 0.0) + P3_RENDER_S
        per_kind[e.kind].append(d)
        worst.append((d, e.label))
    measured = {"snapshots": len(snaps), "r_max_s": None if r_max is None else round(r_max, 3), "events": len(evs),
                "unreflected": len(unreflected),
                "by_kind": {k: _dist_s(v) for k, v in per_kind.items()},
                "worst": [{"label": label, "d_s": round(d, 3)} for d, label in sorted(worst, reverse=True)[:3]]}
    all_d = [d for v in per_kind.values() for d in v]
    max_d = max(all_d) if all_d else None
    measured["max_d_s"] = None if max_d is None else round(max_d, 3)
    problems = []
    if not snaps:
        problems.append("no snapshots")
    if not evs:
        problems.append("no events")
    # 부동소수 뺄셈 오차가 경계 판정을 바꾸지 않게 1 µs 단위로 비교한다
    if r_max is not None and round(r_max, 6) > P3_R_MAX_S:
        problems.append("r_max %.3f s > %.1f s" % (r_max, P3_R_MAX_S))
    if max_d is not None and round(max_d, 6) > P3_LIMIT_S:
        problems.append("max D %.3f s > %.1f s (%s)" % (max_d, P3_LIMIT_S, max(worst)[1]))
    if unreflected:
        measured["max_d_s"] = math.inf
        problems.append("%d event(s) not reflected within %.0f s (D = inf): %s"
                        % (len(unreflected), P3_UNREFLECTED_S, "; ".join(e.label for e in unreflected[:5])))
    detail = "; ".join(problems) or "max D %.3f s over %d events, r_max %.3f s" % (max_d, len(evs), r_max)
    return Check("P-3", "dashboard update 5 s", not problems, detail, measured)


def _first_reflecting(e, snaps, ends, until):
    """t_rx(E) 이후 응답을 받은 스냅숏 중 until까지 반영 조건이 처음 참인 것."""
    for s in snaps[bisect.bisect_left(ends, e.t_rx):]:
        if s.t_end > until:
            return None
        if reflected(e, s.body):
            return s
    return None


def p3_pending(msgs, snapshots, start, end):
    """[start, end] 이벤트 중 아직 반영되지 않았고 t_rx + 10초가 지나지 않은 것의 수.

    실행 코드는 대상 구간이 끝난 뒤에도 이 값이 0이 되거나 마지막 이벤트의 10초가 지날 때까지 폴러를 돌린다(D-29).
    """
    snaps = sorted(snapshots, key=lambda s: s.t_end)
    ends = [s.t_end for s in snaps]
    last = ends[-1] if ends else -math.inf
    n = 0
    for e in events(msgs, snaps, start, end):
        if last < e.t_rx + P3_UNREFLECTED_S and _first_reflecting(e, snaps, ends, math.inf) is None:
            n += 1
    return n


def _dist_s(values):
    if not values:
        return {"count": 0, "p50_s": None, "p95_s": None, "max_s": None}
    return {"count": len(values), "p50_s": round(nearest_rank(values, 50), 3), "p95_s": round(nearest_rank(values, 95), 3),
            "max_s": round(max(values), 3)}


# ---------------------------------------------------------------- P-4

def pdm_integration_delays(msgs, start, end, sensor_id=scenarios.SENSOR_ID):
    """구간 E의 PR마다 t(PR) − t(chunk), chunk = 같은 센서 timestamp == PR.ts − 100 ms."""
    chunks = {}
    for m in scenarios.sensors(msgs, sensor_id):
        ts = _ts(m.parsed.get("timestamp"))
        if ts is not None:
            chunks.setdefault(ts, m.rx_mono)
    out = []
    for m in scenarios.results(scenarios.within(msgs, start, end), sensor_id):
        ts = _ts(m.parsed.get("timestamp"))
        if ts is not None and ts - 100 in chunks:
            out.append(m.rx_mono - chunks[ts - 100])
    return out


def vision_delays(msgs):
    vr = {m.parsed.get("product_id"): m for m in scenarios.visions(msgs)}
    return [max(0.0, vr[p.parsed["product_id"]].rx_mono - p.rx_mono) for p in scenarios.products(msgs)
            if p.parsed.get("product_id") in vr]


def p4(msgs, phase_e=None, interlock=None):
    """P-4 참고값(판정 없음). phase_e=(start, end) 단조 시각(full만), interlock=(R, S, LSs) 메시지(구간 C)."""
    out = {"pdm_integration": None, "vision": distribution_ms(vision_delays(msgs)),
           "interlock_critical_to_stop": distribution_ms([]), "interlock_stop_to_stopped": distribution_ms([])}
    if phase_e is not None:
        out["pdm_integration"] = distribution_ms(pdm_integration_delays(msgs, *phase_e))
    if interlock is not None and all(interlock):
        r, s, lss = interlock
        out["interlock_critical_to_stop"] = distribution_ms([s.rx_mono - r.rx_mono])
        out["interlock_stop_to_stopped"] = distribution_ms([lss.rx_mono - s.rx_mono])
    return out

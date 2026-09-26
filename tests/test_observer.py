"""MQTT 관찰기 기록 규칙 (docs/spec/03-harness.md 6절). Broker 없이 가짜 메시지·client로 확인한다."""

import json
import os
import time
from types import SimpleNamespace

import pytest

from conftest import TOPIC_OF
from sf_integration import contract, observer


class FakeClock:
    def __init__(self, t=100.0):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def fake_message(topic, payload, qos=1, retain=False):
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
    return SimpleNamespace(topic=topic, payload=raw, qos=qos, retain=retain)


def test_sensor_summary(examples):
    clock = FakeClock()
    obs = observer.Observer(clock=clock, wall=lambda: 1_790_000_000.5)
    obs.on_message(None, None, fake_message(TOPIC_OF["sensor_vibration"], examples["sensor_vibration"], qos=0))
    obs.on_message(None, None, fake_message(TOPIC_OF["pdm_spectrum"], examples["pdm_spectrum"], qos=0))
    obs.on_message(None, None, fake_message(TOPIC_OF["pdm_result"], examples["pdm_result"], retain=True))
    obs.on_message(None, None, fake_message("factory/product/created", b"\xff not json"))
    sensor, spectrum, result, broken = obs.messages()
    assert [m.seq for m in obs.messages()] == [1, 2, 3, 4]
    # Sensor: 배열 세 개는 요약만, 원문 바이트는 들고 있지 않다
    assert sensor.payload is None and sensor.qos == 0 and sensor.rx_mono == 100.0 and sensor.rx_wall == 1_790_000_000.5
    for k in contract.SENSOR_ARRAYS:
        s = sensor.parsed[k]
        assert s["len"] == 1000 and s["finite"] and s["decimals_ok"] and s["_summary"]
    assert sensor.parsed["seq"] == 1234 and sensor.parsed["sensor_id"] == "motor01"
    assert len(json.dumps(sensor.parsed)) < 1000
    # Spectrum: 배열 여섯 개 요약 + 길이
    assert spectrum.payload is None
    assert all(spectrum.parsed[k]["len"] == 501 and spectrum.parsed[k]["nonneg"] for k in contract.SPECTRUM_ARRAYS)
    # 나머지 Topic은 원문을 둔다
    assert result.payload == json.dumps(examples["pdm_result"]).encode("utf-8")
    assert result.parsed == examples["pdm_result"] and result.retain is True
    assert broken.parsed is None and "UTF-8" in broken.error
    # 요약된 기록으로도 계약 검사가 같은 판정을 한다
    assert contract.message_problems(sensor.topic, sensor.parsed) == []
    assert contract.message_problems(spectrum.topic, spectrum.parsed) == []
    bad = dict(examples["sensor_vibration"], vibration_x=[0.1] * 999 + [float("nan")])
    raw = json.dumps(bad).encode("utf-8")  # NaN 리터럴은 JSON이 아니다 → K-02
    m = obs.record(TOPIC_OF["sensor_vibration"], 0, False, raw)
    assert m.parsed is None and m.error
    short = obs.record(TOPIC_OF["sensor_vibration"], 0, False,
                       json.dumps(dict(examples["sensor_vibration"], vibration_y=[0.12345] * 1000)).encode())
    assert {k for k, _ in contract.message_problems(short.topic, short.parsed)} == {"K-03"}


def test_sensor_summary_is_fast(examples):
    raw = json.dumps(examples["sensor_vibration"]).encode("utf-8")
    parsed, _ = contract.parse_payload(raw)
    n = 50
    start = time.perf_counter()
    for _ in range(n):
        contract.check_sensor(parsed)
    per_msg = (time.perf_counter() - start) / n
    assert per_msg < 0.005, per_msg  # spec 1 ms 목표, CI 러너 여유를 둔 상한


def test_disconnect_marks_gap():
    clock = FakeClock()
    obs = observer.Observer(clock=clock)
    assert obs.connection_check().passed
    clock.t = 150.25
    obs.on_disconnect(None, None, None, "Unspecified error", None)
    c = obs.connection_check()
    assert c.id == "R-7" and not c.passed and "150.250" in c.detail and c.measured["disconnects"] == 1
    # 스스로 닫을 때의 끊김은 공백이 아니다
    obs2 = observer.Observer(clock=clock)
    obs2.close()
    obs2.on_disconnect(None, None, None, "Normal disconnection", None)
    assert obs2.connection_check().passed


def test_wait_for_polls_until_timeout():
    clock = FakeClock()
    obs = observer.Observer(clock=clock)
    assert obs.wait_for(lambda msgs: len(msgs) >= 1, timeout=1.0, sleep=clock.sleep) is None
    assert 101.0 <= clock.t < 101.1

    def arrive(s):
        clock.sleep(s)
        if clock.t >= 101.5 and not obs.messages():
            obs.record("factory/line/status", 1, True, b'{"schema_version": 1, "online": false}')

    got = obs.wait_for(lambda msgs: [m for m in msgs if m.topic == "factory/line/status"], timeout=2.0, sleep=arrive)
    assert got and got[0].seq == 1


class FakeClient:
    def __init__(self, cid, suback_ok=True):
        self.cid = cid
        self.suback_ok = suback_ok
        self.calls = []

    def connect(self, host, port, keepalive):
        self.calls.append(("connect", host, port, keepalive))

    def loop_start(self):
        self.calls.append(("loop_start",))
        self.on_connect(self, None, None, SimpleNamespace(is_failure=False), None)

    def subscribe(self, topic, qos):
        self.calls.append(("subscribe", topic, qos))
        self.on_subscribe(self, None, 1, [SimpleNamespace(is_failure=not self.suback_ok)], None)

    def disconnect(self):
        self.calls.append(("disconnect",))

    def loop_stop(self):
        self.calls.append(("loop_stop",))


def test_connect_subscribes_factory_qos1():
    clients = []

    def factory(cid):
        clients.append(FakeClient(cid))
        return clients[-1]

    obs = observer.Observer()
    obs.connect(factory=factory)
    c = clients[0]
    assert c.cid == "integration-e2e-%d" % os.getpid()
    assert c.calls[:3] == [("connect", "127.0.0.1", 21883, 30), ("loop_start",), ("subscribe", "factory/#", 1)]
    obs.close()
    assert c.calls[-2:] == [("disconnect",), ("loop_stop",)]

    with pytest.raises(RuntimeError, match="SUBACK"):
        observer.Observer().connect(factory=lambda cid: FakeClient(cid, suback_ok=False), timeout=0.1)


def test_collect_retained_uses_new_client():
    seen = []

    def factory(cid):
        client = FakeClient(cid)
        seen.append(client)
        return client

    def sleep(_):
        seen[0].on_message(seen[0], None, fake_message("factory/line/status", {"schema_version": 1, "online": True},
                                                     retain=True))

    msgs = observer.collect_retained(factory=factory, sleep=sleep)
    assert seen[0].cid == "integration-retained-%d" % os.getpid()
    assert [m.topic for m in msgs] == ["factory/line/status"] and msgs[0].retain

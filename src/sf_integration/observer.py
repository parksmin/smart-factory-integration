"""MQTT 관찰기 (docs/spec/03-harness.md 6절).

검증 실행 동안 `factory/#`을 QoS 1로 구독해 받은 모든 메시지를 Msg로 기록한다. 발행하지 않는다
(spec AGREEMENTS I-06). Sensor Vibration·PdM Spectrum은 원문 배열을 들고 있지 않고 수신 콜백에서
요약으로 바꾼다(contract.check_sensor, contract.summarize_spectrum). 도중에 연결이 끊기면 그 시각을
기록하고 R-7 실패로 둔다.

Broker 연결(connect)은 실제 스택에서 쓴다(INT-5B). 기록·요약·끊김 처리는 record·on_message·
on_disconnect에 가짜 메시지를 넣어 단위 테스트한다.
"""

import os
import threading
import time
from dataclasses import dataclass

from sf_integration import contract
from sf_integration.report import Check

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 21883
SUBSCRIBE_TOPIC = "factory/#"
SUBSCRIBE_QOS = 1
KEEPALIVE_S = 30
SUBACK_TIMEOUT_S = 10.0
WAIT_INTERVAL_S = 0.05
RETAINED_WINDOW_S = 3.0


@dataclass
class Msg:
    """받은 메시지 하나. payload는 원문 바이트(요약한 Sensor·Spectrum은 None), parsed는 JSON 객체 또는 None."""

    seq: int
    rx_mono: float
    rx_wall: float
    topic: str
    qos: int
    retain: bool
    payload: bytes
    parsed: dict
    error: str


def _summarizer(topic):
    iface = contract.interface_of(topic)
    if iface == contract.SENSOR:
        return contract.check_sensor
    if iface == contract.SPECTRUM:
        return contract.summarize_spectrum
    return None


def client_id(prefix="integration-e2e"):
    """시스템에서 유일한 client id (vision V-07)."""
    return "%s-%d" % (prefix, os.getpid())


def _new_client(cid):
    import paho.mqtt.client as mqtt
    from paho.mqtt.enums import CallbackAPIVersion

    return mqtt.Client(CallbackAPIVersion.VERSION2, client_id=cid, clean_session=True, protocol=mqtt.MQTTv311)


class Observer:
    """받은 메시지 기록. 목록은 lock으로 보호하고, 시나리오 코드는 wait_for로 조건을 기다린다."""

    def __init__(self, clock=time.monotonic, wall=time.time):
        self._clock = clock
        self._wall = wall
        self._lock = threading.Lock()
        self._msgs = []
        self._seq = 0
        self.disconnects = []  # [(rx_mono, rx_wall, 이유)]
        self._closing = False
        self._client = None
        self._subscribed = threading.Event()
        self._connected = threading.Event()
        self.connect_error = None
        self.summarize_max_s = 0.0   # 콜백의 센서·Spectrum 검사·요약 최대 시간(03 6절 "1 ms 이하" 확인용)
        self.summarize_count = 0

    # -------------------------------------------------- 기록

    def record(self, topic, qos, retain, payload):
        """메시지 하나를 기록하고 Msg를 돌려준다. 센서·Spectrum은 배열을 요약한다."""
        rx_mono, rx_wall = self._clock(), self._wall()
        parsed, error = contract.parse_payload(payload)
        summarize = _summarizer(topic)
        if summarize is not None:
            if parsed is not None:
                t0 = time.perf_counter()
                parsed = summarize(parsed)
                spent = time.perf_counter() - t0
                self.summarize_count += 1
                if spent > self.summarize_max_s:
                    self.summarize_max_s = spent
            payload = None
        else:
            payload = bytes(payload)
        with self._lock:
            self._seq += 1
            msg = Msg(self._seq, rx_mono, rx_wall, topic, qos, bool(retain), payload, parsed, error)
            self._msgs.append(msg)
        return msg

    def on_message(self, client, userdata, message):
        self.record(message.topic, message.qos, message.retain, message.payload)

    def on_disconnect(self, client, userdata, flags, reason_code, properties=None):
        if self._closing:
            return
        with self._lock:
            self.disconnects.append((self._clock(), self._wall(), str(reason_code)))

    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        if getattr(reason_code, "is_failure", False):
            self.connect_error = str(reason_code)
        else:
            client.subscribe(SUBSCRIBE_TOPIC, qos=SUBSCRIBE_QOS)
        self._connected.set()

    def on_subscribe(self, client, userdata, mid, reason_codes, properties=None):
        if all(not getattr(rc, "is_failure", False) for rc in reason_codes):
            self._subscribed.set()
        else:
            self.connect_error = "SUBACK failure: %s" % ", ".join(str(rc) for rc in reason_codes)
            self._connected.set()

    # -------------------------------------------------- 조회

    def messages(self):
        with self._lock:
            return list(self._msgs)

    def wait_for(self, pred, timeout, interval=WAIT_INTERVAL_S, sleep=time.sleep):
        """pred(메시지 목록)이 참 값을 돌려줄 때까지 interval 간격으로 확인한다. 제한 시간이 지나면 None."""
        deadline = self._clock() + timeout
        while True:
            value = pred(self.messages())
            if value:
                return value
            if self._clock() >= deadline:
                return None
            sleep(interval)

    def connection_check(self):
        """R-7: 관찰기가 끝까지 연결을 유지했다."""
        with self._lock:
            gaps = list(self.disconnects)
        if not gaps:
            return Check("R-7", "observer connection", True, "connected for the whole run", {"disconnects": 0})
        detail = "observer disconnected %d time(s): %s" % (
            len(gaps), "; ".join("at mono %.3f (%s)" % (m, why) for m, _, why in gaps[:contract.DETAIL_LIMIT]))
        return Check("R-7", "observer connection", False, detail, {"disconnects": len(gaps)})

    # -------------------------------------------------- 연결

    def connect(self, host=DEFAULT_HOST, port=DEFAULT_PORT, timeout=SUBACK_TIMEOUT_S, factory=_new_client):
        """연결하고 `factory/#` QoS 1 구독의 SUBACK까지 기다린다. 실패하면 RuntimeError."""
        client = factory(client_id())
        client.on_connect = self.on_connect
        client.on_subscribe = self.on_subscribe
        client.on_message = self.on_message
        client.on_disconnect = self.on_disconnect
        self._client = client
        client.connect(host, port, keepalive=KEEPALIVE_S)
        client.loop_start()
        if not self._subscribed.wait(timeout) or self.connect_error:
            self.close()
            raise RuntimeError("observer could not subscribe %s on %s:%d within %.0f s: %s"
                               % (SUBSCRIBE_TOPIC, host, port, timeout, self.connect_error or "no SUBACK"))

    def close(self):
        self._closing = True
        if self._client is not None:
            try:
                self._client.disconnect()
            finally:
                self._client.loop_stop()


def collect_retained(host=DEFAULT_HOST, port=DEFAULT_PORT, duration=RETAINED_WINDOW_S, factory=_new_client,
                     sleep=time.sleep):
    """K-13: 새 client(`integration-retained-<pid>`)가 `factory/#`을 구독하고 duration초 동안 받은 메시지."""
    obs = Observer()
    client = factory(client_id("integration-retained"))
    client.on_connect = obs.on_connect
    client.on_subscribe = obs.on_subscribe
    client.on_message = obs.on_message
    obs._client = client
    client.connect(host, port, keepalive=KEEPALIVE_S)
    client.loop_start()
    try:
        if not obs._subscribed.wait(SUBACK_TIMEOUT_S) or obs.connect_error:
            raise RuntimeError("retained check could not subscribe: %s" % (obs.connect_error or "no SUBACK"))
        sleep(duration)
    finally:
        obs.close()
    return obs.messages()

"""자극·조회 수단 (docs/spec/03-harness.md 5절). subprocess·HTTP는 주입해 인자와 값 처리만 확인한다."""

import io
import json
import subprocess
import urllib.error

import pytest

from sf_integration import probes, stack


class Recorder:
    """run(args, input=None, env=None, timeout=None) 주입용. 응답을 차례로 돌려준다."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, args, input=None, env=None, timeout=None):
        self.calls.append({"args": args, "input": input, "env": env, "timeout": timeout})
        rc, out, err = self.responses.pop(0)
        return subprocess.CompletedProcess(args, rc, out, err)


def make_probes(tmp_path, *responses):
    rec = Recorder(*responses)
    return probes.Probes(root=str(tmp_path), run=rec, clock=iter(range(1000)).__next__), rec


def prefix(tmp_path):
    return stack.compose_command(str(tmp_path), "sf-e2e", [])


def test_db_query_read_only_args(tmp_path):
    p, rec = make_probes(tmp_path, (0, b'[{"ts": "2026-09-25T05:20:13.400Z", "seq": 1}]\n', b""))
    rows = p.db_query("SELECT 1 AS x")
    assert rows == [{"ts": "2026-09-25T05:20:13.400Z", "seq": 1}]
    args = rec.calls[0]["args"]
    pre = prefix(tmp_path)
    assert args[:len(pre)] == pre
    assert args[len(pre):] == ["exec", "-T", "-e", "PGOPTIONS=-c default_transaction_read_only=on", "db", "psql", "-X",
                               "-q", "-v", "ON_ERROR_STOP=1", "-U", "factory", "-d", "factory", "-tA", "-c",
                               "SELECT coalesce(json_agg(t), '[]'::json) FROM (SELECT 1 AS x) t"]
    env = rec.calls[0]["env"]
    assert env["MQTT_HOST_PORT"] == "21883" and env["FSIM_HOST_PORT"] == "28000" and env["FOPS_HOST_PORT"] == "28080"
    # .env의 DB 계정을 쓴다
    (tmp_path / ".env").write_text("DB_USER=alice\nDB_NAME='plant'\n", encoding="utf-8")
    args = p.db_query_args("SELECT 1")
    assert args[args.index("-U") + 1] == "alice" and args[args.index("-d") + 1] == "plant"
    assert "--env-file" in args and str(tmp_path / ".env") in args
    # 실패와 JSON 아닌 출력은 ProbeError
    p, _ = make_probes(tmp_path, (1, b"", b"ERROR:  cannot execute INSERT in a read-only transaction"))
    with pytest.raises(probes.ProbeError, match="read-only"):
        p.db_query("SELECT 1")
    p, _ = make_probes(tmp_path, (0, b"not json", b""))
    with pytest.raises(probes.ProbeError, match="not JSON"):
        p.db_query("SELECT 1")
    p, _ = make_probes(tmp_path, (0, b'{"a": 1}', b""))
    with pytest.raises(probes.ProbeError, match="array"):
        p.db_query("SELECT 1")


def test_sql_values_validated():
    assert probes.sql_literal("P-00000001", "product_id") == "'P-00000001'"
    assert probes.sql_literal("9f1c2e7a-4b1d-4e0a-9a51-0f3b2c7d8e11", "command_id").startswith("'9f1c")
    assert probes.sql_literal("3b0f6a52-8f0e-4c55-9d7e-2f1c9a4b7e10", "alarm_id")
    assert probes.sql_literal("2026-09-25T05:20:13.400Z", "timestamp") == "'2026-09-25T05:20:13.400Z'"
    for value, kind in (("P-0000001'; DROP TABLE product; --", "product_id"), ("P-00000001\n", "product_id"),
                        ("a'b", "command_id"), ("x" * 65, "command_id"), ("", "command_id"),
                        ("3B0F6A52-8F0E-4C55-9D7E-2F1C9A4B7E10", "alarm_id"), ("2026-09-25 05:20:13", "timestamp"),
                        ("2026-09-25T05:20:13.400Z' OR '1'='1", "timestamp"), (7, "product_id"), ("Motor01", "sensor_id")):
        with pytest.raises(ValueError):
            probes.sql_literal(value, kind)
    with pytest.raises(ValueError):
        probes.sql_literal("x", "unknown")
    with pytest.raises(ValueError):
        probes.select_products([])
    # SELECT 문: 값 확인을 거치고 timestamp는 UTC CONVENTIONS 문자열로
    sql = probes.select_sensor_chunks("motor01", "2026-09-25T05:20:13.400Z", "2026-09-25T05:20:33.300Z")
    assert "to_char(\"timestamp\" AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.MS\"Z\"') AS ts" in sql
    assert "FROM sensor_chunk WHERE sensor_id = 'motor01'" in sql
    assert "BETWEEN '2026-09-25T05:20:13.400Z'::timestamptz AND '2026-09-25T05:20:33.300Z'::timestamptz" in sql
    assert "FROM equipment_state" in probes.select_equipment_states("motor01", "2026-09-25T05:20:13.400Z",
                                                                    "2026-09-25T05:20:33.300Z")
    sql = probes.select_inspections(["P-00000001", "P-00000002"])
    assert "WHERE product_id IN ('P-00000001', 'P-00000002')" in sql and "pdm_timestamp_at_time" in sql
    for col in ("image_path", "defect", "defect_type", "confidence", "bbox", "judgement_source", "health_index_at_time"):
        assert col in sql
    assert "alarm_id = '3b0f6a52-8f0e-4c55-9d7e-2f1c9a4b7e10'::uuid" in probes.select_alarm("3b0f6a52-8f0e-4c55-9d7e-2f1c9a4b7e10")
    sql = probes.select_control("abc-1")
    assert "command_id = 'abc-1'" in sql and "trigger_timestamp" in sql and "origin" in sql
    with pytest.raises(ValueError):
        probes.select_inspections(["P-1"])


def test_fake_renderer_args(tmp_path):
    out = b"uploaded 1\nuploaded 2\n" + json.dumps({"product_ids": ["P-00000001", "P-00000002"]}).encode() + b"\n"
    p, rec = make_probes(tmp_path, (0, out, b""))
    result = p.fake_renderer(2, 90)
    assert result.returncode == 0 and result.product_ids == ["P-00000001", "P-00000002"] and result.error is None
    assert result.t_end > result.t_start
    args = rec.calls[0]["args"]
    assert args[len(prefix(tmp_path)):] == ["exec", "-T", "factory-simulator", "python", "scripts/fake_renderer.py",
                                            "--url", "http://127.0.0.1:8000", "--count", "2", "--timeout", "90"]
    assert p.fake_renderer_args(150, 330.0)[-2:] == ["--timeout", "330"]
    # 실패: 종료 코드, 마지막 줄 형식
    p, _ = make_probes(tmp_path, (1, b"", b"timeout: 1 of 2 uploaded"))
    r = p.fake_renderer(2, 90)
    assert r.error and "exit 1" in r.error and r.product_ids == []
    p, _ = make_probes(tmp_path, (0, b"done\n", b""))
    assert "product_ids" in p.fake_renderer(2, 90).error
    # 볼륨 파일: 컨테이너 안 cat, 상대 경로만
    p, rec = make_probes(tmp_path, (0, b"\xff\xd8..", b""), (1, b"", b"No such file"))
    assert p.read_file("products/P-00000001.jpg") == b"\xff\xd8.."
    assert rec.calls[0]["args"][len(prefix(tmp_path)):] == ["exec", "-T", "factory-simulator", "cat",
                                                             "/data/products/P-00000001.jpg"]
    assert p.read_file("ground_truth/products.jsonl") is None
    for bad in ("/etc/passwd", "../x", "products/../../x", "", "products//x"):
        with pytest.raises(ValueError):
            p.read_file_args(bad)
    # PdM 추론 시간: logs stdout을 latency_report stdin으로
    report = {"count": 3, "p50_ms": 10.0, "p95_ms": 12.0, "max_ms": 13.0, "over_100ms": 0, "rc_nonzero": 0}
    p, rec = make_probes(tmp_path, (0, b"PDM_TIMING {\"latency_ms\": 10}\n", b""), (0, json.dumps(report).encode(), b""))
    assert p.pdm_latency_report() == report
    assert rec.calls[0]["args"][len(prefix(tmp_path)):] == ["logs", "--no-log-prefix", "predictive-maintenance"]
    assert rec.calls[1]["args"][len(prefix(tmp_path)):] == ["exec", "-T", "predictive-maintenance", "python", "-m",
                                                             "pdm.latency_report"]
    assert rec.calls[1]["input"] == b"PDM_TIMING {\"latency_ms\": 10}\n"
    p, _ = make_probes(tmp_path, (0, b"", b""), (1, b"", b"no PDM_TIMING lines"))
    with pytest.raises(probes.ProbeError, match="latency_report"):
        p.pdm_latency_report()


class FakeResponse(io.BytesIO):
    def __init__(self, status, body):
        super().__init__(body)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_http_stimulus_requests():
    sent = []
    clock = iter([10.0, 10.25, 20.0, 20.5, 30.0, 30.1, 40.0, 40.1, 50.0, 50.2]).__next__

    def opener(req, timeout):
        sent.append((req.get_method(), req.full_url, req.data, req.get_header("Content-type"), timeout))
        if req.full_url.endswith("/api/conveyor"):
            return FakeResponse(202, b'{"command_id": "c-1", "command": "START", "timestamp": "2026-09-25T05:21:00.012Z", '
                                     b'"judged_state": "NORMAL"}')
        if req.full_url.endswith("/readyz"):
            raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", {}, io.BytesIO(b'{"db_ok": false}'))
        if req.full_url.endswith("/healthz"):
            raise urllib.error.URLError(ConnectionRefusedError(61, "Connection refused"))
        return FakeResponse(200, b'{"fault_level": 6}')

    r = probes.set_fault_level(6, opener=opener, clock=clock)
    assert (r.status, r.body, r.t_sent, r.t_mono, r.elapsed_s) == (200, {"fault_level": 6}, 10.0, 10.25, 0.25)
    assert sent[0] == ("PUT", "http://127.0.0.1:28000/api/fault-level", b'{"value": 6}', "application/json", 5.0)
    r = probes.post_conveyor("START", opener=opener, clock=clock)
    assert r.status == 202 and r.body["command_id"] == "c-1"
    assert sent[1][:3] == ("POST", "http://127.0.0.1:28080/api/conveyor", b'{"command": "START"}')
    r = probes.get_readyz(opener=opener, clock=clock)
    assert r.status == 503 and r.body == {"db_ok": False}
    assert sent[2][:3] == ("GET", "http://127.0.0.1:28080/readyz", None)
    r = probes.get_healthz(opener=opener, clock=clock)
    assert r.status == 0 and "refused" in r.error
    r = probes.get_snapshot(opener=opener, clock=clock)
    assert sent[4][1] == "http://127.0.0.1:28080/api/snapshot" and r.status == 200
    with pytest.raises(ValueError):
        probes.post_conveyor("PAUSE", opener=opener, clock=clock)


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_poll_until_deadline():
    clock = Clock()
    seen = []

    def fetch():
        seen.append(clock.t)
        return len(seen)

    # 조건을 만족하면 바로 끝난다
    r = probes.poll_until(fetch, lambda v: v >= 3, 5.0, clock=clock, sleep=clock.sleep)
    assert r.ok and r.value == 3 and r.attempts == 3 and seen == [0.0, 0.5, 1.0]
    # 제한 시간(DB 5초)까지 0.5초 간격, 마지막 결과로 실패
    clock.t, seen[:] = 0.0, []
    r = probes.poll_until(fetch, lambda v: False, probes.DB_TIMEOUT_S, clock=clock, sleep=clock.sleep)
    assert not r.ok and r.attempts == 11 and seen[-1] == 5.0 and r.value == 11
    # 볼륨 2초
    clock.t, seen[:] = 0.0, []
    r = probes.poll_until(fetch, lambda v: False, probes.FILE_TIMEOUT_S, clock=clock, sleep=clock.sleep)
    assert r.attempts == 5 and seen[-1] == 2.0
    # 조회 오류는 다시 시도하고 마지막 오류를 남긴다
    clock.t = 0.0
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise probes.ProbeError("db not ready")
        return [{"x": 1}]

    r = probes.poll_until(flaky, bool, 5.0, clock=clock, sleep=clock.sleep)
    assert r.ok and r.value == [{"x": 1}] and r.error is None
    r = probes.poll_until(lambda: (_ for _ in ()).throw(probes.ProbeError("down")), bool, 1.0, clock=clock, sleep=clock.sleep)
    assert not r.ok and r.error == "down"

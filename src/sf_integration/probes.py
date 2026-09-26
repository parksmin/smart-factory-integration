"""자극과 조회 수단 (docs/spec/03-harness.md 5절, 05-scenarios.md 3~6절).

검증 도구는 MQTT로 발행하지 않는다. 자극은 simulator 보조 HTTP(`PUT /api/fault-level`, 컨테이너 안
`scripts/fake_renderer.py`)와 Operations `POST /api/conveyor`로만 준다(조율 C-14). DB는 서버가 강제하는
읽기 전용 트랜잭션의 SELECT만 한다(D-23). Image Storage는 컨테이너 안에서 `cat`으로 읽기만 한다.

외부 호출은 주입한다: HTTP는 opener(urllib.request.urlopen과 같은 모양), 컨테이너 명령은
run(args, input=None, env=None, timeout=None) -> CompletedProcess(bytes). 단위 테스트는 인자만 확인한다.
"""

import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from sf_integration import contract, stack, timefmt

SIM_URL = "http://127.0.0.1:%d" % stack.E2E["ports"]["FSIM_HOST_PORT"]
OPS_URL = "http://127.0.0.1:%d" % stack.E2E["ports"]["FOPS_HOST_PORT"]
HTTP_TIMEOUT_S = 5.0

DB_TIMEOUT_S = 5.0      # operations A-08 "수신 뒤 5초 안"
FILE_TIMEOUT_S = 2.0
POLL_INTERVAL_S = 0.5

SIM_SERVICE = "factory-simulator"
PDM_SERVICE = "predictive-maintenance"
DB_SERVICE = "db"
FAKE_RENDERER_URL = "http://127.0.0.1:8000"  # 컨테이너 안에서 simulator 자신
READ_ONLY_PGOPTIONS = "PGOPTIONS=-c default_transaction_read_only=on"
DEFAULT_DB = {"DB_USER": "factory", "DB_NAME": "factory"}

COMMAND_ID_RE = re.compile(r"[A-Za-z0-9._:-]{1,64}")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class ProbeError(RuntimeError):
    pass


# ---------------------------------------------------------------- HTTP

@dataclass
class HttpResult:
    """HTTP 응답 하나. t_sent·t_mono는 요청을 보낸·응답을 받은 단조 시각, body는 JSON이면 값, 아니면 None."""

    method: str
    url: str
    status: int
    text: str
    body: object
    t_sent: float
    t_mono: float
    error: str = None

    @property
    def elapsed_s(self):
        return self.t_mono - self.t_sent


def http_request(method, url, payload=None, opener=urllib.request.urlopen, clock=time.monotonic,
                 timeout=HTTP_TIMEOUT_S):
    """요청 하나. HTTP 오류 상태도 결과로 돌려주고, 연결 실패는 status 0과 error로 돌려준다."""
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    t_sent = clock()
    error = None
    try:
        with opener(req, timeout=timeout) as resp:
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read() or b""
    except (urllib.error.URLError, OSError) as exc:
        status, raw, error = 0, b"", str(getattr(exc, "reason", exc))
    t_mono = clock()
    text = raw.decode("utf-8", "replace")
    try:
        body = json.loads(text) if text else None
    except ValueError:
        body = None
    return HttpResult(method, url, status, text, body, t_sent, t_mono, error)


def set_fault_level(value, base=SIM_URL, **kw):
    """`PUT /api/fault-level {"value": n}` → 200 기대(simulator 06-internal-api 3절)."""
    return http_request("PUT", base + "/api/fault-level", {"value": int(value)}, **kw)


def post_conveyor(command, base=OPS_URL, **kw):
    """`POST /api/conveyor {"command": ...}` → 202 `{"command_id", "command", "timestamp", "judged_state"}`."""
    if command not in ("START", "STOP"):
        raise ValueError("command must be START or STOP: %r" % (command,))
    return http_request("POST", base + "/api/conveyor", {"command": command}, **kw)


def get_readyz(base=OPS_URL, **kw):
    return http_request("GET", base + "/readyz", **kw)


def get_healthz(base=OPS_URL, **kw):
    return http_request("GET", base + "/healthz", **kw)


READY_TIMEOUT_S = 60.0   # C-02, 01-stack.md 7절
READY_INTERVAL_S = 0.5


def wait_readyz(base=OPS_URL, timeout=READY_TIMEOUT_S, interval=READY_INTERVAL_S, clock=time.monotonic,
                sleep=time.sleep, **kw):
    """Operations `GET /readyz`를 interval 간격으로 200이 될 때까지(최대 timeout초). 마지막 HttpResult를 돌려준다."""
    deadline = clock() + timeout
    while True:
        res = get_readyz(base, clock=clock, **kw)
        if res.status == 200 or clock() >= deadline:
            return res
        sleep(interval)


def get_snapshot(base=OPS_URL, **kw):
    return http_request("GET", base + "/api/snapshot", **kw)


# ---------------------------------------------------------------- 컨테이너 명령

def run_process(args, input=None, env=None, timeout=None):
    """인자 목록으로 실행(bytes 입출력). 실행 파일이 없으면 returncode 127."""
    try:
        return subprocess.run(args, input=input, env=env, capture_output=True, timeout=timeout, check=False)
    except OSError as exc:
        return subprocess.CompletedProcess(args, 127, b"", str(exc).encode())
    except subprocess.TimeoutExpired as exc:
        return subprocess.CompletedProcess(args, 124, exc.stdout or b"", b"timeout after %.0f s" % timeout)


def db_settings(root):
    """DB 사용자·이름: 저장소 루트 `.env`의 DB_USER·DB_NAME, 없으면 compose.yaml 기본값 factory."""
    values = dict(DEFAULT_DB)
    path = Path(root) / stack.DOTENV
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and key in values and value.strip():
                values[key] = value.strip().strip("'\"")
    return values


@dataclass
class FakeRendererResult:
    returncode: int
    product_ids: list
    stderr: str
    t_start: float
    t_end: float
    error: str = None


@dataclass
class Probes:
    """검증 스택(`sf-e2e`)의 컨테이너 명령. run·clock은 주입한다."""

    root: str = "."
    project: str = stack.E2E["project"]
    ports: dict = field(default_factory=lambda: dict(stack.E2E["ports"]))
    run: object = run_process
    clock: object = time.monotonic

    def dc(self, args):
        return stack.compose_command(self.root, self.project, args)

    def _run(self, args, input=None, timeout=None):
        return self.run(args, input=input, env=stack.compose_env(self.ports), timeout=timeout)

    # -------------------------------------------------- DB

    def db_query_args(self, select):
        db = db_settings(self.root)
        wrapped = "SELECT coalesce(json_agg(t), '[]'::json) FROM (%s) t" % select
        return self.dc(["exec", "-T", "-e", READ_ONLY_PGOPTIONS, DB_SERVICE, "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1",
                        "-U", db["DB_USER"], "-d", db["DB_NAME"], "-tA", "-c", wrapped])

    def db_query(self, select):
        """SELECT 결과 행 목록(dict). 실패하면 ProbeError."""
        proc = self._run(self.db_query_args(select), timeout=30)
        if proc.returncode != 0:
            raise ProbeError("psql failed (exit %d): %s" % (proc.returncode, _text(proc.stderr).strip()))
        try:
            rows = json.loads(_text(proc.stdout).strip() or "null")
        except ValueError as exc:
            raise ProbeError("psql output is not JSON: %s" % exc) from None
        if not isinstance(rows, list):
            raise ProbeError("psql output is not a JSON array: %r" % (rows,))
        return rows

    # -------------------------------------------------- Image Storage

    def read_file_args(self, rel_path):
        return self.dc(["exec", "-T", SIM_SERVICE, "cat", "/data/" + check_rel_path(rel_path)])

    def read_file(self, rel_path):
        """볼륨 파일 바이트. 없거나 읽지 못하면 None."""
        proc = self._run(self.read_file_args(rel_path), timeout=30)
        return bytes(proc.stdout) if proc.returncode == 0 else None

    # -------------------------------------------------- fake renderer

    def fake_renderer_args(self, count, timeout):
        return self.dc(["exec", "-T", SIM_SERVICE, "python", "scripts/fake_renderer.py", "--url", FAKE_RENDERER_URL,
                        "--count", str(int(count)), "--timeout", _num(timeout)])

    def fake_renderer(self, count, timeout):
        """제품 count개를 올린다(simulator 10-verification 3.6절). stdout 마지막 줄 `{"product_ids": [...]}`."""
        t_start = self.clock()
        proc = self._run(self.fake_renderer_args(count, timeout), timeout=timeout + 30)
        t_end = self.clock()
        return parse_fake_renderer(proc, t_start, t_end)

    # -------------------------------------------------- PdM 추론 시간

    def pdm_logs_args(self):
        return self.dc(["logs", "--no-log-prefix", PDM_SERVICE])

    def latency_report_args(self):
        return self.dc(["exec", "-T", PDM_SERVICE, "python", "-m", "pdm.latency_report"])

    def pdm_latency_report(self):
        """PdM 로그 stdout을 `python -m pdm.latency_report` stdin으로 넘긴 JSON(PdM 06 6.1절). 실패하면 ProbeError."""
        logs = self._run(self.pdm_logs_args(), timeout=60)
        if logs.returncode != 0:
            raise ProbeError("docker compose logs failed (exit %d): %s" % (logs.returncode, _text(logs.stderr).strip()))
        proc = self._run(self.latency_report_args(), input=logs.stdout, timeout=60)
        if proc.returncode != 0:
            raise ProbeError("latency_report failed (exit %d): %s" % (proc.returncode, _text(proc.stderr).strip()))
        try:
            report = json.loads(_text(proc.stdout).strip().splitlines()[-1])
        except (ValueError, IndexError) as exc:
            raise ProbeError("latency_report output is not JSON: %s" % exc) from None
        if not isinstance(report, dict):
            raise ProbeError("latency_report output is not a JSON object")
        return report


def parse_fake_renderer(proc, t_start, t_end):
    out = _text(proc.stdout).strip().splitlines()
    ids, error = [], None
    if proc.returncode != 0:
        error = "fake renderer exit %d: %s" % (proc.returncode, _text(proc.stderr).strip()[-300:])
    elif not out:
        error = "fake renderer printed nothing"
    else:
        try:
            last = json.loads(out[-1])
            ids = last["product_ids"]
            if not (isinstance(ids, list) and all(isinstance(i, str) for i in ids)):
                raise ValueError("product_ids is not a list of strings")
        except (ValueError, KeyError, TypeError) as exc:
            ids, error = [], "fake renderer last line is not {\"product_ids\": [...]}: %s" % exc
    return FakeRendererResult(proc.returncode, ids, _text(proc.stderr), t_start, t_end, error)


def _text(b):
    return b.decode("utf-8", "replace") if isinstance(b, (bytes, bytearray)) else (b or "")


def _num(v):
    return ("%g" % v) if isinstance(v, float) else str(int(v))


def check_rel_path(rel):
    """Image Storage 루트 기준 상대 경로(절대 경로·`..`·빈 조각 금지)."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or any(p in ("", ".", "..") for p in rel.split("/")):
        raise ValueError("not a relative Image Storage path: %r" % (rel,))
    return rel


# ---------------------------------------------------------------- 재조회

@dataclass
class PollResult:
    ok: bool
    value: object
    attempts: int
    error: str = None


def poll_until(fetch, ok, timeout, interval=POLL_INTERVAL_S, clock=time.monotonic, sleep=time.sleep):
    """fetch()의 결과가 ok(값)을 만족할 때까지 interval 간격으로 다시 조회한다. 제한 시간이 지나면 마지막 결과로 실패.

    fetch가 ProbeError를 내면 그 시도는 실패로 보고 다시 조회한다(마지막 오류를 error에 둔다).
    """
    deadline = clock() + timeout
    attempts = 0
    value, error = None, None
    while True:
        attempts += 1
        try:
            value, error = fetch(), None
            if ok(value):
                return PollResult(True, value, attempts)
        except ProbeError as exc:
            error = str(exc)
        if clock() + interval > deadline:
            return PollResult(False, value, attempts, error)
        sleep(interval)


# ---------------------------------------------------------------- SQL

def sql_literal(value, kind):
    """정규식으로 확인한 값만 SQL 문자열 리터럴로 만든다. kind: product_id, command_id, alarm_id, timestamp, sensor_id."""
    checks = {
        "product_id": lambda v: contract.PRODUCT_ID_RE.fullmatch(v),
        "command_id": lambda v: COMMAND_ID_RE.fullmatch(v),
        "alarm_id": lambda v: UUID_RE.fullmatch(v),
        "timestamp": timefmt.is_timestamp,
        "sensor_id": lambda v: contract.SENSOR_ID_RE.fullmatch(v),
    }
    if kind not in checks:
        raise ValueError("unknown SQL value kind %r" % (kind,))
    if not (isinstance(value, str) and checks[kind](value)):
        raise ValueError("refusing %s value for SQL: %r" % (kind, value))
    return "'%s'" % value


def sql_in(values, kind):
    if not values:
        raise ValueError("empty IN list")
    return "(%s)" % ", ".join(sql_literal(v, kind) for v in values)


def ts_text(column='"timestamp"'):
    """timestamptz를 Payload와 같은 CONVENTIONS 문자열로 (UTC, 밀리초 3자리, Z)."""
    return "to_char(%s AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.MS\"Z\"')" % column


def select_sensor_chunks(sensor_id, first_ts, last_ts):
    return ('SELECT %s AS ts, seq, fault_level FROM sensor_chunk WHERE sensor_id = %s AND "timestamp" BETWEEN %s::timestamptz '
            'AND %s::timestamptz ORDER BY "timestamp"'
            % (ts_text(), sql_literal(sensor_id, "sensor_id"), sql_literal(first_ts, "timestamp"),
               sql_literal(last_ts, "timestamp")))


def select_equipment_states(sensor_id, first_ts, last_ts):
    return ('SELECT %s AS ts, state, health_index, anomaly_score FROM equipment_state WHERE sensor_id = %s '
            'AND "timestamp" BETWEEN %s::timestamptz AND %s::timestamptz ORDER BY "timestamp"'
            % (ts_text(), sql_literal(sensor_id, "sensor_id"), sql_literal(first_ts, "timestamp"),
               sql_literal(last_ts, "timestamp")))


def select_inspections(product_ids):
    return ("SELECT product_id, %s AS ts, image_path, defect, defect_type, confidence, bbox, judgement_source, "
            "health_index_at_time, %s AS pdm_ts FROM inspection WHERE product_id IN %s ORDER BY product_id"
            % (ts_text(), ts_text("pdm_timestamp_at_time"), sql_in(product_ids, "product_id")))


def select_products(product_ids):
    return "SELECT product_id FROM product WHERE product_id IN %s ORDER BY product_id" % sql_in(product_ids, "product_id")


def select_alarm(alarm_id):
    return "SELECT alarm_id::text AS alarm_id, severity FROM alarm WHERE alarm_id = %s::uuid" % sql_literal(alarm_id, "alarm_id")


def select_control(command_id):
    return ("SELECT command_id, command, reason, origin, result, %s AS trigger_ts FROM control WHERE command_id = %s"
            % (ts_text("trigger_timestamp"), sql_literal(command_id, "command_id")))

"""검증 실행 `run` (docs/spec/03-harness.md 4절, 05-scenarios.md 1~6절, 06-verification.md 3절).

순서: 조합 읽기 → composition.env → `sf-e2e` down -v → 포트 확인 → 준비(R-1~R-7) → 구간 A~D → P-3 폴러 꼬리
(D-29) → 수집(K, P, 로그·이미지·digest·stats) → down -v(finally) → 결과 파일.

판정은 scenarios·contract·perf의 순수 함수가 한다. 이 모듈은 자극을 주고, 제한 시간까지 기다리고, 조회하고,
판정 함수를 부르는 순서만 가진다. 외부 호출(stack, 관찰기, HTTP, 컨테이너 명령, 시계)은 모두 주입한다.
"""

import json
import platform
import sys
import time
import traceback
from pathlib import Path

from sf_integration import composition, contract, observer as observer_mod, perf, probes, report, scenarios, stack, timefmt
from sf_integration.report import Check

MODES = ("functional", "full")
EXIT_OK, EXIT_FAIL, EXIT_PREP = 0, 1, 2

RUNS_DIR = Path(".work/runs")
SERVICES = ("mosquitto", "db", "factory-simulator", "predictive-maintenance", "vision-inspection", "factory-operations")
GROUND_TRUTH = "ground_truth/products.jsonl"
STABLE_TIMEOUT_S = 30.0     # R-5 (D-12)
P3_TAIL_STEP_S = 0.2
PDM_SRC = stack.SRC_DIR / "predictive-maintenance"

R_NAMES = {
    "R-1": "fetch and build",
    "R-2": "stack up --wait",
    "R-3": "operations ready",
    "R-4": "operations commit",
    "R-5": "stable state",
    "R-6": "running images",
    "R-7": "observer connection",
}
PHASE_FAULT = {"A": [0], "B": [6], "C": [10], "D": [0], "E": [0, 3, 6]}

# 구간 E (05 7절)
E_COUNT = 150
E_RENDER_TIMEOUT_S = 330.0     # 흐름 구간 제한(EE.3)
E_CLOSE_S = 332.0              # 늦어도 이때 구간 E를 닫는다
E_FAULT_3_S = 100.0
E_FAULT_6_S = 200.0
E_SEGMENT_S = perf.P1_SEGMENT_S            # 측정 구간 300초
E_SEGMENT_LS_MARGIN_S = 1.5    # 측정 구간 끝 경계 LS(t_E0 + 300초 뒤 첫 LS, 1초 간격)를 받을 여유


class Background:
    """fn을 daemon 스레드로 실행한다. join(timeout) 뒤 alive면 아직 끝나지 않은 것이다."""

    def __init__(self, fn):
        import threading
        self.result = None
        self.error = None

        def target():
            try:
                self.result = fn()
            except Exception as exc:  # 결과로 넘긴다
                self.error = exc
        self._thread = threading.Thread(target=target, name="fake-renderer-e", daemon=True)
        self._thread.start()

    def join(self, timeout):
        self._thread.join(max(0.0, timeout))

    def alive(self):
        return self._thread.is_alive()


class PrepError(Exception):
    """스택을 띄우기 전의 준비 오류(조합, 포트, 도구). 종료 코드 2."""


def r_check(rid, passed, detail, measured=None):
    return Check(rid, R_NAMES[rid], bool(passed), detail, dict(measured or {}))


def _passed(out):
    c = out[0] if isinstance(out, tuple) else out
    return bool(c.passed)


def _tail(text, n=400):
    text = (text or "").strip()
    return text[-n:]


# ---------------------------------------------------------------- 주입 가능한 외부 호출

class StackOps:
    """검증 프로젝트(`sf-e2e`, 포트 21883·28000·28080)의 compose·docker 호출."""

    def __init__(self, root, run=stack.run_process):
        self.root = str(root)
        self.run = run
        self.project = stack.E2E["project"]
        self.ports = stack.E2E["ports"]

    def write_env(self, comp):
        return composition.write_env(comp, Path(self.root) / stack.COMPOSITION_ENV)

    def down(self):
        stack.down(self.root, self.project, self.ports, run=self.run)

    def busy_ports(self):
        return stack.busy_ports([self.ports[v] for v in stack.PORT_VARS])

    def wait_ports_released(self):
        return stack.wait_ports_bindable([self.ports[v] for v in stack.PORT_VARS])

    def fetch(self, comp):
        stack.fetch(self.root, comp, run=self.run)

    def build(self):
        stack.build(self.root, self.project, self.ports, run=self.run, capture=False)

    def up(self):
        stack.up(self.root, self.project, self.ports, run=self.run, capture=True)

    def ps(self):
        return stack.ps(self.root, self.project, self.ports, run=self.run, all=True)

    def config(self):
        proc = self.run(stack.compose_command(self.root, self.project, ["config", "--format", "json"]),
                        env=stack.compose_env(self.ports))
        if proc.returncode != 0:
            return None
        try:
            return json.loads(proc.stdout)
        except ValueError:
            return None

    def save_logs(self, out_dir):
        return stack.save_logs(self.root, self.project, self.ports, SERVICES, out_dir, run=self.run)

    def images(self, containers):
        return stack.container_images(containers, run=self.run)

    def infra(self):
        return stack.infra_digests(run=self.run)

    def stats(self, containers):
        return stack.docker_stats(containers, run=self.run)

    def environment(self):
        def out(args):
            proc = self.run(args)
            return (proc.stdout or "").strip() if proc.returncode == 0 else None
        cpu = out(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.machine()
        mem = out(["sysctl", "-n", "hw.memsize"])
        info = out(["docker", "info", "--format", "{{.NCPU}} {{.MemTotal}}"]) or ""
        ncpu, _, mem_total = info.partition(" ")
        compose = out(["docker", "compose", "version", "--short"])
        return {
            "host": "%s, %s bytes" % (cpu, mem) if mem else cpu,
            "os": "%s %s" % (platform.system(), platform.release()),
            "python": platform.python_version(),
            "docker": out(["docker", "version", "--format", "{{.Server.Version}}"]),
            "compose": ("v" + compose) if compose and not compose.startswith("v") else compose,
            "docker_ncpu": int(ncpu) if ncpu.isdigit() else None,
            "docker_mem_bytes": int(mem_total) if mem_total.strip().isdigit() else None,
        }


class Http:
    """검증 스택의 HTTP 자극·조회 (probes 함수, 포트 28000·28080)."""

    def __init__(self, clock=time.monotonic, sleep=time.sleep, sim=probes.SIM_URL, ops=probes.OPS_URL):
        self.clock, self.sleep, self.sim, self.ops = clock, sleep, sim, ops

    def fault(self, level):
        return probes.set_fault_level(level, self.sim, clock=self.clock)

    def conveyor(self, command):
        return probes.post_conveyor(command, self.ops, clock=self.clock)

    def wait_ready(self):
        return probes.wait_readyz(self.ops, clock=self.clock, sleep=self.sleep)

    def healthz(self):
        return probes.get_healthz(self.ops, clock=self.clock)

    def snapshot(self, clock=None):
        return probes.get_snapshot(self.ops, clock=clock or self.clock)


# ---------------------------------------------------------------- 실행

class Runner:
    def __init__(self, root, mode, composition_path, keep=False, ops=None, probe=None, http=None,
                 observer_factory=None, poller_factory=perf.SnapshotPoller, retained=None,
                 clock=time.monotonic, wall=time.time, sleep=time.sleep, out=print,
                 state=report.integration_state, shared_config=None, spawn=Background):
        if mode not in MODES:
            raise ValueError("mode must be one of %s" % (MODES,))
        self.root = Path(root)
        self.mode = mode
        self.composition_path = composition_path
        self.keep = keep
        self.clock, self.wall, self.sleep, self.out = clock, wall, sleep, out
        self.ops = ops or StackOps(self.root)
        self.probe = probe or probes.Probes(root=str(self.root), clock=clock)
        self.http = http or Http(clock=clock, sleep=sleep)
        self.observer_factory = observer_factory or (lambda: observer_mod.Observer(clock=clock, wall=wall))
        self.poller_factory = poller_factory
        self.retained = retained or (lambda: observer_mod.collect_retained(port=stack.E2E["ports"]["MQTT_HOST_PORT"]))
        self.state = state
        self.shared_config = shared_config
        self.spawn = spawn
        self.t_e0 = None
        self.phase_e_span = None
        self.phase_b_span = None

        self.obs = None
        self.poller = None
        self.poll_start = None
        self.last_end = None
        self.chain = scenarios.Chain()
        self.r_checks = []
        self.r7 = None
        self.other_checks = []
        self.warnings = []
        self.phases = []
        self.metrics = {}
        self.images = {}
        self.infra = {}
        self.environment = {}
        self.build_seconds = None
        self.interlock = None
        self.lss = None
        self.comp = None

    # -------------------------------------------------- 기다림

    def _wait(self, pred, until):
        """pred(메시지 목록)이 참이 될 때까지, 늦어도 until(단조 시각)까지 기다린다."""
        return self.obs.wait_for(pred, max(0.0, until - self.clock()), sleep=self.sleep)

    def _judge(self, fn, until):
        """fn(메시지 목록)이 통과할 때까지 until까지 기다린 뒤, 그때의 기록으로 다시 판정한다."""
        self._wait(lambda ms: _passed(fn(ms)), until)
        return fn(self.obs.messages())

    def _sleep_until(self, until):
        left = until - self.clock()
        if left > 0:
            self.sleep(left)

    def _poll_db(self, fetch, judge, timeout=probes.DB_TIMEOUT_S):
        """DB를 judge(값)이 통과할 때까지 재조회(03 5절)하고 마지막 값으로 판정한다. 조회 오류는 detail에 붙인다."""
        res = probes.poll_until(fetch, lambda v: judge(v).passed, timeout, clock=self.clock, sleep=self.sleep)
        c = judge(res.value) if res.value is not None else judge(None)
        if not c.passed and res.error:
            c.detail = "%s (last query error: %s)" % (c.detail, res.error)
        return c

    # -------------------------------------------------- 진입점

    def execute(self):
        started = self.wall()
        run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(started))
        run_dir = self.root / RUNS_DIR / run_id
        try:
            self.comp = self._load_composition()
            run_dir.mkdir(parents=True, exist_ok=True)
            self._clean_and_check_ports()
        except PrepError as exc:
            self.out("run: %s" % exc, file=sys.stderr)
            return EXIT_PREP
        self.out("run %s (%s): %s" % (run_id, self.mode, run_dir))

        aborted = None
        try:
            if self.prepare():
                self.run_phases()
            self.finish_poller()
            self.collect(run_dir)
        except KeyboardInterrupt:
            aborted = "interrupted (KeyboardInterrupt)"
        except Exception as exc:  # 결과 파일에 남기고 스택을 내린다
            aborted = "%s: %s" % (type(exc).__name__, exc)
            (run_dir / "traceback.txt").write_text(traceback.format_exc(), encoding="utf-8")
        finally:
            self._stop_background()
            if aborted is not None:
                self._best_effort_logs(run_dir)
            finished = self.wall()
            if not self.keep:
                try:
                    self.ops.down()
                    # 호스트 포트의 TIME_WAIT가 풀릴 때까지: 다음 실행·다른 프로세스가 바로 bind할 수 있게(D-31)
                    left = self.ops.wait_ports_released()
                    if left:
                        self.warnings.append("ports still not bindable 60 s after down -v: %s"
                                             % ", ".join(str(p) for p in left))
                except Exception as exc:
                    self.warnings.append("teardown down -v failed: %s" % exc)
        return self._write_result(run_dir, run_id, started, finished, aborted)

    def phase_plan(self):
        plan = [("A", self.phase_a), ("B", self.phase_b), ("C", self.phase_c), ("D", self.phase_d)]
        return plan + [("E", self.phase_e)] if self.mode == "full" else plan

    def run_phases(self):
        """구간을 차례로. 단계가 실패하면 뒤 구간은 실행하지 않고 "실행 안 됨"으로 둔다(D-26)."""
        plan = self.phase_plan()
        for i, (_, fn) in enumerate(plan):
            if not self.chain.ok:
                self.chain.skip_phases(*[name for name, _ in plan[i:]])
                return
            fn()

    def _load_composition(self):
        try:
            comp = composition.load(self.composition_path)
            config = self.shared_config if self.shared_config is not None else \
                composition.load_shared_config(self.root / composition.SHARED_CONFIG)
        except composition.CompositionError as exc:
            raise PrepError(str(exc)) from None
        reasons = composition.validate(comp, config)
        if reasons:
            raise PrepError("%s is invalid: %s" % (self.composition_path, "; ".join(reasons)))
        return comp

    def _clean_and_check_ports(self):
        """2단계: composition.env를 먼저 쓰고(`*_REV` 없이는 compose가 실패) sf-e2e down -v, 그다음 세 포트."""
        try:
            self.ops.write_env(self.comp)
            self.ops.down()
        except (stack.StackError, OSError) as exc:
            raise PrepError("cleanup of project %s failed: %s" % (stack.E2E["project"], exc)) from None
        busy = self.ops.busy_ports()
        if busy:
            raise PrepError("ports in use by another process: %s (need %s free on 127.0.0.1)"
                            % (", ".join(str(p) for p in busy),
                               ", ".join(str(stack.E2E["ports"][v]) for v in stack.PORT_VARS)))

    # -------------------------------------------------- 준비 (4절 3~8단계)

    def _prep_fail(self, failed):
        """준비 단계 실패: 그 Check를 기록하고, 남은 R 검사는 실행 안 됨, 구간 A~D도 실행 안 됨으로 둔다."""
        if failed.id == "R-7":
            self.r7 = failed
        else:
            self.r_checks.append(failed)
        done = {c.id for c in self.r_checks}
        for rid in R_NAMES:
            if rid not in done and rid != "R-7":
                self.r_checks.append(r_check(rid, False, scenarios.NOT_RUN % failed.id, {"not_run": True}))
        if self.r7 is None and self.obs is None:
            self.r7 = r_check("R-7", False, scenarios.NOT_RUN % failed.id, {"not_run": True})
        self.chain.failed = failed.id
        self.chain.skip_phases(*[name for name, _ in self.phase_plan()])
        return False

    def prepare(self):
        revs = {c["name"]: c["revision"] for c in self.comp["components"]}
        # 3: fetch, build (R-1)
        try:
            self.ops.fetch(self.comp)
            t0 = self.clock()
            self.ops.build()
            self.build_seconds = round(self.clock() - t0, 1)
        except stack.StackError as exc:
            return self._prep_fail(r_check("R-1", False, str(exc)))
        self.r_checks.append(r_check("R-1", True, "fetched and built 4 images in %.1f s" % self.build_seconds,
                                     {"build_seconds": self.build_seconds}))
        # 4: up --wait (R-2)
        t0 = self.clock()
        try:
            self.ops.up()
        except stack.StackError as exc:
            return self._prep_fail(r_check("R-2", False, "%s; containers: %s" % (exc, self._container_states())))
        up_s = round(self.clock() - t0, 1)
        self.r_checks.append(r_check("R-2", True, "all services healthy in %.1f s" % up_s, {"up_seconds": up_s}))
        # R-6: 실행 이미지 (03 4절)
        c6 = self._running_images(revs)
        if not c6.passed:
            return self._prep_fail(c6)
        self.r_checks.append(c6)
        # 5: 관찰기 (SUBACK 10초)
        obs = self.observer_factory()
        try:
            obs.connect()
        except (RuntimeError, OSError) as exc:
            return self._prep_fail(r_check("R-7", False, "observer could not connect: %s" % exc))
        self.obs = obs
        # 6: /readyz (R-3), /healthz commit (R-4)
        ready = self.http.wait_ready()
        if ready.status != 200:
            return self._prep_fail(r_check("R-3", False, "/readyz did not return 200 within %.0f s (last: %s %s)"
                                           % (probes.READY_TIMEOUT_S, ready.status or ready.error, _tail(ready.text, 200))))
        self.r_checks.append(r_check("R-3", True, "/readyz 200"))
        health = self.http.healthz()
        commit = health.body.get("commit") if isinstance(health.body, dict) else None
        want = revs["factory-operations"]
        if commit != want:
            return self._prep_fail(r_check("R-4", False, "/healthz commit %r, composition factory-operations %s"
                                           % (commit, want)))
        self.r_checks.append(r_check("R-4", True, "/healthz commit %s" % commit))
        # 7: 안정 상태 (R-5)
        t0 = self.clock()
        if not self.obs.wait_for(self._stable, STABLE_TIMEOUT_S, sleep=self.sleep):
            return self._prep_fail(r_check("R-5", False, "no RUNNING Line Status with fault_level 0 and a PdM Result "
                                           "within %.0f s" % STABLE_TIMEOUT_S))
        self.r_checks.append(r_check("R-5", True, "stable after %.1f s" % (self.clock() - t0)))
        # 8: 스냅숏 폴러 (P-3)
        self.poller = self.poller_factory(get=self.http.snapshot, clock=self.clock, sleep=self.sleep)
        self.poll_start = self.clock()
        self.poller.start()
        return True

    @staticmethod
    def _stable(msgs):
        ok_ls = any(m.parsed.get("conveyor") == "RUNNING" and m.parsed.get("fault_level") == 0
                    for m in scenarios.line_statuses(msgs))
        return ok_ls and bool(scenarios.results(msgs))

    def _container_states(self):
        try:
            return ", ".join("%s %s%s" % (c.get("Service"), c.get("State"),
                                           ("/" + c["Health"]) if c.get("Health") else "") for c in self.ops.ps())
        except Exception as exc:
            return "ps failed: %s" % exc

    def _running_images(self, revs):
        try:
            containers = self.ops.ps()
        except stack.StackError as exc:
            return r_check("R-6", False, str(exc))
        by_service = {c.get("Service"): c for c in containers}
        problems = []
        for name, rev in revs.items():
            c = by_service.get(name)
            want = "%s:%s" % (name, rev)
            if c is None:
                problems.append("%s: no container" % name)
            elif c.get("Image") != want:
                problems.append("%s runs %s (need %s)" % (name, c.get("Image"), want))
            elif c.get("State") != "running":
                problems.append("%s is %s" % (name, c.get("State")))
        return r_check("R-6", not problems, "; ".join(problems) or "4 components run their composition images")

    # -------------------------------------------------- 구간

    def _begin(self):
        return self.clock(), self.wall()

    def _end(self, name, w0):
        self.last_end = self.clock()
        self.phases.append({"name": name, "start_wall": timefmt.iso_ms(int(w0 * 1000)),
                            "end_wall": timefmt.iso_ms(int(self.wall() * 1000)), "fault_levels": PHASE_FAULT[name]})

    def _fault(self, sid, level):
        """PUT fault-level → LS `fault_level == level`(PUT 응답 + 2초). (Check, LS)."""
        put = self.http.fault(level)
        if put.status == 200:
            self._wait(lambda ms: scenarios.find_fault_ls(ms, put.t_sent, level), put.t_mono + scenarios.FAULT_LS_S)
        return scenarios.judge_fault_level(sid, put, self.obs.messages(), level)

    def phase_a(self):
        ch = self.chain
        start, w0 = self._begin()
        self.sleep(scenarios.PHASE_A_S)
        end = self.clock()
        msgs = self.obs.messages()
        ch.step("E1.1", lambda: scenarios.e1_1(msgs, start, end))
        ch.step("E1.2", lambda: scenarios.e1_2(msgs, start, end))
        ch.step("E1.3", lambda: scenarios.e1_3(msgs, start, end))
        ch.step("E1.4", lambda: self._e1_db("E1.4", msgs, start, end, scenarios.e1_chunk_range,
                                            probes.select_sensor_chunks, scenarios.e1_4))
        ch.step("E1.5", lambda: self._e1_db("E1.5", msgs, start, end, scenarios.e1_result_range,
                                            probes.select_equipment_states, scenarios.e1_5))
        self._end("A", w0)

    def _e1_db(self, sid, msgs, start, end, span, select, judge):
        rng = span(msgs, start, end)
        if rng is None:
            return scenarios.check(sid, False, "no observed messages in phase A to bound the DB query")
        sql = select(scenarios.SENSOR_ID, *rng)
        return self._poll_db(lambda: self.probe.db_query(sql), lambda rows: judge(msgs, start, end, rows or []))

    def phase_b(self):
        ch = self.chain
        start, w0 = self._begin()
        ls6 = ch.step("E2.1", lambda: self._fault("E2.1", 6))
        render = ch.step("E2.2", lambda: self._render("E2.2", scenarios.E2_COUNT, scenarios.E2_RENDER_TIMEOUT_S))
        ch.step("E2.3", lambda: self._e2_3(start, render))
        ch.step("E2.4", lambda: self._e2_4(start))
        ch.step("E2.5", lambda: self._e2_5(render.product_ids))
        ch.step("E2.6", lambda: self._e2_6(render.product_ids))
        alarm = ch.step("E2.7", lambda: scenarios.e2_7(self.obs.messages(), ls6, self.clock()))
        ch.step("E2.8", lambda: self._alarm_row(alarm, scenarios.e2_8))
        self._end("B", w0)
        self.phase_b_span = (start, self.last_end)

    def _render(self, sid, count, timeout):
        result = self.probe.fake_renderer(count, timeout)
        return scenarios.judge_fake_renderer(sid, result, count, timeout), result

    def _e2_3(self, start, render):
        self._sleep_until(render.t_end + scenarios.E2_PC_AFTER_RENDER_S)
        return scenarios.e2_3(self.obs.messages(), render.product_ids, start, render.t_end)

    def _e2_4(self, start):
        pcs = scenarios.products(self.obs.messages())
        until = max((m.rx_mono for m in pcs), default=self.clock()) + scenarios.VISION_S
        self._wait(lambda ms: scenarios.e2_4(ms).passed, until)
        return scenarios.e2_4(self.obs.messages(), phase=(start, self.clock()))

    def _e2_5(self, product_ids):
        def has_all(text):
            rows = scenarios.ground_truth_rows(text or b"")
            return all(p in rows for p in product_ids)
        res = probes.poll_until(lambda: self.probe.read_file(GROUND_TRUTH), has_all, probes.FILE_TIMEOUT_S,
                                clock=self.clock, sleep=self.sleep)
        return scenarios.e2_5(self.obs.messages(), product_ids, res.value)

    def _e2_6(self, product_ids):
        msgs = self.obs.messages()

        def fetch():
            return (self.probe.db_query(probes.select_products(product_ids)),
                    self.probe.db_query(probes.select_inspections(product_ids)))
        return self._poll_db(fetch, lambda v: scenarios.e2_6(msgs, product_ids, *(v or ([], []))))

    def _alarm_row(self, alarm, judge):
        sql = probes.select_alarm(alarm.parsed["alarm_id"])
        return self._poll_db(lambda: self.probe.db_query(sql), lambda rows: judge(alarm, rows or []))

    def phase_c(self):
        ch = self.chain
        start, w0 = self._begin()
        ls10 = ch.step("E3.1", lambda: self._fault("E3.1", 10))
        r = ch.step("E3.2", lambda: self._judge(lambda ms: scenarios.e3_2(ms, ls10),
                                                ls10.rx_mono + scenarios.CRITICAL_PR_S))
        alarm = ch.step("E3.3", lambda: self._judge(lambda ms: scenarios.e3_3(ms, r, start, self.clock()),
                                                    r.rx_mono + scenarios.ALARM_S))
        s = ch.step("E3.4", lambda: self._judge(lambda ms: scenarios.e3_4(ms, r, ls10.rx_mono),
                                                r.rx_mono + scenarios.STOP_S))
        lss = ch.step("E3.5", lambda: self._judge(lambda ms: scenarios.e3_5(ms, s), s.rx_mono + scenarios.STOPPED_LS_S))
        ch.step("E3.6", lambda: self._e3_6(lss))
        ch.step("E3.7", lambda: self._e3_7(s, r, alarm))
        self.interlock = (r, s, lss)
        self.lss = lss
        self._end("C", w0)

    def _e3_6(self, lss):
        self._sleep_until(lss.rx_mono + scenarios.STOPPED_QUIET_S)
        return scenarios.e3_6(self.obs.messages(), lss)

    def _e3_7(self, s, r, alarm):
        control_sql = probes.select_control(s.parsed["command_id"])
        alarm_sql = probes.select_alarm(alarm.parsed["alarm_id"])

        def fetch():
            return self.probe.db_query(control_sql), self.probe.db_query(alarm_sql)
        def judge(v):
            control_rows, alarm_rows = v or ([], [])
            return scenarios.e3_7(s, r, control_rows, alarm, alarm_rows)
        return self._poll_db(fetch, judge)

    def phase_d(self):
        ch = self.chain
        start, w0 = self._begin()
        state = {}
        started = ch.step("E3.8", lambda: self._e3_8(state))
        post = state.get("post")
        cid = started[1] if started else None
        cc = ch.step("E3.9", lambda: self._judge(lambda ms: scenarios.e3_9(ms, post, cid), post.t_mono + scenarios.POST_S))
        lsr = ch.step("E3.10", lambda: self._judge(lambda ms: scenarios.e3_10(ms, cc), cc.rx_mono + scenarios.START_LS_S))
        ch.step("E3.11", lambda: self._e3_11(lsr))
        ch.step("E3.12", lambda: scenarios.e3_12(self.obs.messages(), self.lss, lsr, start, self.clock()))
        ch.step("E3.13", lambda: self._poll_db(lambda: self.probe.db_query(probes.select_control(cid)),
                                               lambda rows: scenarios.e3_13(cid, rows or [])))
        self._end("D", w0)

    def _e3_8(self, state):
        put = self.http.fault(0)
        post = None
        if put.status == 200:
            self._wait(lambda ms: scenarios.find_fault_ls(ms, put.t_sent, 0), put.t_mono + scenarios.FAULT_LS_S)
            c, _ = scenarios.judge_fault_level("E3.8", put, self.obs.messages(), 0)
            if c.passed:
                post = self.http.conveyor("START")
        state["post"] = post
        return scenarios.e3_8(put, self.obs.messages(), post)

    def _e3_11(self, lsr):
        self._wait(lambda ms: scenarios.e3_11(ms, lsr, [])[0].passed, lsr.rx_mono + scenarios.RESTART_PR_S)
        return scenarios.e3_11(self.obs.messages(), lsr, self.warnings)

    def phase_e(self):
        """구간 E (05 7절): t_E0에 fake renderer 150개(330초)를 백그라운드로, +100초 Fault Level 3, +200초 6.

        측정 구간은 [t_E0, t_E0 + 300초](P-1 개수), 흐름 구간은 t_E0부터 fake renderer 종료까지(EE.3, 330초).
        흐름이 끝나고 측정 구간 끝 경계 LS를 받은 뒤, 늦어도 t_E0 + 332초에 닫는다.
        """
        ch = self.chain
        t0, w0 = self._begin()
        self.t_e0 = t0
        job = self.spawn(lambda: self.probe.fake_renderer(E_COUNT, E_RENDER_TIMEOUT_S))

        def fault_at(sid, offset, level):
            self._sleep_until(t0 + offset)
            return self._fault(sid, level)
        ch.step("EE.1", lambda: fault_at("EE.1", E_FAULT_3_S, 3))
        ch.step("EE.2", lambda: fault_at("EE.2", E_FAULT_6_S, 6))
        ch.step("EE.3", lambda: self._ee_3(job, t0))
        if ch.ok:
            self._sleep_until(min(t0 + E_SEGMENT_S + E_SEGMENT_LS_MARGIN_S, t0 + E_CLOSE_S))
        end = self.clock()
        ch.step("EE.4", lambda: scenarios.ee_4(self.obs.messages(), t0, end))
        self.phase_e_span = (t0, end)
        self._end("E", w0)
        if ch.ok:
            self._recheck_e2_4()

    def _ee_3(self, job, t0):
        job.join(t0 + E_CLOSE_S - self.clock())
        if job.alive():
            return scenarios.check("EE.3", False, "fake renderer did not finish within %.0f s of t_E0" % E_CLOSE_S)
        if job.error is not None:
            return scenarios.check("EE.3", False, "fake renderer failed: %s" % job.error)
        result = job.result
        c = scenarios.judge_fake_renderer("EE.3", result, E_COUNT, E_RENDER_TIMEOUT_S)
        if c.passed and result.t_end > t0 + E_RENDER_TIMEOUT_S:
            c = scenarios.check("EE.3", False, "flow ended %.1f s after t_E0 (limit %.0f s)"
                                % (result.t_end - t0, E_RENDER_TIMEOUT_S), c.measured)
        # 마지막 제품의 Vision Result(2초)를 받을 때까지, 구간을 닫는 시각 안에서
        pcs = scenarios.products(self.obs.messages())
        last = max((m.rx_mono for m in pcs), default=self.clock())
        self._wait(lambda ms: scenarios.e2_4(ms).passed, min(last + scenarios.VISION_S, t0 + E_CLOSE_S))
        return c

    def _recheck_e2_4(self):
        """E2.4는 실행 전체의 Product Created에 적용한다(05 7절). 구간 E까지 받은 기록으로 다시 판정한다."""
        c = scenarios.e2_4(self.obs.messages(), phase=self.phase_b_span)
        for i, old in enumerate(self.chain.checks):
            if old.id == "E2.4":
                self.chain.checks[i] = c
        if not c.passed and self.chain.failed is None:
            self.chain.failed = "E2.4"

    # -------------------------------------------------- P-3 꼬리와 수집

    def finish_poller(self):
        """마지막 구간 뒤에도 대상 이벤트가 모두 반영되거나 마지막 이벤트의 10초가 지날 때까지 폴러를 돌린다(D-29)."""
        if self.poller is None or self.last_end is None:
            return
        deadline = self.last_end + perf.P3_UNREFLECTED_S + 1.0
        while self.clock() < deadline and \
                perf.p3_pending(self.obs.messages(), self.poller.records(), self.poll_start, self.last_end) > 0:
            self.sleep(P3_TAIL_STEP_S)
        self.poller.stop()

    def collect(self, run_dir):
        msgs = self.obs.messages() if self.obs is not None else []
        revs = {c["name"]: c["revision"] for c in self.comp["components"]}
        stack_up = any(c.passed for c in self.r_checks if c.id == "R-2")
        # 10: retained (K-13)
        retained = []
        if stack_up:
            try:
                retained = self.retained()
            except Exception as exc:
                self.warnings.append("retained check failed: %s" % exc)
        # K 전체
        images, ground_truth, config = {}, None, None
        if stack_up:
            for m in scenarios.products(msgs):
                path = m.parsed.get("image_path")
                if isinstance(path, str) and path not in images:
                    try:
                        images[path] = self.probe.read_file(path)
                    except ValueError:
                        images[path] = None
            ground_truth = self.probe.read_file(GROUND_TRUTH)
        config = self.ops.config()
        self.other_checks += contract.check_all(msgs, retained, images, ground_truth, config, self.warnings)
        # P-1: PdM 로그 집계 (스택을 내리기 전)
        latency = None
        if stack_up:
            try:
                latency = self.probe.pdm_latency_report()
            except probes.ProbeError as exc:
                self.warnings.append("P-1 latency_report: %s" % exc)
        p1 = perf.p1(latency, msgs, self.mode, t_e0=self.t_e0)
        metrics_doc, path = perf.load_metrics(self.root / PDM_SRC)
        p2 = perf.p2(metrics_doc, msgs, path=str(PDM_SRC / perf.P2_METRICS), commit=revs["predictive-maintenance"])
        snaps = self.poller.records() if self.poller is not None else []
        end = self.last_end if self.last_end is not None else self.clock()
        start = self.poll_start if self.poll_start is not None else end
        p3 = perf.p3(msgs, snaps, start, end)
        self.other_checks += [p1, p2, p3]
        self.metrics = {"P-1": p1.measured, "P-2": p2.measured, "P-3": p3.measured,
                        "P-4": perf.p4(msgs, self.phase_e_span, self.interlock)}
        if self.obs is not None:
            self.r7 = self.obs.connection_check()
            spent_ms = self.obs.summarize_max_s * 1000
            self.metrics["observer"] = {"summarized": self.obs.summarize_count, "summarize_max_ms": round(spent_ms, 3)}
            if spent_ms > 1.0:
                self.warnings.append("observer callback sensor check max %.3f ms (> 1 ms, spec 03 6절)" % spent_ms)
        # 11: 로그, 이미지, digest, stats (판정이 아닌 기록이라 실패는 warnings로)
        self.ops.save_logs(run_dir)
        containers = []
        for what, fn in (("ps", lambda: [c for c in self.ops.ps() if c.get("State") == "running"]),
                         ("images", lambda: self.ops.images(containers)), ("infra", self.ops.infra),
                         ("environment", self.ops.environment), ("stats", lambda: self.ops.stats(containers))):
            try:
                value = fn()
            except (stack.StackError, OSError, ValueError) as exc:
                self.warnings.append("collecting %s failed: %s" % (what, exc))
                continue
            if what == "ps":
                containers = value
            elif what == "images":
                self.images = value
            elif what == "infra":
                self.infra = value
            elif what == "environment":
                self.environment = dict(value, stats=self.environment.get("stats", {}))
            else:
                self.environment["stats"] = value

    def _stop_background(self):
        if self.poller is not None:
            try:
                self.poller.stop()
            except Exception:
                pass
        if self.obs is not None:
            try:
                self.obs.close()
            except Exception:
                pass

    def _best_effort_logs(self, run_dir):
        try:
            self.ops.save_logs(run_dir)
        except Exception as exc:
            self.warnings.append("saving logs after abort failed: %s" % exc)

    # -------------------------------------------------- 결과

    def all_checks(self):
        r = sorted(self.r_checks + ([self.r7] if self.r7 is not None else []), key=lambda c: c.id)
        return r + self.chain.checks + self.other_checks

    def _write_result(self, run_dir, run_id, started, finished, aborted):
        try:
            commit, dirty = self.state(str(self.root))
        except Exception as exc:
            commit, dirty = None, True
            self.warnings.append("integration git state: %s" % exc)
        result = report.build_result(
            run_id=run_id, mode=self.mode,
            started_at=timefmt.iso_ms(int(started * 1000)), finished_at=timefmt.iso_ms(int(finished * 1000)),
            integration_commit=commit, integration_dirty=dirty, contract_ref=contract.CONTRACT_REF,
            composition=self.comp, environment=self.environment, images=self.images, infra=self.infra,
            build_seconds=self.build_seconds, phases=self.phases, checks=self.all_checks(), metrics=self.metrics,
            warnings=self.warnings, aborted=aborted)
        path = report.write_result(run_dir / "result.json", result)
        for line in report.summary_lines(result):
            self.out(line)
        self.out("result file: %s" % path)
        return EXIT_OK if result["result"] == "pass" else EXIT_FAIL

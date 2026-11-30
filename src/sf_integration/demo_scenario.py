"""시연 시나리오 자동 진행 (docs/spec/00-overview.md 3절 흐름).

Fault Level을 0 → 3 → 6 → 9로 올려 설비 이상, 불량 증가, Interlock 정지를 차례로 보여 주고,
0으로 내린 뒤 Operations에 START를 보내 재가동한다. 각 구간이 끝나면 PdM 판정과 검사·불량 수를 출력한다.
simulator 화면이 열려 있어야 제품이 투입된다(simulator A-17). 중간에 멈추거나 실패하면 Fault Level을 0으로 돌린다.
"""

import json
import time
import urllib.request

# (Fault Level, 유지 초, 제목, 화면에서 볼 것). 유지 초 None은 Interlock 정지를 기다린다.
STEPS = (
    (0, 40, "정상 가동", "PdM NORMAL. 제품이 2초마다 검사되고 양품으로 판정됩니다."),
    (3, 30, "이상 징후", "진동이 조금 커지고 PdM CAUTION. 아직 불량은 드뭅니다."),
    (6, 80, "이상 악화", "PdM WARNING. 약 13초 뒤부터 불량 칩이 늘고, Vision AI가 실시간 AI 검사 패널에 결함 위치와 Grad-CAM을 띄웁니다."),
    (9, None, "위험", "PdM CRITICAL. Interlock이 라인을 자동으로 멈춥니다."),
)
STOP_TIMEOUT_S = 30.0
START_TIMEOUT_S = 15.0
RENDERER_TIMEOUT_S = 60.0
POLL_S = 1.0


class ScenarioError(Exception):
    pass


class Api:
    """simulator HTTP(상태·Fault Level)와 Operations HTTP(스냅숏·START)."""

    def __init__(self, sim_url, ops_url, timeout=5.0):
        self.sim_url = sim_url.rstrip("/")
        self.ops_url = ops_url.rstrip("/")
        self.timeout = timeout

    def _call(self, method, url, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read() or b"{}")

    def state(self):
        return self._call("GET", self.sim_url + "/api/state")

    def set_fault(self, level):
        self._call("PUT", self.sim_url + "/api/fault-level", {"value": level})

    def snapshot(self):
        return self._call("GET", self.ops_url + "/api/snapshot")

    def start(self):
        """Operations가 Conveyor Control START를 발행한다(Control History에 OPERATOR_START)."""
        self._call("POST", self.ops_url + "/api/conveyor", {"command": "START"})


def summary(api):
    # 검사·불량 수는 Operations가 DB 요약을 주기적으로 갱신해 늦으므로 출력하지 않는다.
    pdm = api.snapshot().get("pdm") or {}
    return "PdM %s(HI %s)" % (pdm.get("state", "—"), pdm.get("health_index", "—"))


def wait_for(check, timeout, sleep, clock):
    end = clock() + timeout
    while clock() < end:
        if check():
            return True
        sleep(POLL_S)
    return check()


def run(api, say=print, sleep=time.sleep, clock=time.monotonic, speed=1.0, restart=True, warning_hold=None):
    """시나리오를 끝까지 진행한다. 실패하면 ScenarioError. 어떤 경우든 Fault Level을 0으로 돌려 놓는다.

    warning_hold: Fault Level 6 유지 초(기본 80). 길수록 불량 검출 장면이 많아진다(불량 확률 약 17%).
    """
    try:
        if not wait_for(lambda: api.state().get("renderer_visible"), RENDERER_TIMEOUT_S, sleep, clock):
            raise ScenarioError("simulator 화면이 열려 있지 않아 제품이 투입되지 않습니다. simulator 주소를 브라우저에 띄우세요.")
        api.set_fault(0)
        if api.state().get("conveyor") != "RUNNING":
            api.start()
            if not wait_for(lambda: api.state().get("conveyor") == "RUNNING", START_TIMEOUT_S, sleep, clock):
                raise ScenarioError("라인이 RUNNING이 되지 않았습니다.")
        for n, (level, hold, title, note) in enumerate(STEPS, 1):
            api.set_fault(level)
            say("[%d/%d] Fault Level %d · %s — %s" % (n, len(STEPS) + 1, level, title, note))
            if hold is not None:
                if level == 6 and warning_hold is not None:
                    hold = warning_hold
                sleep(hold / speed)
                say("      %s" % summary(api))
        if not wait_for(lambda: api.state().get("conveyor") == "STOPPED", STOP_TIMEOUT_S, sleep, clock):
            raise ScenarioError("%.0f초 안에 Interlock 정지가 일어나지 않았습니다." % STOP_TIMEOUT_S)
        say("      Interlock STOP — 라인 정지. %s" % summary(api))
        api.set_fault(0)
        if not restart:
            say("[%d/%d] Fault Level 0 · 복구 — Dashboard START로 재가동하세요." % (len(STEPS) + 1, len(STEPS) + 1))
            return
        sleep(3 / speed)
        api.start()
        if not wait_for(lambda: api.state().get("conveyor") == "RUNNING", START_TIMEOUT_S, sleep, clock):
            raise ScenarioError("재가동 START 뒤 라인이 RUNNING이 되지 않았습니다.")
        say("[%d/%d] Fault Level 0 · 복구 — 운영자 START로 재가동, PdM이 곧 NORMAL로 돌아옵니다." % (len(STEPS) + 1, len(STEPS) + 1))
    finally:
        try:
            api.set_fault(0)
        except OSError:
            pass

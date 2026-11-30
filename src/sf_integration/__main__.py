"""python -m sf_integration <명령> (docs/spec/03-harness.md 2절).

종료 코드: 성공 0, 판정 실패 1, 준비 오류(조합·포트·도구) 2.
"""

import argparse
import os
import sys

from sf_integration import composition, demo_scenario, probes, report, stack, static
from sf_integration import run as run_mod

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_PREP = 2


def cmd_candidate(args, run=composition.run_command):
    try:
        config = composition.load_shared_config()
        comp = composition.candidate(config, run=run)
    except composition.CompositionError as exc:
        print("candidate: %s" % exc, file=sys.stderr)
        return EXIT_PREP
    path = composition.write(comp, args.out)
    for c in comp["components"]:
        print("%s %s" % (c["name"], c["revision"]))
    print("wrote %s" % path)
    return EXIT_OK


def cmd_check_static(args, run=static.run_process):
    checks = static.check_static(".", run=run)
    for c in checks:
        print("%s %s: %s" % (c.id, "pass" if c.passed else "FAIL", c.detail))
    failed = [c.id for c in checks if not c.passed]
    if failed:
        print("check-static failed: %s" % ", ".join(failed), file=sys.stderr)
        return EXIT_FAIL
    return EXIT_OK


def cmd_record(args, run=report.run_process):
    ok, out = report.record(".", args.result_json, run=run)
    if not ok:
        for reason in out:
            print("record: %s" % reason, file=sys.stderr)
        return EXIT_FAIL
    for path in out:
        print("wrote %s" % path)
    print("fill the placeholders (연관 Shared Issue, 실패 시 복구) in VALIDATION.md before make static")
    return EXIT_OK


def load_composition(path):
    """조합 파일을 읽고 R-1~R-3을 확인한다. 실패하면 CompositionError(준비 오류)."""
    comp = composition.load(path)
    reasons = composition.validate(comp, composition.load_shared_config())
    if reasons:
        raise composition.CompositionError("%s is invalid: %s" % (path, "; ".join(reasons)))
    return comp


def _fetch(args, run):
    comp = load_composition(args.composition)
    env = stack.fetch(os.getcwd(), comp, run=run, log=print)
    print("wrote %s" % os.path.relpath(env))
    return comp


def cmd_fetch(args, run=stack.run_process):
    try:
        _fetch(args, run)
    except composition.CompositionError as exc:
        print("fetch: %s" % exc, file=sys.stderr)
        return EXIT_PREP
    except stack.StackError as exc:
        print("fetch: %s" % exc, file=sys.stderr)
        return EXIT_FAIL
    return EXIT_OK


def cmd_build(args, run=stack.run_process):
    try:
        _fetch(args, run)
        stack.build(os.getcwd(), stack.E2E["project"], stack.E2E["ports"], run=run)
    except composition.CompositionError as exc:
        print("build: %s" % exc, file=sys.stderr)
        return EXIT_PREP
    except stack.StackError as exc:
        print("build: %s" % exc, file=sys.stderr)
        return EXIT_FAIL
    return EXIT_OK


DEMO_URLS = ("http://localhost:%d" % stack.DEMO["ports"]["FSIM_HOST_PORT"],
             "http://localhost:%d" % stack.DEMO["ports"]["FOPS_HOST_PORT"])
DEMO_OPS = "http://127.0.0.1:%d" % stack.DEMO["ports"]["FOPS_HOST_PORT"]


def cmd_demo_up(args, run=stack.run_process, wait_readyz=probes.wait_readyz):
    """fetch·build → smart-factory up --wait 180 → /readyz 200(60초) → 두 주소 (01-stack.md 7절)."""
    root, demo = os.getcwd(), stack.DEMO
    try:
        _fetch(args, run)
        stack.build(root, demo["project"], demo["ports"], run=run)
        stack.up(root, demo["project"], demo["ports"], run=run)
    except composition.CompositionError as exc:
        print("demo-up: %s" % exc, file=sys.stderr)
        return EXIT_PREP
    except stack.StackError as exc:
        print("demo-up: %s (make demo-down으로 정리)" % exc, file=sys.stderr)
        return EXIT_FAIL
    res = wait_readyz(DEMO_OPS)
    if res.status != 200:
        print("demo-up: factory-operations /readyz did not return 200 within %.0f s (last: %s %s) (make demo-down으로 정리)"
              % (probes.READY_TIMEOUT_S, res.status or res.error, res.text[:200]), file=sys.stderr)
        return EXIT_FAIL
    print("factory-simulator  %s" % DEMO_URLS[0])
    print("factory-operations %s" % DEMO_URLS[1])
    return EXIT_OK


def cmd_demo_down(args, run=stack.run_process):
    try:
        stack.down(os.getcwd(), stack.DEMO["project"], stack.DEMO["ports"], run=run)
    except stack.StackError as exc:
        print("demo-down: %s" % exc, file=sys.stderr)
        return EXIT_FAIL
    return EXIT_OK


def cmd_demo_watch(args, run=stack.run_process):
    """시연 스택의 Line Status·Alarm Event·Conveyor Control을 터미널에 출력한다(Ctrl-C로 끝)."""
    try:
        proc = run(stack.demo_watch_args(os.getcwd()), env=stack.compose_env(stack.DEMO["ports"]), capture=False)
    except KeyboardInterrupt:
        return EXIT_OK
    if proc.returncode not in (0, 130):
        print("demo-watch: exit %d (make demo-up 뒤에 실행한다)" % proc.returncode, file=sys.stderr)
        return EXIT_FAIL
    return EXIT_OK


def cmd_demo_scenario(args, api=None):
    """시연 흐름(00-overview.md 3절)을 Fault Level 조작부터 재가동까지 자동으로 진행한다."""
    api = api or demo_scenario.Api(args.sim, args.ops)
    try:
        demo_scenario.run(api, speed=args.speed, restart=not args.no_restart, warning_hold=args.warning_hold)
    except KeyboardInterrupt:
        print("demo-scenario: 중단 (Fault Level 0으로 돌림)", file=sys.stderr)
        return EXIT_FAIL
    except (demo_scenario.ScenarioError, OSError) as exc:
        print("demo-scenario: %s" % exc, file=sys.stderr)
        return EXIT_FAIL
    return EXIT_OK


def cmd_run(args):
    """검증 실행 (03-harness.md 4절). 종료 코드: 통과 0, 판정 실패 1, 준비 오류 2."""
    return run_mod.Runner(os.getcwd(), args.mode, args.composition, keep=args.keep).execute()


def build_parser():
    parser = argparse.ArgumentParser(prog="python -m sf_integration")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("candidate", help="네 Component main의 현재 commit으로 후보 조합을 쓴다")
    p.add_argument("--out", default=str(composition.DEFAULT_CANDIDATE))
    p.set_defaults(func=cmd_candidate)
    p = sub.add_parser("check-static", help="정적 검사 S-1~S-5 (02-composition.md 7절)")
    p.set_defaults(func=cmd_check_static)
    p = sub.add_parser("record", help="통과한 full 결과 파일을 validation/과 VALIDATION.md에 기록한다 (02-composition.md 5절)")
    p.add_argument("result_json")
    p.set_defaults(func=cmd_record)
    for name, func, text in (("fetch", cmd_fetch, "조합의 commit으로 .work/src/에 checkout하고 .work/composition.env를 쓴다"),
                             ("build", cmd_build, "fetch 후 docker compose build (프로젝트 sf-e2e)"),
                             ("demo-up", cmd_demo_up, "시연 스택(smart-factory)을 빌드·기동하고 두 주소를 출력한다")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--composition", default="COMPOSITION.json")
        p.set_defaults(func=func)
    p = sub.add_parser("run", help="검증 실행: sf-e2e 스택을 띄워 준비·구간·수집을 판정하고 결과 파일을 쓴다")
    p.add_argument("--mode", choices=run_mod.MODES, required=True)
    p.add_argument("--composition", default="COMPOSITION.json")
    p.add_argument("--keep", action="store_true", help="끝나도 스택을 내리지 않는다(디버깅용)")
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("demo-down", help="시연 스택을 내리고 볼륨을 지운다")
    p.set_defaults(func=cmd_demo_down)
    p = sub.add_parser("demo-watch", help="시연 스택의 Line Status·Alarm Event·Conveyor Control을 출력한다")
    p.set_defaults(func=cmd_demo_watch)
    p = sub.add_parser("demo-scenario", help="Fault Level 0→3→6→9 시연 흐름과 재가동을 자동으로 진행한다")
    p.add_argument("--sim", default=DEMO_URLS[0], help="simulator 주소")
    p.add_argument("--ops", default=DEMO_OPS, help="Operations 주소")
    p.add_argument("--speed", type=float, default=1.0, help="유지 시간을 이 배수만큼 줄인다(리허설용)")
    p.add_argument("--no-restart", action="store_true", help="정지 뒤 재가동은 Dashboard START로 직접 한다")
    p.add_argument("--warning-hold", type=float, default=None, help="Fault Level 6 유지 초(기본 80). 불량 검출 장면을 늘릴 때")
    p.set_defaults(func=cmd_demo_scenario)
    return parser


def main(argv=None):
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        # argparse 사용법 오류(2)는 준비 오류와 같은 코드다. --help(0)는 그대로 둔다.
        return exc.code if isinstance(exc.code, int) else EXIT_PREP
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

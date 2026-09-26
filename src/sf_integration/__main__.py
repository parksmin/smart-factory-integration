"""python -m sf_integration <명령> (docs/spec/03-harness.md 2절).

종료 코드: 성공 0, 판정 실패 1, 준비 오류(조합·포트·도구) 2.
"""

import argparse
import sys

from sf_integration import composition, report, static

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

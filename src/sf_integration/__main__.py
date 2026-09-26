"""python -m sf_integration <명령> (docs/spec/03-harness.md 2절).

종료 코드: 성공 0, 판정 실패 1, 준비 오류(조합·포트·도구) 2.
"""

import argparse
import sys

from sf_integration import composition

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


def build_parser():
    parser = argparse.ArgumentParser(prog="python -m sf_integration")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("candidate", help="네 Component main의 현재 commit으로 후보 조합을 쓴다")
    p.add_argument("--out", default=str(composition.DEFAULT_CANDIDATE))
    p.set_defaults(func=cmd_candidate)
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

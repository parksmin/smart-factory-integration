# 03 검증 도구 계획 (M1 INT-2, M3 INT-5B)

> 목적: INT-2(검증 도구 골격)와 INT-5B(`run` 실행 순서와 `e2e-functional`)의 PLAN 정의와 단계 개요. 판정 함수는 `04-contract.md`(INT-4), `05-scenarios.md`(INT-5A), `06-verification.md`(INT-6A)가 만든다.
> 읽어야 할 때: INT-2·INT-5B를 실행하거나 등록할 때, 모듈을 어느 task가 만드는지 볼 때. 같이 읽을 spec: `docs/spec/03-harness.md`.

## 1. 요약

| task | 선행 | 착수 조건 | size | 내용 |
|---|---|---|---|---|
| INT-2 | INT-1 | 없음 | M | `pyproject.toml`, `requirements*.txt`, `Makefile`(venv, test, candidate), `.gitignore`, `__main__`, `timefmt`, `composition`(R-1~R-4, `candidate`, `composition.env`), `Check` 타입, verify `unit` |
| INT-5B | INT-3B, INT-6A | INT-3B 조건 + operations OPS-10 merge, 조율 agent 실행 허가 | M | `run` 1~13단계(모드 `functional`), 관찰기 연결, 준비 R-1~R-7, 구간 A~D 실행, 수집, 결과 파일, `make e2e-functional` |

모듈을 만드는 task(spec 03 3절 구조):

| 모듈 | task |
|---|---|
| `__init__.py`, `__main__.py`, `timefmt.py`, `composition.py`, `report.py`의 `Check` | INT-2 |
| `stack.py`(compose 명령 생성기, 포트 확인), `static.py`, `contract.py`의 `CONTRACT_REF` | INT-3A |
| `contract.py`(K-01~K-13), `jpeg.py`, `observer.py` | INT-4 |
| `probes.py`, `scenarios.py`(판정 함수) | INT-5A |
| `perf.py`, `report.py`(결과 파일, VALIDATION 절, `record`) | INT-6A |
| `stack.py`(fetch, build, up, down, logs, 이미지·digest), `demo-*` 명령 | INT-3B |
| `run.py`(`run` 실행 순서, 구간 A~D 실행, 수집), `__main__`의 `run` | INT-5B |
| `run.py`의 구간 E, `run --mode full` | INT-6B |

- `candidate`는 spec 00 6절 표에서 INT-3 명령이지만 `composition.py`에 있고 스택이 필요 없어 INT-2로 옮겼다(D-27). R-3(`shared_contract.revision == contract_ref`)을 쓰므로 INT-1 뒤다.
- `Check(id, name, passed, detail, measured)`는 여러 모듈이 쓰므로 INT-2가 `report.py`에 먼저 둔다. `report.py`의 나머지는 INT-6A가 채운다.

## 2. task

### INT-2 검증 도구 골격

```yaml
  - id: INT-2
    milestone: M1
    type: feature
    title: 검증 도구 골격, 조합 읽기·검증·후보 조합, make test
    why: 모든 검사와 명령이 같은 venv·패키지·시각 함수·조합 검증 위에서 돌아야 하고, 판정 로직을 Docker 없이 단위 테스트할 기반이 필요하다 (C-01, spec 03 1~3절, 02 1~3절, D-06·D-07)
    depends_on: [INT-1]
    scope: [src/**, tests/**, pyproject.toml, requirements.txt, requirements-dev.txt, Makefile, .gitignore, agent/config.yaml, docs/spec/02-composition.md, docs/spec/03-harness.md, docs/spec/DECISIONS.md]
    acceptance:
      - id: A1
        text: make test가 Python 3.12 venv를 만들고 단위 테스트를 통과한다
        check: {type: command, run: "make test"}
      - id: A2
        text: timefmt(CONVENTIONS 정규식 통과·거부, parse_ms·iso_ms 왕복)와 composition(올바른 예 통과, R-1~R-3 위반별 실패 이유, composition.env 네 줄, 주입한 gh 응답으로 쓴 candidate) 테스트가 있고 통과한다 (spec 06 2절)
        check:
          type: command
          run: |
            .venv/bin/python -m pytest -q tests/test_timefmt.py::test_timestamp_pattern tests/test_timefmt.py::test_parse_and_format_roundtrip tests/test_composition.py::test_valid_composition_passes tests/test_composition.py::test_rule_violations_fail tests/test_composition.py::test_composition_env_lines tests/test_composition.py::test_candidate_from_injected_gh
      - id: A3
        text: make candidate가 네 Component main의 현재 commit과 SHARED_CONFIG.json의 계약으로 spec 02 1절 형식의 .work/composition.candidate.json을 쓴다
        check:
          type: command
          run: |
            make candidate || exit 1
            jq -e --arg ref "$(jq -r .contract_ref SHARED_CONFIG.json)" '
              (keys_unsorted == ["shared_contract", "components"])
              and .shared_contract == {"repository": "dltndn-personal-project/smart-factory-shared-repository", "revision": $ref}
              and ([.components[].name] == ["factory-simulator", "predictive-maintenance", "vision-inspection", "factory-operations"])
              and ([.components[].repository] == ["dltndn-personal-project/smart-factory-simulator", "dltndn-personal-project/smart-factory-pdm", "dltndn-personal-project/smart-factory-vision-inspection", "dltndn-personal-project/smart-factory-operations"])
              and all(.components[]; (keys_unsorted == ["name", "repository", "revision"]) and (.revision | test("^[0-9a-f]{40}$")))' .work/composition.candidate.json
      - id: A4
        text: 의존 파일과 pytest 설정이 spec 03 2절과 같다 (직접 의존만 == 고정, runtime은 paho-mqtt 하나)
        check:
          type: command
          run: |
            test "$(grep -v '^[[:space:]]*$' requirements.txt)" = 'paho-mqtt==2.1.0' || exit 1
            grep -qxF -- '-r requirements.txt' requirements-dev.txt && grep -qxF 'pytest==9.1.1' requirements-dev.txt || exit 1
            grep -qF 'pythonpath = ["src"]' pyproject.toml && grep -qF 'testpaths = ["tests"]' pyproject.toml && grep -qF 'addopts = "--strict-markers"' pyproject.toml
      - id: A5
        text: .gitignore에 spec 03 2절 항목이 있고 .work/와 .venv/가 git에 들어가지 않는다
        check:
          type: command
          run: |
            for p in .venv/ '**/__pycache__/' .pytest_cache/ .work/ .env; do grep -qxF "$p" .gitignore || { echo "missing $p"; exit 1; }; done
            test -z "$(git ls-files .work .venv)"
      - id: A6
        text: 테스트가 건너뛰기로 통과하지 않는다 (spec 06 1절, pytest skip 금지)
        check: {type: command, run: "! grep -rnE 'pytest\\.skip|mark\\.skip|skipif|importorskip' tests"}
      - id: A7
        text: agent/config.yaml verify에 spec 06 4절의 unit 명령이 그대로 있다
        check: {type: command, run: "python3 -c \"import sys, yaml; v = yaml.safe_load(open('agent/config.yaml'))['verify']; sys.exit(0 if {'name': 'unit', 'run': 'make test'} in v else 1)\""}
    size: M
```

단계 개요:
1. `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, `.gitignore`, `Makefile`(`venv`, `test`, 모든 대상 `.PHONY`, GNU Make 3.81 문법, spec 03 2절 표 그대로). → A4, A5
2. `timefmt.py`(정규식, `parse_ms`, `iso_ms`, 밀리초 미만 버림)와 `tests/test_timefmt.py`. → A2
3. `composition.py`: 읽기, R-1~R-4 검증(위반마다 이유), 저장소 이름 표, `composition.env` 작성(네 줄 `<NAME>_REV=<40자리>`), JSON 쓰기 형식(2칸, 키 순서, 끝 줄바꿈). `tests/test_composition.py`. → A2
4. `candidate`: `gh api repos/<repository>/commits/main --jq .sha`를 주입 가능한 실행 함수로 부른다(인자 목록, shell 문자열 없음). `__main__.py` argparse(`candidate [--out PATH]`, 종료 코드 0/1/2 규칙), `Makefile` `candidate`. → A2, A3
5. `report.py`에 `Check` dataclass만 둔다. `src/sf_integration/__init__.py`. → A1
6. `make test`를 새 venv에서 실행해 통과를 확인하고 `agent/config.yaml` verify에 `unit`을 추가한다 → `validate.py --remote`. → A1, A6, A7

읽을 spec: 03 1~3절, 02 1~3절, 06 1·2·4절, `DECISIONS.md` D-06·D-07·D-25.

### INT-5B `run`과 `e2e-functional`

```yaml
  - id: INT-5B
    milestone: M3
    type: feature
    title: run 실행 순서(준비, 구간 A~D, 수집, 결과 파일)와 make e2e-functional
    why: 고정 commit으로 빌드한 스택에서 준비·계약·E2E-1~3·P-1~P-3을 한 번의 실행으로 자동 판정하고 결과 파일을 남겨야 조합을 검증할 수 있다 (C-02, C-03, C-04, spec 03 4·6·7절, 05 1~6절, D-12·D-14·D-26)
    depends_on: [INT-3B, INT-6A]
    scope: [src/**, tests/**, Makefile, docs/spec/03-harness.md, docs/spec/05-scenarios.md, docs/spec/DECISIONS.md]
    acceptance:
      - id: A1
        text: 네 Component main의 후보 조합으로 make e2e-functional이 종료 코드 0으로 끝난다 (준비, 구간 A~D의 모든 검사 통과)
        check: {type: command, run: "make candidate && make e2e-functional COMPOSITION=.work/composition.candidate.json"}
      - id: A2
        text: 가장 최근 결과 파일이 mode functional·result pass·aborted null·contract_ref cb6dc3c이고, R-1~R-7, K-01~K-13, E1.1~E1.5, E2.1~E2.8, E3.1~E3.13, P-1~P-3이 모두 통과로 있으며, 실행 폴더에 여섯 서비스 로그가 있다
        check:
          type: command
          run: |
            python3 - <<'PY'
            import glob, json, os, sys
            runs = sorted(glob.glob(".work/runs/*/result.json"))
            if not runs:
                sys.exit("no result.json")
            r = json.load(open(runs[-1]))
            ids = {c["id"] for c in r["checks"]}
            need = {"K-%02d" % i for i in range(1, 14)} | {"R-%d" % i for i in range(1, 8)} | {"E1.%d" % i for i in range(1, 6)} | {"E2.%d" % i for i in range(1, 9)} | {"E3.%d" % i for i in range(1, 14)} | {"P-1", "P-2", "P-3"}
            d = os.path.dirname(runs[-1])
            logs = [s + ".log" for s in ("mosquitto", "db", "factory-simulator", "predictive-maintenance", "vision-inspection", "factory-operations")]
            ok = (r["mode"] == "functional" and r["result"] == "pass" and r["aborted"] is None
                  and r["contract_ref"] == "cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8"
                  and need <= ids and all(c["passed"] for c in r["checks"])
                  and all(os.path.isfile(os.path.join(d, x)) for x in logs))
            print(runs[-1], r["result"], "missing:", sorted(need - ids))
            sys.exit(0 if ok else 1)
            PY
      - id: A3
        text: 검증 포트 21883·28000·28080 중 하나라도 다른 프로세스가 쓰고 있으면 run이 아무것도 띄우지 않고 종료 코드 2로 끝나고 그 포트를 출력에 적는다 (spec 03 4절 2단계, 세 포트 각각)
        check:
          type: command
          run: |
            make candidate >/dev/null || exit 1
            d=$(mktemp -d) || exit 1
            for port in 21883 28000 28080; do
              python3 -c "import socket, sys, time; s = socket.socket(); s.bind(('127.0.0.1', int(sys.argv[1]))); s.listen(); open(sys.argv[2], 'w').close(); time.sleep(120)" "$port" "$d/ready-$port" &
              pid=$!
              for i in 1 2 3 4 5 6 7 8 9 10; do [ -f "$d/ready-$port" ] && break; sleep 0.5; done
              [ -f "$d/ready-$port" ] || { kill "$pid"; echo "could not bind $port"; exit 1; }
              PYTHONPATH=src .venv/bin/python -m sf_integration run --mode functional --composition .work/composition.candidate.json > "$d/out-$port" 2>&1
              rc=$?
              kill "$pid"
              echo "port $port exit code: $rc"
              [ "$rc" -eq 2 ] && grep -q "$port" "$d/out-$port" || { cat "$d/out-$port"; exit 1; }
              left=$(docker ps -aq --filter label=com.docker.compose.project=sf-e2e) || exit 1
              test -z "$left" || exit 1
            done
      - id: A4
        text: 실행이 끝나면 sf-e2e 프로젝트의 컨테이너와 볼륨이 남지 않는다 (down -v)
        check:
          type: command
          run: |
            c=$(docker ps -aq --filter label=com.docker.compose.project=sf-e2e) || exit 1
            v=$(docker volume ls -q --filter label=com.docker.compose.project=sf-e2e) || exit 1
            test -z "$c" && test -z "$v"
      - id: A5
        text: 실행 순서 단위 테스트가 통과한다 (주입한 stack·관찰기로 예외에도 down -v, 중단 시 result fail·aborted 기록, 실패한 단계 뒤 구간 미실행)
        check: {type: command, run: ".venv/bin/python -m pytest -q tests/test_run.py::test_teardown_always_runs tests/test_run.py::test_abort_writes_failed_result tests/test_run.py::test_stops_after_failed_phase"}
      - id: A6
        text: 검증 도구가 MQTT로 발행하지 않고 테스트에 건너뛰기가 없다 (spec AGREEMENTS I-06, 06 1절)
        check: {type: command, run: "! grep -rnE '\\.publish\\(' src/sf_integration && ! grep -rnE 'pytest\\.skip|mark\\.skip|skipif|importorskip' tests"}
    size: M
```

단계 개요(8개 이하. 컨테이너 로그·이미지 ID·Infra digest·`docker stats` 조회는 INT-3B `stack.py`, PdM `latency_report` 파이프와 재조회는 INT-5A `probes.py`, 결과 파일·P 계산은 INT-6A가 이미 만든 것을 조립만 한다):
1. `run` 뼈대(spec 03 4절 1·2·13단계): `run_id`, `.work/runs/<run_id>/`, 조합 읽기·검증, `.work/composition.env`를 조합으로 먼저 쓴 뒤 `sf-e2e` `down -v`(env 파일 없이는 compose가 `*_REV`에서 실패한다), 세 포트 확인(사용 중인 포트를 출력), 종료 코드 0/1/2, `finally`의 `down -v`, 예외·Ctrl-C 시 `aborted`. `tests/test_run.py`(stack·관찰기·시계 주입). → A3, A5
2. 준비(3~8단계): fetch·build(R-1), `up --wait`(R-2), 관찰기 연결·SUBACK 10초, `/readyz`(R-3), `/healthz` `commit`(R-4), 안정 상태(R-5), 실행 이미지(R-6), 관찰기 끊김(R-7), 스냅숏 폴러 시작.
3. 구간 A·B 실행: `probes`로 자극·조회, INT-5A 판정 함수로 판정. 실패한 단계 뒤 구간은 "실행 안 됨(앞 단계 실패)"(D-26). → A5
4. 구간 C·D 실행(같은 방식). → A5
5. 수집과 결과(10~12단계): retained 확인(K-13), K 검사 전체, P-1(`latency_report`)·P-2·P-3, 서비스 로그·이미지·digest·`docker stats`를 결과 파일(INT-6A `report.py`)로. 요약 출력, `Makefile` `e2e-functional`, `make test`. → A6
6. **멈추고 조율 agent에 알린다**(`README.md` 5절). 허가를 받으면 A1~A4를 실행한다. 실패는 결과 파일 `detail`로 원인을 나눈다: 검증 도구의 결함이면 고친다. 다른 Component의 동작이면 고치지 않고 멈춘다(stops `contract` 또는 `scope`, 재현 근거와 함께). 끝나면 조율 agent에 알린다. → A1~A4
7. 결과 파일의 준비 시간, 구간별 시간, P-1·P-3 최댓값, `docker stats`를 PR 본문에 적는다.

읽을 spec: 03 4~7절, 05 1~6절, 01 6·8절, 06 3절, `DECISIONS.md` D-12·D-14·D-26, `AGREEMENTS.md` I-01~I-04·I-06.

- 구현 중 결정(INT-5B): D-31. `down -v` 뒤 세 검증 포트가 `SO_REUSEADDR` 없이 bind될 때까지 최대 60초 기다리고, 넘으면 `warnings`에 적는다(spec 03 4절 13단계). 구간 실행은 계획의 `scenarios.py`가 아니라 새 모듈 `run.py`에 두었다(`scenarios.py`는 판정 함수만).

- 판정 제한 시간·허용 범위를 바꿔야 통과한다면 멈춘다(acceptance를 약하게 바꾸지 않는다). 판정 기준 변경은 spec 변경 PR로 조율 agent가 정한다.
- 관찰기 콜백의 센서 검사 시간(1 ms 이하, spec 03 6절)을 결과 파일 `warnings`나 PR 본문에 적는다.

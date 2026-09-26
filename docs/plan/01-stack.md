# 01 시스템 스택 계획 (M1 INT-3A, M3 INT-3B)

> 목적: spec 00 6절의 INT-3을 스택 없이 끝나는 INT-3A(실행 정의, 정적 검사, CI)와 네 Component 이미지가 필요한 INT-3B(fetch·build·기동, 시연 스택)로 나눈 PLAN 정의와 단계 개요.
> 읽어야 할 때: INT-3A·INT-3B를 실행하거나 등록할 때. 같이 읽을 spec: `docs/spec/01-stack.md`, `docs/spec/02-composition.md` 7절.

## 1. 요약

| task | 선행 | 착수 조건 | size | 내용 |
|---|---|---|---|---|
| INT-3A | INT-2 | 없음 | M | `compose.yaml`, `docker/mosquitto.conf`, `.env.example`, `stack.py` compose 명령 생성기·포트 확인, `static.py` S-1~S-5, `contract.py` `CONTRACT_REF`, `make static`, `.github/workflows/integration-static.yml`, verify `static` |
| INT-3B | INT-3A | PdM RUN-1, operations OPS-9A merge, 조율 agent 실행 허가 | M | `stack.py` fetch·build·up·down·logs·이미지 조회, `fetch`·`build`·`demo-up`·`demo-down`·`demo-watch` 명령과 `Makefile` 대상, 후보 조합으로 시연 스택 기동 |

- INT-3A는 Docker CLI(Compose v2)만 쓰고 컨테이너를 띄우지 않는다(`docker compose config`). 빌드 context 폴더가 없어도 변수만 있으면 통과한다(spec 01 2절, 2026-09-27 확인).
- INT-3A의 PR부터 CI `Integration Static / static`이 돈다. 그 뒤 모든 PR의 merge 조건이다(`README.md` 6절).
- INT-3B는 이 저장소에서 처음으로 이미지를 빌드하고 스택을 띄운다. 첫 빌드(네 이미지, 인터넷)는 10분 이상 걸릴 수 있다. 이 빌드가 Docker 캐시를 만들어 뒤 task(INT-5B~INT-8)의 시간을 줄인다.
- `fetch`는 각 저장소를 GitHub에서 `.work/src/<name>/`로 clone한다. 작업 공간의 인접 폴더(`../factory-simulator` 등)를 읽거나 그 작업 트리를 바꾸지 않는다(조율 결정 C-24).

## 2. task

### INT-3A 실행 정의, 정적 검사, CI

```yaml
  - id: INT-3A
    milestone: M1
    type: feature
    title: 시스템 compose 정의, 정적 검사 check-static, CI 워크플로
    why: 시연과 검증이 같은 실행 정의를 쓰고, 그 정의가 Component 실행 조건과 K-12 조건을 지키는지, 조합·계약·기록이 서로 맞는지를 스택 없이 모든 PR에서 확인해야 한다 (C-01, C-06, spec 01 1~3·6절, 02 7절, 06 5절, D-09·D-11·D-19)
    depends_on: [INT-2]
    scope: [compose.yaml, docker/**, .env.example, src/**, tests/**, Makefile, .github/workflows/integration-static.yml, agent/config.yaml, docs/spec/01-stack.md, docs/spec/02-composition.md, docs/spec/DECISIONS.md]
    acceptance:
      - id: A1
        text: make static이 통과한다 (S-1 contract_ref와 CONTRACT_REF 일치, S-2 compose 해석, S-3 서비스별 환경 변수·마운트·포트. COMPOSITION.json이 없으므로 S-4·S-5는 해당 없음으로 통과)
        check: {type: command, run: "make static"}
      - id: A2
        text: 정적 검사와 compose 명령 생성기 단위 테스트가 통과한다 (S-1 불일치, S-3 위반 네 가지, S-5 결과 파일 없음·자리표시가 실패, compose 인자 순서, 포트 사용 중 확인)
        check: {type: command, run: ".venv/bin/python -m pytest -q tests/test_static.py::test_contract_ref_mismatch_fails tests/test_static.py::test_runtime_definition_violations_fail tests/test_static.py::test_validation_record_checks tests/test_stack.py::test_compose_argument_order tests/test_stack.py::test_port_in_use_detected"}
      - id: A3
        text: 환경 변수 없이 해석한 compose 구성이 프로젝트 smart-factory, 서비스 여섯 개, 호스트 포트 127.0.0.1의 1883(mosquitto)·8000(factory-simulator)·8080(factory-operations)만 연다 (spec 01 1·2·6절)
        check:
          type: command
          run: |
            z=0000000000000000000000000000000000000000
            f=$(mktemp) || exit 1
            printf 'FACTORY_SIMULATOR_REV=%s\nPREDICTIVE_MAINTENANCE_REV=%s\nVISION_INSPECTION_REV=%s\nFACTORY_OPERATIONS_REV=%s\n' $z $z $z $z > "$f"
            env -u MQTT_HOST_PORT -u FSIM_HOST_PORT -u FOPS_HOST_PORT docker compose -f compose.yaml --env-file "$f" config --format json > "$f.json" || exit 1
            python3 - "$f.json" <<'PY'
            import json, sys
            d = json.load(open(sys.argv[1]))
            s = d["services"]
            ports = {k: sorted((p.get("host_ip"), str(p.get("published")), p.get("target")) for p in v.get("ports", [])) for k, v in s.items()}
            print(d["name"], ports)
            ok = d["name"] == "smart-factory" and ports == {"mosquitto": [("127.0.0.1", "1883", 1883)], "db": [], "factory-simulator": [("127.0.0.1", "8000", 8000)], "predictive-maintenance": [], "vision-inspection": [], "factory-operations": [("127.0.0.1", "8080", 8080)]}
            sys.exit(0 if ok else 1)
            PY
      - id: A4
        text: '*_REV 변수가 없으면 compose 해석이 실패한다 (.work/composition.env 없이 스택을 띄우지 못한다, spec 01 2절)'
        check: {type: command, run: "docker compose version >/dev/null && ! env -u FACTORY_SIMULATOR_REV -u PREDICTIVE_MAINTENANCE_REV -u VISION_INSPECTION_REV -u FACTORY_OPERATIONS_REV docker compose -f compose.yaml --env-file /dev/null config -q"}
      - id: A5
        text: docker/mosquitto.conf가 spec 01 3절 네 줄과 같고, .env.example이 DB 계정 변수 세 개를 설명한다
        check:
          type: command
          run: |
            printf 'listener 1883\nallow_anonymous true\npersistence false\nlog_dest stdout\n' | cmp - docker/mosquitto.conf || exit 1
            for v in DB_USER DB_PASSWORD DB_NAME; do grep -qE "^#? ?$v=" .env.example || { echo "missing $v"; exit 1; }; done
      - id: A6
        text: CI 워크플로가 spec 06 5절대로 Integration Static / static 작업에서 fetch-depth 0 checkout, Python 3.12, make test, make static을 실행한다
        check:
          type: command
          run: |
            python3 - <<'PY'
            import sys, yaml
            w = yaml.safe_load(open(".github/workflows/integration-static.yml"))
            on = w.get("on", w.get(True))
            steps = w["jobs"]["static"]["steps"]
            runs = [s.get("run") for s in steps]
            ok = (w["name"] == "Integration Static" and "pull_request" in on and on["push"]["branches"] == ["main"]
                  and any(s.get("uses", "").startswith("actions/checkout@") and s.get("with", {}).get("fetch-depth") == 0 for s in steps)
                  and any(s.get("uses", "").startswith("actions/setup-python@") and str(s.get("with", {}).get("python-version")) == "3.12" for s in steps)
                  and runs.index("make test") < runs.index("make static"))
            sys.exit(0 if ok else 1)
            PY
      - id: A7
        text: agent/config.yaml verify에 spec 06 4절의 static 명령이 그대로 있다
        check: {type: command, run: "python3 -c \"import sys, yaml; v = yaml.safe_load(open('agent/config.yaml'))['verify']; sys.exit(0 if {'name': 'static', 'run': 'make static'} in v else 1)\""}
    size: M
```

단계 개요:
1. `compose.yaml`(spec 01 2절 전문 그대로), `docker/mosquitto.conf`(3절), `.env.example`(`DB_USER`·`DB_PASSWORD`·`DB_NAME` 주석과 기본값, 포트 변수는 도구가 준다는 설명). → A3, A4, A5
2. `stack.py`의 compose 명령 생성기(spec 01 6절 형식, `.env`가 있을 때만 `--env-file .env`, 포트는 프로세스 환경)와 포트 확인(`127.0.0.1` TCP 연결 거부 = 비어 있음). `tests/test_stack.py`(실행 함수 주입). → A2
3. `contract.py`에 `CONTRACT_REF` 상수만. `static.py` S-1~S-4(docker 호출은 주입, S-2는 임시 env 파일, S-3은 `config --format json`의 서비스별 환경 변수 이름·볼륨·`read_only`·`host_ip`). → A1, A2
4. S-5(`validation/*.json`, `git diff --quiet <integration_commit> HEAD -- <판정 파일>`과 작업 트리 변경, `VALIDATION.md` 첫 절·자리표시). `record`(INT-6A)가 같은 판정 파일 목록을 쓰도록 목록을 한 곳(상수)에 둔다. `tests/test_static.py`(임시 폴더, 합성 JSON). → A2
5. `__main__`의 `check-static`, `Makefile` `static`. 실패한 항목을 모두 출력한 뒤 종료 코드 1. → A1
6. `.github/workflows/integration-static.yml`(spec 06 5절 전문). `validate-component.yml`은 건드리지 않는다. → A6
7. `make static`을 실행해 통과를 확인하고 `agent/config.yaml` verify에 `static`을 추가한다 → `validate.py --remote`. PR에서 CI 두 작업(`Validate Component / validate`, `Integration Static / static`)이 통과하는지 본다. → A7

읽을 spec: 01 1~3·6절, 02 1·5·7절, 04 2절 K-12, 06 1·4·5절, `DECISIONS.md` D-09·D-11·D-19.

### INT-3B fetch·build와 시연 스택

```yaml
  - id: INT-3B
    milestone: M3
    type: feature
    title: 고정 commit fetch·build, 스택 기동·정리, 시연 명령 demo-up·demo-down·demo-watch
    why: 조합의 commit으로 각 저장소를 checkout해 이 맥에서 빌드하고 같은 compose.yaml로 시연 스택을 띄우고 내려야 E2E와 시연이 가능하다 (C-02 사전 확인, spec 01 4·5·7절, 02 2절, D-08·D-10)
    depends_on: [INT-3A]
    scope: [src/**, tests/**, Makefile, compose.yaml, docker/**, docs/spec/01-stack.md, docs/spec/DECISIONS.md]
    acceptance:
      - id: A1
        text: fetch·build·demo 명령 단위 테스트가 통과한다 (git·gh credential helper 인자, main 조상이 아닌 revision 거부, Dockerfile·db/schema.sql 없으면 실패, build·demo-watch compose 인자)
        check: {type: command, run: ".venv/bin/python -m pytest -q tests/test_stack.py::test_fetch_commands tests/test_stack.py::test_fetch_rejects_revision_not_on_main tests/test_stack.py::test_fetch_requires_dockerfile_and_schema tests/test_stack.py::test_build_command tests/test_stack.py::test_demo_watch_command"}
      - id: A2
        text: 후보 조합으로 make fetch가 네 저장소를 .work/src/<name>/에 그 revision으로 checkout하고, .work/composition.env 네 줄이 조합의 revision이며, 각 루트 Dockerfile과 factory-operations db/schema.sql이 있다
        check:
          type: command
          run: |
            make candidate >/dev/null && make fetch COMPOSITION=.work/composition.candidate.json || exit 1
            python3 - <<'PY'
            import json, os, subprocess, sys
            comp = json.load(open(".work/composition.candidate.json"))
            env = dict(line.split("=", 1) for line in open(".work/composition.env").read().split())
            ok = len(env) == 4 and os.path.isfile(".work/src/factory-operations/db/schema.sql")
            for c in comp["components"]:
                head = subprocess.run(["git", "-C", ".work/src/" + c["name"], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
                key = c["name"].upper().replace("-", "_") + "_REV"
                ok = ok and env.get(key) == c["revision"] == head and os.path.isfile(".work/src/%s/Dockerfile" % c["name"])
                print(c["name"], head[:12], env.get(key, "")[:12])
            sys.exit(0 if ok else 1)
            PY
      - id: A3
        text: 후보 조합으로 make demo-up이 빌드·기동(--wait 180초)·/readyz 200까지 끝내고 두 주소를 출력하며, 그때 simulator /healthz와 Operations /readyz가 200이고, make demo-down 뒤 smart-factory 프로젝트의 컨테이너가 남지 않는다
        check:
          type: command
          run: |
            make candidate >/dev/null || exit 1
            log=$(mktemp) || exit 1
            make demo-up COMPOSITION=.work/composition.candidate.json > "$log" 2>&1
            rc=$?
            cat "$log"
            if [ "$rc" -eq 0 ]; then
              grep -qF 'http://localhost:8000' "$log" && grep -qF 'http://localhost:8080' "$log" || rc=1
              curl -fsS --max-time 2 http://127.0.0.1:8000/healthz >/dev/null && curl -fsS --max-time 2 http://127.0.0.1:8080/readyz >/dev/null || rc=1
            fi
            make demo-down || rc=1
            left=$(docker ps -aq --filter label=com.docker.compose.project=smart-factory) || rc=1
            test -z "$left" || rc=1
            exit "$rc"
    size: M
```

단계 개요:
1. `stack.py` fetch(spec 01 5절: credential helper 인자, clone 또는 fetch, `checkout --force --detach`, `clean -ffdxq`, `rev-parse` 확인, `merge-base --is-ancestor <rev> origin/main`, `Dockerfile`·`db/schema.sql` 확인)와 `composition.env` 쓰기, build(`docker compose … build`). 모두 실행 함수 주입. `tests/test_stack.py`. → A1
2. up(`-d --wait --wait-timeout 180`), down(`-v`), 서비스 로그 저장, 컨테이너 이미지·ID, Infra 이미지 digest, `docker stats --no-stream` 조회 함수. 뒤 task(INT-5B)는 조립만 하도록 여기서 만든다(계획 Codex 리뷰 5번). → A1
3. `__main__`의 `fetch`, `build`, `demo-up`(fetch·build → `smart-factory` up → `/readyz` 200까지 60초 → 두 주소 출력), `demo-down`, `demo-watch`(spec 01 7절 명령), `Makefile` 대상. → A1
4. **멈추고 조율 agent에 알린다**(`README.md` 5절, 첫 빌드와 기본 포트 1883·8000·8080 사용). 허가를 받으면 A2·A3을 실행한다. 컨테이너가 뜨지 않으면 로그로 원인을 나눈다: integration 실행 정의의 문제는 고치고, 다른 Component의 문제는 고치지 않고 멈춘다. 끝나면 조율 agent에 알린다. → A2, A3
5. 첫 빌드 시간, 두 번째 빌드 시간(캐시), `up --wait` 시간, `docker stats --no-stream` 한 번을 PR 본문에 적는다(spec 01 8절의 첫 기록).

읽을 spec: 01 4·5·7·8절, 02 2·3절, 03 2절, `DECISIONS.md` D-08·D-10, `AGREEMENTS.md` I-01~I-04.

- 구현 중 결정(INT-3B): D-30. `.work/composition.env`가 없을 때의 `down -v`는 네 `*_REV`를 40자리 0으로 둔 `.work/composition.placeholder.env`를 넘긴다(spec 01 6절).

- `compose.yaml`은 spec 01 2절 전문이 기준이다. 기동 실패를 고치려고 서비스 값(환경 변수, 마운트, `ENTRYPOINT`)을 바꿔야 하면 그 값의 근거인 Component AGREEMENTS와 다른 것이므로 멈춘다(stops `contract`).

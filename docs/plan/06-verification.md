# 06 검증 계획 (M2 INT-6A, M3 INT-6B, M4 INT-8, M5 HUM-1)

> 목적: verify 명령을 어느 task가 언제 넣는지와 그 비용, acceptance 명령의 규칙, 성능 판정 task(INT-6A·INT-6B), 안내·verify task(INT-8), 사람 task HUM-1의 PLAN 정의와 기록 방법.
> 읽어야 할 때: verify 명령을 추가하는 task(INT-2, INT-3A, INT-8), INT-6A·INT-6B, 사람 task를 준비·기록할 때. 같이 읽을 spec: `docs/spec/06-verification.md`, `docs/spec/05-scenarios.md` 7절.

## 1. verify 명령 추가 순서

명령 문자열은 spec 06 4절 그대로다. 추가하는 task는 먼저 그 명령을 직접 실행해 통과를 확인하고, 추가한 뒤 `python3 agent/core/tools/validate.py --remote`를 실행한다. 목록 끝에 붙인다.

| 순서(PLAN 순) | 추가하는 task | name | run | 추정 시간 |
|---|---|---|---|---|
| 기존 | BOOT-1 | `agent-files` | `python3 agent/core/tools/validate.py` | 5초 미만 |
| 1 | INT-2 | `unit` | `make test` | 수 초(첫 venv 설치 +30초 안팎) |
| 2 | INT-3A | `static` | `make static` | 5초 안팎(`docker compose config`) |
| 3 | INT-8 | `e2e` | `make e2e-functional` | 약 4분(새 commit이 있으면 빌드 +수 분, 첫 빌드 10분 이상) |

`agent.py verify`는 task acceptance를 먼저, 그다음 verify 명령 전체를 돈다. 그래서 task마다 내는 비용은 다음과 같다(PLAN 순서로 진행할 때, 추정. 실제 값은 PR 본문에 적는다).

| 구간 | 공통 verify | acceptance에서 도는 긴 명령 | verify 한 번(추정) |
|---|---|---|---|
| INT-1 | agent-files | `gh api` 세 번, `validate.py --remote` | 1분 미만 |
| INT-2 | + unit | `make candidate`(`gh api` 네 번) | 1분 미만 |
| INT-3A~INT-6A (M1 끝, M2) | + static | 단위 테스트만 | 1분 미만 |
| INT-3B | agent-files, unit, static | fetch(첫 clone), `demo-up`(첫 빌드 10분 이상 + 기동 1~2분) | 첫 실행 약 15분, 이후 약 3분 |
| INT-5B | 같음 | `e2e-functional` | 약 5분(새 commit 빌드 제외) |
| INT-6B | 같음 | `e2e` | 약 10분 |
| INT-7 | 같음 | 없음(`make e2e`는 task 안에서 한 번, 약 9분) | 1분 미만 |
| INT-8 뒤(FIX·조합 갱신 포함) | + e2e | - | 약 5분 |

- M3부터 Docker Desktop이 켜져 있어야 하고, INT-8 뒤에는 모든 task의 verify가 스택을 띄운다(`README.md` 5절의 실행 허가 규칙이 verify에도 적용된다).
- `budget.verify_attempts` 3, `check_timeout` 1800초는 바꾸지 않는다. 첫 빌드와 `make e2e`가 한 명령에 겹쳐 1800초를 넘으면 `repeated-failure`로 멈춘다(INT-3B가 먼저 캐시를 만든다).
- `make e2e`(구간 E 포함 약 9분)는 공통 verify에 넣지 않는다(spec 06 4절). INT-6B acceptance와 조합 task 안에서만 돈다.

## 2. acceptance 명령의 규칙

- 명령은 이 맥에서 비대화식으로 돈다: `/bin/sh`, Python 3.12.13, GNU Make 3.81, `jq` 1.7.1, `gh` 2.20.2(로그인), Docker 28.3.0 + Compose v2.38.1, `curl`. 호스트에 `mosquitto`·`psql`·`pytest`는 없다. pytest는 `.venv`(`make venv`)로 돈다. PyYAML은 `agent/core/requirements.txt`로 호스트 `python3`에 있다(`agent.py`가 쓴다).
- 여러 줄 명령은 각 줄의 실패를 `|| exit 1`이나 `&&`로 잇는다.
- 테스트 node id를 가리키는 acceptance는 그 이름의 테스트가 있어야 통과한다(없으면 pytest 종료 코드 4). 테스트를 더하는 것은 된다. 이름을 바꾸거나 기대값을 느슨하게 하면 acceptance를 약하게 바꾼 것이다(AGENTS.md 불변 규칙).
- pytest `skip`을 쓰지 않는다(spec 06 1절). M2의 acceptance가 `tests/`에서 건너뛰기 표현을 찾는다.
- 스택을 띄우는 acceptance(INT-3B A2·A3, INT-5B A1·A3, INT-6B A1)와 verify `e2e`는 `README.md` 5절의 실행 허가 뒤에만 돌린다.
- 포트와 compose 프로젝트(spec 01 6절, 조율 결정 C-23):

| 사용처 | MQTT | simulator | Operations | compose 프로젝트 |
|---|---|---|---|---|
| 시연(`make demo-*`, INT-3B A3, HUM-1) | 1883 | 8000 | 8080 | `smart-factory` |
| 검증(`make e2e*`, INT-5B·INT-6B·INT-7, verify `e2e`) | 21883 | 28000 | 28080 | `sf-e2e` |
| 정적 검사(`make static`, INT-3A A3·A4) | 없음(컨테이너를 띄우지 않는다) | | | |

## 3. 성능 task

### INT-6A 성능 계산과 결과 기록

```yaml
  - id: INT-6A
    milestone: M2
    type: feature
    title: 성능 P-1~P-4 계산·스냅숏 폴러, 결과 파일·VALIDATION 절·record
    why: P-1~P-3 판정과 P-4 기록, 결과 파일의 pass 규칙, 통과한 full 결과만 기록하는 record를 스택 없이 경계값까지 단위 테스트로 확인해 두어야 조합 기록을 믿을 수 있다 (C-05, C-07, spec 06 3절, 03 7절, 02 5절, D-15·D-16·D-17·D-18)
    depends_on: [INT-5A]
    scope: [src/**, tests/**, docs/spec/02-composition.md, docs/spec/03-harness.md, docs/spec/DECISIONS.md]
    acceptance:
      - id: A1
        text: make test가 통과한다
        check: {type: command, run: "make test"}
      - id: A2
        text: spec 06 2절 test_perf·test_report 항목(P-1 최댓값 100.0/100.001·rc_nonzero·개수 부족·구간 E 589개, P-3 반영 조건·D·r_max 0.5·10초 미반영, P-2 0.80 경계·model_version 불일치, P-4 nearest-rank, pass 규칙, VALIDATION 절 렌더링, record 거부 네 가지와 정상 기록)이 이름대로 있고 통과한다
        check:
          type: command
          run: |
            .venv/bin/python -m pytest -q \
              tests/test_perf.py::test_p1_latency_judgement \
              tests/test_perf.py::test_p1_segment_e_count \
              tests/test_perf.py::test_p2_metrics_file \
              tests/test_perf.py::test_p3_reflection_delay \
              tests/test_perf.py::test_p3_unreflected_event_fails \
              tests/test_perf.py::test_p4_percentiles \
              tests/test_report.py::test_result_pass_rule \
              tests/test_report.py::test_validation_section \
              tests/test_report.py::test_record_rejects \
              tests/test_report.py::test_record_writes_files
      - id: A3
        text: 검증 도구가 MQTT로 발행하지 않고 테스트에 건너뛰기가 없다 (spec AGREEMENTS I-06, 06 1절)
        check: {type: command, run: "! grep -rnE '\\.publish\\(' src/sf_integration && ! grep -rnE 'pytest\\.skip|mark\\.skip|skipif|importorskip' tests"}
    size: M
```

단계 개요:
1. `perf.py` P-1: `latency_report` JSON + 관찰기 PR 수 + (full) 구간 E PR 수로 판정, `metrics.P-1`. → A2
2. P-2: `models/v1/report/metrics.json`(PdM 05 7절 형식) 읽기, `binary.f1 ≥ 0.80`, `binary.positive`, `model_version` 대조. 예시 파일 fixture. → A2
3. P-3: 스냅숏 폴러(0.2초 간격, 이전 요청 뒤, 시계·HTTP 주입), 이벤트 종류별 반영 조건(spec 06 3.3절 표), `D`, `r_max`, 10초 미반영 = ∞. P-4 백분위(nearest-rank, 소수 1자리). → A2
4. `report.py`: 결과 파일(spec 03 7절 형식, `integration_dirty`, `composition` 원문, `result` 규칙), 요약 출력, VALIDATION 절 렌더링(spec 02 5절, P-4 줄은 세 값의 p50/p95/max(D-28), 자리표시 두 개). → A2
5. `record`: 거부 조건(조합 불일치, `mode`, `result`, `integration_dirty`, `contract_ref`, `integration_commit` 이후 판정 파일 변경. 판정 파일 목록은 INT-3A S-5의 상수), `validation/<run_id>.json` 복사, `VALIDATION.md` 첫 제목 아래 삽입(없으면 제목과 한 줄 설명으로 생성), `__main__`의 `record`. → A2
6. `tests/test_perf.py`, `tests/test_report.py`(임시 git 저장소로 `integration_commit` 확인). `make test`. → A1, A3

읽을 spec: 06 3절, 03 7절, 02 5절, `AGREEMENTS.md` I-02·I-04, `DECISIONS.md` D-15·D-16·D-17·D-18.

- 구현 중 결정(INT-6A): D-29. P-3 스냅숏 폴러는 마지막 구간이 끝난 뒤에도 대상 구간의 이벤트가 모두 반영되거나 마지막 이벤트 수신 뒤 10초가 지날 때까지 돌고(`perf.p3_pending`, spec 03 4절), `t_seen(E)`는 `t_rx(E)` 이후 응답 중 반영 조건이 처음 참인 것의 응답 시각이다. 판정 기준(5초, `r_max` 0.5초, 10초 미반영 실패)은 그대로다.

### INT-6B 구간 E와 `make e2e`

```yaml
  - id: INT-6B
    milestone: M3
    type: feature
    title: 구간 E(성능 300초), run --mode full, make e2e
    why: 과제 성능(P-1 추론 100 ms, P-2 F1, P-3 Dashboard 5초)과 P-4 참고값을 실제 제품 흐름·Dashboard 폴링·DB 기록이 함께 도는 통합 환경에서 판정해야 조합을 기록할 수 있다 (C-05, spec 05 7절, 06 3절, 03 4절, D-14·D-15)
    depends_on: [INT-5B]
    scope: [src/**, tests/**, Makefile, docs/spec/05-scenarios.md, docs/spec/03-harness.md, docs/spec/DECISIONS.md]
    acceptance:
      - id: A1
        text: 네 Component main의 후보 조합으로 make e2e가 종료 코드 0으로 끝난다 (준비, 구간 A~E의 모든 검사 통과)
        check: {type: command, run: "make candidate && make e2e COMPOSITION=.work/composition.candidate.json"}
      - id: A2
        text: 가장 최근 결과 파일이 mode full·result pass·aborted null이고, EE.1~EE.4와 P-1~P-3이 통과로 있으며, 구간 E 기록과 metrics.P-4가 있다
        check:
          type: command
          run: |
            python3 - <<'PY'
            import glob, json, sys
            runs = sorted(glob.glob(".work/runs/*/result.json"))
            if not runs:
                sys.exit("no result.json")
            r = json.load(open(runs[-1]))
            checks = {c["id"]: c["passed"] for c in r["checks"]}
            need = {"EE.1", "EE.2", "EE.3", "EE.4", "P-1", "P-2", "P-3"}
            ok = (r["mode"] == "full" and r["result"] == "pass" and r["aborted"] is None
                  and all(checks.get(i) is True for i in need) and all(checks.values())
                  and any(p.get("name") == "E" for p in r["phases"]) and bool(r["metrics"].get("P-4")))
            print(runs[-1], r["mode"], r["result"], {i: checks.get(i) for i in sorted(need)})
            sys.exit(0 if ok else 1)
            PY
      - id: A3
        text: 구간 E 일정 단위 테스트가 통과한다 (가짜 시계로 fake renderer 시작, +100초 Fault Level 3, +200초 6, 측정 구간 300초, 흐름 구간 330초 제한, 332초 안에 닫힘)
        check: {type: command, run: ".venv/bin/python -m pytest -q tests/test_run.py::test_full_mode_schedule"}
      - id: A4
        text: 실행이 끝나면 sf-e2e 프로젝트의 컨테이너와 볼륨이 남지 않는다
        check:
          type: command
          run: |
            c=$(docker ps -aq --filter label=com.docker.compose.project=sf-e2e) || exit 1
            v=$(docker volume ls -q --filter label=com.docker.compose.project=sf-e2e) || exit 1
            test -z "$c" && test -z "$v"
    size: M
```

단계 개요:
1. 구간 E 실행(spec 05 7절): `t_E0`, fake renderer `--count 150 --timeout 330` 백그라운드, +100초·+200초 Fault Level(EE.1·EE.2), 흐름 구간 종료(EE.3), EE.4 판정, 측정 구간 경계 LS. 시계 주입. `tests/test_run.py::test_full_mode_schedule`. → A3
2. `run --mode full`: 스냅숏 폴러를 구간 E 끝까지, P-1 개수 조건(구간 E PR ≥ 590), P-4 PdM 통합 지연, `Makefile` `e2e`. `make test`.
3. **멈추고 조율 agent에 알린다**(`README.md` 5절, 성능 측정. 다른 Component의 빌드·학습·smoke·측정이 없어야 한다). 허가를 받으면 A1·A2·A4를 실행하고 `agent.py verify`까지 마친 뒤 조율 agent에 끝났다고 알린다. → A1, A2, A4
4. P-1이 100 ms를 넘거나 P-3이 5초를 넘으면 결과 파일 `metrics`와 `environment.stats`를 근거로 원인을 적고 멈춘다(판정 기준을 바꾸지 않는다. PdM·Operations는 고치지 않는다, stops `repeated-failure`).
5. P-1 최댓값·개수, P-2 F1, P-3 최댓값·`r_max`, P-4, `docker stats`, 실행 시간을 PR 본문에 적는다.

읽을 spec: 05 7절, 06 3절, 03 4·7절, `DECISIONS.md` D-14·D-15·D-16.

## 4. 안내와 verify

### INT-8 verify `e2e`와 README

```yaml
  - id: INT-8
    milestone: M4
    type: chore
    title: verify e2e 추가, README를 integration 실행·검증 안내로 교체, COMPONENT.md 실행 절
    why: 첫 검증 조합이 main에 들어간 뒤로는 모든 변경이 그 조합으로 E2E를 다시 통과해야 하고, 저장소 안내가 템플릿 설명이 아니라 실제 실행·검증 방법이어야 한다 (C-02~C-04 회귀, spec 06 4절, ARCHITECTURE 11.1절 3번, D-05)
    depends_on: [INT-7]
    scope: [README.md, docs/COMPONENT.md, agent/config.yaml]
    acceptance:
      - id: A1
        text: agent/config.yaml verify에 spec 06 4절의 e2e 명령이 그대로 있다 (verify 단계에서 COMPOSITION.json으로 make e2e-functional이 실제로 돈다)
        check: {type: command, run: "python3 -c \"import sys, yaml; v = yaml.safe_load(open('agent/config.yaml'))['verify']; sys.exit(0 if {'name': 'e2e', 'run': 'make e2e-functional'} in v else 1)\""}
      - id: A2
        text: README.md에 템플릿 안내가 없고 integration 명령(make test, make static, make e2e, make demo-up)과 COMPOSITION.json·VALIDATION.md 설명이 있다
        check:
          type: command
          run: |
            ! grep -qF '모든 task는 회고' README.md || exit 1
            ! grep -qF '공통 Component 템플릿 안내' README.md || exit 1
            for w in 'make test' 'make static' 'make e2e' 'make demo-up' COMPOSITION.json VALIDATION.md; do grep -qF "$w" README.md || { echo "missing $w"; exit 1; }; done
      - id: A3
        text: docs/COMPONENT.md 실행·검증 환경 절이 계획 단계 요약에서 실제 실행 방법으로 바뀌었다
        check: {type: command, run: "! grep -qF 'INT-8이 실제 명령으로 갱신한다' docs/COMPONENT.md && grep -qF 'make demo-up' docs/COMPONENT.md && grep -qF 'make e2e' docs/COMPONENT.md"}
    size: S
```

단계 개요:
1. `README.md`를 integration 안내로 교체한다: 목적, 필요한 것(Docker Desktop, `gh auth`, Python 3.12), 명령 표(spec 03 2절), 시연 순서 요약(spec 00 3절을 가리킴), 조합 갱신 절차(spec 02 4절을 가리킴), agent 작업 방법(`AGENTS.md`를 가리킴). 템플릿 설명은 지운다. → A2
2. `docs/COMPONENT.md` 실행·검증 환경 절을 실제 명령과 시간(INT-5B~INT-7 PR 본문 값)으로 바꾼다. → A3
3. `agent/config.yaml` verify에 `e2e`를 추가한다 → `validate.py --remote`. → A1
4. **멈추고 조율 agent에 알린다**(`README.md` 5절). 허가를 받으면 `agent.py verify`(verify `e2e`가 `COMPOSITION.json`으로 약 4분)를 실행하고 끝나면 알린다.

읽을 spec: 03 2절, 06 4절, 00 3절, 02 4절, `DECISIONS.md` D-05.

- 이 task는 spec 06 7절 예의 acceptance `make e2e-functional`을 A1(verify 등록 확인)로 바꿨다. `agent.py verify`가 acceptance 뒤에 verify `e2e`로 같은 명령을 실행하므로, acceptance에 다시 넣으면 약 4분짜리 실행을 두 번 한다(D-27).

## 5. 사람 task

HUM-1은 `owner: human`이라 `agent.py start`가 고르지 않는다. 조율 agent가 INT-8 merge 뒤 책임자에게 요청한다(`HUMAN.md`).

### HUM-1 시스템 5분 시연

```yaml
  - id: HUM-1
    milestone: M5
    type: chore
    title: 시스템 5분 시연 확인 (M-01~M-08)
    why: 네 Component를 함께 띄운 화면 흐름, 렌더링 시간(P-3 R), 시연 시간은 자동 검사로 확인할 수 없다. vision·PdM의 시스템 수준 사람 확인도 여기서 한다 (C-08, spec D-03·D-24, HUMAN.md H-2, 조율 결정 C-17)
    depends_on: [INT-8]
    scope: [docs/reviews/HUM-1.md]
    owner: human
    acceptance:
      - id: M01
        text: 준비
        check: {type: manual, how: "docs/spec/06-verification.md 6절 M-01. 결과는 docs/reviews/HUM-1.md"}
      - id: M02
        text: 0:00 흐름
        check: {type: manual, how: "docs/spec/06-verification.md 6절 M-02. 결과는 docs/reviews/HUM-1.md"}
      - id: M03
        text: Fault Level 3
        check: {type: manual, how: "docs/spec/06-verification.md 6절 M-03. 결과는 docs/reviews/HUM-1.md"}
      - id: M04
        text: Fault Level 6
        check: {type: manual, how: "docs/spec/06-verification.md 6절 M-04. 결과는 docs/reviews/HUM-1.md"}
      - id: M05
        text: Fault Level 9
        check: {type: manual, how: "docs/spec/06-verification.md 6절 M-05. 결과는 docs/reviews/HUM-1.md"}
      - id: M06
        text: 재가동
        check: {type: manual, how: "docs/spec/06-verification.md 6절 M-06. 결과는 docs/reviews/HUM-1.md"}
      - id: M07
        text: 렌더링 시간
        check: {type: manual, how: "docs/spec/06-verification.md 6절 M-07. 결과는 docs/reviews/HUM-1.md"}
      - id: M08
        text: 시간과 정리
        check: {type: manual, how: "docs/spec/06-verification.md 6절 M-08. 결과는 docs/reviews/HUM-1.md"}
    size: M
```

준비와 순서(항목 문장은 spec 06 6절이 원본, 여기서 반복하지 않는다):
1. 최신 main에서 `make demo-up`(`COMPOSITION.json`의 조합). 맥북 Chrome 창 두 개를 나란히: `http://localhost:8000`, `http://localhost:8080/?debug=1`. 터미널에 `make demo-watch`.
2. spec 00 3절 시나리오를 시계를 보며 진행한다(M-02~M-07).
3. `make demo-down` 뒤 M-08의 `docker ps` 확인.
약 15분(spec `HUMAN.md` H-2). 시연 전에 다른 Component의 compose가 1883·8000·8080을 쓰고 있지 않아야 한다(조율 agent가 확인).

## 6. 사람 task 기록과 완료

spec 06 7절(조율 결정 C-25 승인, simulator D-45 선례). `agent.py`는 사람 task를 시작·검증하지 않으므로 기록은 다음과 같이 한다.

1. 책임자가 결과를 채팅으로 알리면 조율 agent의 요청을 받은 agent가 `docs/reviews/HUM-1.md`에 적는다: 확인 일시, 기준 main commit(SHA), `COMPOSITION.json`의 조합, 항목별 결과(통과/실패)·메모, 원 보고 문장(판정을 바꾸지 않는다).
2. 같은 agent가 `agent/tasks/HUM-1.yaml`을 쓴다.
   - 모두 통과: `status: done`, `commit`(확인 기준 main SHA), `finished_at`, `checks`(M01~M08 모두 `pass`).
   - 일부 실패: `status: verifying`, 통과 항목 `pass`, 실패 항목 `pending`. 수정 task를 추가한다(`00-overview.md` 5절).
3. 1·2를 PR 하나(브랜치 `agent/HUM-1-record`)로 올리고 `python3 agent/core/tools/validate.py --remote`를 통과시킨다. merge는 조율 agent가 한다.
4. 수정이 merge되고 조합이 다시 검증되면 책임자가 `pending` 항목만 다시 확인하고 1~3을 반복한다.

책임자의 실제 확인 없이 `pass`를 쓰지 않는다(AGENTS.md 불변 규칙: 검증 증거 없이 완료를 주장하지 않는다).

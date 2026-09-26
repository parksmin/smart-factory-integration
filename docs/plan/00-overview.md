# 00 계획 개요

> 목적: 단계(= milestone M1~M5)의 결과와 종료 조건, 모든 task의 의존 관계와 다른 Component에 대한 착수 조건, 완료 정의 C-01~C-08을 어느 task가 만족시키는지, 계획의 위험을 정한다.
> 읽어야 할 때: 계획을 등록·수정할 때, 다음에 무엇을 할지 정할 때, milestone 완료를 판단할 때. 같이 읽을 spec: `docs/spec/00-overview.md`, `DECISIONS.md` 1절·D-27.
> 진행: M0~M4 완료(INT-8 merge). 남은 것은 M5 HUM-1(`owner: human`)이다. 아래 "지금"·착수 조건 문장은 계획 당시 기준이다.

## 1. 단계

단계 하나가 milestone 하나다. spec 00 6절의 M1~M4를 스택 필요 여부로 다시 묶었다(D-27): spec의 INT-3·INT-5·INT-6을 Docker 스택 없이 끝나는 부분(A)과 네 Component 이미지로 스택을 띄워야 하는 부분(B)으로 나누고, B를 새 단계 M3에 모았다. 그래서 M1·M2는 지금 진행할 수 있고, M3부터는 다른 Component의 merge를 기다린다(조율 결정 C-06·C-25).

| 단계 | 결과 | task | 새 verify | 다른 Component 착수 조건 |
|---|---|---|---|---|
| M0 bootstrap | 도메인 슬롯과 첫 verify | BOOT-1 | `agent-files` (이 계획 PR) | 없음 |
| M1 계약과 골격 | `contract_ref`, 검증 도구 골격, compose 정의, 정적 검사·CI | INT-1 → INT-2 → INT-3A | `unit`, `static` | 없음(Shared `cb6dc3c` merge 완료) |
| M2 판정 로직 | 관찰기, K·E·P 판정, 자극·조회, 결과 파일·`record`가 순수 함수로 단위 테스트됨 | INT-4 → INT-5A → INT-6A | 없음 | 없음 |
| M3 스택 실행 | 후보 조합으로 fetch·build·시연 스택, `e2e-functional`, `e2e` 통과 | INT-3B → INT-5B → INT-6B | 없음 | PdM RUN-1, operations OPS-9A·OPS-10 merge (2절) |
| M4 첫 검증 조합 | `COMPOSITION.json`·`validation/`·`VALIDATION.md`, verify `e2e`, README | INT-7 → INT-8 | `e2e` | 네 Component의 모든 agent 구현 task merge (2절) |
| M5 사람 확인 | 시스템 5분 시연 | HUM-1 (`owner: human`) | 없음 | INT-8 merge |

PLAN.yaml에 넣을 milestone 블록(M0은 그대로 두고, 모두 `proposed` 없음. spec D-02·D-03):

```yaml
  - id: M1
    outcome: SHARED_CONFIG.json의 contract_ref가 Shared cb6dc3c이고, 검증 도구 골격(조합 읽기·검증·후보 조합)과 시스템 compose.yaml·Mosquitto 설정이 있으며, 단위 테스트와 정적 검사가 Docker 스택 없이 로컬과 CI에서 통과한다
    exit_criteria:
      - SHARED_CONFIG.json의 contract_ref가 cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8이고 validate.py --remote가 통과한다 (C-06)
      - make test와 make static이 통과하고 GitHub Actions Integration Static / static이 같은 두 명령으로 통과한다 (C-01)
      - agent/config.yaml verify에 unit과 static이 있다
  - id: M2
    outcome: 관찰기, 계약 검사 K-01~K-13, 자극·조회 수단, 구간 A~D와 EE.4 판정, 성능 P-1~P-4 계산, 결과 파일·VALIDATION 절·record가 기록된 메시지와 조회 결과를 받는 함수로 구현되어 Docker 없이 단위 테스트로 확인된다
    exit_criteria:
      - make test가 통과하고 test_contract·test_jpeg·test_observer·test_probes·test_scenarios·test_perf·test_report의 이름 붙은 테스트가 그 안에 있다 (C-01, C-03·C-04·C-05의 판정 로직)
      - 검증 도구 코드에 MQTT 발행이 없고 runtime 의존이 paho-mqtt 하나다 (spec AGREEMENTS I-06, D-06)
  - id: M3
    outcome: 네 Component main의 후보 조합으로 검증 도구가 소스 checkout·빌드·기동·관찰·자극·조회·판정·정리를 끝까지 실행하고, 시연 스택 명령이 동작한다
    exit_criteria:
      - 후보 조합으로 make demo-up이 두 주소를 출력하고 make demo-down 뒤 smart-factory 프로젝트 컨테이너가 남지 않는다
      - 후보 조합으로 make e2e-functional과 make e2e가 통과하고 결과 파일의 R·K·E·EE·P 검사가 모두 통과다 (C-02~C-05를 후보 조합에서 확인)
  - id: M4
    outcome: 검증을 통과한 첫 조합이 COMPOSITION.json·validation/·VALIDATION.md로 main에 있고, 이후 모든 변경이 verify e2e로 그 조합을 다시 확인하며, README.md가 integration 실행·검증 안내다
    exit_criteria:
      - main의 COMPOSITION.json과 같은 조합의 full·pass 결과 파일과 VALIDATION.md 첫 절이 있고 make static(S-4·S-5)과 validate.py --remote가 통과한다 (C-07)
      - agent/config.yaml verify에 e2e가 있다
      - README.md에 템플릿 안내가 없다
  - id: M5
    outcome: 사람이 시연 스택으로 시스템 5분 시연을 끝까지 진행하고 확인 항목을 통과시켰다
    exit_criteria:
      - HUM-1의 M-01~M-08이 모두 통과다 (C-08)
```

## 2. task 목록과 의존

PLAN 순서(= `agent.py next`의 우선순위):

| # | task | 단계 | 선행(PLAN) | 착수 조건(다른 Component·Shared) | size | 내용 | 계획 파일 |
|---|---|---|---|---|---|---|---|
| 1 | BOOT-1 | M0 | - | - | M | 이 계획 PR에서 완료(A3는 D-02로 갈음) | `README.md` 7절 |
| 2 | INT-1 | M1 | BOOT-1 | Shared PR #7 merge(충족) | S | `contract_ref` = `cb6dc3c…` | `02-composition.md` |
| 3 | INT-2 | M1 | INT-1 | 없음 | M | 골격, `timefmt`, `composition`(검증·`candidate`·`composition.env`), `Makefile` venv·test·candidate, verify `unit` | `03-harness.md` |
| 4 | INT-3A | M1 | INT-2 | 없음 | M | `compose.yaml`, `docker/mosquitto.conf`, `.env.example`, compose 명령 생성기, `check-static` S-1~S-5, CI, verify `static` | `01-stack.md` |
| 5 | INT-4 | M2 | INT-3A | 없음 | M | 관찰기, K-01~K-13, JPEG 확인, Shared 예시 fixture | `04-contract.md` |
| 6 | INT-5A | M2 | INT-4 | 없음 | M | 자극·조회 수단(`probes`), 구간 A~D·EE.4 판정 함수 | `05-scenarios.md` |
| 7 | INT-6A | M2 | INT-5A | 없음 | M | P-1~P-4 계산·스냅숏 폴러, 결과 파일·VALIDATION 절·`record` | `06-verification.md` |
| 8 | INT-3B | M3 | INT-3A | PdM RUN-1, operations OPS-9A merge + 조율 agent 실행 허가 | M | fetch·build·up·down, `demo-*`, 후보 조합으로 시연 스택 기동 | `01-stack.md` |
| 9 | INT-5B | M3 | INT-3B, INT-6A | INT-3B 조건 + operations OPS-10 merge + 실행 허가 | M | `run` 실행 순서(준비·구간 A~D·수집), `e2e-functional` | `03-harness.md` |
| 10 | INT-6B | M3 | INT-5B | INT-5B 조건 + 실행 허가(측정) | M | 구간 E, P-1 개수·P-4, `e2e` | `06-verification.md` |
| 11 | INT-7 | M4 | INT-6B | 네 Component의 모든 agent 구현 task merge + 실행 허가(측정) | S | 첫 `COMPOSITION.json`, `make e2e`, `record` | `02-composition.md` |
| 12 | INT-8 | M4 | INT-7 | 실행 허가(e2e) | S | verify `e2e`, README, COMPONENT.md 실행 절 | `06-verification.md` |
| 13 | HUM-1 | M5 | INT-8 | 책임자 | M | 시스템 5분 시연 M-01~M-08 (`owner: human`) | `06-verification.md` |

"착수 조건"은 `agent.py`가 검사하지 못한다. 조율 agent가 확인하고 phase subagent를 띄운다(`README.md` 5·6절).

| Component | 필요한 task(각 저장소 PLAN ID) | 이유 | 필요한 integration task |
|---|---|---|---|
| factory-simulator | 없음(완료. RUN-2의 `Dockerfile`, `scripts/fake_renderer.py`, `PUT /api/fault-level`이 main에 있다) | - | INT-3B~INT-6B |
| factory-simulator | RUN-2 | 이 Component의 마지막 agent task. 첫 검증 조합은 완료된 commit이어야 한다(조율 C-00). INT-7 A5가 완료 기록을 확인한다 | INT-7 |
| vision-inspection | 없음(완료. VIS-4의 `Dockerfile`이 main에 있다) | - | INT-3B~INT-6B |
| vision-inspection | VIS-4, SHARED-5 | 이 Component의 마지막 agent task(INT-7 A5가 완료 기록을 확인한다) | INT-7 |
| predictive-maintenance | RUN-1 | 루트 `Dockerfile`과 이미지 안 Model Bundle `models/v1`(TRAIN-2), `pdm.healthcheck`·`pdm.latency_report`(SVC-1). `models/v1/report/metrics.json`(P-2)도 TRAIN-2로 들어온다 | INT-3B, INT-5B, INT-6B |
| predictive-maintenance | RUN-2, CONTRACT-1 | 이 Component의 모든 agent task. 첫 검증 조합은 완료된 commit이어야 한다(조율 C-00) | INT-7 |
| factory-operations | OPS-9A | 루트 `Dockerfile`(OPS-7A까지의 흐름·`/readyz`·`/api/snapshot`·`POST /api/conveyor` 포함), `db/schema.sql`(OPS-4A) | INT-3B |
| factory-operations | OPS-10 | Shared `cb6dc3c` 확정본으로 파서·Alarm Event를 맞춘 것. 계약 검사 K-03·K-06이 이 형식을 본다(조율 C-21이 OPS-2 직후로 당겼으므로 OPS-9A보다 먼저 끝난다) | INT-5B |
| factory-operations | OPS-9B, OPS-10 | 이 Component의 모든 agent task(사람 task HUM-1은 조건이 아니다) | INT-7 |

의존 그래프(화살표는 "먼저 끝나야 한다", 점선 상자는 다른 Component의 merge):

```text
BOOT-1 (done) ─▶ INT-1 ─▶ INT-2 ─▶ INT-3A ─┬─▶ INT-4 ─▶ INT-5A ─▶ INT-6A ─┐
                                           │                               ▼
                                           └─▶ INT-3B ─────────────────▶ INT-5B ─▶ INT-6B ─▶ INT-7 ─▶ INT-8 ─▶ HUM-1
                                                 ▲                         ▲                    ▲
                                  ┌──────────────┴───────────┐ ┌───────────┴─────┐ ┌───────────┴──────────────────────┐
                                  : PdM RUN-1, ops OPS-9A    : : + ops OPS-10    : : PdM RUN-2·CONTRACT-1,            :
                                  └──────────────────────────┘ └─────────────────┘ : ops OPS-9B·OPS-10,               :
                                                                                   : sim RUN-2, vision VIS-4·SHARED-5 :
                                                                                   : (모든 agent task)                :
                                                                                   └──────────────────────────────────┘
```

- `depends_on`은 이 저장소 안의 실제 선행만 적는다. INT-3B는 INT-3A만 필요하므로, M3 착수 조건이 M2보다 먼저 충족되면 조율 agent가 `agent.py start INT-3B`로 먼저 시킬 수 있다(scope가 겹쳐 병렬은 아니다, `README.md` 4절).
- M2의 세 task는 M3의 스택 없이 끝난다. M3 착수 조건을 기다리는 동안 M1·M2를 모두 끝내 두는 것이 이 분해의 목적이다.
- INT-7 뒤 Component main이 바뀌어 조합을 갱신할 때는 INT-7과 같은 형식의 조합 갱신 task(`COMP-<번호>`, milestone M4, 같은 scope·acceptance)를 추가한다(`02-composition.md` 3절).

## 3. 완료 정의 대응

모든 C-xx가 하나 이상의 task acceptance로 덮인다. "테스트"는 acceptance가 가리키는 pytest 파일·node id다(`06-verification.md` 2절).

| ID | 확인 | task(acceptance) |
|---|---|---|
| C-01 | `make test`, `make static`, CI `Integration Static / static` | INT-2(A1 `make test`, A7 verify `unit`), INT-3A(A1 `make static`, A6 CI 워크플로, A7 verify `static`), M2 task의 이름 붙은 테스트, verify `unit`·`static`. CI 통과는 INT-3A PR부터 merge 조건(`README.md` 6절) |
| C-02 | `make e2e-functional`이 고정 commit 빌드로 `--wait` 180초·`/readyz` 60초 | INT-3B(A3 시연 스택 기동·`/readyz`), INT-5B(A1·A2 R-1~R-7), INT-8 뒤 verify `e2e` |
| C-03 | 같은 실행에서 K-01~K-13 통과 | INT-4(A2 단위), INT-5B(A2 결과 파일의 K 검사), INT-7(A6 기록한 조합의 결과 파일) |
| C-04 | 같은 실행에서 E2E-1~3 모든 단계 통과 | INT-5A(A2 단위), INT-5B(A2 E1.x·E2.x·E3.x), INT-7(A6) |
| C-05 | `make e2e`에서 P-1·P-2·P-3 통과, P-4 기록 | INT-6A(A2 단위), INT-6B(A1 `make e2e`, A2 EE.x·P-4), INT-7(A1 S-5, A6 EE.x·P-x·P-4) |
| C-06 | `contract_ref` = `cb6dc3c…`, 검사 코드 기준 표기 일치 | INT-1(A1·A2), INT-3A(S-1을 포함한 A1 `make static`), verify `static` |
| C-07 | main의 `COMPOSITION.json`, 같은 조합의 `pass` 결과 파일·`VALIDATION.md`, `validate.py --remote`·`make static` | INT-7(A1~A6) |
| C-08 | 시스템 5분 시연 | HUM-1(M01~M08) |

한 번 들어간 verify 명령은 이후 모든 task에서 돈다. 그래서 C-01·C-06(`unit`, `static`)은 INT-3A 뒤, C-02~C-04(`e2e` = `make e2e-functional`)는 INT-8 뒤의 모든 변경에서 다시 확인된다.

## 4. 위험

| 위험 | 영향 | 대응 |
|---|---|---|
| Docker Desktop VM 메모리 약 3.8 GiB(2026-09-27 `docker info`). 여섯 컨테이너(TimescaleDB, Operations, PdM numpy 추론 포함)와 이미지 빌드가 함께 돈다 | 컨테이너 `OOMKilled`, `--wait` 180초 초과, P-1·P-3 최댓값 초과로 M3·M4 task 실패 | 결과 파일 `environment.stats`에 컨테이너별 메모리를 남긴다(INT-5B). `OOMKilled`면 실패로 기록하고 멈춰 조율 agent에 알린다. Docker Desktop 메모리 증설은 사람이 한다(spec `HUMAN.md` H-1, 조율 C-25, `HUMAN.md`). 검사를 느슨하게 하지 않는다 |
| 다른 Component의 무거운 작업(이미지 빌드, PdM 학습·RUN-2 측정, smoke)과 E2E가 겹침 | 서로의 최댓값 측정(P-1, PdM RUN-2)이 흔들린다. 고정 포트 충돌 | 스택을 띄우는 task는 실행 직전 멈추고 조율 agent의 허가를 받는다(`README.md` 5절, 조율 C-22·C-23) |
| M3 착수 조건(PdM RUN-1, operations OPS-9A)이 늦음 | M3 이후 전체가 기다린다 | M1·M2를 먼저 끝낸다. 가짜 이미지로 통과시키지 않는다(spec 00 6절) |
| 후보 조합이 실행마다 바뀜(`make candidate`는 각 main의 현재 commit) | acceptance 재실행 사이에 새 commit이 들어와 다시 빌드한다 | 빌드 시간만 늘어난다. 실패하면 결과 파일의 조합으로 재현한다(`make e2e COMPOSITION=…`) |
| 첫 빌드 시간(네 이미지, 10분 이상) + `make e2e`(약 9분) | `check_timeout` 1800초에 근접 | INT-3B가 먼저 빌드해 Docker 캐시를 만든다. 넘으면 `repeated-failure`로 멈춘다(제한을 늘리지 않는다) |
| P-1(PdM `latency_ms` 최댓값 100 ms)이 통합 부하에서 넘음 | INT-5B·INT-6B·INT-7 실패 | integration은 PdM을 고치지 않는다. 결과 파일 `metrics.P-1`과 `docker stats`를 근거로 조율 agent에 알린다(spec AGREEMENTS I-06) |
| QoS 0 유실(Sensor Vibration, PdM Spectrum)이 관찰기와 Operations에서 다름 | 개수 검사(E1.1·E1.3) 경계 근처 거짓 실패 | spec이 이미 허용 범위와 관찰 공백 제외를 정했다(05 3절, 04 5절). 반복되면 원인을 적고 멈춘다(판정 기준을 바꾸려면 spec 변경 PR) |
| `gh` 인증·인터넷 없음 | `candidate`, INT-1 A2, fetch, `validate.py --remote` 실패 | 실패로 멈춘다. 건너뛰어 통과로 만들지 않는다(spec 06 1절) |

## 5. 사람 task에서 문제가 나오면

HUM-1에서 실패한 항목은 조율 agent가 원인 영역을 정한다. integration의 문제면 `type: fix` task(ID `FIX-<번호>`, milestone M5, scope는 그 영역, acceptance는 가능한 한 command)를 추가하고, 다른 Component의 문제면 그 Component에 알린다. 수정이 merge되면 조합 갱신 task로 새 조합을 검증한 뒤 사람은 실패했던 항목만 다시 확인한다(`06-verification.md` 4절).

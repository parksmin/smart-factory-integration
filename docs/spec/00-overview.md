# 00 개요

> 목적: 무엇을 만들고 언제 끝났다고 하는지, 시연에서 이 저장소의 역할, 구현 순서를 정한다.
> 읽어야 할 때: 계획(PLAN) 작업, milestone 완료 판단, 범위가 애매할 때.

## 1. 목표

integration은 Runtime Component가 아니다(Shared ARCHITECTURE 19.1). 이 저장소는 세 가지를 만든다.

1. **시스템 실행 정의**: 루트 `compose.yaml` 하나로 Mosquitto, TimescaleDB(PostgreSQL 17) 컨테이너 하나, Image Storage named volume, 네 Component(factory-simulator, predictive-maintenance, vision-inspection, factory-operations)를 띄운다. Component 이미지는 `COMPOSITION.json`에 고정한 commit의 각 저장소 루트 `Dockerfile`로 이 맥에서 빌드한다(`01-stack.md`).
2. **조합 고정**: 검증을 통과한 Component commit 네 개와 Shared 계약 commit을 `COMPOSITION.json`에, 검증 결과를 `VALIDATION.md`와 `validation/<run_id>.json`에 남긴다(`02-composition.md`).
3. **조합 검증**: 호스트 Python 검증 도구(`src/sf_integration/`)가 고정 조합을 띄우고, Broker를 관찰하고, simulator 보조 HTTP로 자극을 주고, DB를 읽기 전용으로 조회해 계약 준수(K-01~K-13), E2E-1~3, 과제 성능(P-1~P-4)을 자동 판정한다(`03-harness.md`~`06-verification.md`).

## 2. 완료 정의

아래가 모두 참이면 이 저장소는 완료다. 다른 Component 구현은 조건이 아니지만, C-05~C-08은 네 Component의 구현이 각 저장소 `main`에 있어야 실행할 수 있다(조율 C-06).

| ID | 관찰할 수 있는 결과 | 확인 |
|---|---|---|
| C-01 | `make test`(검증 도구 단위 테스트)와 `make static`(compose 문법, 조합·계약·기록 일치)이 통과하고, GitHub Actions `Integration Static / static`이 같은 두 명령으로 통과한다 | 자동, `06-verification.md` 2·5절 |
| C-02 | `make e2e-functional`이 `COMPOSITION.json`의 commit으로 checkout·빌드한 이미지로 스택을 띄우고, `docker compose up --wait`가 180초 안에 끝나며 그 뒤 60초 안에 Operations `/readyz`가 200이다 | 자동, `03-harness.md` 4절 |
| C-03 | 같은 실행에서 계약 검사 K-01~K-13이 모두 통과한다 | 자동, `04-contract.md` |
| C-04 | 같은 실행에서 E2E-1(센서 흐름)·E2E-2(검사 흐름)·E2E-3(Interlock·Alarm·재가동)의 모든 단계가 제한 시간 안에 통과한다 | 자동, `05-scenarios.md` |
| C-05 | `make e2e`(성능 구간 300초 포함)에서 P-1(PdM 추론 100 ms, 최댓값 기준)·P-2(PdM 이진 F1 ≥ 0.80 수집)·P-3(Dashboard 5초, 최댓값 기준. 렌더링 예산 `R`은 C-08의 M-07이 확인)이 통과하고 P-4 참고값이 기록된다 | 자동, `06-verification.md` 3절 |
| C-06 | `SHARED_CONFIG.json` `contract_ref`가 여덟 Interface가 모두 확정된 Shared commit `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`(조율 C-20, Shared PR #7 merge)이고, 계약 검사 코드의 기준 commit 표기가 같다 | 자동, `02-composition.md` 6절 |
| C-07 | main의 `COMPOSITION.json`이 C-06의 계약 commit과 네 Component commit을 담고, 같은 조합으로 C-05를 통과한 `validation/<run_id>.json`(`result: "pass"`)과 `VALIDATION.md` 행이 함께 있으며 `validate.py --remote`와 `make static`이 통과한다 | 자동, `02-composition.md` 4·5절 |
| C-08 | 시스템 5분 시연(3절)을 사람이 끝까지 진행하고 `06-verification.md` 6절 확인 항목을 통과시켰다 | 사람 task |

## 3. 시연 흐름에서의 역할

integration은 화면이 없다. 시연 환경을 띄우고 내리는 명령과 순서를 소유한다. 시연 스택은 `make demo-up`으로 띄운다(`01-stack.md` 7절). 맥북 Chrome 창 두 개를 **서로 가리지 않게 나란히** 연다: simulator 화면 `http://localhost:8000`(제품 투입은 이 화면이 보이는 동안에만 일어난다, simulator A-17), Operations Dashboard `http://localhost:8080`.

이 시나리오는 simulator 시연(simulator `00-overview.md` 3절)과 Operations 시연(operations `00-overview.md` 3절)을 한 흐름으로 합친 것이다. Fault Level은 simulator 화면 슬라이더로 바꾼다.

| 시각 | 조작 | 보여 줄 것 |
|---|---|---|
| 0:00 | 시작(Fault Level 0) | simulator: 투입·이동·캡처. Dashboard: Conveyor `RUNNING`, State `NORMAL`, 진동·FFT Spectrum, 검사 결과가 2초마다 늘어남 |
| 0:40 | Fault Level 3 | 장비 흔들림 약간 증가, 약 1~2초 뒤 State `CAUTION`(HI 78~79, 경계 근처라 `NORMAL`과 섞일 수 있다). Alarm 없음 |
| 1:10 | Fault Level 6, 1분 20초 유지 | 약 1~2초 뒤 State `WARNING`, Alarm History `WARNING` 1건. 약 13초 뒤부터 결함 칩과 불량 검사 결과·Defect Rate 증가. 상관관계 칸이 "표본 부족"에서 값으로 바뀜 |
| 2:30 | Fault Level 9 | 약 1~2초 뒤 `CRITICAL` Alarm, Interlock `STOP`, simulator 라인 정지, Control History `INTERLOCK_CRITICAL`·`APPLIED`. PdM 칸이 "마지막 판정 · 라인 정지 중"으로 바뀜 |
| 3:20 | Fault Level 0으로 내린 뒤 Dashboard `START`(확인 창에서 확인) | Control History `OPERATOR_START`·`APPLIED`, 라인 재가동, 약 1~2초 뒤 새 판정 `NORMAL` |
| 4:00 | 정리 | Alarm·Control History, 상관관계, 최근 검사 썸네일, 터미널의 `make demo-watch`(Line Status·Alarm·Control 메시지) |
| 5:00 | 끝 | `make demo-down` |

Fault Level과 State의 대응은 PdM Health Index 목표 `100·(1 − (f/10)^1.3)`(조율 C-19)에서 나온 예상값이다(3 → 79, 6 → 48, 9 → 13).

## 4. 범위

| 한다 | 하지 않는다 |
|---|---|
| 시스템 `compose.yaml`, Mosquitto 설정, named volume, DB 서비스와 DDL 적용 | Runtime 로직, Runtime Topic 발행(검증 도구는 관찰자) |
| 고정 commit checkout·로컬 빌드, `COMPOSITION.json`·`VALIDATION.md`·결과 파일 | 이미지 레지스트리 게시, 이미지 digest로 조합 고정 |
| 계약 검사 K-01~K-13, E2E-1~3, 성능 P-1~P-4 자동 판정 | DDL 작성, DB 쓰기(검증 조회는 읽기 전용 트랜잭션) |
| simulator 보조 HTTP(`PUT /api/fault-level`, `fake_renderer.py`)와 Operations `POST /api/conveyor`로 자극(조율 C-14) | 다른 Component 코드 수정, 모델 지표 산출(수집만), Vision FPS·mAP(현재 범위 제외) |
| 시연 스택 기동·정리 명령 | 장애 주입·복구·중복·유실 시나리오, 운영 수준 보안·HA·성능(Shared 2절) |
| CI 정적 검사(다른 private 저장소 없이 가능한 것) | CI에서 조합 기동·E2E(다른 private 저장소를 checkout할 수 없다) |
| 교차 Component 문제의 재현 근거 기록과 Shared MESSAGE 게시 | 계약 결정(Shared 책임자) |

## 5. 경계와 외부 의존

- 외부와 주고받는 것은 `AGREEMENTS.md`가 전부다. 계약 기준은 Shared(`contract_ref`), 실행 조건은 각 Component spec의 AGREEMENTS(simulator A-17, PdM A-05·A-06, vision V-04~V-07, operations A-08~A-11)다.
- 소유: `compose.yaml`, `docker/mosquitto.conf`, `COMPOSITION.json`, `VALIDATION.md`, `validation/`, 검증 도구와 그 판정 기준.
- 의존: Docker Desktop(Docker 28, Compose v2), `gh` 인증(다른 private 저장소 clone), 인터넷(첫 빌드), Shared 원격 저장소.

## 6. 구현 순서 (계획 입력)

계획 작업이 `agent/PLAN.yaml`로 옮길 milestone과 task 후보다. task 하나가 PR 하나이고 앞 task가 merge된 뒤 시작한다. acceptance는 자동 검사만 쓴다(`DECISIONS.md` D-03). scope 열은 glob이다. BOOT-1(M0)은 plan 단계에서 끝낸다(조율 C-09). plan PR은 CODEOWNERS placeholder를 `@dltndn`으로 바꾼다(조율 C-15).

| milestone | task | 내용 | scope | 읽을 spec |
|---|---|---|---|---|
| M1 계약과 골격 | INT-1 `contract_ref` | `SHARED_CONFIG.json` `contract_ref`를 `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`로 채택(`90-shared.md` 1절로 세 문서를 그 commit에서 읽을 수 있는지 확인), `docs/ARCHITECTURE.md` 0절 표에 채택 사실 한 줄 | `SHARED_CONFIG.json`, `docs/ARCHITECTURE.md` | 02 6절 |
| | INT-2 골격 | `pyproject.toml`, `requirements*.txt`, `Makefile`(venv, test), `.gitignore`, `src/sf_integration/` 패키지 골격(`__main__`, `timefmt`, `composition` 읽기·검증), 단위 테스트, verify에 `unit` 추가 | `src/**`, `tests/**`, `pyproject.toml`, `requirements*.txt`, `Makefile`, `.gitignore`, `agent/config.yaml` | 03, 06 |
| | INT-3 스택 | `compose.yaml`, `docker/mosquitto.conf`, `.env.example`, `candidate`·`fetch`·`build`·`up`·`down`·`demo-*` 명령, `check-static`, `.github/workflows/integration-static.yml`, verify에 `static` 추가. 후보 조합(`.work/`)으로 스택 기동 확인 | `compose.yaml`, `docker/**`, `.env.example`, `src/**`, `tests/**`, `Makefile`, `.github/workflows/integration-static.yml`, `agent/config.yaml` | 01, 02, 03 |
| M2 검사기 | INT-4 관찰과 계약 검사 | MQTT 기록기, K-01~K-13 검사 함수, JPEG 확인, Shared 예시 fixture와 단위 테스트 | `src/**`, `tests/**` | 03, 04 |
| | INT-5 시나리오 | 자극(simulator·Operations HTTP), DB·볼륨 조회, 구간 A~D 실행과 E2E-1~3 판정, `e2e-functional` 명령과 결과 파일 작성 | `src/**`, `tests/**`, `Makefile` | 03, 05 |
| | INT-6 성능 | 구간 E, P-1~P-4 수집·판정, `e2e` 명령 | `src/**`, `tests/**`, `Makefile` | 05, 06 3절 |
| M3 첫 검증 조합 | INT-7 조합 검증 | 네 Component main commit으로 `COMPOSITION.json` 작성, `make e2e` 통과, `record`로 `validation/<run_id>.json`·`VALIDATION.md` 기록(조합 갱신 PR, `02-composition.md` 4절) | `COMPOSITION.json`, `VALIDATION.md`, `validation/**` | 02, 06 |
| | INT-8 안내와 verify | verify에 `e2e` 추가, `README.md`를 integration 실행·검증 안내로 교체(템플릿 안내 제거, ARCHITECTURE 11.1절 3번), `docs/COMPONENT.md` 실행 절 갱신 | `README.md`, `docs/COMPONENT.md`, `agent/config.yaml` | 03 2절, 06 4절 |
| M4 사람 확인 | HUM-1 (`owner: human`) | 시스템 5분 시연(3절)과 확인 항목 | 없음 | 06 6절 |

- 계약 검사(K-01~K-13)의 기준은 처음부터 Shared `cb6dc3c`다. 조율 C-20의 Shared PR #7이 이 spec 작성 중 merge되어 여덟 Interface가 모두 확정되었다(`DECISIONS.md` D-04).
- INT-3~INT-6의 스택 기동 확인은 네 Component의 `Dockerfile`과 구현이 각 main에 있어야 한다(조율 C-06). 없으면 해당 task는 멈추고 조율 agent에 알린다(가짜 이미지를 만들어 통과시키지 않는다). 기동이 필요 없는 부분(단위 테스트, 정적 검사)은 먼저 진행한다.
- INT-7은 네 Component 구현(PdM `models/v1` 포함)이 main에 있어야 시작한다. 조합 갱신 PR에는 다른 변경을 섞지 않으므로(Shared 19.1) 문서·verify 변경은 INT-8로 나눴다. 실패하면 `COMPOSITION.json`을 main에 올리지 않고 재현 근거를 PR과 Shared MESSAGE로 남긴다(`02-composition.md` 5절).
- 발견된 결함은 해당 영역의 수정 task로 추가한다. 다른 Component의 결함은 고치지 않고 알린다.
- 계획(`docs/plan/`)은 위 표를 입력으로 INT-3·INT-5·INT-6을 스택 없이 끝나는 A와 스택이 필요한 B로 나누고, B를 새 milestone M3(스택 실행)에 모아 M1~M5로 다시 묶었다. `candidate`는 INT-2로 옮겼다(`DECISIONS.md` D-27). 실행 기준은 `agent/PLAN.yaml`이다.

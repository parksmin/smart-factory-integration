# Integration — Component 도메인 설명

시스템 내 책임은 Shared `docs/ARCHITECTURE.md` 19절이 기준이다. Runtime 컴포넌트가 아니라 Shared Infrastructure 실행 정의와 Component 조합 검증을 맡는 저장소다. 이 파일은 그 범위 안에서 저장소 수준의 세부를 적는다. 구현 기준은 `docs/spec/`(먼저 `docs/spec/README.md`)이고, 설계의 배경과 근거는 `docs/ARCHITECTURE.md`에 있다. 실행 순서는 `docs/plan/`에 있다.

Agent가 계획·구현·검증할 때 참조하는 이 Component의 도메인 슬롯이다. `agent/core`의 절차는 도메인을 모르므로 도메인 지식은 이 파일에만 둔다. 사람이 리뷰한다.

## 목적과 책임

네 Runtime Component(factory-simulator, predictive-maintenance, vision-inspection, factory-operations)와 Shared Infrastructure(Mosquitto, TimescaleDB, Image Storage 볼륨)를 루트 `compose.yaml` 하나로 띄우는 시스템 실행 정의를 소유하고, 검증을 통과한 Component commit 네 개와 Shared 계약 commit을 `COMPOSITION.json`에 고정한다. 호스트 Python 검증 도구(`src/sf_integration/`)가 고정 조합을 띄워 Broker를 관찰하고, simulator 보조 HTTP·Operations 운영자 API로 자극을 주고, DB를 읽기 전용으로 조회해 계약 준수(K-01~K-13), E2E-1~3, 과제 성능(P-1~P-4)을 자동 판정하고 결과를 `VALIDATION.md`와 `validation/<run_id>.json`에 남긴다. 완료 정의는 `docs/spec/00-overview.md` 2절(C-01~C-08)이다.

## 경계

- 하지 않는 일: Runtime 로직과 Runtime Topic 발행(검증 도구는 관찰자), 다른 Component 코드·DDL 수정, DB 쓰기, 이미지 레지스트리 게시, 모델 지표 산출(PdM 평가 파일을 수집만), Vision FPS·mAP 측정(현재 범위 제외), 장애 주입·복구 시나리오, 운영 수준 보안·HA·성능, CI에서 조합 기동·E2E(다른 private 저장소를 checkout할 수 없다), 계약 결정(Shared 책임자). 자세한 표는 `docs/spec/00-overview.md` 4절.
- 소유하는 데이터·자원: `compose.yaml`, `docker/mosquitto.conf`, `.env.example`, `COMPOSITION.json`, `VALIDATION.md`, `validation/`, 검증 도구와 판정 기준(K·E·P·R·S 검사), `Makefile` 명령, CI 워크플로 `integration-static.yml`, 작업 사본 `.work/`(git 무시).
- Integration Component다. 조합·검증 대상은 `factory-simulator`(`dltndn-personal-project/smart-factory-simulator`), `predictive-maintenance`(`…/smart-factory-pdm`), `vision-inspection`(`…/smart-factory-vision-inspection`), `factory-operations`(`…/smart-factory-operations`) 네 개다(`docs/spec/02-composition.md` 1절). 다른 Component의 결함은 고치지 않고 재현 근거를 남겨 조율 agent에 알린다.

## 용어

| 용어 | 뜻 |
|---|---|
| 조합(composition) | Shared 계약 commit 하나와 네 Component commit(전체 40자리 SHA)의 묶음. main의 `COMPOSITION.json`에는 `make e2e`를 통과한 조합만 있다 |
| 후보 조합 | `.work/composition.candidate.json`(git 무시). `COMPOSITION.json` 전이나 새 조합 시험에 쓰고 기록할 수 없다 |
| 검증 스택 / 시연 스택 | 같은 `compose.yaml`을 프로젝트 `sf-e2e`(포트 21883·28000·28080) / `smart-factory`(1883·8000·8080)로 띄운 것 |
| 관찰기 | 검증 도구의 MQTT 구독자(`integration-e2e-<pid>`, `factory/#` QoS 1). 발행하지 않는다 |
| 구간 A~E | 한 번의 검증 실행 안의 자극 순서. A 센서 흐름(E2E-1), B 검사 흐름(E2E-2), C Interlock, D 재가동(E2E-3), E 성능 300초(`full`만) |
| `functional` / `full` | 구간 A~D만 / A~E 모두 실행하는 모드(`make e2e-functional` / `make e2e`). 기록은 `full`만 |
| 검사 ID | 완료 정의 C-xx, 준비 R-x, 정적 S-x, 계약 K-01~K-13, E2E E1.x·E2.x·E3.x·EE.x, 성능 P-x(`docs/spec/DECISIONS.md` D-20) |
| 결과 파일 | 검증 실행마다 쓰는 `.work/runs/<run_id>/result.json`. `record`가 통과한 `full` 결과를 `validation/<run_id>.json`으로 복사한다 |
| `CONTRACT_REF` | `src/sf_integration/contract.py`의 상수. `SHARED_CONFIG.json` `contract_ref`와 같아야 한다(S-1) |

## 구조

task `scope` glob의 기준이다. 원본은 `docs/spec/03-harness.md` 2·3절과 `docs/spec/01-stack.md`이며, 각 경로는 표의 task가 만든다(`docs/plan/00-overview.md`).

| 경로 | 역할 | 만드는 task |
|---|---|---|
| `src/sf_integration/**` | 검증 도구(`__main__`, `timefmt`, `composition`, `stack`, `observer`, `contract`, `jpeg`, `probes`, `scenarios`, `perf`, `report`, `static`, `run`) | INT-2~INT-6B(모듈별 task는 `docs/plan/03-harness.md` 1절) |
| `tests/**` | pytest 단위 테스트와 fixture(Shared 예시 Payload). Docker·네트워크를 쓰지 않는다 | INT-2~INT-6B |
| `Makefile`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `.gitignore` | 명령 진입점, pytest 설정, 의존 고정(`paho-mqtt`, `pytest`), 무시 파일 | INT-2(`Makefile` 대상은 그 명령을 만든 INT-3A·INT-3B·INT-5B·INT-6B가 더함) |
| `compose.yaml`, `docker/mosquitto.conf`, `.env.example` | 시스템 실행 정의 | INT-3A |
| `.github/workflows/integration-static.yml` | CI 정적 검사(`make test`, `make static`) | INT-3A |
| `COMPOSITION.json`, `VALIDATION.md`, `validation/**` | 검증 조합과 기록 | INT-7(조합 갱신 PR) |
| `docs/**` | 구현 spec(`docs/spec/`), 계획(`docs/plan/`), 리뷰 기록, 아키텍처 초안, 이 파일 | - |
| `agent/**`, `SHARED_CONFIG.json`, `SHARED_ISSUE_STATUS.yaml` | 작업 절차와 계획, Shared 연결 설정과 Issue 검토 기록 | INT-1(`contract_ref`) |

commit하지 않는 경로: `.work/`(Component 소스 checkout, `composition.env`, `down -v` 전용 `composition.placeholder.env`(D-30), 후보 조합, 실행 로그 `runs/`), `.venv/`, `.env`.

## 외부 의존과 계약

- Shared 계약: task의 `contract`에 적고 `agent/core/process/90-shared.md` 1절로 `contract_ref` 기준 문서를 읽는다. `contract_ref`는 여덟 Interface가 모두 확정된 Shared `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`이다(INT-1에서 채택). 계약 검사 기준도 이 commit이다(`docs/spec/DECISIONS.md` D-04, 조율 결정 C-05·C-20).
- 다른 Component의 실행 조건·관찰 지점·측정 출력과 integration의 약속은 `docs/spec/AGREEMENTS.md` I-01~I-06이다. 원본은 각 Component spec의 AGREEMENTS(simulator A-17, PdM A-05·A-06, vision V-04~V-07, operations A-08~A-11)다.
- 그 외 의존: 네 Component 저장소(private, 루트 `Dockerfile`, operations `db/schema.sql`, PdM `models/v1/report/metrics.json`), Docker Desktop(Docker 28, Compose v2), Infra 이미지 `eclipse-mosquitto:2.1.2-alpine`·`timescale/timescaledb:2.30.1-pg17`, Python 3.12, paho-mqtt 2.1.0, pytest 9.1.1, GNU Make, `gh` 인증(`gh auth git-credential`로 private 저장소 clone), 인터넷(첫 빌드).

## 실행·검증 환경

원본은 `docs/spec/03-harness.md` 2절(명령과 `Makefile`)과 `docs/spec/06-verification.md`다. 시간은 이 맥(Apple M1, Docker VM 8 CPU·3.8 GiB)에서 이미지 캐시가 있을 때 INT-3B~INT-7이 잰 값이다.

- 검증 도구 진입점: `PYTHONPATH=src .venv/bin/python -m sf_integration <명령>`(`candidate`, `fetch`, `build`, `run`, `record`, `check-static`, `demo-up`, `demo-down`, `demo-watch`). 보통은 아래 `make` 대상을 쓴다. `COMPOSITION` 변수(기본 `COMPOSITION.json`)로 후보 조합을 줄 수 있다.
- 단위·정적: `make venv`(첫 번만), `make test`(Docker 안 씀), `make static`(S-1~S-5: 계약 commit 일치, compose 문법, K-12 정적 조건, 조합 형식, 조합과 기록 일치). 수 초. CI `Integration Static / static`이 같은 두 명령을 실행한다.
- 조합: `make candidate`(네 Component `main`으로 `.work/composition.candidate.json`), `make fetch`(`.work/src/` checkout, 약 6초), `make build`(프로젝트 `sf-e2e`, 첫 빌드 10분 이상, 캐시 있으면 약 2~5초).
- 검증 실행(프로젝트 `sf-e2e`, 포트 21883·28000·28080, 끝나면 도구가 `down -v`): `make e2e-functional`(구간 A~D, 약 1분 30초~2분), `make e2e`(구간 A~E, 성능 300초 포함, 약 7분). 결과 파일은 `.work/runs/<run_id>/result.json`.
- 기록: `make e2e` 통과 뒤 `PYTHONPATH=src .venv/bin/python -m sf_integration record .work/runs/<run_id>/result.json` → `validation/<run_id>.json`, `VALIDATION.md` 첫 절(조합 갱신 절차는 `docs/spec/02-composition.md` 4절). 첫 검증 조합은 INT-7의 `20260926T224823Z`다.
- 시연(프로젝트 `smart-factory`, 포트 1883·8000·8080): `make demo-up`(fetch·build·`up --wait`·`/readyz`, 약 20초) → Chrome 두 창 `http://localhost:8000`·`http://localhost:8080` → `make demo-watch` → `make demo-down`. 흐름은 `docs/spec/00-overview.md` 3절. 시연과 검증 스택을 동시에 띄우지 않는다.
- 필요한 것: Docker Desktop 실행(VM 메모리 약 3.8 GiB, 여섯 컨테이너 합계 약 340 MB 사용, 부족하면 사람이 늘린다), `gh auth` 로그인, 첫 빌드에 인터넷(`docs/spec/HUMAN.md` H-1). 호스트에 `mosquitto`·`psql`은 없어도 된다(컨테이너 안의 것을 쓴다).

공통 검증 명령은 `agent/config.yaml`의 `verify`에 둔다: `agent-files`(BOOT-1), `unit`(INT-2, `make test`), `static`(INT-3A, `make static`), `e2e`(INT-8, `make e2e-functional`). 추가 시점과 명령은 `docs/spec/06-verification.md` 4절에 고정되어 있다. `e2e`는 Docker Desktop과 `COMPOSITION.json`이 필요하고, 스택을 띄우는 실행은 조율 agent의 허가를 받는다(`docs/plan/README.md` 5절). `make e2e`는 공통 verify에 넣지 않고 조합 갱신 task의 acceptance와 `record` 입력으로만 쓴다.

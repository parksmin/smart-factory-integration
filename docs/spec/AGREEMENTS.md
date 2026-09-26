# 교차 Component 약속

> 목적: integration이 다른 Component·Shared에 기대는 것(실행 조건, 관찰 지점, 측정 출력)과 integration이 약속하는 것(시스템 실행 정의, 검증 도구의 행동)을 정한다.
> 읽어야 할 때: `compose.yaml`·검증 도구가 다른 Component의 값을 쓸 때, 다른 Component가 integration의 실행 방식을 알아야 할 때.
> 지위: 계약(Topic·Payload·ID·timestamp)은 Shared `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`가 원본이다(`04-contract.md`). 여기의 의존 항목은 각 Component spec(main)의 AGREEMENTS가 원본이며, 이 파일은 integration이 그중 무엇을 어떻게 쓰는지 적는다. integration은 다른 Component에 변경을 요구하지 않는다.
> 참고한 원본: factory-simulator `main@ee5654d6e2901572d47314d7f75a91e3a326c0b1`, predictive-maintenance `main@23c3ceda0c38b0c203b96bb7c05a2942f725d4e5`, vision-inspection `main@166ee718e80a90387d11b8539ac6abec42088831`, factory-operations `main@ffb2c4c66749c26449b547cb0e805d485c0ca85e`의 `docs/spec/`(2026-09-27, 각 저장소 `origin/main`에서 읽음).

항목 형식: **의존·약속**, **근거**, **integration에서 쓰는 곳**, **맞출 Component**.

## 목록

| ID | 항목 | 방향 | 맞출 Component |
|---|---|---|---|
| I-01 | factory-simulator 실행 조건과 검증 보조 수단 | 의존 | 없음 |
| I-02 | predictive-maintenance 실행 조건, 측정 출력, 평가 파일 | 의존 | 없음 |
| I-03 | vision-inspection 실행 조건 | 의존 | 없음 |
| I-04 | factory-operations 실행 조건, DB, 관찰 지점, 제안에 대한 답 | 의존 | factory-operations(DB 열 이름 유지) |
| I-05 | Shared 계약 채택과 통합·릴리스 조건 | 의존 | 없음 |
| I-06 | integration의 시스템 실행 정의와 검증 도구 행동 | 약속 | 모든 Component |

factory-simulator에 바라는 변경은 없다(조율 C-00, C-15).

## I-01 factory-simulator

**의존**
- 실행(simulator A-17, 09-runtime): 저장소 루트 `Dockerfile`, build arg `GIT_COMMIT`, 환경 변수 `MQTT_URL=mqtt://mosquitto:1883`·`IMAGE_ROOT=/data`, 컨테이너 포트 8000, 이미지 HEALTHCHECK(`/healthz`), `/data` 쓰기 마운트, root 실행, Broker가 늦게 떠도 기동·재연결.
- Broker(A-17): Mosquitto `2.1.2-alpine`, 익명, 1883. integration은 내장 `/mosquitto-no-auth.conf` 대신 같은 조건의 설정 파일을 쓴다(`DECISIONS.md` D-11). A-17의 조건(버전, 익명, 1883)은 모두 만족한다.
- 초기화(A-09): 볼륨과 DB를 함께 지운다(`down -v`).
- 검증 보조(조율 C-14, Runtime 계약 아님): `PUT /api/fault-level {"value": n}`(06-internal-api 3절), 컨테이너 안 `python scripts/fake_renderer.py --url http://127.0.0.1:8000 --count N --timeout T`(10-verification 3.6절, stdout `{"product_ids": [...]}`). fake renderer의 의존(`websockets`)은 이미지에 있다(`server/requirements.txt`).
- 기본 seed(20260925)와 설정으로 돈다. integration은 simulator 설정을 바꾸지 않는다.

**integration에서 쓰는 곳**: `01-stack.md` 1·2절, `03-harness.md` 5절, `05-scenarios.md`.

**맞출 Component**: 없음. simulator A-17 "맞출 Component: integration" 항목(compose 정의, Mosquitto 버전, 볼륨, 초기화 절차, 가짜 렌더러를 쓴 제품 흐름 검증)을 위 곳에서 모두 맞췄다.

## I-02 predictive-maintenance

**의존**
- 실행(PdM A-06, 07 5절): 루트 `Dockerfile`, build arg `GIT_COMMIT`, 필수 환경 변수 `MQTT_URL` 하나, 포트·볼륨·DB 없음, Model Bundle(`models/v1`)이 이미지 안에 있음, HEALTHCHECK(`python -m pdm.healthcheck`, MQTT 연결·구독 뒤 `healthy`), 재시작 정책 권장 `"no"`.
- 측정 출력(PdM A-05, 06 6절): 결과마다 stdout `PDM_TIMING {…,"latency_ms":…,"rc":…}`, 이미지 안 `python -m pdm.latency_report`(stdin 로그 → JSON 한 줄 `count`, `p50_ms`, `p95_ms`, `max_ms`, `over_100ms`, `rc_nonzero`).
- 평가 파일(PdM 05 7절): 고정 commit의 `models/v1/report/metrics.json`(`model_version`, `binary.f1`, `binary.positive` 등).
- PdM Result `model_version`을 항상 넣는다(Shared INTERFACES PdM Result, PdM 구현 약속).

**integration의 답**: PdM A-05가 integration spec에 맡긴 "통합 지표"의 판정 기준은 두지 않고 참고값으로 기록한다(`DECISIONS.md` D-15, P-4). 과제 판정은 `latency_ms` 최댓값 ≤ 100 ms(P-1)로, PdM의 Component 판정(최댓값, `rc ≠ 0` 0건)과 같은 규칙이다.

**integration에서 쓰는 곳**: `01-stack.md` 1·2절, `06-verification.md` 3.1·3.2절.

**맞출 Component**: 없음. PdM A-05·A-06·A-08의 "맞출 Component: integration" 항목을 위와 `04-contract.md`(PdM Result·PdM Spectrum 검사, Ground Truth 부재)에서 맞췄다.

## I-03 vision-inspection

**의존**
- 마운트(V-04, 조율 C-16): `image-storage:/data:ro`, `IMAGE_ROOT=/data`.
- 실행(V-05): 루트 `Dockerfile`, build arg 없음, 환경 변수 `MQTT_URL`·`IMAGE_ROOT`, 포트 없음, HEALTHCHECK(`healthy` = Product Created 구독 SUBACK), 재시작 정책 없음. E2E는 `healthy` 뒤 제품 생산을 시작한다(`docker compose up --wait` 뒤 fake renderer, D-12).
- MQTT(V-07): client id `vision-inspection`은 시스템에서 유일해야 한다. integration의 client id는 `integration-` 접두사를 쓴다(I-06).
- 관측 로그(V-06)는 쓰지 않는다. Payload 검사로 충분하다.

**integration에서 쓰는 곳**: `01-stack.md` 1·2절, `03-harness.md` 6절.

**맞출 Component**: 없음.

## I-04 factory-operations

**의존**
- DB(operations A-08, 05 4절): `timescale/timescaledb:2.30.1-pg17`, 컨테이너·DB 하나, 스키마 `public`, 고정 commit의 `db/schema.sql` 한 파일(확장 생성 포함, 반복 실행 가능), initdb 마운트 적용, 준비 확인 `pg_isready -h 127.0.0.1`과 `schema_info` 버전 1.
- DB 계정: A-08이 integration에 맡겼다. integration은 `factory`·`factory`·`factory`(사용자·비밀번호·DB, `.env`로 바꿀 수 있음)로 정하고 `DATABASE_URL=postgresql://factory:factory@db:5432/factory`를 Operations에만 준다.
- 검증 조회에 쓰는 테이블·열(스키마 버전 1, operations 05 4절): `sensor_chunk`(`sensor_id`, `timestamp`, `seq`, `fault_level`), `equipment_state`(`sensor_id`, `timestamp`, `state`, `health_index`, `anomaly_score`), `product`(`product_id`), `inspection`(`product_id`, `timestamp`, `image_path`, `defect`, `defect_type`, `confidence`, `bbox`, `judgement_source`, `health_index_at_time`, `pdm_timestamp_at_time`), `control`(`command_id`, `command`, `reason`, `origin`, `result`, `trigger_timestamp`), `alarm`(`alarm_id`, `severity`).
- 실행(A-09): 루트 `Dockerfile`, build arg `GIT_COMMIT`, 환경 변수 `MQTT_URL`·`DATABASE_URL`·`IMAGE_ROOT`, 컨테이너 포트 8080, `image-storage:/data:ro`, 기본 `CMD`, `/healthz`(응답 `commit` = `GIT_COMMIT`)·`/readyz`.
- 관찰 지점(A-10, 06 3절): `GET /api/snapshot`의 `line.timestamp`, `pdm.timestamp`, `spectrum.timestamp`, `vibration.timestamp`, `inspections[].product_id`, `alarms[].alarm_id`, `controls[].command_id`·`result`. 브라우저 polling 1.0초.
- 운영자 명령(06 2절): `POST /api/conveyor {"command":"START"}` → 202 `{"command_id", …}`.
- 동작(A-11): `CRITICAL` → STOP(`reason: INTERLOCK_CRITICAL`, `command_id` = DB `control.command_id`), Alarm Event(A-02 = Shared Alarm Event), 자동 `START` 없음.

**Operations 제안에 대한 답**
- `/readyz`를 E2E 시작 조건으로: **받는다**(`DECISIONS.md` D-12).
- E2E-3 단계 2 제한 시간 "`CRITICAL` 수신 뒤 2초": **받는다**(`DECISIONS.md` D-13). `CRITICAL` Alarm Event에도 같은 2초를 쓴다.
- Dashboard 5초를 operations 08 4.1절 방법으로: **받는다**. 반영되지 않은 이벤트(10초)를 실패로 두는 규칙을 더했다(`DECISIONS.md` D-16).

**integration에서 쓰는 곳**: `01-stack.md` 1·2·4절, `03-harness.md` 4·5절, `05-scenarios.md`, `06-verification.md` 3.3절.

**맞출 Component**: factory-operations — 위 테이블·열 이름을 바꾸면(스키마 버전을 올리면) integration 검사도 바꿔야 한다. operations A-08 "스키마 버전" 규칙대로 PR 본문에 적고 조율 agent에 알려 주기를 바란다. 그 밖에는 없다.

## I-05 Shared

**의존**
- 계약: `contract_ref` = `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`(조율 C-05·C-20). 이 commit에서 쓰이는 Interface 여덟 개가 모두 확정이다.
- Shared ARCHITECTURE 19절 "통합·릴리스 조건: … 세부 조건은 미정": integration의 합격 기준은 이 spec이 정한다 — `COMPOSITION.json` 조합에서 `make e2e`의 R·K·E·P 검사 전부 통과(`00-overview.md` C-03~C-05, `02-composition.md` 4절).

**Shared DOCUMENT_CHANGE**: 올리지 않는다. 계약에 빈 곳이 없고, 릴리스 세부 조건은 integration 저장소 소유 범위다. Shared 19절에 "세부 조건은 integration spec" 한 줄을 넣을지는 조율 agent가 정한다(필요하면 별도 Shared 작업).

## I-06 integration이 약속하는 것

- 시스템 실행 정의(`01-stack.md`): 서비스 이름 `mosquitto`, `db`, `factory-simulator`, `predictive-maintenance`, `vision-inspection`, `factory-operations`. 각 Component의 요구 환경 변수만 기본값으로 준다. Image Storage 쓰기는 simulator만, 나머지 `:ro`. DB 연결 정보는 Operations에만. 호스트 노출은 `127.0.0.1`만. 재시작 정책 없음. 기본 `ENTRYPOINT`·`CMD`를 바꾸지 않는다.
- 초기화: 매 검증 실행과 시연 종료에 Image Storage와 DB를 함께 지운다.
- 검증 도구: Runtime Topic에 발행하지 않는다. client id는 `integration-` 접두사(`integration-e2e-<pid>`, `integration-retained-<pid>`)만 쓴다. 자극은 `03-harness.md` 5절 수단(simulator `PUT /api/fault-level`·fake renderer, Operations `POST /api/conveyor`)만 쓴다. DB는 읽기 전용 트랜잭션으로만 조회한다.
- 조합: main의 `COMPOSITION.json`에는 통과한 조합만 올린다. 실패하면 Component를 고치지 않고 재현 근거(검사 ID, 조합, 결과 파일 `detail`, 로그 발췌)를 PR·task 결과에 남기고 조율 agent에 알린다. Shared MESSAGE 게시는 사용자(조율 agent)가 요청할 때 한다(`02-composition.md` 4절, `AGENTS.md` Shared 절).

## ARCHITECTURE 미결 사항 → 해결 위치

| `docs/ARCHITECTURE.md` | 해결 |
|---|---|
| Q-04 DB 인스턴스·이름·연결 정보 | 컨테이너 하나, DB 하나, 계정 `factory`(I-04, `01-stack.md` 4절) |
| Q-08 DDL 위치·형식·순서·확장 | `db/schema.sql` initdb 마운트(`01-stack.md` 4절, D-10) |
| Q-13 통합·릴리스 조건 세부 | `00-overview.md` C-03~C-05, `05-scenarios.md` 제한 시간, `06-verification.md` 3절 판정(반복 없이 한 실행, 최댓값 기준, 허용 실패 0) |
| Q-16 PdM Result와 입력 chunk 대응 | Shared PdM Result `timestamp` = 마지막 chunk + 0.1초, `window_start` = 첫 chunk. K-07(`04-contract.md` 5절) |
| Q-17 성능 측정 방법 | P-1(PdM `PDM_TIMING`), P-3(operations 4.1절 방법), P-4 참고(`06-verification.md` 3절) |
| Q-18 모델 지표 제출 형식 | PdM `models/v1/report/metrics.json` 수집(P-2, D-17) |
| Q-21 Alarm Event 소비자·Schema | Shared Alarm Event(소비자 없음, integration 관찰). E2.7, E3.3, K 검사 |
| Q-24 CODEOWNERS | 조율 C-15: plan PR에서 `@dltndn`으로 바꾼다 |
| 4.1 DB 이미지 태그 | `timescale/timescaledb:2.30.1-pg17`(operations A-08) |
| 4.2·4.3·4.4 Component 실행 형태, 포트, 환경 변수 | `01-stack.md` 1·2·6절, I-01~I-04 |
| 4.3 DB 호스트 포트 `127.0.0.1:5432` | 노출하지 않음(D-09) |
| 4.5 DDL 적용 주체(검증 도구가 psql 실행) | initdb 마운트(D-10) |
| 5.2 절차의 스크립트 이름 | `python -m sf_integration fetch`·`build`(`03-harness.md` 2절) |
| 6.3 E2E 판정의 후속 확정(PdM Result, Alarm, DB, 제한 시간) | `05-scenarios.md` |
| 6.4 C-01~C-12 계약 검사 | K-01~K-13(`04-contract.md`, D-20·D-21) |
| 6.5 `verify`와 E2E 명령 구분 | `06-verification.md` 4절 |
| 7.2 목표 구조 | `03-harness.md` 2·3절, `01-stack.md` 5절(`scripts/` 대신 `src/sf_integration/`, `tests/contract`·`tests/e2e` 대신 단위 테스트 + `run` 명령) |
| 9.2 목표 실행 흐름 | `make e2e-functional`·`make e2e`·`make demo-*`(`03-harness.md` 2절) |
| 11.1-3 README 교체 | INT-8(`00-overview.md` 6절) |
| 12절 각 Component가 제공할 것 | I-01~I-04. 모두 각 spec에 있다 |

# Integration 저장소 아키텍처 (초안)

> 상태: **초안(Draft)**. Codex 리뷰(`docs/reviews/architecture-codex-1.md`)를 반영했다. 구현 기준은 뒤에 쓸 `docs/spec/`이다.
> 이 문서는 `integration` 저장소 내부 구조를 다룬다. 시스템 전체 아키텍처는 Shared `docs/ARCHITECTURE.md`가 원본이며, 이 문서와 충돌하면 Shared가 우선한다.

## 0. 문서 기준

| 항목 | 값 |
|---|---|
| Shared 저장소 | `dltndn-personal-project/smart-factory-shared-repository` |
| `SHARED_CONFIG.json`의 `contract_ref` | `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8` (INT-1에서 채택. 여덟 Interface 모두 확정, `docs/spec/DECISIONS.md` D-04) |
| 이 문서가 읽은 Shared ref | `d0c997c97129141d9853a42ce6e0d1f8f7309ae9` (2026-09-27 조회 시점의 `main` head). 첫 초안은 `6bcd2aad8e374a7e96f816051585a49cb5e30f86` 기준이었다 |
| 읽은 Shared 문서 | `docs/ARCHITECTURE.md`(특히 2, 4.3, 4.4, 5, 7, 8, 14, 19, 19.1절), `docs/INTERFACES.md`, `docs/CONVENTIONS.md` |
| 읽은 방법 | `agent/core/process/90-shared.md` 2절 방식으로 원격 기본 브랜치 commit을 고정하고 Contents API(`gh api`)로 조회했다. 로컬 `shared-repository/` 폴더는 읽지 않았다 |
| 맞출 실행 정의 | factory-simulator `main@ee5654d`의 `compose.yaml`, `Dockerfile`, `docs/spec/09-runtime.md`, `docs/spec/AGREEMENTS.md`(A-17 integration 실행 조건). factory-simulator는 완료된 Component이며 integration이 그 실행 방식에 맞춘다 |

위 "읽은 Shared ref"는 이 초안을 쓸 때의 **참고용** ref이며, 이 문서의 Topic, 필드, ID 형식 인용은 모두 그 ref 기준이다. 구현 기준은 채택한 `contract_ref`와 `docs/spec/`이다(`docs/spec/04-contract.md`가 `contract_ref` 본문과 대조했다).

표기 규칙:

- **확정**: Shared 문서(위 ref), factory-simulator의 실행 정의, 이 저장소의 `agent/core`에 근거가 있다. 근거를 괄호로 적는다.
- **결정**: 근거 문서는 없지만 integration이 소유한 범위라 이 문서에서 정했다. 이유를 함께 적는다.
- **후속 확정**: 다른 Component(predictive-maintenance, vision-inspection, factory-operations)의 spec이 main에 merge된 뒤 integration spec에서 확정한다. 지금은 기본안만 적는다.
- **미정**: 사람 또는 Shared의 결정이 필요하며 11절 질문 목록에 올렸다.

---

## 1. 목적과 위치

`integration`은 Smart Factory System의 **Runtime 컴포넌트가 아니다**. Shared 6·7절의 Runtime 데이터 흐름에 참여하지 않으며, 1절의 4개 핵심 컴포넌트에 포함되지 않는다 (ARCHITECTURE 19.1, 확정).

이 저장소가 하는 일은 세 가지다.

1. **Shared Infrastructure 실행 정의**: MQTT Broker, TimescaleDB, PostgreSQL, Image Storage 볼륨과 시스템 Docker Compose 정의 (19.1, CONVENTIONS 실행 환경, 확정)
2. **Component 조합 고정**: 검증 대상 Component의 revision과 Shared 계약 revision을 `COMPOSITION.json`에 고정한다 (19.1, `90-shared.md` 8절, 확정)
3. **조합 검증**: 고정된 조합으로 End-to-End 시나리오, Interface 준수, 시스템 수준 성능을 검증하고 `VALIDATION.md`에 기록한다 (19, 19.1, 확정)

### 1.1 "Integration"이라는 이름의 두 의미

| 구분 | 위치 | 뜻 |
|---|---|---|
| Runtime 데이터 통합 | Factory Operations & Control (ARCHITECTURE 4.4) | PdM·Vision 결과를 수집·결합하여 관제·제어한다 |
| 저장소 조합·호환성 검증 | 이 저장소 (ARCHITECTURE 19.1) | Component revision 조합이 계약대로 함께 동작하는지 확인한다 |

두 책임을 한 저장소에 두지 않는다. 검증 대상이 자신의 조합을 판정하지 않게 하고, 구현 변경과 조합 검증 변경이 한 task에 섞이지 않게 하기 위해서다 (19.1, 확정).

---

## 2. 책임과 경계

### 2.1 담당 (ARCHITECTURE 19.1, 확정)

| 책임 | 산출물 |
|---|---|
| Shared Infrastructure 실행 정의 | 시스템 Compose 파일, Broker 설정, 볼륨 정의, `.env.example` |
| Image Storage 볼륨 정의 소유 | Docker named volume 하나 (INTERFACES Image Reference, CONVENTIONS 실행 환경) |
| DB 초기화 | `COMPOSITION.json`에 고정한 `factory-operations` commit의 DDL을 **가져와 실행**한다. DDL을 작성하지는 않는다 |
| 검증 조합 고정 | `COMPOSITION.json` |
| 검증 기록 | `VALIDATION.md` |
| E2E 시나리오 검증 | ARCHITECTURE 7.1, 7.2, 7.3절 흐름 |
| Interface 준수 검사 | Payload Schema, ID 형식, AI 추론 입력의 Ground Truth 미포함 |
| 시스템 수준 성능 측정 | Dashboard 5초 이내 갱신, 통합 환경의 PdM Inference 시간. **Vision FPS는 현재 범위 제외** (2, 4.3절) |
| 교차 Component 문제 보고 | 관찰·재현 근거 기록과 Shared MESSAGE 게시 |
| 모델 지표 수집 | predictive-maintenance가 산출한 F1-Score 결과를 모아 `VALIDATION.md`에 기록. **Vision mAP@0.5는 현재 범위 제외** (19.1) |

### 2.2 하지 않는 것 (확정)

- **Runtime 로직**: 센서·제품 생성, 분석, 추론, 알람, Interlock 판단 등 어떤 Runtime 처리도 구현하지 않는다. 검증 도구가 MQTT를 구독하는 것은 관찰이며 Runtime 흐름에 참여하는 것이 아니다.
- **Runtime Topic 발행**: 검증 도구는 Runtime Topic에 메시지를 발행하지 않는다. 시나리오 자극은 simulator의 로컬 HTTP API(6.1절)로 준다.
- **다른 Component 구현 수정**: 문제를 발견하면 근거를 기록하고 MESSAGE를 게시한다 (`90-shared.md` 8절).
- **계약 결정**: Topic, Payload Schema, ID·Timestamp 규칙은 Shared가 정한다. 검증에 필요한 계약이 비어 있으면 Shared에 제기한다.
- **DB 테이블 스키마(DDL) 작성과 데이터베이스 기록**: Factory Operations & Control 소유 (4.4 Data Persistence). integration은 초기화 때 DDL을 실행하고, 검증 때는 SELECT만 한다(4.5절).
- **모델 지표 산출**: 평가 데이터셋을 가진 각 Component가 측정한다.
- **Production 수준 비기능 구성**: HA, Failover, 백업, TLS, 인증, Secret Vault, 자동 재시작·복구를 구성하지 않는다 (ARCHITECTURE 2, 12, 13절).

### 2.3 소유 자원

| 자원 | 소유 | 비고 |
|---|---|---|
| 시스템 Compose 파일, Broker 설정, 볼륨 정의 | integration | CONVENTIONS "시스템 compose 정의는 `integration`이 소유" |
| `COMPOSITION.json`, `VALIDATION.md` | integration | |
| E2E·계약 검사 코드와 결과 로그 | integration | |
| DB 스키마(DDL) | factory-operations | integration은 고정 commit에서 가져와 실행만 한다 |
| MQTT Topic·Payload 계약 | Shared | integration은 `contract_ref` 기준으로 읽기만 한다 |
| Component 컨테이너 빌드 정의(Dockerfile) | 각 Component | integration은 고정 commit의 Dockerfile로 로컬 빌드한다 (5.2절, 결정) |
| 각 Component의 단독 개발용 compose | 각 Component | 시스템 Compose에 병합하지 않는다. 실행 값(포트, 환경 변수, health check)의 참고 기준으로만 쓴다 |

---

## 3. 시스템 맥락

```mermaid
flowchart LR
    subgraph Shared["Shared 저장소 (계약 원본)"]
        ARCH["ARCHITECTURE / INTERFACES / CONVENTIONS"]
        ISSUES["issues/ (MESSAGE, DOCUMENT_CHANGE)"]
    end

    subgraph Components["Runtime Component 저장소"]
        SIM["factory-simulator"]
        PDM["predictive-maintenance"]
        VIS["vision-inspection"]
        OPS["factory-operations"]
    end

    subgraph INT["integration (Runtime 아님)"]
        COMP["COMPOSITION.json<br/>조합 고정 (commit SHA)"]
        BUILD["고정 commit checkout<br/>+ 로컬 docker build"]
        INFRA["시스템 Compose<br/>Broker, DB, Volume, Component"]
        TESTS["E2E / 계약 준수 / 성능 검증<br/>(호스트 Python)"]
        VAL["VALIDATION.md<br/>검증 기록"]
    end

    ARCH -- "contract_ref로 읽기" --> TESTS
    SIM & PDM & VIS -- "commit SHA 고정" --> COMP
    OPS -- "commit SHA 고정 + DDL 제공" --> COMP
    COMP --> BUILD --> INFRA
    INFRA --> TESTS
    TESTS --> VAL
    TESTS -. "교차 Component 문제: MESSAGE 게시" .-> ISSUES
```

- integration은 다른 Component의 **코드를 import하지 않는다**. 조합은 commit SHA로만 참조하고, 그 commit의 Dockerfile로 이미지를 만든다 (ARCHITECTURE 10절, 확정).
- Shared 문서는 원격에서 고정 commit으로 읽는다. 인접 로컬 폴더를 원본으로 쓰지 않는다 (`AGENTS.md` Shared 절, 확정).

---

## 4. Shared Infrastructure 실행 구성

### 4.1 구성 요소

| 서비스 | 구현 | 근거 | 상태 |
|---|---|---|---|
| 실행 방식 | Docker Compose, 시스템 compose는 integration 소유 | CONVENTIONS 실행 환경 | 확정 |
| MQTT Broker | Eclipse Mosquitto `2.1.2-alpine` | ARCHITECTURE 5.1, simulator `compose.yaml`, AGREEMENTS A-17 | 확정 |
| Time-Series DB + Relational DB | TimescaleDB 확장이 있는 PostgreSQL **컨테이너 하나** | ARCHITECTURE 5.2, 5.3 (역할만 나열하고 물리 인스턴스 수는 정하지 않음) | 결정(기본안). DB 이름·스키마 분리는 후속 확정 |
| Image Storage | Docker named volume 하나, 컨테이너 경로 `/data` | INTERFACES Image Reference, CONVENTIONS 실행 환경, A-17 | 확정 |

TimescaleDB는 PostgreSQL 확장이므로 한 인스턴스가 5.2절(시계열)과 5.3절(관계형) 역할을 모두 맡을 수 있다. toy 범위에서 컨테이너·포트·연결 정보를 하나로 줄이기 위해 **한 컨테이너**를 기본안으로 정한다. 한 DB 안에서 테이블로 나눌지 DB를 둘로 나눌지는 DDL 소유자인 factory-operations spec을 보고 integration spec에서 확정한다(후속 확정, Q-04). 이미지 태그(예: `timescale/timescaledb`의 PostgreSQL 주 버전)도 그때 고정한다.

### 4.2 컨테이너 토폴로지

```mermaid
flowchart TB
    subgraph host["Host (로컬 macOS, Docker Desktop)"]
        subgraph net["Compose 기본 네트워크 (프로젝트 1개)"]
            MQ["mosquitto<br/>:1883"]
            DB["db<br/>PostgreSQL + TimescaleDB<br/>:5432"]
            SIMc["factory-simulator<br/>:8000 (/healthz)"]
            PDMc["predictive-maintenance"]
            VISc["vision-inspection"]
            OPSc["factory-operations<br/>(Dashboard)"]
        end
        VOL[("image-storage (named volume)<br/>/data: products/ ground_truth/<br/>training/ evaluation/ gradcam/")]
        RUN["검증 도구 (호스트 Python 3.12)<br/>127.0.0.1 포트로 접속"]
    end

    SIMc -- "pub/sub" --> MQ
    PDMc <-- "sub / pub" --> MQ
    VISc <-- "sub / pub" --> MQ
    OPSc <-- "sub / pub" --> MQ
    RUN -- "sub (관찰)" --> MQ

    OPSc -- "write" --> DB
    RUN -. "초기화: DDL 실행<br/>검증: SELECT만" .-> DB

    SIMc -- "rw: products/ ground_truth/" --> VOL
    VISc -- "r: products/ ground_truth/" --> VOL
    OPSc -- "r: products/ gradcam/ (ground_truth/는 평가 목적)" --> VOL
    RUN -. "docker compose exec로 파일 확인" .-> VOL
    RUN -. "HTTP: Fault Level 설정, fake renderer" .-> SIMc
```

- **확정**: DB에 기록하는 Runtime Component는 factory-operations뿐이다 (4.4, 5.2, 5.3). 다른 Runtime Component에는 DB 연결 정보를 주지 않는다.
- **확정**: Image Storage 경로별 기록·읽기 주체는 INTERFACES Image Reference 표를 따른다. simulator는 `products/`, `ground_truth/`에만 쓰고 `training/`, `evaluation/`에는 쓰지 않는다. vision-inspection은 현재 범위(pass-through)에서 `ground_truth/products.jsonl`을 읽고, `gradcam/`은 비어 있다.
- **확정**: 볼륨은 Docker가 관리하는 일반 named volume이다. 호스트 폴더 bind mount를 쓰지 않는다 (CONVENTIONS 실행 환경, A-17).
- **확정**: 마운트 권한은 simulator만 쓰기(`/data`), 나머지는 읽기 전용(`:ro`)이다. `gradcam/`을 쓰는 경우의 vision-inspection만 쓰기 권한이 필요하다(INTERFACES). 현재 범위에서 Vision은 `gradcam/`에 쓰지 않으므로 기본안은 읽기 전용이며, vision-inspection spec이 쓰기를 요구하면 바꾼다(후속 확정).
- **확정**: MQTT에는 Image Storage 루트 기준 상대 경로만 싣고, 루트는 각 프로세스 설정(`IMAGE_ROOT` 등)으로 받는다 (INTERFACES, CONVENTIONS).
- **확정**: simulator는 web·server가 든 **단일 컨테이너**이며 root로 실행한다. Broker가 늦게 떠도 기동하고 재연결한다. 기동 확인은 `GET /healthz` 200이다(simulator `Dockerfile` HEALTHCHECK, A-17).
- **확정**: 제품 이미지는 렌더러(브라우저 화면)가 붙어 있는 동안에만 생긴다. 브라우저 없이 돌리면 센서와 Line Status만 나온다. 제품 흐름 자동 검증에는 simulator의 `scripts/fake_renderer.py`를 컨테이너 안에서 실행한다(A-17, simulator `10-verification.md` 3.6절).
- **결정**: 서비스 이름은 `mosquitto`, `db`, `factory-simulator`, `predictive-maintenance`, `vision-inspection`, `factory-operations`이고 Compose 기본 네트워크 하나에서 서비스 이름을 hostname으로 쓴다. Broker 이름은 simulator와 같게 두어 simulator 설정 예시(`MQTT_URL=mqtt://mosquitto:1883`)를 그대로 쓴다.
- **결정**: Mosquitto 설정은 simulator `docker/mosquitto.conf`와 같은 내용(`listener 1883`, `allow_anonymous true`, `persistence false`, `log_dest stdout`)을 이 저장소에 두고 마운트한다. A-17의 이미지 내장 `/mosquitto-no-auth.conf`와 익명·1883 조건은 같지만, 내장 파일은 2.1.2에서 HTTP API listener(9883)도 열기 때문에 simulator가 검증한 설정을 따른다.
- **후속 확정**: predictive-maintenance, vision-inspection, factory-operations의 실행 형태(명령, 포트, health 신호)는 각 spec을 받은 뒤 적는다.

### 4.3 포트

모든 호스트 노출은 `127.0.0.1`에만 바인딩한다(simulator `compose.yaml`과 같은 방식). 호스트 포트는 환경 변수로 바꿀 수 있게 한다 (ARCHITECTURE 14절, 확정 원칙).

| 서비스 | 컨테이너 포트 | 호스트 노출 기본값 | 근거 |
|---|---|---|---|
| mosquitto | 1883 | 127.0.0.1:1883 | Mosquitto 기본값, simulator compose. 검증 도구가 호스트에서 구독한다 |
| db | 5432 | 127.0.0.1:5432 | 검증 도구의 SELECT와 DDL 실행용 |
| factory-simulator | 8000 | 127.0.0.1:8000 | 화면(맥 브라우저)과 로컬 HTTP API (09-runtime 7절, A-17) |
| factory-operations Dashboard | 후속 확정 | 후속 확정 | factory-operations spec |
| predictive-maintenance, vision-inspection | 없음(기본안) | 없음 | MQTT만 쓰면 노출할 포트가 없다. health 신호 방식은 각 spec |

simulator 단독 compose와 같은 호스트 포트를 쓰므로 둘을 동시에 띄우지 않는다. 동시에 띄워야 하면 호스트 포트 변수로 바꾼다.

### 4.4 환경 변수

ARCHITECTURE 14절과 CONVENTIONS는 **무엇을** 설정으로 빼야 하는지만 정하고 공통 변수 이름은 정하지 않는다. 공통 이름을 Shared에 요구하지 않고, 시스템 Compose가 각 Component의 변수 이름으로 값을 매핑한다(결정). 이미 완료된 simulator의 이름을 바꾸지 않기 위해서다.

| 계층 | 변수 | 대상 | 상태 |
|---|---|---|---|
| Compose (호스트) | `MQTT_HOST_PORT`, `DB_HOST_PORT`, `FSIM_HOST_PORT` 등 호스트 포트 | 시스템 Compose | 결정(이름은 spec에서 확정) |
| Compose (호스트) | DB 사용자·비밀번호·DB 이름 | `db` 컨테이너, factory-operations, 검증 도구 | 결정. 실제 값이 든 `.env`는 commit하지 않고 `.env.example`만 둔다 (CONVENTIONS) |
| factory-simulator | `MQTT_URL=mqtt://mosquitto:1883`, `IMAGE_ROOT=/data` | simulator 컨테이너 | 확정 (09-runtime 2절, A-17) |
| 다른 Component | Broker URL, `IMAGE_ROOT`, DB URL(operations만), Model Path 등 | 각 컨테이너 | 후속 확정. 각 spec의 변수 이름으로 매핑한다 |

### 4.5 DB 초기화와 검증 조회

DDL 작성은 factory-operations 소유다. integration은 `COMPOSITION.json`에 고정된 factory-operations commit에서 DDL을 가져와 초기화에만 쓴다 (19.1, 확정). DDL은 이미지를 빌드할 때 받은 같은 commit의 소스(5.2절)에서 읽는다. 이미지 안에서 꺼내지 않는다(결정: commit SHA 방식이라 소스가 이미 있다).

```mermaid
sequenceDiagram
    participant C as COMPOSITION.json
    participant I as integration 스크립트
    participant O as factory-operations 소스<br/>(고정 commit checkout)
    participant DB as db

    I->>C: factory-operations commit 읽기
    I->>O: 해당 commit의 DDL 파일 읽기 (경로는 operations spec)
    I->>DB: 빈 DB에 DDL 실행 (Runtime Component 기동 전)
    Note over I,DB: DDL 수정·보정은 하지 않는다.<br/>실패하면 VALIDATION.md에 기록하고 MESSAGE 게시
    I->>DB: E2E 판정 단계: SELECT만
```

- **결정**: 검증 도구의 DB 조회는 SELECT만 한다. ARCHITECTURE 4.4의 "다른 Component는 데이터베이스에 접근하지 않고"는 Runtime Component의 기록 경계이고, integration은 Runtime Component가 아니다(19.1). DDL 적용(초기화 단계)과 판정 조회(검증 단계)를 나누고, 판정 단계에서는 쓰기 SQL을 실행하지 않는다. 별도 읽기 전용 DB 사용자는 두지 않는다(toy 범위, 13절).
- **확정**: 매 검증 실행은 빈 볼륨·빈 DB에서 시작하고, 볼륨과 DB를 함께 지운다. 볼륨을 지우면 `product_id`가 1부터 다시 시작하기 때문이다(CONVENTIONS ID, A-09). 백업·마이그레이션은 범위 밖이다 (12절).
- **후속 확정**: DDL 경로·형식·적용 순서, 필요한 확장(`CREATE EXTENSION timescaledb` 포함 여부), 검증에 쓸 테이블·키 (factory-operations spec, Q-08).

---

## 5. Component 조합(버전) 고정

### 5.1 `COMPOSITION.json` (형식 확정)

형식은 `agent/core/examples/COMPOSITION.json`과 `agent/core/tools/validate.py`의 `validate_composition`이 정한다 (확정).

```json
{
  "shared_contract": {
    "repository": "dltndn-personal-project/smart-factory-shared-repository",
    "revision": "<SHARED_CONFIG.json contract_ref와 같은 전체 commit SHA>"
  },
  "components": [
    {"name": "factory-simulator",      "repository": "dltndn-personal-project/smart-factory-simulator",         "revision": "<40자리 commit SHA>"},
    {"name": "predictive-maintenance", "repository": "dltndn-personal-project/smart-factory-pdm",               "revision": "<40자리 commit SHA>"},
    {"name": "vision-inspection",      "repository": "dltndn-personal-project/smart-factory-vision-inspection", "revision": "<40자리 commit SHA>"},
    {"name": "factory-operations",     "repository": "dltndn-personal-project/smart-factory-operations",       "revision": "<40자리 commit SHA>"}
  ]
}
```

validate.py 검사 규칙 (확정):

- 최상위 키는 `shared_contract`, `components`만 허용한다.
- `shared_contract.repository`는 `SHARED_CONFIG.json`의 `repository`와 같아야 하고, `revision`은 전체 commit SHA여야 한다.
- 각 component는 `name`, `repository`, `revision`만 가진다. `name`은 중복될 수 없고 `revision`은 전체 commit SHA 또는 `sha256:` digest여야 한다.
- `COMPOSITION.json`이 있으면 `VALIDATION.md`도 있어야 한다.
- `--base`로 검사할 때 `COMPOSITION.json`이 바뀌었으면 `VALIDATION.md`도 같이 바뀌어야 한다.

이 저장소의 추가 규칙:

- **확정**: Component `name`은 ARCHITECTURE 19절 표의 이름을 쓴다.
- **결정**: `repository`는 각 Component 저장소의 실제 GitHub 이름(위 표, 작업 공간 각 폴더의 `origin`)을 쓴다. Shared 19절에 저장소 이름을 추가하도록 요구하지 않는다. 대응은 이 파일이 기록한다.
- **결정**: `shared_contract.revision`은 `SHARED_CONFIG.json`의 `contract_ref`와 같아야 한다. validate.py는 이것을 검사하지 않으므로 integration의 검사 스크립트가 검사한다(spec에서 명령 확정).
- **결정**: validate.py는 `contract_ref`가 null이어도 `COMPOSITION.json` 생성을 막지 않는다. 그러나 계약 의존 검증을 기준 없이 할 수 없으므로, **`contract_ref`를 채택하기 전에는 `COMPOSITION.json`을 만들지 않는다**(절차상 게이트). 채택 시점은 조율 결정 C-05를 따른다: PdM Result·Alarm Event가 Shared에 확정된 뒤 그 commit으로 채택한다.
- **결정**: Infra 이미지(Mosquitto, PostgreSQL+TimescaleDB)는 Component가 아니므로 `COMPOSITION.json`에 넣지 않는다. Compose 파일에 **고정 태그**로 적고(예: `eclipse-mosquitto:2.1.2-alpine`), 실행한 이미지의 digest(`docker image inspect`)를 `VALIDATION.md`에 기록한다. Compose에 digest까지 적지는 않는다(toy 범위, 태그 고정과 실행 기록으로 재현 근거가 충분하다).

### 5.2 revision 표현: commit SHA + 로컬 빌드 (결정)

| 방식 | 판단 |
|---|---|
| **commit SHA + 로컬 빌드** (채택) | integration이 각 저장소를 해당 commit으로 가져와 그 commit의 루트 `Dockerfile`로 이미지를 빌드한다. 레지스트리가 필요 없고, DDL도 같은 소스에서 읽는다. simulator는 이미 이 방식(`docker build --build-arg GIT_COMMIT=<sha>`)을 전제로 한다(A-17 "`COMPOSITION.json`에 고정한 commit", 09-runtime 5절) |
| 이미지 digest | digest만으로는 pull할 이미지 이름이 없고, 각 Component가 레지스트리(GHCR 등)에 게시하는 절차와 권한이 새로 필요하다. 현재 어느 Component도 이미지를 게시하지 않는다. 채택하지 않는다 |

절차 (세부 명령과 스크립트 이름은 spec에서 정한다):

1. `COMPOSITION.json`의 각 component에 대해 `git clone`(또는 이미 있으면 `git fetch`) 후 해당 commit을 checkout한다. 위치는 저장소 안의 git 무시 작업 폴더(예: `.work/src/<name>/`)다. 로컬 맥의 `gh auth` 자격으로 private 저장소를 읽는다.
2. `docker build --build-arg GIT_COMMIT=<sha> -t <name>:<sha> .<작업 폴더>`로 빌드한다. 이미지 태그에 commit SHA를 넣어 Compose가 그 태그를 참조한다.
3. 빌드 결과 이미지 ID와 기반 이미지 정보를 `VALIDATION.md`에 기록한다.

전제: 각 Component 저장소 루트에 빌드 가능한 `Dockerfile`이 있다. simulator는 있다(확정). 나머지 세 Component는 각 spec과 구현에서 제공한다(후속 확정, 12절 목록).

### 5.3 갱신 절차

`90-shared.md` 8절, ARCHITECTURE 19절, 조율 결정 C-01(merge는 조율 agent)을 조합 갱신에 적용한 흐름이다.

```mermaid
flowchart TD
    A["트리거<br/>- Component 새 commit 준비<br/>- contract_ref 변경<br/>- 교차 Component 문제 수정 확인"] --> B["agent/&lt;task-id&gt; 브랜치 생성"]
    B --> C["COMPOSITION.json revision 갱신<br/>(Component 또는 shared_contract)"]
    C --> D["고정 commit checkout·빌드<br/>→ 볼륨·DB 초기화 → DDL → Component 기동"]
    D --> E["E2E / 계약 준수 / 성능 검증 (로컬 맥)"]
    E --> F{"통과?"}
    F -- "예" --> G["VALIDATION.md에 환경·명령·결과·릴리스 판단 기록"]
    F -- "아니오" --> H["PR 본문·브랜치에 실패와 재현 근거 기록<br/>+ 교차 Component 문제면 Shared MESSAGE 게시"]
    G --> I["validate.py --remote 통과 확인 후 PR<br/>(CI가 COMPOSITION·VALIDATION 동시 변경 검사)"]
    H --> J["main의 COMPOSITION.json 유지 (복구 기준)"]
    I --> K["조율 agent가 CI 확인 후 merge = 새 검증 조합"]
```

원칙:

- **확정**: 조합이나 계약 revision이 바뀌면 다시 검증한다. 개별 Component의 `applied` 기록만으로 전체 호환성을 선언하지 않는다 (`90-shared.md` 8절, ARCHITECTURE 19.1).
- **확정**: 실패 시 복구는 마지막으로 검증된 Component commit 조합과 계약 commit으로 되돌리는 것이다 (ARCHITECTURE 19절).
- **결정**: main의 `COMPOSITION.json`에는 **검증을 통과한 조합만** merge한다. 그래서 merge된 `COMPOSITION.json` 이력이 곧 복구 지점 목록이다. 실패한 조합은 main에 올리지 않고 PR·브랜치와 Shared MESSAGE에 재현 근거를 남긴다(Q-11 해소).
- **확정**: 한 PR은 조합 갱신 하나만 담는다. Component 구현 변경을 함께 담지 않는다 (19.1).
- **확정**: `VALIDATION.md`에는 검증 조합, 환경(맥 CPU·메모리, Docker Desktop 자원 설정, Infra 이미지 digest), 실행 명령, 결과(일시, 로그 위치), 연관 Shared Issue, 릴리스 판단, 실패 시 복구 조합을 적는다 (`agent/core/examples/VALIDATION.md`).
- **후속 확정**: "통합·릴리스 조건"의 세부 기준(필수 시나리오, 반복 횟수, 시간 제한). Shared 19절은 "세부 조건은 미정"이며, integration spec이 세 Component spec을 받은 뒤 이 저장소의 합격 기준으로 정한다(Q-13).

---

## 6. 검증 구조

### 6.1 구성

```mermaid
flowchart LR
    subgraph runner["검증 도구 (호스트 Python 3.12, pytest)"]
        STIM["자극<br/>simulator HTTP: Fault Level, fake renderer"]
        OBS["MQTT 관찰자<br/>factory/# 구독, 수신 시각 기록"]
        SCH["계약 검사기<br/>필드, Timestamp, ID,<br/>Ground Truth, Image Reference"]
        SCN["시나리오 검사기<br/>7.1 / 7.2 / 7.3 흐름 상관"]
        PERF["성능 수집<br/>PdM 측정 로그, Dashboard 갱신 시각"]
        REP["결과 보고서"]
    end
    CONTRACT["Shared INTERFACES / CONVENTIONS<br/>@contract_ref"] --> SCH
    STIM --> SIM["factory-simulator :8000"]
    BROKER["mosquitto"] --> OBS
    OBS --> SCH & SCN & PERF
    STORE[("image-storage<br/>docker compose exec")] -.-> SCH
    DBS[("db<br/>SELECT만")] -.-> SCN
    SCH & SCN & PERF --> REP --> VALMD["VALIDATION.md"]
```

- **결정**: 검증 도구는 별도 컨테이너가 아니라 **호스트의 Python 3.12 가상환경**에서 실행한다(pytest, paho-mqtt). Broker·DB·simulator HTTP는 `127.0.0.1` 호스트 포트로 접속한다. 볼륨 안 파일은 호스트에서 직접 읽을 수 없으므로(named volume) `docker compose exec`로 확인한다. 이미지 하나를 더 만들지 않기 위해서다.
- **확정**: 검증 도구는 **관찰자**다. Runtime Topic에 발행하지 않는다.
- **확정**: 자극 수단. Fault Level은 simulator의 `PUT /api/fault-level {"value": 0~10}`으로 바꾼다(simulator `06-internal-api.md` 3절). 제품 흐름은 `docker compose exec -T factory-simulator python scripts/fake_renderer.py --url http://127.0.0.1:8000 --count N`으로 만든다(A-17, 10-verification 3.6절). 두 수단은 simulator의 개발·시연 보조 API이며, Component 간 Runtime 계약이 아니다. integration이 검증 목적으로만 쓰고 계약으로 승격하지 않는다. A-17의 "다른 Component가 이 HTTP API를 호출하지 않는다"는 Runtime Component에 대한 말이며, simulator 자신의 smoke 테스트도 같은 방식을 쓴다.
- **확정**: fake renderer는 회색 단색 fixture 이미지를 올린다. 따라서 fake renderer로 한 E2E-2는 **메시지·파일 흐름**만 검증한다. 실제 렌더링 이미지 품질은 검증 범위가 아니며 `VALIDATION.md`에 그렇게 적는다.
- **결정**: 검사 기준(Topic, 필드, 형식 규칙)은 `contract_ref`의 INTERFACES·CONVENTIONS 표를 검사 코드로 옮긴다. Shared에 JSON Schema 파일을 요구하지 않는다(Q-15 해소). 코드에 옮긴 기준은 검사 코드 옆에 기준 `contract_ref`를 적어, 계약을 바꿀 때 다시 대조한다.

### 6.2 대상 Topic (Shared `d0c997c` 기준)

| Interface | Topic | 생산자 | 소비자 | QoS / retain | 상태 | 관련 시나리오 |
|---|---|---|---|---|---|---|
| Sensor Vibration | `factory/sensor/<sensor_id>/vibration` | factory-simulator | predictive-maintenance, factory-operations | 0 / false | 확정 | E2E-1 |
| Product Created | `factory/product/created` | factory-simulator | vision-inspection, factory-operations | 1 / false | 확정 | E2E-2 |
| PdM Result | `factory/pdm/result` | predictive-maintenance | factory-operations | 미정 | 미정 (생산자 spec → Shared DOCUMENT_CHANGE, C-04) | E2E-1, E2E-3 |
| Vision Result | `factory/vision/result` | vision-inspection | factory-operations | 1 / false | 확정 (pass-through) | E2E-2 |
| Alarm Event | `factory/alarm/event` | factory-operations | 미정 | 미정 | 미정 (factory-operations가 Topic 발행 여부까지 정함, C-04) | E2E-3 |
| Conveyor Control | `factory/control/conveyor` | factory-operations | factory-simulator | 1 / false | 확정 | E2E-3 |
| Line Status | `factory/line/status` | factory-simulator | factory-operations | 1 / true (LWT `online: false`) | 확정 | E2E-3 |

확정된 다섯 Interface의 필드·형식은 INTERFACES 해당 절이 원본이다. 이 문서에 다시 적지 않는다.

### 6.3 E2E 시나리오 (ARCHITECTURE 7절)

흐름은 7절에 근거가 있어 확정이다. 확정 Interface에 대한 판정은 확정이고, PdM Result·Alarm Event·DB 테이블에 걸친 판정은 후속 확정이다.

#### E2E-1 Sensor Data Flow (7.1)

| 단계 | 관찰 | 판정 | 상태 |
|---|---|---|---|
| 1 | Sensor Vibration 수신 | 계약 검사(6.4) 통과. `seq`가 1씩 증가, `timestamp` 100 ms 간격, 배열 길이 1000 | 확정 |
| 2 | 같은 `sensor_id`의 PdM Result 수신 | 필드와 `state` 값 집합(`NORMAL`/`CAUTION`/`WARNING`/`CRITICAL`) | 후속 확정 (PdM Result 계약) |
| 3 | PdM Result의 `timestamp`와 입력 chunk의 대응 | 윈도우 단위라 입력 chunk와 1:1이 아니다. 어떤 chunk의 timestamp를 싣는지는 PdM Result 계약이 정한다 | 후속 확정 (Q-16) |
| 4 | Time-Series DB 적재 | factory-operations가 chunk를 적재했는지 SELECT. `fault_level` 열은 Line Status as-of join 값 | 후속 확정 (DDL) |

#### E2E-2 Vision Inspection Flow (7.2, 현재 범위 pass-through)

| 단계 | 관찰 | 판정 | 상태 |
|---|---|---|---|
| 0 | 자극 | fake renderer로 제품 N개 생성 (6.1절) | 확정 |
| 1 | Product Created 수신 | 필드 4개, `product_id` `^P-[0-9]{8}$`, `image_path`가 `products/` 아래 상대 경로 | 확정 |
| 2 | 이벤트 수신 시점의 파일 | `products/<id>.jpg` 존재·JPEG 디코딩 가능, `ground_truth/products.jsonl`에 같은 `product_id`의 완성된 줄 | 확정 |
| 3 | 같은 `product_id`의 Vision Result 수신 | `product_id`·`timestamp`·`image_path`가 Product Created와 같다. `defect`·`defect_type`이 Ground Truth 줄과 같다. `confidence`·`bbox`·`gradcam_path` 키가 있고 null. `judgement_source`가 있으면 `PASS_THROUGH` | 확정 |
| 4 | Relational DB Inspection History | 같은 `product_id`의 행과 최소 필드(5.3절) SELECT | 후속 확정 (DDL) |

Vision FPS, mAP@0.5, Grad-CAM 파일 검사는 현재 범위 제외다 (4.3절).

#### E2E-3 Production Control Flow (7.3)

| 단계 | 관찰 | 판정 | 상태 |
|---|---|---|---|
| 0 | 자극 | `PUT /api/fault-level {"value": 10}` (6.1절). Line Status `fault_level == 10` 확인 | 확정 |
| 1 | PdM Result `state == CRITICAL` | 자극 이후 처음 나온 `CRITICAL`. 제한 시간은 PdM 윈도우·임계값을 보고 정한다 | 후속 확정 (PdM Result 계약) |
| 2 | Conveyor Control `STOP` 수신 | 1단계 이후 factory-operations가 발행한 `STOP`. 그 `command_id`를 기록한다. retain false | 확정 (형식), 제한 시간은 후속 확정 |
| 3 | Line Status로 결과 확인 | `last_command.command_id`가 2단계와 같고 `source == "mqtt"`, `result`가 `APPLIED`(이미 정지였으면 `NO_CHANGE`), `conveyor == "STOPPED"`, `motor_rpm == 0`. `conveyor`만 보고 판정하지 않는다(로컬 HTTP 정지나 이전 정지와 구분하기 위해) | 확정 |
| 4 | Alarm | Alarm Event 발행 여부와 Alarm History 기록 SELECT. `WARNING`, `CRITICAL`은 반드시 알람 대상 (4.4) | 후속 확정 (Alarm Event, DDL) |

Line Status 검사는 `online: false` LWT 메시지(다른 필드 없음)를 예외로 처리한다. 시나리오 시작 전에 Line Status `conveyor == "RUNNING"`을 확인한다(simulator 기동 시 항상 `RUNNING`).

#### E2E-4 시스템 수준 성능 (ARCHITECTURE 2절, 19.1)

| 지표 | 기준 (확정) | 측정 방법 | 상태 |
|---|---|---|---|
| PdM Inference | 100 ms 이내. 구간: 분석 윈도우의 마지막 Sensor Vibration 수신 시각 → 그 윈도우의 PdM Result 발행 시각 (Shared 2절) | Broker에서 본 두 메시지 도착 시각 차이는 이 구간이 아니다(윈도우 채움·발행 지연이 섞임). predictive-maintenance가 통합 환경에서 이 구간을 기록한 로그·지표를 제공하고 integration이 수집한다 | 후속 확정 (PdM spec의 측정 출력) |
| Dashboard 갱신 | 5초 이내 | factory-operations가 제공하는 관찰 지점(예: 갱신 시각을 담은 HTTP 응답)으로 측정 | 후속 확정 (operations spec) |
| PdM F1-Score | ≥ 0.80 | predictive-maintenance가 산출한 결과를 수집만 한다 | 후속 확정 (제출 형식) |
| Vision FPS, mAP@0.5 | — | 현재 범위 제외 (4.3절) | 해당 없음 |

측정 환경은 로컬 맥(GPU 없음)이며 CPU·메모리·Docker Desktop 자원 설정을 결과와 함께 `VALIDATION.md`에 기록한다. 반복 횟수·분위수·허용 실패 수는 합격 기준(5.3절 Q-13)과 함께 spec에서 정한다.

### 6.4 계약 준수 검사

| ID | 검사 | 기준 | 상태 |
|---|---|---|---|
| C-01 | Payload 필드 | 확정 다섯 Interface의 필수 필드·타입·`schema_version: 1`. 모르는 필드는 허용(CONVENTIONS "소비자는 모르는 필드를 무시") | 확정. PdM Result·Alarm Event는 후속 확정 |
| C-02 | Timestamp 형식 | 생산자 Payload는 `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$` (CONVENTIONS). Conveyor Control은 simulator가 0~6자리도 **받지만** 생산자 표준은 3자리이므로 3자리로 검사한다 | 확정 |
| C-03 | Timestamp 보존 | Vision Result `timestamp` == Product Created `timestamp` (`product_id`로 짝지음) | 확정. PdM은 후속 확정 (Q-16) |
| C-04 | `product_id` | 정규식, 볼륨 수명 안에서 Product Created의 `product_id` 중복 없음, 번호 증가(빈 번호 허용) | 확정 |
| C-05 | `sensor_id` | `^[a-z][a-z0-9_]{0,31}$`, Topic 경로의 값과 Payload 값이 같다 | 확정 |
| C-06 | 열거값 | Line Status `conveyor`, `last_command.result`, Conveyor Control `command`는 대문자 값 집합. 결함 유형은 소문자. Equipment State는 PdM Result 확정 뒤 | 확정 (Equipment State는 후속 확정) |
| C-07 | Ground Truth 미포함 | Topic별로 판정한다. Sensor Vibration·Product Created: Ground Truth 필드(`fault_level`, `severity`, `defect_probability`, `defect`, `defect_type`, `bbox`, `defect_params`, `render_seed`, `spawned_at`) 없음. Vision Result: `defect`·`defect_type`은 pass-through 예외로 허용하고, `fault_level`·`severity`·`defect_probability`·`defect_params`·`render_seed`가 없어야 한다. Line Status의 `fault_level`은 Dashboard·평가용 상태 필드라 대상이 아니다 (INTERFACES Ground Truth, Line Status) | 확정 |
| C-08 | Image Reference 경로 | 상대 경로, 절대 경로·루트 디렉터리 미포함, 정해진 하위 디렉터리, 점으로 시작하는 파일 아님 | 확정 |
| C-09 | Image 기록 완료 | 이벤트 수신 시점에 최종 파일 존재·JPEG 디코딩 가능, Ground Truth 줄이 `\n`으로 끝남. 외부 관찰로 rename 원자성 자체를 증명하지는 않는다(simulator 자체 테스트가 근거) | 확정 |
| C-10 | Topic 이름 | 확정 Topic과 prefix `factory`, 내부 구현(`simulator` 등) 미노출 | 확정 |
| C-11 | 미등록 Topic | INTERFACES에 없는 Topic 발행을 **경고로만** 기록한다. PdM Result·Alarm Event까지 확정되기 전에는 실패로 판정하지 않는다 | 결정 |
| C-12 | DB 연결 주체 | 시스템 Compose에서 DB 연결 정보를 factory-operations에만 주는지 **정적으로** 확인한다. 런타임 연결 관찰은 하지 않는다 | 결정 |

멱등성, 중복, 순서, 재전송은 **검사하지 않는다**. 프로젝트가 이를 구현하지 않기 때문이다 (ARCHITECTURE 3.2, 12절, INTERFACES).

### 6.5 CI 연계

현재 상태 (확정): `.github/workflows/validate-component.yml`은 PR과 main push에서 다음만 실행한다.

- `validate.py --base "$BASE_SHA" --remote`: agent 파일, Shared 기록, `agent/core` 일치, `COMPOSITION.json` 형식과 `VALIDATION.md` 동시 변경
- `agent/core/tools` 단위 테스트
- 학습 층 PR 자동 승인

결정:

| 단계 | 실행 위치 | 내용 |
|---|---|---|
| 정적 검사 | CI (모든 PR) | 기존 `validate.py`, 검사 코드 단위 테스트, `docker compose config` 문법 검사, `shared_contract.revision == contract_ref` 검사 |
| 조합 기동과 E2E-1~3, C-01~C-12 | **로컬 맥에서만** | 결과를 `VALIDATION.md`에 기록하고 PR에 포함한다 |
| 성능 (E2E-4) | 로컬 맥에서만 | 위와 같다 |

GitHub 호스팅 러너에서는 다른 private Component 저장소를 checkout할 수 없다. 현재 secret은 Shared 읽기용 `SHARED_READ_TOKEN`뿐이다. 새 교차 저장소 token을 만들지 않고 E2E를 로컬 실행으로 둔다(toy 범위, Q-20 해소). 조율 agent는 merge 전에 PR의 `VALIDATION.md` 기록과 CI 결과를 확인한다(C-01, C-10).

`agent/config.yaml`의 `verify`는 비어 있다. 실제로 실행해 본 명령만 넣는다는 규칙에 따라 명령이 생기기 전까지 비워 둔다. 로컬 전용 E2E 명령은 CI에서 돌지 않으므로 `verify`에 넣을 명령(정적 검사)과 `VALIDATION.md`에 기록할 명령(E2E)을 spec에서 나눈다.

---

## 7. 저장소 구조

### 7.1 현재 (확정)

```text
AGENTS.md, CLAUDE.md, README.md
SHARED_CONFIG.json          # contract_ref: cb6dc3c... (INT-1), process_ref: 6bcd2aa...
SHARED_ISSUE_STATUS.yaml    # issues: {}
.github/                    # validate-component.yml, CODEOWNERS(placeholder)
agent/                      # PLAN(BOOT-1 대기), SESSION, config(verify 비어 있음), LESSONS, core/
docs/COMPONENT.md           # 도메인 슬롯, 미정 표시 남음
docs/ARCHITECTURE.md        # 이 문서
docs/reviews/               # 리뷰 기록
```

### 7.2 목표 구조 (기본안, spec에서 확정)

```text
COMPOSITION.json            # 루트 고정 (validate.py가 루트 경로를 검사)
VALIDATION.md               # 루트 고정 (validate.py가 루트 경로를 검사)
compose.yaml                # 시스템 Compose (Infra + Component 서비스)
.env.example                # 호스트 포트, DB 계정 예시 (실제 .env는 commit 금지)
docker/mosquitto.conf       # simulator와 같은 내용
scripts/                    # 조합 checkout·빌드, 초기화(볼륨·DB·DDL), 기동·정리
tests/
  contract/                 # C-xx 검사
  e2e/                      # E2E-1~4 시나리오
.work/                      # git 무시. 고정 commit checkout 위치
```

`COMPOSITION.json`과 `VALIDATION.md`의 위치만 확정이다. 시스템 Compose를 루트 `compose.yaml`에 두는 것은 simulator와 같은 배치이고 `docker compose`가 기본으로 찾는 이름이기 때문이다(결정). 나머지 이름은 spec에서 확정하고 `docs/COMPONENT.md`의 "구조" 절과 task `scope` glob의 기준으로 옮긴다.

---

## 8. 기술 스택

| 영역 | 선택 | 상태 | 근거 |
|---|---|---|---|
| 컨테이너 실행 | Docker Compose (Docker 28) | 확정 | CONVENTIONS 실행 환경 |
| MQTT Broker | `eclipse-mosquitto:2.1.2-alpine` | 확정 | ARCHITECTURE 5.1, A-17 |
| DB | PostgreSQL + TimescaleDB 확장, 컨테이너 하나 | 결정(기본안). 이미지 태그는 후속 확정 | ARCHITECTURE 5.2, 5.3, 4.1절 |
| Image Storage | Docker named volume | 확정 | CONVENTIONS, INTERFACES |
| Component 이미지 | 고정 commit의 Dockerfile로 로컬 빌드 | 결정 | 5.2절 |
| Agent 도구 | Python 3.10+ (CI 3.12), `gh`, `jq` | 확정 | README, 워크플로 |
| 검증 코드 | Python 3.12, pytest, paho-mqtt, DB 드라이버(psycopg) | 결정 | Agent 도구·simulator와 같은 언어. JSON Schema 라이브러리는 쓰지 않는다(6.1절) |
| CI | GitHub Actions, 정적 검사만 | 결정 | 6.5절 |

---

## 9. 실행 방법

### 9.1 지금 실행할 수 있는 것 (확정)

```sh
python3 -m pip install -r agent/core/requirements.txt
python3 agent/core/tools/validate.py --remote
python3 -m unittest discover -s agent/core/tools -p 'test_*.py'
```

`--remote`는 `gh auth login` 인증과 Shared 읽기 권한이 필요하다.

### 9.2 목표 실행 흐름 (기본안, 아직 구현 없음)

```sh
cp .env.example .env                       # 값 채우기, commit 금지
scripts/fetch-build                        # COMPOSITION.json의 commit checkout과 docker build
scripts/up                                 # 볼륨·DB 초기화 → DDL → Infra·Component 기동 → health 대기
pytest tests/contract tests/e2e            # 계약·시나리오 검증 (호스트 Python)
scripts/down                               # docker compose down -v (볼륨과 DB를 함께 지운다)
```

명령 이름과 인자는 spec에서 정한다. 실제로 실행해 본 뒤에만 `agent/config.yaml`의 `verify`와 `VALIDATION.md`에 적는다.

---

## 10. 설계 원칙 요약

1. **관찰하되 참여하지 않는다**: 검증 도구는 Runtime Topic을 구독만 한다. 자극은 simulator의 로컬 HTTP 보조 API로 준다.
2. **복제하지 않고 참조한다**: 계약은 `contract_ref`의 Shared 문서, 이미지와 DDL은 고정된 commit의 각 저장소에서 가져온다.
3. **조합 단위로 판정한다**: 개별 Component 완료가 아니라 `COMPOSITION.json`의 고정 조합에 대한 검증 결과만 호환성 근거로 쓴다. main에는 통과한 조합만 올린다.
4. **고치지 않고 알린다**: 다른 Component나 계약의 문제는 재현 근거와 함께 Shared MESSAGE로 게시한다.
5. **완료된 쪽에 맞춘다**: factory-simulator의 서비스 이름, 환경 변수, 포트, Broker 설정을 그대로 쓰고 simulator 변경을 요구하지 않는다.
6. **Happy Path 기준, 로컬 실행**: 장애 주입, 복구, 중복·유실 시나리오는 검증 범위에 두지 않는다(12절). E2E는 로컬 맥에서 실행한다.

---

## 11. 미결 사항

"대상"은 결정해야 할 곳이다. 처리 결과는 `docs/reviews/architecture-codex-1.md`와 이 표의 "현재" 열에 적었다. 이 문서 작성 과정에서는 아무것도 게시하지 않았다.

| ID | 질문 | 현재 | 대상 |
|---|---|---|---|
| Q-01 | Shared 계약을 언제 어떤 commit으로 채택하는가? | **해소**: PdM Result·Alarm Event가 Shared에 확정된 뒤 그 commit으로 채택한다(C-05). 채택 전에는 `COMPOSITION.json`을 만들지 않는다(5.1절) | 조율 agent, integration |
| Q-02 | `shared_contract.revision` == `contract_ref`인가? | **해소**: 같게 유지하고 integration 검사 스크립트로 확인한다(5.1절) | integration |
| Q-03 | 공통 실행 방식 | **해소**: Docker Compose (CONVENTIONS) | — |
| Q-04 | TimescaleDB·PostgreSQL 인스턴스 구성, DB 이름·연결 정보 | **부분 해소**: 컨테이너 하나(4.1절). DB·스키마 분리와 연결 정보는 후속 확정 | factory-operations spec → integration spec |
| Q-05 | commit SHA vs 이미지 digest | **해소**: commit SHA + 로컬 빌드(5.2절) | — |
| Q-06 | simulator 실행 형태, 브라우저 없는 실행 | **해소**: 단일 컨테이너, 제품 흐름은 fake renderer(4.2, 6.1절) | — |
| Q-07 | 공통 환경 변수 이름 | **해소**: 공통 이름을 요구하지 않고 Compose가 매핑한다(4.4절) | — |
| Q-08 | factory-operations DDL 위치·형식·순서, 필요한 확장 | 후속 확정 | factory-operations spec |
| Q-09 | integration의 DB 읽기 전용 조회 | **해소**: 초기화 DDL 실행과 판정 SELECT만(4.5절) | — |
| Q-10 | Infra 이미지 버전 고정·기록 | **해소**: Compose에 태그 고정, 실행 digest는 `VALIDATION.md`(5.1절) | — |
| Q-11 | 실패한 조합의 기록 | **해소**: main에는 통과한 조합만(5.3절) | — |
| Q-12 | Component 이름과 저장소 이름 대응 | **해소**: `COMPOSITION.json`이 기록한다(5.1절) | — |
| Q-13 | 통합·릴리스 조건 세부(시나리오, 반복 횟수, 시간 제한) | 후속 확정: integration spec의 합격 기준 | integration spec |
| Q-14 | Fault Level 자극 수단 | **해소**: `PUT /api/fault-level`(6.1절) | — |
| Q-15 | 기계 판독 Schema | **해소**: 요구하지 않는다(6.1절) | — |
| Q-16 | PdM Result와 입력 chunk의 대응(timestamp·윈도우) | 후속 확정 | predictive-maintenance spec (PdM Result 계약) |
| Q-17 | 성능 측정 방법 | **부분 해소**: PdM 구간은 Shared 2절, Vision FPS 제외. PdM 측정 출력과 Dashboard 관찰 지점은 후속 확정 | predictive-maintenance, factory-operations spec |
| Q-18 | 모델 지표 제출 형식 | 후속 확정 (PdM F1만. Vision mAP 제외) | predictive-maintenance spec |
| Q-19 | Sensor Vibration의 `fault_level` 모순 | **해소**: Sensor Vibration에서 제외, Line Status에만 있음, 적재는 as-of join (INTERFACES) | — |
| Q-20 | CI의 교차 저장소 권한 | **해소**: E2E는 로컬에서만(6.5절) | — |
| Q-21 | Alarm Event 소비자·Schema | 후속 확정 | factory-operations spec (C-04) |
| Q-22 | Timestamp 자릿수, `sensor_id` 형식, `product_id` 유일성, 단위 | **해소**: CONVENTIONS | — |
| Q-23 | 이 문서 이름이 Shared 문서와 같음 | **해소**: 유지한다. 인용할 때 "Shared ARCHITECTURE"로 구분한다 | — |
| Q-24 | Shared 19절 소유자와 `.github/CODEOWNERS` placeholder | 미정: 사람이 지정한다. branch protection은 쓸 수 없어(C-10) 조율 agent가 merge 전 CI를 확인한다 | 사람 |

### 11.1 이 저장소 안의 후속 작업 후보

아래는 spec·plan 단계에서 정리할 항목이다. 이 문서 작성에서는 PLAN을 수정하지 않았다.

1. spec 작성: 세 Component spec이 main에 merge된 뒤(C-06) 후속 확정 항목(4.1, 4.2, 4.4, 4.5, 5.3, 6.3, 6.4)을 채운다.
2. `BOOT-1` 수행: `docs/COMPONENT.md`의 미정 표시를 spec 기준으로 채운다(C-09).
3. `README.md` 정리: 현재 README는 Component 템플릿 안내이며 실제와 다른 곳이 있다. "모든 task는 회고로 끝난다"는 현행 `AGENTS.md`(회고는 사용자 요청 시에만)와 다르고, branch protection 필수 설정은 GitHub Free private 저장소에서 쓸 수 없다(C-10). integration 실행·검증 안내로 바꾼다. 이 PR의 범위(아키텍처 문서)가 아니므로 plan 단계 task로 둔다.
4. Infra Compose(Mosquitto, DB, 볼륨)와 기동 확인.
5. 조합 checkout·빌드 스크립트, 계약 채택 후 첫 `COMPOSITION.json`과 `VALIDATION.md`.
6. 계약 검사기: 확정 Interface 대상(C-01~C-10)부터.
7. E2E-2(simulator + vision-inspection만으로 가능한 흐름부터), E2E-1, E2E-3, E2E-4.

---

## 12. 각 Component가 integration에 제공해야 할 것 (초안)

integration spec 작성 전에 각 Component spec에서 정해지기를 기대하는 항목이다. factory-simulator는 이미 모두 제공한다.

| Component | 제공할 것 | 현재 |
|---|---|---|
| factory-simulator | 루트 `Dockerfile`(`GIT_COMMIT` build arg), 컨테이너 포트 8000과 `/healthz`, `MQTT_URL`·`IMAGE_ROOT`, `/data` 쓰기 마운트, `scripts/fake_renderer.py`, `PUT /api/fault-level` | 제공됨 (09-runtime, A-17). 변경 요구 없음 |
| predictive-maintenance | 루트 `Dockerfile`과 실행 명령, Broker URL 등 환경 변수 이름, 모델 파일을 이미지에 넣는지 여부, 기동 확인 방법(health 신호 또는 로그), PdM Result 계약(Shared 확정), 윈도우와 입력 chunk의 대응 규칙, 통합 환경의 추론 시간 측정 출력(Shared 2절 구간), F1 결과 제출 형식 | spec 대기 |
| vision-inspection | 루트 `Dockerfile`과 실행 명령, Broker URL·`IMAGE_ROOT`·Ground Truth 파일 경로 환경 변수 이름, `/data` 마운트 권한(읽기 전용으로 충분한지), 기동 확인 방법 | spec 대기 |
| factory-operations | 루트 `Dockerfile`과 실행 명령, Dashboard 포트와 기동 확인 방법, Broker URL·DB 연결·`IMAGE_ROOT` 환경 변수 이름, DDL 경로·형식·적용 순서·필요한 확장, DB·스키마 분리 여부, 검증 SELECT에 쓸 테이블·키, Dashboard 갱신 시각의 관찰 지점, Interlock STOP 조건과 제한 시간, Alarm Event 계약(또는 발행하지 않음) | spec 대기 |

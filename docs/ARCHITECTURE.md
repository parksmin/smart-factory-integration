# Integration 저장소 아키텍처 (초안)

> 상태: **초안(Draft)**. 사람 리뷰 전이며 구현 기준이 아니다.
> 이 문서는 `integration` 저장소 내부 구조를 다룬다. 시스템 전체 아키텍처는 Shared `docs/ARCHITECTURE.md`가 원본이며, 이 문서와 충돌하면 Shared가 우선한다.

## 0. 문서 기준

| 항목 | 값 |
|---|---|
| Shared 저장소 | `dltndn-personal-project/smart-factory-shared-repository` |
| `SHARED_CONFIG.json`의 `contract_ref` | `null` (계약 미채택) |
| 이 문서가 읽은 Shared ref | `6bcd2aad8e374a7e96f816051585a49cb5e30f86` (2026-09-24 조회 시점의 `main` head. `process_ref`와 같은 commit) |
| 읽은 Shared 문서 | `docs/ARCHITECTURE.md`(특히 2, 5, 7, 8, 12~14, 19, 19.1절), `docs/INTERFACES.md`, `docs/CONVENTIONS.md`, `docs/SHARED_WORKFLOW.md`, `issues/index.json`(운영 Issue 0건) |
| 읽은 방법 | `agent/core/process/90-shared.md` 2절 방식으로 원격 기본 브랜치 commit을 고정하고 Contents API(`gh api`)로 조회했다. 로컬 `shared-repository/` 폴더는 읽지 않았다 |

`contract_ref`가 null이므로 위 ref는 **참고용**이다. 이 문서의 Topic, 필드, ID 형식 인용은 모두 위 ref 기준이며 계약이 채택되면 다시 대조해야 한다(11절 Q-01).

표기 규칙:

- **확정**: Shared 문서(위 ref)나 이 저장소의 `agent/core`에 근거가 있다. 근거 절을 괄호로 적는다.
- **가정**: 근거가 없지만 초안 작성을 위해 둔 전제다. 결정 전에는 구현 기준으로 쓰지 않는다.
- **미정**: 결정이 필요하며 11절 질문 목록에 올렸다.

---

## 1. 목적과 위치

`integration`은 Smart Factory System의 **Runtime 컴포넌트가 아니다**. 6·7절의 Runtime 데이터 흐름에 참여하지 않으며, 1절의 4개 핵심 컴포넌트에 포함되지 않는다 (ARCHITECTURE 19.1, 확정).

이 저장소가 하는 일은 세 가지다.

1. **Shared Infrastructure 실행 정의**: MQTT Broker, TimescaleDB, PostgreSQL, Image Storage 볼륨의 구성 파일과 설정 예시 (19.1, 확정)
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
| Shared Infrastructure 실행 정의 | Compose 파일, Broker·DB 설정, 볼륨 정의, 설정 예시(`.env.example` 등) |
| Image Storage 볼륨 정의 소유 | 공유 Docker Volume 정의 (INTERFACES Image Reference, 확정) |
| DB 초기화 | `COMPOSITION.json`에 고정한 `factory-operations` commit의 DDL을 **가져와 실행**한다. DDL을 작성하지는 않는다 |
| 검증 조합 고정 | `COMPOSITION.json` |
| 검증 기록 | `VALIDATION.md` |
| E2E 시나리오 검증 | ARCHITECTURE 7.1, 7.2, 7.3절 흐름 |
| Interface 준수 검사 | Payload Schema, ID 형식, Ground Truth 미포함 |
| 시스템 수준 성능 측정 | Dashboard 5초 이내 갱신, 통합 환경의 Vision FPS와 PdM Inference 시간 |
| 교차 Component 문제 보고 | 관찰·재현 근거 기록과 Shared MESSAGE 게시 |
| 모델 지표 수집 | 각 Component가 산출한 mAP@0.5, F1-Score 결과를 모아 `VALIDATION.md`에 기록 |

### 2.2 하지 않는 것 (확정)

- **Runtime 로직**: 센서·제품 생성, 분석, 추론, 알람, Interlock 판단 등 어떤 Runtime 처리도 구현하지 않는다. 검증 도구가 MQTT를 구독하는 것은 관찰이며 Runtime 흐름에 참여하는 것이 아니다.
- **다른 Component 구현 수정**: 문제를 발견하면 근거를 기록하고 MESSAGE를 게시한다 (`90-shared.md` 8절).
- **계약 결정**: Topic, Payload Schema, ID·Timestamp 규칙은 Shared가 정한다. 검증에 필요한 계약이 비어 있으면 Shared에 제기한다.
- **DB 테이블 스키마(DDL) 작성과 데이터베이스 기록**: Factory Operations & Control 소유 (4.4 Data Persistence).
- **모델 지표 산출**: 평가 데이터셋을 가진 각 Component가 측정한다.
- **Production 수준 비기능 구성**: HA, Failover, 백업, TLS, 인증, Secret Vault, 자동 재시작·복구를 구성하지 않는다 (ARCHITECTURE 2, 12, 13절).

### 2.3 소유 자원

| 자원 | 소유 | 비고 |
|---|---|---|
| Compose 파일, Broker 설정, 볼륨 정의 | integration | |
| `COMPOSITION.json`, `VALIDATION.md` | integration | |
| E2E·계약 검사 코드와 결과 로그 | integration | |
| DB 스키마(DDL) | factory-operations | integration은 고정 commit에서 가져와 실행만 한다 |
| MQTT Topic·Payload 계약 | Shared | integration은 `contract_ref` 기준으로 읽기만 한다 |
| Component 컨테이너 이미지·빌드 정의 | 각 Component | 미정 (11절 Q-05) |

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
        COMP["COMPOSITION.json<br/>조합 고정"]
        INFRA["Infra 실행 정의<br/>Compose, Broker, DB, Volume"]
        TESTS["E2E / 계약 준수 / 성능 검증"]
        VAL["VALIDATION.md<br/>검증 기록"]
    end

    ARCH -- "contract_ref로 읽기" --> TESTS
    SIM & PDM & VIS -- "revision 고정" --> COMP
    OPS -- "revision 고정 + DDL 제공" --> COMP
    COMP --> INFRA
    INFRA --> TESTS
    TESTS --> VAL
    TESTS -. "교차 Component 문제: MESSAGE 게시" .-> ISSUES
```

- integration은 다른 Component의 **코드를 import하지 않는다**. 조합은 revision(commit SHA 또는 이미지 digest)으로만 참조한다 (ARCHITECTURE 10절, 확정).
- Shared 문서는 원격에서 고정 commit으로 읽는다. 인접 로컬 폴더를 원본으로 쓰지 않는다 (`AGENTS.md` Shared 절, 확정).

---

## 4. Shared Infrastructure 실행 구성

### 4.1 구성 요소

| 서비스 | 구현 | 근거 | 상태 |
|---|---|---|---|
| MQTT Broker | Eclipse Mosquitto | ARCHITECTURE 5.1 "권장" | 확정(권장). 버전 미정 |
| Time-Series DB | TimescaleDB | 5.2 "권장" | 확정(권장). 버전 미정 |
| Relational DB | PostgreSQL | 5.3 "권장" | 확정(권장). 버전 미정 |
| Image Storage | 공유 Docker Volume 1개 | 5.4, INTERFACES Image Reference | 확정 |
| 실행 방식 | Docker Compose | CONVENTIONS "공통 실행 방식(Docker Compose 등): 미정", `agent/core/examples/VALIDATION.md` 예시 | **가정** (Q-03) |

TimescaleDB는 PostgreSQL 확장이므로 TimescaleDB와 PostgreSQL을 **하나의 인스턴스로 합칠지, 두 컨테이너로 분리할지**가 정해지지 않았다. ARCHITECTURE 5절은 둘을 별도 항목으로 나열한다. 이 초안은 5절 표기를 따라 **두 서비스로 분리한다고 가정**한다 (Q-04).

### 4.2 컨테이너 토폴로지 (가정)

```mermaid
flowchart TB
    subgraph host["Host (개발·데모 환경)"]
        subgraph net["Docker network: factory-net (가정, 단일 bridge)"]
            MQ["mqtt-broker<br/>Mosquitto<br/>:1883"]
            TS["tsdb<br/>TimescaleDB<br/>:5432"]
            PG["rdb<br/>PostgreSQL<br/>:5432"]
            SIMc["factory-simulator"]
            PDMc["predictive-maintenance"]
            VISc["vision-inspection"]
            OPSc["factory-operations"]
            E2E["e2e-runner<br/>(검증 전용, 관찰자)"]
        end
        VOL[("image-storage volume<br/>products/ training/<br/>evaluation/ gradcam/")]
        DDL["factory-operations@고정 commit의 DDL"]
    end

    SIMc -- "pub" --> MQ
    PDMc <-- "sub / pub" --> MQ
    VISc <-- "sub / pub" --> MQ
    OPSc <-- "sub / pub" --> MQ
    E2E -- "sub (관찰)" --> MQ

    OPSc -- "write" --> TS
    OPSc -- "write" --> PG
    E2E -. "read-only 조회 (가정, Q-09)" .-> TS & PG
    DDL -. "초기화 시 실행" .-> TS & PG

    SIMc -- "rw: products/ training/ evaluation/" --> VOL
    VISc -- "r: products/ training/ evaluation/<br/>rw: gradcam/" --> VOL
    OPSc -- "r: products/ gradcam/" --> VOL
    E2E -. "r (파일 존재·완성 확인)" .-> VOL
```

확정된 부분과 가정을 구분한다.

- **확정**: DB에 기록하는 Component는 factory-operations뿐이다 (4.4, 5.2, 5.3). 다른 Runtime Component는 DB에 접근하지 않는다.
- **확정**: Image Storage 디렉터리별 기록·읽기 주체는 INTERFACES Image Reference 표를 따른다. 위 그림의 화살표는 그 표를 옮긴 것이다.
- **확정**: MQTT에는 Image Storage 루트 기준 상대 경로만 싣고, 루트는 각 프로세스 설정으로 받는다 (INTERFACES, CONVENTIONS).
- **가정**: 단일 bridge 네트워크, 서비스 이름을 hostname으로 사용, 서비스 이름(`mqtt-broker`, `tsdb`, `rdb`).
- **가정**: 보안이 범위 밖이므로(13절) Mosquitto는 인증 없이 익명 접속을 허용하는 listener로 설정한다. Mosquitto 2.x는 설정 없이 외부 접속을 받지 않으므로 명시적 listener 설정이 필요하다.
- **가정**: 볼륨 쓰기 권한은 문서상 규칙이며 강제하지 않는다. 필요하면 읽기 전용 마운트나 subpath 마운트로 좁힐 수 있다(선택 사항).
- **미정**: Factory Simulator의 실행 형태. Three.js 기반 브라우저 앱이며 진동 데이터는 Python 기반 Fault Injection으로 생성할 수 있다 (16절). 컨테이너 하나인지, 헤드리스 실행이 가능한지 정해지지 않았다 (Q-06).
- **미정**: Dashboard(factory-operations), Simulator UI의 서비스 형태와 포트.

### 4.3 포트 (가정)

| 서비스 | 컨테이너 포트 | Host 노출 | 근거 |
|---|---|---|---|
| mqtt-broker | 1883 | 1883 (가정) | Mosquitto 기본값. 계약 근거 없음 |
| tsdb | 5432 | 5433 (가정) | 두 DB를 분리할 경우 Host 충돌 회피 |
| rdb | 5432 | 5432 (가정) | PostgreSQL 기본값 |
| factory-operations Dashboard | 미정 | 미정 | factory-operations 결정 |
| factory-simulator UI | 미정 | 미정 | factory-simulator 결정 |

모든 포트는 Compose 파일에 하드코딩하지 않고 환경 변수로 덮어쓸 수 있게 한다 (ARCHITECTURE 14절, 확정 원칙).

### 4.4 환경 변수 구조

ARCHITECTURE 14절과 CONVENTIONS는 **무엇을** 설정으로 빼야 하는지만 정하고 **변수 이름**은 정하지 않았다. CONVENTIONS에 예시로 나온 이름은 `IMAGE_ROOT`뿐이다. 아래 이름은 모두 **가정**이며, Component 간 공통 이름이 필요한지 Shared에 제기한다 (Q-07).

| 계층 | 변수 (가정) | 대상 | 비고 |
|---|---|---|---|
| Infra | `MQTT_PORT`, `TSDB_PORT`, `RDB_PORT` | Compose | Host 포트 매핑 |
| Infra | `TSDB_USER`, `TSDB_PASSWORD`, `TSDB_DB`, `RDB_USER`, `RDB_PASSWORD`, `RDB_DB` | DB 컨테이너 | 실제 값이 든 `.env`는 commit하지 않는다 (CONVENTIONS, 확정). `.env.example`만 둔다 |
| 공통 | `MQTT_BROKER_URL` | 4개 Component, e2e-runner | 예: `mqtt://mqtt-broker:1883` |
| 공통 | `IMAGE_ROOT` | simulator, vision, operations, e2e-runner | 볼륨 마운트 경로. 5.4절 예시는 `/data/` |
| operations | `TSDB_URL`, `RDB_URL` | factory-operations, (e2e-runner 조회용) | DB 기록 주체만 필요 |
| Component별 | Topic Name, Sampling Rate, FFT Window, Threshold, Model Path, Fault Parameters | 각 Component | 각 Component가 정의. integration은 조합 시 값을 주입만 한다 |

설정 파일 계층(가정):

```text
.env.example            # 변수 목록과 기본값 예시 (commit)
.env                    # 실제 값 (commit 금지, .gitignore)
compose 파일            # ${VAR:-기본값} 형태로 참조
```

### 4.5 DB 초기화 흐름

DDL 작성은 factory-operations 소유다. integration은 `COMPOSITION.json`에 고정된 factory-operations revision에서 DDL을 가져와 초기화에만 쓴다 (19.1, 확정).

```mermaid
sequenceDiagram
    participant C as COMPOSITION.json
    participant I as integration 스크립트
    participant O as factory-operations 저장소
    participant DB as tsdb / rdb

    I->>C: factory-operations revision 읽기
    I->>O: 해당 revision의 DDL 파일 조회 (경로 미정)
    I->>DB: 빈 DB에 DDL 실행
    Note over I,DB: DDL 수정·보정은 하지 않는다.<br/>실패하면 VALIDATION.md에 기록하고 MESSAGE 게시
```

- **미정**: factory-operations 저장소 안의 DDL 위치와 형식, TSDB·RDB 분리 여부에 따른 파일 구분 (Q-08).
- **미정**: revision이 이미지 digest일 때 DDL을 이미지 안에서 꺼낼지, 같은 commit의 저장소에서 가져올지 (Q-05와 연결).
- **가정**: 매 검증 실행은 빈 볼륨·빈 DB에서 시작한다. 백업·마이그레이션은 범위 밖이다 (12절).

---

## 5. Component 조합(버전) 고정

### 5.1 `COMPOSITION.json` (형식 확정)

형식은 `agent/core/examples/COMPOSITION.json`과 `agent/core/tools/validate.py`의 `validate_composition`이 정한다 (확정).

```json
{
  "shared_contract": {
    "repository": "dltndn-personal-project/smart-factory-shared-repository",
    "revision": "<검증한 Shared 계약의 전체 commit SHA>"
  },
  "components": [
    {"name": "factory-simulator",      "repository": "dltndn-personal-project/smart-factory-simulator",          "revision": "<40자리 commit SHA 또는 sha256 digest>"},
    {"name": "predictive-maintenance", "repository": "dltndn-personal-project/smart-factory-pdm",                "revision": "..."},
    {"name": "vision-inspection",      "repository": "dltndn-personal-project/smart-factory-vision-inspection",  "revision": "..."},
    {"name": "factory-operations",     "repository": "dltndn-personal-project/smart-factory-operations",        "revision": "..."}
  ]
}
```

검사 규칙 (validate.py, 확정):

- 최상위 키는 `shared_contract`, `components`만 허용한다.
- `shared_contract.repository`는 `SHARED_CONFIG.json`의 `repository`와 같아야 하고, `revision`은 전체 commit SHA여야 한다.
- 각 component는 `name`, `repository`, `revision`만 가진다. `name`은 중복될 수 없고 `revision`은 전체 commit SHA 또는 `sha256:` digest여야 한다.
- `COMPOSITION.json`이 있으면 `VALIDATION.md`도 있어야 한다.
- `--base`로 검사할 때 `COMPOSITION.json`이 바뀌었으면 `VALIDATION.md`도 같이 바뀌어야 한다.

주의:

- Component `name`은 ARCHITECTURE 19절 표의 이름을 쓴다 (확정).
- Component 저장소 이름은 **Shared 문서에 없다**. 위 예시의 `repository` 값은 작업 공간의 각 폴더 Git remote와 GitHub API 조회로 확인한 값이며 계약 근거는 아니다 (가정, Q-12).
- 현재 `contract_ref`가 null이므로 `shared_contract.revision`에 넣을 값이 없다. **실제 `COMPOSITION.json`은 계약 채택 전에는 만들 수 없다** (Q-01).
- `shared_contract.revision`과 `SHARED_CONFIG.json`의 `contract_ref`가 같아야 하는지는 validate.py가 검사하지 않는다. 이 초안은 **같게 유지한다고 가정**한다 (Q-02).
- Infra 이미지(Mosquitto, TimescaleDB, PostgreSQL)는 Component가 아니므로 `COMPOSITION.json` 스키마에 넣을 자리가 없다. Compose 파일에서 **태그 대신 digest로 고정**한다고 가정한다 (Q-10).

### 5.2 revision 표현: commit SHA 또는 이미지 digest (미정)

| 방식 | 조합 실행 방법 | 전제 | 장단점 |
|---|---|---|---|
| commit SHA | integration이 각 저장소를 해당 commit으로 가져와 이미지를 빌드 | 각 Component 저장소에 빌드 정의(Dockerfile 등)가 있어야 한다 | 레지스트리 불필요. 빌드 재현성은 각 Dockerfile에 의존 |
| 이미지 digest | 레지스트리에서 digest로 pull | 각 Component가 이미지를 게시하는 레지스트리와 이름 규칙이 필요하다 | 실행 재현성이 높다. `repository` 필드와 이미지 이름의 대응 규칙이 필요 |

어느 방식이든 **다른 Component 저장소에 빌드 정의나 이미지 게시를 요구**하게 되므로 integration이 혼자 정할 수 없다 (Q-05). 결정 전까지 이 저장소는 두 방식을 모두 허용하는 validate.py 규칙만 따른다.

### 5.3 갱신 절차 (초안)

`90-shared.md` 8절, ARCHITECTURE 19절, `agent/core/process/00-session.md`의 task·PR 규칙을 조합 갱신에 적용한 흐름이다. 절차 틀은 확정이고, E2E 실행 명령은 미정이다.

```mermaid
flowchart TD
    A["트리거<br/>- Component 새 revision 준비<br/>- contract_ref 변경<br/>- 교차 Component 문제 수정 확인"] --> B["agent/&lt;task-id&gt; 브랜치 생성"]
    B --> C["COMPOSITION.json revision 갱신<br/>(Component 또는 shared_contract)"]
    C --> D["Infra 기동 + DDL 초기화 + Component 기동"]
    D --> E["E2E / 계약 준수 / 성능 검증 실행"]
    E --> F{"통과?"}
    F -- "예" --> G["VALIDATION.md에 환경·명령·결과·릴리스 판단 기록"]
    F -- "아니오" --> H["VALIDATION.md에 실패와 재현 근거 기록<br/>+ 교차 Component 문제면 Shared MESSAGE 게시"]
    G --> I["validate.py --remote 통과 확인 후 PR<br/>(CI가 COMPOSITION·VALIDATION 동시 변경 검사)"]
    H --> J["이전 검증 조합 유지 (복구 기준)"]
    I --> K["사람 리뷰 후 merge = 새 검증 조합"]
```

원칙 (확정):

- 조합이나 계약 revision이 바뀌면 다시 검증한다. 개별 Component의 `applied` 기록만으로 전체 호환성을 선언하지 않는다 (`90-shared.md` 8절, ARCHITECTURE 19.1).
- 실패 시 복구는 마지막으로 검증된 Component commit 조합과 계약 commit으로 되돌리는 것이다 (ARCHITECTURE 19절). 따라서 merge된 `COMPOSITION.json` 이력이 곧 복구 지점 목록이다.
- 한 PR은 조합 갱신 하나만 담는다. Component 구현 변경을 함께 담지 않는다 (19.1).
- `VALIDATION.md`에는 검증 조합, 환경, 실행 명령, 결과(일시, 로그 링크), 연관 Shared Issue, 릴리스 판단, 실패 시 복구 조합을 적는다 (`agent/core/examples/VALIDATION.md`, 확정).

미정:

- 검증에 실패한 조합을 `COMPOSITION.json`에 merge할지(실패 기록으로), 브랜치에만 남길지 (Q-11).
- "통합·릴리스 조건"의 세부 기준 (ARCHITECTURE 19절 "세부 조건은 미정", Q-13).

---

## 6. 검증 구조

### 6.1 구성

```mermaid
flowchart LR
    subgraph runner["e2e-runner (검증 전용)"]
        OBS["MQTT 관찰자<br/>factory/# 구독, 수신 시각 기록"]
        SCH["계약 검사기<br/>Schema, Timestamp, ID,<br/>Ground Truth, Image Reference"]
        SCN["시나리오 검사기<br/>7.1 / 7.2 / 7.3 흐름 상관"]
        PERF["성능 측정<br/>Dashboard, FPS, Inference"]
        REP["결과 보고서"]
    end
    CONTRACT["Shared INTERFACES / CONVENTIONS<br/>@contract_ref"] --> SCH
    BROKER["mqtt-broker"] --> OBS
    OBS --> SCH & SCN & PERF
    STORE[("image-storage")] -.-> SCH
    DBS[("tsdb / rdb<br/>read-only, 가정")] -.-> SCN
    SCH & SCN & PERF --> REP --> VALMD["VALIDATION.md"]
```

- e2e-runner는 **관찰자**다. Runtime Topic에 결과를 발행하지 않는다. 시나리오를 시작하기 위한 자극(Fault Level 변경 등)을 주는 방법은 미정이다 (Q-14).
- 검사 기준(Topic 이름, Payload Schema, 형식 규칙)은 코드에 복제하지 않고 `contract_ref`의 Shared 문서에서 가져오는 것을 목표로 한다. Schema를 기계 판독 형식(JSON Schema 파일 등)으로 제공할지는 Shared 결정 사항이다 (Q-15).

### 6.2 대상 Topic (위 ref 기준, 모두 "후보")

INTERFACES는 "아직 승인된 Interface는 없다"고 명시한다. 아래 Topic은 **후보**이고 Payload Schema는 전부 미정이다.

| Interface | Topic (후보) | 생산자 | 소비자 | 관련 시나리오 |
|---|---|---|---|---|
| Sensor Vibration | `factory/sensor/<sensor_id>/vibration` | factory-simulator | predictive-maintenance, factory-operations | E2E-1 |
| Product Created | `factory/product/created` | factory-simulator | vision-inspection, factory-operations | E2E-2 |
| PdM Result | `factory/pdm/result` | predictive-maintenance | factory-operations | E2E-1, E2E-3 |
| Vision Result | `factory/vision/result` | vision-inspection | factory-operations | E2E-2 |
| Alarm Event | `factory/alarm/event` | factory-operations | 미정 | E2E-3 |
| Conveyor Control | `factory/control/conveyor` | factory-operations | factory-simulator | E2E-3 |
| Line Status | `factory/line/status` | factory-simulator | factory-operations | E2E-3 |

### 6.3 E2E 시나리오 (ARCHITECTURE 7절)

각 시나리오의 **흐름**은 7절에 근거가 있어 확정이다. **판정 조건의 수치와 필드 이름**은 계약 미정이므로 가정이다.

#### E2E-1 Sensor Data Flow (7.1)

| 단계 | 관찰 | 판정 (가정) |
|---|---|---|
| 1 | Sensor Vibration 이벤트 수신 | 계약 검사(6.4) 통과 |
| 2 | 같은 `sensor_id`의 PdM Result 수신 | `anomaly_score`, `health_index`(0~100), `state` 존재. `state`는 `NORMAL`/`CAUTION`/`WARNING`/`CRITICAL` 중 하나 (4.2, CONVENTIONS) |
| 3 | PdM Result의 `timestamp` | Simulator가 생성한 timestamp를 변경 없이 유지 (CONVENTIONS, 17절). 입력 이벤트와의 매칭 규칙은 미정 (Q-16) |
| 4 | Time-Series DB 적재 | factory-operations가 센서 데이터를 기록했는지 read-only 조회 (가정, Q-09) |

#### E2E-2 Vision Inspection Flow (7.2)

| 단계 | 관찰 | 판정 (가정) |
|---|---|---|
| 1 | Product Created 수신 | `product_id`가 `^P-[0-9]{8}$` (CONVENTIONS, 확정). `image_path`가 상대 경로이고 `products/` 아래 |
| 2 | 이벤트 수신 시점에 이미지 파일 존재·완성 | 생산자는 기록 완료(임시 이름 후 rename) 뒤 발행한다 (INTERFACES, 확정 규칙) |
| 3 | 같은 `product_id`의 Vision Result 수신 | `defect`, `defect_type`, `confidence`, `bbox`, `image_path`, `gradcam_path` (4.3 예시. 필수 여부 미정) |
| 4 | `gradcam_path` 파일 존재 | `gradcam/` 아래 상대 경로 |
| 5 | Relational DB Inspection History | 최소 필드 `id`, `timestamp`, `product_id`, `image_path`, `defect_type`, `confidence`, `bbox`, `health_index_at_time` (5.3). read-only 조회 (가정, Q-09) |

#### E2E-3 Production Control Flow (7.3)

| 단계 | 관찰 | 판정 (가정) |
|---|---|---|
| 0 | 자극: Fault Level 상승 | **방법 미정**. Fault Level은 사용자가 Simulator에서 바꾸며 이를 자동화할 인터페이스가 없다 (Q-14) |
| 1 | PdM Result `state == CRITICAL` | |
| 2 | Conveyor Control STOP 명령 수신 | 발행자는 factory-operations뿐 (4.4 Interlock, 17절) |
| 3 | Line Status가 정지 상태로 바뀜 | Line Status로 제어 결과를 확인한다 (INTERFACES) |
| 4 | Alarm Event 수신, Alarm History 기록 | `WARNING`, `CRITICAL`은 반드시 알람 대상 (4.4) |

#### E2E-4 시스템 수준 성능 (ARCHITECTURE 2절, 19.1)

| 지표 | 기준 (확정) | 측정 방법 |
|---|---|---|
| Dashboard 갱신 | 5초 이내 | 미정. Dashboard 형태(웹 UI, API)가 정해지지 않았다 (Q-17) |
| Vision Inference | 20 FPS 이상 (통합 환경) | 미정. 입력·출력 이벤트 수신 시각 차이로는 Broker·I/O가 포함되므로 Component가 처리 시간을 노출해야 할 수 있다 (Q-17) |
| PdM Inference | 100ms 이내 (통합 환경) | 미정. 위와 같다 |
| mAP@0.5 ≥ 0.80, F1 ≥ 0.80 | 각 Component가 산출 | integration은 결과를 **수집만** 한다. 제출 형식 미정 (Q-18) |

측정 환경(GPU 유무, Host 사양)은 결과와 함께 `VALIDATION.md`에 기록한다.

### 6.4 계약 준수 검사

| ID | 검사 | 기준 | 상태 |
|---|---|---|---|
| C-01 | Payload Schema | Topic별 필수/선택 필드, 타입, 단위 (INTERFACES 작성 항목) | **미정**. 승인된 Schema 없음 |
| C-02 | Timestamp 형식 | UTC, ISO 8601, `Z` 접미사 (CONVENTIONS, ARCHITECTURE 9절) | 확정. 소수점 자릿수는 미정 |
| C-03 | Timestamp 보존 | 하위 Component가 Simulator timestamp를 변경하지 않는다 | 확정 규칙. 대응 이벤트 매칭 방법은 미정 |
| C-04 | `product_id` 형식 | `^P-[0-9]{8}$` | 확정. 유일성 범위 미정 |
| C-05 | `sensor_id` 형식 | 예시 `motor01`만 있음 | 미정 |
| C-06 | Equipment State 값 | `NORMAL`, `CAUTION`, `WARNING`, `CRITICAL` | 값은 확정, 대소문자 표기는 INTERFACES에서 확정 예정 |
| C-07 | Ground Truth 미포함 | AI 추론 입력 Payload에 `fault_level`, 생성한 defect type 등이 없다 (ARCHITECTURE 8절, CONVENTIONS) | 확정 규칙. **Sensor Vibration의 `fault_level` 처리 모순**이 있다 (Q-19) |
| C-08 | Image Reference 경로 | 상대 경로, 절대 경로·루트 디렉터리 미포함, 정해진 하위 디렉터리 | 확정 |
| C-09 | Image 기록 완료 | 이벤트 수신 시점에 파일이 최종 이름으로 완성되어 있다 | 확정 규칙. "완성" 판정 방법은 가정(파일 존재 + 디코딩 가능) |
| C-10 | Topic 이름 | 내부 구현(`simulator` 등)을 드러내지 않는다 (INTERFACES, ARCHITECTURE 15절) | 확정 |
| C-11 | 미등록 Topic | INTERFACES에 없는 Topic 발행 관찰 시 보고 | 가정 (관찰만, 실패 판정 여부 미정) |
| C-12 | DB 기록 주체 | factory-operations 외 Component가 DB에 연결하지 않는다 | 가정. 연결 관찰 방법 미정, 우선순위 낮음 |

멱등성, 중복, 순서, 재전송은 **검사하지 않는다**. 프로젝트가 이를 구현하지 않기 때문이다 (ARCHITECTURE 3.2, 12절, INTERFACES 작성 항목).

### 6.5 CI 연계

현재 상태 (확정): `.github/workflows/validate-component.yml`은 PR과 main push에서 다음만 실행한다.

- `validate.py --base "$BASE_SHA" --remote`: agent 파일, Shared 기록, `agent/core` 일치, `COMPOSITION.json` 형식과 `VALIDATION.md` 동시 변경
- `agent/core/tools` 단위 테스트
- 학습 층 PR 자동 승인

E2E·계약 검사를 CI에 붙이는 방식은 미정이며 초안 제안은 다음과 같다 (가정).

| 단계 | 트리거 | 내용 | 제약 |
|---|---|---|---|
| 정적 검사 | 모든 PR | `validate.py`(기존), Compose 파일 문법 검사, 계약 검사기 단위 테스트 | 추가 권한 불필요 |
| 기능 E2E (E2E-1~3, C-01~C-10) | `COMPOSITION.json` 변경 PR, 수동 실행 | 조합 기동 후 시나리오 실행 | Component 저장소가 private이므로 교차 저장소 읽기 token 또는 레지스트리 pull 권한이 필요하다. 현재 secret은 Shared 읽기용 `SHARED_READ_TOKEN`뿐이다 (Q-20) |
| 성능 측정 (E2E-4) | 수동, 로컬 또는 전용 러너 | 통합 환경 성능 측정 | GitHub 호스팅 러너에는 GPU가 없을 수 있다. 결과를 사람이 `VALIDATION.md`에 기록 (Q-17) |

`agent/config.yaml`의 `verify`는 비어 있다. 실제로 실행해 본 명령만 넣는다는 규칙에 따라 E2E 명령이 생기기 전까지 비워 둔다 (확정 규칙).

---

## 7. 저장소 구조

### 7.1 현재 (확정)

```text
AGENTS.md, CLAUDE.md, README.md
SHARED_CONFIG.json          # contract_ref: null, process_ref: 6bcd2aa...
SHARED_ISSUE_STATUS.yaml    # issues: {}
.github/                    # validate-component.yml, CODEOWNERS(placeholder)
agent/                      # PLAN(BOOT-1 대기), SESSION, config(verify 비어 있음), LESSONS, core/
docs/COMPONENT.md           # 도메인 슬롯, 미정 표시 남음
docs/ARCHITECTURE.md        # 이 문서
```

Compose 파일, 스크립트, 설정, 테스트 코드, `COMPOSITION.json`, `VALIDATION.md`는 아직 없다.

### 7.2 목표 구조 (가정)

```text
COMPOSITION.json            # 루트 고정 (validate.py가 루트 경로를 검사)
VALIDATION.md               # 루트 고정 (validate.py가 루트 경로를 검사)
infra/
  compose.yaml              # Shared Infrastructure + Component 서비스
  mosquitto/mosquitto.conf
  .env.example
scripts/
  fetch-ddl.*               # 고정 revision에서 DDL 가져오기
  up.* / down.*             # 조합 기동·정리
tests/
  contract/                 # C-xx 검사
  e2e/                      # E2E-1~4 시나리오
```

`COMPOSITION.json`과 `VALIDATION.md`의 위치만 확정이고(validate.py가 저장소 루트에서 찾는다), 나머지 디렉터리 이름은 가정이다. 구조가 정해지면 `docs/COMPONENT.md`의 "구조" 절과 task `scope` glob의 기준으로 옮긴다.

---

## 8. 기술 스택

| 영역 | 선택 | 상태 | 근거 |
|---|---|---|---|
| MQTT Broker | Eclipse Mosquitto | 확정(권장) | ARCHITECTURE 5.1 |
| Time-Series DB | TimescaleDB | 확정(권장) | 5.2 |
| Relational DB | PostgreSQL | 확정(권장) | 5.3 |
| Image Storage | Docker Volume | 확정 | 5.4, INTERFACES |
| 컨테이너 실행 | Docker Compose | 가정 | CONVENTIONS에서 미정. VALIDATION 예시와 작업 공간 README가 Compose를 언급 |
| Agent 도구 | Python 3.10+ (CI 3.12), `gh`, `jq` | 확정 | README, 워크플로 |
| 검증 코드 언어 | Python | 가정 | Agent 도구와 CI가 이미 Python이다 |
| 테스트·MQTT·Schema 라이브러리 | pytest, paho-mqtt, jsonschema | 가정 | Schema 제공 형식(Q-15)에 따라 바뀔 수 있다 |
| Infra 이미지 버전 | 미정 | 미정 | Q-10 |
| CI | GitHub Actions | 확정(기존 validate), E2E 연계는 미정 | 6.5절 |

---

## 9. 실행 방법

### 9.1 지금 실행할 수 있는 것 (확정)

```sh
python3 -m pip install -r agent/core/requirements.txt
python3 agent/core/tools/validate.py --remote
python3 -m unittest discover -s agent/core/tools -p 'test_*.py'
```

`--remote`는 `gh auth login` 인증과 Shared 읽기 권한이 필요하다.

### 9.2 목표 실행 흐름 (가정, 아직 구현 없음)

```sh
cp infra/.env.example infra/.env          # 값 채우기, commit 금지
scripts/up                                 # Infra 기동 → DDL 초기화 → COMPOSITION.json 조합 기동
pytest tests/contract tests/e2e            # 계약·시나리오 검증
scripts/down                               # 컨테이너·볼륨 정리
```

명령 이름과 인자는 구현 시 정한다. 실제로 실행해 본 뒤에만 `agent/config.yaml`의 `verify`와 `VALIDATION.md`에 적는다.

---

## 10. 설계 원칙 요약

1. **관찰하되 참여하지 않는다**: 검증 도구는 Runtime Topic을 구독만 한다.
2. **복제하지 않고 참조한다**: 계약은 `contract_ref`의 Shared 문서, DDL은 고정된 factory-operations revision에서 가져온다.
3. **조합 단위로 판정한다**: 개별 Component 완료가 아니라 `COMPOSITION.json`의 고정 조합에 대한 검증 결과만 호환성 근거로 쓴다.
4. **고치지 않고 알린다**: 다른 Component나 계약의 문제는 재현 근거와 함께 Shared MESSAGE로 게시한다.
5. **Happy Path 기준**: 장애 주입, 복구, 중복·유실 시나리오는 검증 범위에 두지 않는다 (12절).

---

## 11. 미결 사항 및 Shared 제기 필요 목록

"대상"은 결정해야 할 곳이다. **Shared**는 계약 변경 승인 책임자에게 DOCUMENT_CHANGE 또는 MESSAGE로 제기할 항목, **Component**는 해당 Component에 MESSAGE로 요청할 항목, **integration**은 이 저장소 안에서 사람이 결정할 항목이다. 이 문서 작성 과정에서는 아무것도 게시하지 않았다.

| ID | 질문 | 대상 | 영향 |
|---|---|---|---|
| Q-01 | Shared 계약을 언제 어떤 commit으로 채택하는가? `contract_ref`가 null이면 `COMPOSITION.json`을 만들 수 없고, 계약 의존 검사(C-01 등)를 구현할 수 없다 | Shared / integration | 5.1, 6.4 전체 |
| Q-02 | `COMPOSITION.json`의 `shared_contract.revision`은 integration의 `contract_ref`와 항상 같아야 하는가? | Shared(agent-core) | 5.1 |
| Q-03 | 공통 실행 방식을 Docker Compose로 확정하는가? (CONVENTIONS "미정") | Shared | 4, 8, 9절 |
| Q-04 | TimescaleDB와 PostgreSQL을 한 인스턴스로 운영하는가, 분리하는가? DB 이름·연결 정보는 누가 정하는가? | Shared, factory-operations | 4.1, 4.3, 4.5 |
| Q-05 | Component revision을 commit SHA로 고정하고 integration이 빌드하는가, 각 Component가 이미지를 게시하고 digest로 고정하는가? 빌드 정의·레지스트리·이미지 이름 규칙은? | Shared, 전 Component | 5.2, 4.5, 6.5 |
| Q-06 | Factory Simulator(Three.js)를 통합 환경에서 어떤 형태로 실행하는가? 브라우저 없이 이벤트를 발행할 수 있는가? | factory-simulator, Shared | 4.2, E2E 전체 |
| Q-07 | Component 간 공통 환경 변수 이름(Broker URL, Image Root 등)을 CONVENTIONS에 정하는가? | Shared | 4.4 |
| Q-08 | factory-operations DDL의 저장 위치·형식·실행 순서는? TSDB용과 RDB용이 구분되는가? | factory-operations | 4.5 |
| Q-09 | integration이 검증 목적으로 DB를 **읽기 전용** 조회해도 되는가? 4.4는 "다른 Component는 데이터베이스에 접근하지 않고"라고 적고 있다 | Shared | E2E-1, E2E-2, E2E-3 DB 확인 단계 |
| Q-10 | Infra 이미지(Mosquitto, TimescaleDB, PostgreSQL) 버전은 어떻게 고정·기록하는가? `COMPOSITION.json` 스키마에는 자리가 없다 | integration(필요 시 Shared agent-core) | 5.1, 8 |
| Q-11 | 검증에 실패한 조합도 `COMPOSITION.json`/`VALIDATION.md`에 merge하여 기록하는가? | integration(필요 시 Shared) | 5.3 |
| Q-12 | Component 이름과 GitHub 저장소 이름의 대응을 Shared ARCHITECTURE 19절에 명시하는가? 현재는 Component 이름만 있다 | Shared | 5.1 |
| Q-13 | 통합·릴리스 조건의 세부 기준(필수 시나리오, 반복 횟수, 측정 시간 등)은? (19절 "세부 조건은 미정") | Shared | 5.3, 6.3 |
| Q-14 | E2E-3의 Fault Level 상승을 자동화할 수단이 있는가? 현재 Fault Level은 사용자가 Simulator에서 조작하며 계약에 제어 Interface가 없다. 테스트용 설정·Topic이 필요한가? | Shared, factory-simulator | E2E-3 |
| Q-15 | Payload Schema를 기계 판독 형식(JSON Schema 파일 등)으로 Shared에 두는가? | Shared | C-01, 6.1 |
| Q-16 | 입력 이벤트와 결과 이벤트를 짝짓는 기준은? (Vision은 `product_id`, PdM은 window 단위라 `sensor_id`+`timestamp`만으로 1:1 대응이 안 될 수 있다) | Shared | C-03, E2E-1 |
| Q-17 | Dashboard 5초 갱신, Vision FPS, PdM Inference 시간을 통합 환경에서 어떻게 측정하는가? Component가 처리 시간을 노출해야 하는가? 측정 환경(GPU)은? | Shared, factory-operations, vision-inspection, predictive-maintenance | E2E-4, 6.5 |
| Q-18 | 모델 지표(mAP@0.5, F1)의 제출 형식과 위치는? | Shared, vision-inspection, predictive-maintenance | E2E-4 |
| Q-19 | **Sensor Vibration Payload의 `fault_level` 모순**: 4.1은 센서 최소 데이터에, 5.2는 TSDB 최소 구조에 `fault_level`을 넣는다. 7.1에 따르면 factory-operations가 같은 Vibration 이벤트를 구독해 TSDB에 적재한다. 그런데 같은 Topic을 PdM도 구독하므로, 8절·CONVENTIONS의 "AI 추론 입력 Payload에 Ground Truth 미포함" 규칙과 충돌할 수 있다. `fault_level`을 별도 Topic으로 분리하는가, PdM이 무시하는 것으로 충분한가? | Shared | C-07, E2E-1 |
| Q-20 | 교차 저장소 E2E를 CI에서 실행하려면 private Component 저장소 또는 레지스트리 읽기 권한이 필요하다. token 발급·범위는 누가 정하는가? | integration 소유자 | 6.5 |
| Q-21 | Alarm Event의 소비자가 "미정"이다. E2E-3에서 Alarm Event는 발행 여부만 확인하는가? | Shared | E2E-3 |
| Q-22 | Timestamp 소수점 자릿수, `sensor_id` 형식, `product_id` 유일성 범위, 물리 단위 | Shared | C-02, C-04, C-05 |
| Q-23 | 이 저장소의 `docs/ARCHITECTURE.md`가 Shared `docs/ARCHITECTURE.md`와 이름이 같아 혼동될 수 있다. 이름을 유지할지 | integration | 문서 관리 |
| Q-24 | ARCHITECTURE 19절의 integration 소유자와 `.github/CODEOWNERS`가 placeholder다 | Shared, integration | 리뷰·승인 경로 |

### 11.1 이 저장소 안의 후속 작업 후보

아래는 이 문서가 승인된 뒤 `agent/PLAN.yaml`에 task로 제안할 수 있는 항목이다. 이 문서 작성에서는 PLAN을 수정하지 않았다.

1. `BOOT-1` 수행: `docs/COMPONENT.md`의 미정 표시를 이 문서의 1~2절, 7절 기준으로 채우고 이 문서를 참조로 연결한다.
2. Infra Compose 초안(Mosquitto, TimescaleDB, PostgreSQL, Image Storage 볼륨)과 기동 확인 (Q-03, Q-04, Q-10 결정 후).
3. 계약 채택 후 첫 `COMPOSITION.json`과 `VALIDATION.md` 작성 (Q-01, Q-05 결정 후).
4. 계약 검사기(C-02, C-04, C-08, C-10처럼 이미 규칙이 있는 항목부터).
5. E2E-1, E2E-2 시나리오 (Q-06, Q-09 결정 후), E2E-3 (Q-14 결정 후), E2E-4 (Q-17 결정 후).

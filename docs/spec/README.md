# Integration 구현 spec

> 상태: **확정** (2026-09-27). 책임자의 채팅 지시(2026-09-27)와 조율 결정(C-00~C-20)에 따라 spec 단계 agent가 정했고 Codex 리뷰 1을 반영했다(`docs/reviews/spec-codex-1.md`).
> 읽어야 할 때: 구현·계획 task를 시작할 때 항상 이 파일부터. 여기서 가리키는 파일(절)만 읽는다.

## 1. 읽는 규칙

1. 2절 표에서 작업 영역을 찾는다.
2. 표가 가리키는 파일·절만 읽는다. 다른 파일은 링크를 따라갈 때만 연다.
3. 한 주제는 한 파일에만 있다. 다른 파일은 그 파일을 가리킨다. 두 곳에 같은 내용이 보이면 원본(가리킴을 받는 쪽)을 따르고 중복을 고친다.
4. spec에 없는 설계 결정이 필요하면 추측으로 진행하지 않는다. `DECISIONS.md`에 새 항목을 추가하는 PR로 정한 뒤 구현한다. 다른 Component나 Shared를 바꿔야 하면 멈추고 조율 agent에 알린다(`AGREEMENTS.md`).

## 2. 작업 영역 → 읽을 문서

| 작업 영역·질문 | 읽을 문서(절) |
|---|---|
| 무엇을 만드나, 언제 끝나나, 시연 순서 | `00-overview.md` |
| PLAN에 milestone·task 추가 | `00-overview.md` 6절, `06-verification.md` 4·6·7절, `DECISIONS.md` 1절 |
| BOOT-1(`docs/COMPONENT.md` 채우기) | `00-overview.md` 1·4·5절(목적·경계), `03-harness.md` 2·3절(구조·명령), `06-verification.md` 4절(verify) |
| `contract_ref` 채택(INT-1)과 이후 계약 변경 | `02-composition.md` 6절, `agent/core/process/90-shared.md` 1절 |
| `compose.yaml`, Mosquitto 설정, 서비스 환경 변수·마운트·포트, DB와 DDL, 시연 스택 | `01-stack.md` |
| `COMPOSITION.json`, 후보 조합, 조합 갱신, `VALIDATION.md`·`validation/`, 정적 검사 | `02-composition.md` |
| 검증 도구 구조, 명령·`Makefile`, 실행 순서, 관찰기, 자극·DB·볼륨 조회, 결과 파일 | `03-harness.md` |
| 계약 준수 검사 K-01~K-13 | `04-contract.md` |
| E2E-1~3와 구간 A~E의 자극·판정·제한 시간 | `05-scenarios.md` |
| 단위 테스트, 성능 P-1~P-4, verify 명령, CI, 사람 확인 목록 | `06-verification.md` |
| 다른 Component의 실행 조건·관찰 지점, integration이 약속하는 것 | `AGREEMENTS.md` |
| 왜 이렇게 정했나 | `DECISIONS.md` |
| 사람이 해야 하는 일 | `HUMAN.md` |

## 3. 문서 목록

| 파일 | 내용 |
|---|---|
| `00-overview.md` | 목표, 완료 정의(C-01~C-08), 시스템 5분 시연, 범위, 구현 순서(M1~M4, 계획에서 M1~M5로 재구성 D-27) |
| `01-stack.md` | 서비스 표, `compose.yaml` 전문, Mosquitto 설정, DB·DDL, 소스 checkout·빌드, 프로젝트 이름과 포트, 시연 스택, 자원 |
| `02-composition.md` | `COMPOSITION.json` 규칙 R-1~R-4, 후보 조합, 갱신 절차, 기록 형식, `contract_ref` 채택, 정적 검사 S-1~S-5 |
| `03-harness.md` | 원칙, 명령과 `Makefile`, 패키지 구조, 실행 순서(R-x), 자극·조회 수단, 관찰기, 결과 파일 |
| `04-contract.md` | 검사 대상 Interface, K-01~K-13, Interface별 필드, 값 관계, 보존, Ground Truth, JPEG 확인 |
| `05-scenarios.md` | 구간 A~E, E1.x·E2.x·E3.x·EE.x 판정과 제한 시간 |
| `06-verification.md` | 단위 테스트, P-1~P-4, verify 명령과 시점, CI, 사람 확인 M-01~M-08, PLAN 반영 규칙 |
| `DECISIONS.md` | 결정 기록 D-01~D-31(D-27·D-28은 계획, D-29~D-31은 구현 중 결정) |
| `AGREEMENTS.md` | 의존·약속 I-01~I-06, ARCHITECTURE 미결 사항의 해결 위치 |
| `HUMAN.md` | 사람이 할 일 H-1~H-2 |

## 4. 기준 문서의 순서

충돌하면 앞의 것을 따른다.

1. 책임자의 현재 지시(채팅)와 조율 결정(`COORDINATION_DECISIONS.md`, 작업 공간 루트)
2. `AGENTS.md`의 불변 규칙. 단, `DECISIONS.md` 1절 D-01~D-03은 책임자가 2026-09-27 채팅으로 지시한 예외다(조율 C-01)
3. Shared 계약 `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`의 INTERFACES·CONVENTIONS(INT-1 뒤 `contract_ref`)
4. 이 spec(`docs/spec/`)
5. 각 Component spec의 AGREEMENTS(실행 조건의 원본. 이 spec의 `AGREEMENTS.md`와 다르면 원본을 따르고 이 spec을 고친다)
6. `docs/COMPONENT.md`(plan 단계 BOOT-1이 이 spec으로 채운다)
7. `docs/ARCHITECTURE.md`(배경과 근거)

## 5. `docs/ARCHITECTURE.md`와 다른 점

ARCHITECTURE는 이 spec의 배경이다. 두 문서가 다르면 이 spec을 따른다.

| ARCHITECTURE | 이 spec |
|---|---|
| 0·5.1절 계약 채택은 PdM Result·Alarm Event 확정 뒤, 그 전 `COMPOSITION.json` 없음 | Shared `cb6dc3c`에서 모두 확정. INT-1이 먼저 채택(D-04) |
| 4.3절 DB `127.0.0.1:5432` 노출, 8절 psycopg | 노출 안 함, 컨테이너 안 `psql`로 읽기 전용 조회(D-06, D-09, D-23) |
| 4.5절 검증 도구가 빈 DB에 DDL 실행 | initdb 마운트(D-10) |
| 4.3절 기본 포트 하나 | 시연(1883/8000/8080)과 검증(21883/28000/28080) 프로젝트 분리(D-09) |
| 5.2절 `scripts/fetch-build`, 7.2절 `scripts/`·`tests/contract`·`tests/e2e` | `python -m sf_integration` 명령 + 단위 테스트, E2E는 `run` 명령(D-07) |
| 6.4절 계약 검사 C-01~C-12, C-11 경고만 | K-01~K-13(D-20), 미등록 Topic 실패(D-21), QoS·retain(K-13)과 Conveyor Control 결과(K-11) 추가 |
| 6.3절 E2E-4 성능(측정 방법 후속) | P-1~P-4(`06-verification.md` 3절), 구간 E(`05-scenarios.md` 7절) |
| 6.3절 E2E 시나리오별 실행 | 한 스택에서 구간 A~E 차례 실행, 실패하면 다음 구간으로 가지 않음(D-14, D-26) |
| 9.2절 `scripts/up`·`pytest tests/…`·`scripts/down` | `make e2e-functional`·`make e2e`·`make demo-*` |
| 6.5절 CI 정적 검사를 기존 워크플로에 | 별도 워크플로 `integration-static.yml`(D-19) |
| 11절 Q-04·Q-08·Q-13·Q-16·Q-17·Q-18·Q-21 후속 확정 | `AGREEMENTS.md` 끝 표 |

## 6. 바꾸는 방법

- spec 변경은 해당 파일과 그것을 가리키는 파일을 같은 PR에서 고친다. 결정이 바뀌면 `DECISIONS.md`에 새 항목을 추가한다.
- 다른 Component의 실행 조건이 바뀌면(그 저장소 AGREEMENTS 변경) `01-stack.md`와 `AGREEMENTS.md`를 같은 PR에서 고치고 조합을 다시 검증한다.
- 계약이 바뀌면 `02-composition.md` 6절 절차를 따른다.
- spec 리뷰 기록은 `docs/reviews/`에 있다. 구현에는 필요 없다.
- 참고한 Shared commit: `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`(2026-09-27 main, Shared PR #7 merge. 원격 Contents API로 `docs/ARCHITECTURE.md`·`INTERFACES.md`·`CONVENTIONS.md`를 읽음). 직전 기준 `d0c997c`와의 차이는 PdM Result·PdM Spectrum·Alarm Event 확정(INTERFACES)과 ARCHITECTURE 4.2 Output 예시·5.1 Topic 그림뿐이다.
- 참고한 Component spec: factory-simulator `ee5654d`, predictive-maintenance `23c3ced`, vision-inspection `166ee71`, factory-operations `ffb2c4c`(각 `origin/main`, `AGREEMENTS.md` 머리말).

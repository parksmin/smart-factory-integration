# 결정 기록

> 목적: 이 저장소 안에서 내린 절차·설계 결정과 그 이유를 한 곳에 둔다. 다른 Component와의 약속과 의존은 `AGREEMENTS.md`에 있다.
> 읽어야 할 때: spec의 값이나 규칙이 왜 그런지 알아야 할 때, 결정을 바꾸려 할 때.
> 기준일: 2026-09-27. 책임자의 채팅 지시(2026-09-27)와 조율 결정(`COORDINATION_DECISIONS.md` C-00~C-20)에 따라 spec 단계 agent가 정했다.

결정을 바꾸려면 새 ID로 항목을 추가하고 이전 항목의 "결정"에 `→ D-xx로 대체`를 붙인다. 지우지 않는다.

## 0. 이미 확정된 결정

`docs/ARCHITECTURE.md`(리뷰 반영본)의 결정을 전제로 쓴다: integration은 Runtime Component가 아니다, 검증 도구는 관찰자이고 자극은 simulator 보조 HTTP로 준다, 조합은 commit SHA + 고정 commit 로컬 빌드, 검증 도구는 호스트 Python, CI는 정적 검사만 하고 E2E는 로컬 맥에서, main의 `COMPOSITION.json`에는 통과한 조합만, DB는 초기화 DDL 적용과 판정 SELECT만, Mosquitto 설정은 simulator와 같은 내용, 서비스 이름은 simulator와 같다, 멱등성·중복·순서는 검사하지 않는다. 이 spec이 ARCHITECTURE와 다르게 정한 곳은 `README.md` 5절이다.

## 1. 절차 (책임자가 이 작업에 승인한 예외)

### D-01 PR merge 주체
- 문맥: `AGENTS.md`는 "Agent는 PR을 merge하지 않는다"고 정한다.
- 선택지: (a) 규칙대로 사람이 merge (b) 조율 agent가 merge
- 결정: (b). 조율 agent가 CI(`Validate Component / validate`, `Integration Static / static`) 통과와 `agent.py finish` 통과를 확인한 뒤 merge commit 방식으로 merge한다(squash·rebase 금지). task를 실행한 agent는 merge하지 않는다.
- 이유: 책임자 채팅 지시(2026-09-27)와 조율 결정 C-01. 사람 확인은 끝의 사람 task로 모았다.
- 영향: `06-verification.md` 5·7절, `HUMAN.md`

### D-02 계획 승인
- 문맥: PLAN의 새 milestone·task에는 `proposed: true`를 붙이고 사람이 지워야 착수할 수 있다.
- 선택지: (a) 매 계획 PR마다 사람이 `proposed`를 지움 (b) 책임자의 채팅 지시를 승인으로 보고 `proposed` 없이 등록
- 결정: (b). 이 spec을 따르는 계획 작업은 milestone과 task를 `proposed` 없이 등록한다. BOOT-1의 A3(manual)도 같은 지시로 갈음한다(조율 C-09).
- 이유: 책임자 채팅 지시(2026-09-27), 조율 결정 C-01.
- 영향: `00-overview.md` 6절

### D-03 acceptance는 자동 검사만
- 문맥: 사람이 없으면 manual acceptance task가 끝나지 않는다.
- 선택지: (a) task마다 manual 유지 (b) 모든 task는 `command`·`artifact`·`metric`만 쓰고 사람 확인은 마지막 milestone의 `owner: human` task로 모음
- 결정: (b). 사람 task는 HUM-1 하나(`06-verification.md` 6절)다.
- 이유: 책임자 채팅 지시(2026-09-27), 조율 결정 C-01.
- 영향: `06-verification.md` 6·7절

### D-04 계약 검사의 기준
- 문맥: 아키텍처 단계에서는 PdM Result·Alarm Event가 미정이었고 `contract_ref`가 null이었다. spec 작성 중 조율 C-20의 Shared PR #7이 merge되어 Shared `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`에서 여덟 Interface(PdM Spectrum 포함)가 모두 확정되었다.
- 선택지: (a) 생산자 spec(PdM A-01·A-02, operations A-02)을 먼저 기준으로 쓰고 나중에 Shared와 대조 (b) 처음부터 Shared `cb6dc3c`를 기준으로, 첫 task에서 `contract_ref` 채택
- 결정: (b). INT-1이 `contract_ref`를 `cb6dc3c`로 채택하고, 계약 검사(`04-contract.md`)와 `contract.py` `CONTRACT_REF`가 이 commit을 기준으로 한다.
- 이유: 기준이 한 곳(Shared)이면 integration이 생산자 spec과 Shared의 차이를 따로 추적하지 않아도 된다(조율 C-04·C-05). Shared 본문은 생산자 spec의 확정본을 그대로 옮긴 것이다(2026-09-27 두 본문을 대조).
- 영향: `00-overview.md` 6절, `02-composition.md` 6절, `04-contract.md`

### D-05 verify 명령 추가 방식
- 문맥: `agent/config.yaml`은 사람 관리 파일이다.
- 선택지: (a) 사람이 따로 추가 (b) 영역을 처음 만드는 task가 `agent/config.yaml`을 scope에 넣고 spec에 고정된 명령을 그대로 추가
- 결정: (b). 명령과 시점은 `06-verification.md` 4절에 고정한다. 약하게 바꾸지 않는다.
- 이유: factory-simulator D-05와 같은 방식. 명령을 미리 고정해 임의 변경을 막는다.
- 영향: `06-verification.md` 4절

## 2. 도구

### D-06 Python 의존성
- 문맥: 이 맥에는 uv가 없고 Python 3.12.13·venv·pip가 있다. 검증 도구는 MQTT 구독, HTTP, DB 조회, JSON 검사가 필요하다.
- 선택지: (a) venv + `paho-mqtt`만, DB는 컨테이너 안 `psql`로 (b) venv + `paho-mqtt` + `psycopg`, DB 포트 노출 (c) JSON Schema·HTTP 라이브러리 추가
- 결정: (a). `requirements.txt`는 `paho-mqtt==2.1.0`, `requirements-dev.txt`는 `-r requirements.txt`, `pytest==9.1.1`. 나머지는 표준 라이브러리.
- 이유: DB 조회가 E2E 단계 몇 개뿐이라 드라이버가 필요 없고, `psql`을 쓰면 DB 호스트 포트를 열지 않아도 된다(D-09). 두 버전은 다른 Component가 이 맥에서 설치를 확인한 버전이다. Shared에 JSON Schema를 요구하지 않는다(ARCHITECTURE 결정).
- 영향: `03-harness.md` 1·2절

### D-07 도구 구조와 진입점
- 선택지: (a) `src/sf_integration/` 패키지 + `python -m sf_integration <명령>` + `Makefile` (b) 셸 스크립트 모음 (c) pytest로 E2E 실행
- 결정: (a). 판정은 순수 함수로 나누어 단위 테스트한다. E2E는 pytest가 아니라 `run` 명령이 실행하고 결과 파일을 쓴다.
- 이유: E2E는 한 번 띄운 스택에서 순서가 있는 구간을 차례로 실행하고 기록 파일을 남기는 절차라 테스트 프레임워크보다 명령 하나가 맞다. 다른 Component와 같은 `src/` + `PYTHONPATH` 방식이다.
- 영향: `03-harness.md` 2·3절

## 3. 스택

### D-08 소스 가져오기와 이미지 이름
- 문맥: 조합은 commit SHA로 고정한다(ARCHITECTURE). 다른 저장소는 private이다.
- 선택지: (a) `git clone`·`fetch`(credential helper를 `gh auth git-credential`로 지정) + `git checkout --detach`를 `.work/src/`에, 이미지 태그 `<name>:<40자리 SHA>` (b) `git archive`로 받아 풀기 (c) 레지스트리 이미지
- 결정: (a). `git merge-base --is-ancestor <rev> origin/main`으로 main에 merge된 commit인지도 확인한다.
- 이유: `gh auth login`만 되어 있으면 되고(`gh auth setup-git`이나 시스템 keychain 설정에 기대지 않는다), 다시 실행할 때 fetch만 하면 된다. 태그에 전체 SHA를 넣으면 실행 중인 컨테이너의 이미지만 보고 조합을 확인할 수 있다(R-6). 레지스트리 게시 절차는 어느 Component에도 없다.
- 영향: `01-stack.md` 5절, `02-composition.md` 2절

### D-09 compose 파일 하나, 프로젝트 이름으로 용도 구분, DB 포트 비노출
- 선택지: (a) 한 `compose.yaml` + 프로젝트 이름·포트 변수로 시연(`smart-factory`, 1883/8000/8080)과 검증(`sf-e2e`, 21883/28000/28080) 구분 (b) 시연·검증 compose 파일 둘 (c) 검증도 기본 포트
- 결정: (a). DB는 호스트에 노출하지 않는다(ARCHITECTURE 4.3의 `127.0.0.1:5432` 노출은 하지 않는다).
- 이유: 같은 실행 정의를 검증해야 시연 환경이 검증된 것과 같다. 검증 포트를 따로 두면 다른 Component의 개발·smoke compose(1883, 8000, 8080, 11883~11885, 18000)와 겹치지 않는다. DB 조회는 컨테이너 안 `psql`로 한다(D-06).
- 영향: `01-stack.md` 2·6절

### D-10 DDL은 initdb 마운트로 적용
- 선택지: (a) 고정 commit의 `db/schema.sql`을 `/docker-entrypoint-initdb.d/100_factory_operations.sql`로 읽기 전용 마운트 (b) 검증 도구가 빈 DB에 `psql -f`로 실행(ARCHITECTURE 4.5 그림)
- 결정: (a).
- 이유: operations A-08이 권장한 방식이고, DB가 처음 뜰 때 자동으로 적용되어 시연(`make demo-up`)과 검증이 같은 경로를 쓴다. 적용 확인은 Operations `/readyz`가 `schema_info`로 한다. integration이 DDL을 실행하는 코드가 없어진다.
- 영향: `01-stack.md` 4절

### D-11 Mosquitto 설정 파일
- 선택지: (a) simulator `docker/mosquitto.conf`와 같은 파일을 마운트 (b) 이미지 내장 `/mosquitto-no-auth.conf`(simulator A-17 예시, vision·operations 개발 compose)
- 결정: (a).
- 이유: 내장 파일은 2.1.2에서 HTTP API listener 9883도 연다(아키텍처 리뷰 때 컨테이너로 확인). 익명·1883 조건은 같아 Component 요구를 모두 만족한다.
- 영향: `01-stack.md` 3절

## 4. 검증

### D-12 E2E 시작 조건
- 문맥: operations A-09는 `/readyz`(MQTT 연결 + DB 스키마 확인)를 E2E 시작 조건으로 쓰자고 제안했다. vision V-05는 `healthy` 뒤 제품 생산을 시작하라고 요구한다.
- 선택지: (a) `docker compose up --wait`만 (b) `--wait`(모든 HEALTHCHECK) + `/readyz` 200 + 안정 상태(RUNNING Line Status와 PdM Result 하나)
- 결정: (b). 제한: `--wait` 180초, `/readyz` 60초, 안정 상태 30초. Operations 제안을 받는다.
- 이유: Operations HEALTHCHECK(`/healthz`)는 프로세스 생존만 뜻해 DB 스키마 적용 전일 수 있다. 첫 PdM Result를 기다리면 구간 A가 윈도우 준비 시간에 걸리지 않는다.
- 영향: `03-harness.md` 4절, `AGREEMENTS.md` I-04

### D-13 E2E-3 제한 시간
- 문맥: operations A-11은 "STOP은 `CRITICAL` 수신 뒤 2초"를 제안했다. ARCHITECTURE E2E-3은 제한 시간을 후속 확정으로 두었다.
- 선택지: (a) 1초(operations Component 목표와 같게) (b) 2초 (c) 5초
- 결정: (b). `CRITICAL` PR 수신 → STOP 수신 2초, → `CRITICAL` Alarm Event 수신 2초. 나머지: Fault Level 반영 2초, `CRITICAL` PR 5초, STOP → Line Status `STOPPED` 2초, DB 행 5초. Operations 제안을 받는다.
- 이유: Operations Component 테스트가 Broker 왕복 포함 1.0초를 이미 요구하므로(operations C-05) 시스템 환경에서는 컨테이너 여섯 개가 함께 도는 부하에 1초 여유를 둔다. 5초는 Interlock의 의미(즉시 정지)에 비해 느슨하다.
- 영향: `05-scenarios.md` 5·6절

### D-14 한 번의 실행에서 구간 A~E를 차례로
- 선택지: (a) 한 스택에서 A(0) → B(6) → C(10) → D(재가동, 0) → E(0 → 3 → 6, 300초) (b) 시나리오마다 스택을 새로 띄움 (c) 성능 구간을 따로 실행
- 결정: (a). `functional`은 A~D, `full`은 A~E.
- 이유: 스택 기동이 1~2분이라 한 번에 하는 것이 빠르고, 구간 E가 실제 제품 흐름·Dashboard 폴링·DB 기록과 함께 돌아 통합 환경 성능을 잰다. Fault Level은 경계에서 떨어진 값(6 → HI 약 48)을 골라 State가 흔들리지 않게 했다. 구간 B를 6으로 두어 불량 제품과 `WARNING` Alarm도 한 번 지나가게 했다. 구간 E는 `CRITICAL`이 나오지 않는 수준만 써 Interlock이 윈도우를 끊지 않게 했다.
- 영향: `05-scenarios.md` 2절

### D-15 PdM 추론 시간 판정은 PdM 측정 로그로
- 문맥: Shared 2절 구간은 PdM 내부 구간이다. PdM A-05는 Broker를 거친 "통합 지표"의 판정 기준을 integration이 정하라고 했다.
- 선택지: (a) `PDM_TIMING`의 `latency_ms`로 판정하고 통합 지표는 참고로 기록 (b) 통합 지표도 100 ms로 판정 (c) 통합 지표만 판정
- 결정: (a). P-1은 통합 환경에서 PdM이 잰 `latency_ms`의 최댓값 ≤ 100 ms. 통합 지표는 P-4 참고값.
- 이유: 통합 지표에는 Broker 전달과 호스트 관찰기의 수신 지연(초당 250 KB 센서 수신 포함)이 섞여 Shared 2절 구간이 아니다. 판정에 섞으면 PdM 성능이 아닌 관찰기 부하로 실패할 수 있다.
- 영향: `06-verification.md` 3.1·3.4절

### D-16 Dashboard 측정은 operations 방법 그대로
- 결정: operations 08 4.1절의 이벤트·반영 조건·`P = 1.0`·`R = 0.2`·`r_max ≤ 0.5`를 그대로 쓰고, 10초 안에 반영되지 않은 이벤트를 실패로 둔다(operations 방법에 없는 보완). 렌더링 예산 `R`은 사람 확인 M-07로 본다.
- 이유: Component와 시스템이 같은 방법이면 두 결과를 비교할 수 있다(operations A-10). 반영되지 않은 이벤트는 `D`를 계산할 수 없으므로 실패로 정해야 빈 곳이 없다.
- 영향: `06-verification.md` 3.3절

### D-17 F1은 고정 commit의 평가 파일을 수집
- 선택지: (a) 고정 commit의 `models/v1/report/metrics.json` 읽기 (b) integration이 PdM `make eval`을 다시 실행
- 결정: (a). 추가로 실행 중 받은 PR의 `model_version`이 파일의 값과 같은지 확인한다.
- 이유: Shared 19.1은 모델 지표 산출을 integration의 일에서 뺀다. `make eval`은 PdM verify가 같은 commit에서 이미 한다(PdM C-02). 다시 실행하면 PyTorch 포함 venv와 데이터셋 생성(수 분)이 integration에 들어온다.
- 영향: `06-verification.md` 3.2절

### D-18 검증 결과 기록
- 선택지: (a) 결과 JSON을 `validation/<run_id>.json`으로 commit하고 `VALIDATION.md`에 요약 절 (b) `VALIDATION.md`에 사람이 요약만 (c) 로그 전체 commit
- 결정: (a). 로그는 `.work/runs/`에만 둔다. `record` 명령이 조합 일치·`full`·`pass`·깨끗한 작업 트리를 확인한 뒤에만 기록한다.
- 이유: CI에서 E2E를 돌릴 수 없으므로, 판정 값이 모두 든 기계 판독 파일이 merge 근거가 되고 `make static`이 그 파일과 조합의 일치를 검사할 수 있다. 로그 전체는 크고 판정에 필요한 값은 결과 파일에 있다.
- 영향: `02-composition.md` 5·7절, `03-harness.md` 7절

### D-19 CI는 별도 워크플로
- 선택지: (a) 템플릿 `validate-component.yml`에 단계 추가 (b) `integration-static.yml`을 따로 추가 (c) CI 추가 없음
- 결정: (b). `make test`, `make static`만 실행한다.
- 이유: 템플릿 워크플로는 학습 층 자동 승인 흐름과 묶여 있어 건드리지 않는다. 정적 검사(compose 문법, K-12 조건, 조합·결과 파일 일치)는 private 저장소 없이 돌 수 있어 CI에 두는 것이 싸다.
- 영향: `06-verification.md` 5절

### D-20 검사 ID 체계
- 문맥: ARCHITECTURE는 계약 검사를 C-01~C-12로 불렀는데, spec의 완료 정의도 C-xx를 쓴다.
- 결정: 완료 정의 C-xx, 준비 R-x, 정적 S-x, 계약 K-01~K-13, E2E E1.x·E2.x·E3.x·EE.x, 성능 P-x로 나눈다. ARCHITECTURE C-01~C-12는 K 검사로 다시 묶었다(`README.md` 5절 표).
- 이유: 같은 ID가 두 뜻을 갖지 않게 한다.

### D-21 미등록 Topic은 실패
- 문맥: ARCHITECTURE C-11은 PdM Result·Alarm Event 확정 전이라 미등록 Topic을 경고로만 두었다.
- 결정: K-01에서 실패로 판정한다.
- 이유: Shared `cb6dc3c`에서 쓰이는 Topic이 모두 확정되었다("현재 후보 상태로 남은 Interface는 없다").
- 영향: `04-contract.md` 2절

### D-22 JPEG는 바이트 구조로 확인
- 선택지: (a) SOI·EOI·SOF 크기 확인(표준 라이브러리) (b) Pillow로 디코딩
- 결정: (a).
- 이유: 의존을 늘리지 않는다. 파일이 잘리지 않았고 크기가 계약과 같은지가 흐름 검증의 목적이다. 픽셀 내용은 fake renderer 회색 이미지라 볼 것이 없다.
- 영향: `04-contract.md` 7절

### D-23 DB 읽기 전용 강제
- 선택지: (a) `PGOPTIONS=-c default_transaction_read_only=on`으로 서버가 쓰기를 거부하게 함 (b) 코드 규칙만 (c) 읽기 전용 DB 사용자
- 결정: (a).
- 이유: 한 줄로 "판정 단계에서는 SELECT만"(ARCHITECTURE 4.5)을 서버가 보장한다. 별도 사용자를 만드는 DDL은 operations 소유 스키마를 건드린다.
- 영향: `03-harness.md` 5절

### D-24 사람 확인은 시스템 시연 하나
- 결정: 사람 task는 HUM-1(시스템 5분 시연, 확인 8개)뿐이다. vision의 사람 확인 생략(조율 C-17)과 PdM의 사람 task 없음(PdM `HUMAN.md`)은 이 시연이 시스템 수준에서 받는다. Operations 화면 세부(HUM-1 M-01~M-10)와 simulator 브라우저 확인은 각 Component의 사람 task로 이미 있으므로 반복하지 않는다.
- 이유: 사람 할 일을 최소로(조율 C-01, 책임자 지시).
- 영향: `06-verification.md` 6절, `HUMAN.md`

### D-25 후보 조합
- 결정: `COMPOSITION.json` 전이나 새 조합 시험은 `.work/composition.candidate.json`(git 무시)으로 한다. 후보로 만든 결과는 기록할 수 없다.
- 이유: ARCHITECTURE의 "통과한 조합만 main" 원칙을 지키면서 구현 중에 실제 스택으로 시험할 수 있어야 한다.
- 영향: `02-composition.md` 3절

### D-26 단계 실패 시 다음 구간으로 가지 않음
- 선택지: (a) 실패한 단계 뒤 수집으로 바로 감 (b) 실패해도 나머지 구간 계속
- 결정: (a).
- 이유: 뒤 구간은 앞 구간의 상태(정지, Alarm 이전 상태)를 전제로 판정한다. 전제가 깨진 상태의 판정은 원인을 흐린다. 결과 파일에는 실행하지 못한 단계가 "실행 안 됨(앞 단계 실패)"으로 남는다.
- 영향: `05-scenarios.md` 1절

## 5. 계획

### D-27 task 분해와 단계 재구성, 스택 실행 허가
- 문맥: spec 00 6절의 INT-3·INT-5·INT-6은 스택이 필요 없는 부분(단위 테스트, 정적 검사)과 네 Component 이미지로 스택을 띄워야 하는 부분을 함께 담는다. 스택이 필요한 부분은 PdM RUN-1·operations OPS-9A 등이 main에 들어간 뒤에만 할 수 있다(조율 C-06·C-25). 스택 실행과 성능 측정은 다른 Component의 무거운 작업과 겹치면 안 된다(조율 C-22·C-23). INT-8 acceptance 예(`make e2e-functional`)는 같은 task의 verify `e2e`와 같은 명령이다.
- 선택지: (a) spec 표 그대로 INT-3~INT-6을 한 task씩 두고 다른 Component를 기다림 (b) 스택 필요 여부로 A·B로 나누고 B를 새 milestone에 모음 (c) 가짜 이미지로 먼저 통과
- 결정: (b). INT-3A(compose·정적 검사·CI) / INT-3B(fetch·build·시연 스택), INT-5A(자극·조회 수단, 판정 함수) / INT-5B(`run`, `e2e-functional`), INT-6A(성능 계산, 결과 파일·`record`) / INT-6B(구간 E, `e2e`). milestone은 M1 계약과 골격(INT-1, INT-2, INT-3A), M2 판정 로직(INT-4, INT-5A, INT-6A), M3 스택 실행(INT-3B, INT-5B, INT-6B), M4 첫 검증 조합(INT-7, INT-8), M5 사람 확인(HUM-1). `candidate`는 `composition.py`에 있고 스택이 필요 없어 INT-2로 옮긴다. INT-1 scope에 `docs/COMPONENT.md`를 더한다(BOOT-1이 쓴 `contract_ref` null 문장을 고치기 위해). INT-8의 `make e2e-functional` acceptance는 verify `e2e` 등록 확인으로 바꾼다(verify가 같은 명령을 실행한다). 스택을 띄우는 명령은 실행 직전 멈추고 조율 agent의 허가를 받는다(`docs/plan/README.md` 5절). (c)는 spec 00 6절이 금지한다.
- 이유: M1·M2(여섯 task)를 다른 Component를 기다리지 않고 끝낼 수 있고, M3 착수 조건이 phase 경계와 일치해 조율 agent가 phase subagent를 띄울 시점이 분명하다. 판정 로직이 스택 실행 전에 단위 테스트로 굳어 있어, 실제 스택의 실패를 판정 로직과 Component 동작으로 나누기 쉽다.
- 영향: `00-overview.md` 6절(계획 문장), `06-verification.md` 1·4·7절, `HUMAN.md` H-2, `docs/plan/`

### D-28 VALIDATION 절의 P-4 기록
- 문맥: `06-verification.md` 3.4절은 P-4(PdM 통합 지연, Vision 지연, Interlock 지연)의 p50·p95·max를 `VALIDATION.md`에 기록하라고 하는데, `02-composition.md` 5절 서식은 "P-4 참고 p95" 한 값만 적었다(계획 Codex 리뷰 2번).
- 결정: 3.4절을 따른다. 서식에 P-4 줄을 따로 두고 세 값 모두 p50/p95/max로 적는다. `record`가 결과 파일 `metrics.P-4`로 채운다(자리표시가 아니다).
- 이유: 참고값이라도 기록 위치가 두 곳에서 다르면 구현자가 골라야 한다. 판정이 없으므로 더 많이 적는 쪽이 비용 없이 안전하다.
- 영향: `02-composition.md` 5절, `docs/plan/06-verification.md` INT-6A, `docs/plan/02-composition.md` INT-7 A6

### D-29 P-3 스냅숏 폴러의 종료 시점과 `t_seen`
- 문맥: `06-verification.md` 3.3절은 대상 구간을 "폴러 시작부터 마지막 구간 끝까지"로, 미반영 판정을 "`t_rx(E)` 뒤 10초 안"으로 정한다. 폴러가 마지막 구간 끝에서 바로 멈추면 끝 직전 몇 초의 이벤트(센서·PdM Result 등, 반영에 약 1~2.5초)는 반영을 볼 기회가 없어 `D = ∞`로 실패한다. 또 `t_seen`을 "응답을 받은 시각에 조건이 처음 참"으로 적었는데, `t_rx(E)`보다 먼저 받은 응답이 이미 조건을 만족하는 경우(Operations가 관찰기보다 먼저 받음)를 셀지 정하지 않았다.
- 결정: (1) 이벤트는 대상 구간(`[폴러 시작, 마지막 구간 끝]`)에 받은 것만 센다. 폴러는 마지막 구간이 끝난 뒤에도 그 이벤트가 모두 반영되거나 마지막 이벤트의 `t_rx + 10초`가 지날 때까지 계속 돈다(`perf.p3_pending`이 0이 될 때까지, INT-5B·INT-6B 실행 코드). (2) `t_seen(E)`는 `t_rx(E)` 이후에 응답을 받은 스냅숏 중 반영 조건이 처음 참인 것의 응답 시각이다(`t_seen ≥ t_rx`, `D`를 작게 잡지 않는 쪽).
- 이유: 판정 기준(5초, `r_max` 0.5초, 10초 미반영 실패)은 그대로 두고, 폴러를 멈춘 시점 때문에 생기는 거짓 실패를 없앤다. (2)는 operations 08 4.1절 방법과 같고 보수적이다.
- 영향: `03-harness.md` 4절, `perf.py`

### D-30 `composition.env`가 없을 때의 `down -v`
- 문맥: `compose.yaml`은 `*_REV` 변수가 없으면 해석이 실패한다(`01-stack.md` 2절). `demo-down`과 검증 실행 2단계의 `down -v`는 `.work/composition.env`가 아직 없거나 지워진 상태(새 clone, `.work/` 삭제)에서도 남은 컨테이너·볼륨을 정리해야 한다. `down`은 프로젝트 이름으로 컨테이너·볼륨을 찾고 이미지 이름을 쓰지 않는다.
- 선택지: (a) `composition.env`가 없을 때만 네 `*_REV`를 40자리 0으로 둔 `.work/composition.placeholder.env`를 대신 넘긴다 (b) `composition.env`가 없으면 `down`을 건너뛴다 (c) 조합을 먼저 읽어 `composition.env`를 쓴 뒤 `down`
- 결정: (a). `down` 외의 compose 명령(build, up, exec, logs, ps)은 항상 `composition.env`를 쓴다.
- 이유: (b)는 `.work/`를 지운 뒤 남은 스택을 정리하지 못한다. (c)는 조합 인자가 없는 `demo-down`에 쓸 수 없다. 자리표시 revision은 이미지 이름에만 들어가므로 `down`의 동작에 영향이 없다.
- 영향: `01-stack.md` 6·7절, `stack.py` `down`

### D-31 실행 끝에 검증 포트가 bind 가능해질 때까지 기다림
- 문맥: INT-5B 첫 실행 뒤 바로 A3(검증 포트를 소켓으로 잡고 `run`이 종료 코드 2인지 확인)를 돌리자 28080 bind가 `EADDRINUSE`로 실패했다. `netstat`으로 보니 스냅숏 폴러(0.2초 간격 요청)가 남긴 연결 약 90개가 호스트 쪽 `127.0.0.1.28080`에서 `TIME_WAIT`였고(Docker Desktop 포트 프록시가 먼저 닫는다), `down -v` 뒤 약 20초가 지나서야 bind가 됐다(macOS `net.inet.tcp.msl` 15000, `TIME_WAIT` 약 30초). 연결 거부로 판단하는 `run`의 포트 확인에는 영향이 없지만, `SO_REUSEADDR` 없이 포트를 여는 다음 프로세스는 실패한다.
- 선택지: (a) `run`이 `down -v` 뒤 세 포트가 `SO_REUSEADDR` 없이 bind될 때까지 최대 60초 기다리고, 넘으면 `warnings`에 적는다 (b) 폴러가 keep-alive 연결 하나를 재사용 (c) 그대로 둠
- 결정: (a).
- 이유: (b)는 요청마다 새 연결을 여는 operations 08 4.1절 측정 방법(`r`에 연결 시간이 들어간다)을 바꾼다. (c)는 실행 직후 같은 포트를 쓰는 검사·도구가 우연히 실패한다. (a)는 판정에 영향이 없고 실행 시간이 최대 약 30초 늘 뿐이다.
- 영향: `03-harness.md` 4절 13단계, `stack.py` `wait_ports_bindable`, `run.py`

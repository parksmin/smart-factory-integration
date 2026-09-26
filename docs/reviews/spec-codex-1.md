# spec 리뷰 기록 1 (Codex)

- 날짜: 2026-09-27
- 리뷰어: Codex CLI `codex-cli 0.155.0-alpha.16.4`, `codex exec -m gpt-6-sol -c model_reasoning_effort="high" -s read-only --skip-git-repo-check -C <이 저장소> -o <scratch 파일> "<요청>"`. 파일 수정 금지를 지시했고, 실행 뒤 `git status`가 깨끗한 것을 확인했다.
- 대상: `docs/spec/**`, `docs/ARCHITECTURE.md`, `docs/COMPONENT.md`, `agent/config.yaml`, `agent/core/tools/validate.py`, `.github/workflows/validate-component.yml` (branch `docs/spec`, commit `9e1bdf9`)
- 비교 기준: Shared `main@cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`의 `docs/ARCHITECTURE.md`·`INTERFACES.md`·`CONVENTIONS.md`(원격 Contents API로 받은 사본), factory-simulator `ee5654d`·predictive-maintenance `23c3ced`·vision-inspection `166ee71`·factory-operations `ffb2c4c`의 `origin/main` 사본(`docs/spec/`, simulator는 `compose.yaml`·`Dockerfile`·`scripts/fake_renderer.py` 포함), `COORDINATION_DECISIONS.md` C-00~C-20.
- 요청 요지: 파일 사이·비교 기준과의 모순, 구현자가 스스로 결정해야 하는 빈 곳, 틀린 식·수치·제한 시간, 이 맥·CI에서 실행할 수 없는 명령, 더 나은 대안이 분명한 약한 결정, README 라우팅 누락, 중복, 다른 Component가 받아들이기 어려운 의존, HUMAN.md 최소 여부, toy 범위에 비해 과한 설계, E2E 거짓 실패·거짓 통과. D-01~D-03은 논쟁 대상에서 뺐다.
- 판정 방법: 지적마다 해당 spec 절과 비교 기준(Shared INTERFACES Interface 목록·Product Created·Vision Result·PdM Result, operations `08-verification.md` 4.1절·`05-storage.md` 5·6절, simulator `agent/tasks/HUM-1.yaml`·`docs/reviews/HUM-1.md`, `agent/core/tools/agent.py`의 사람 task 처리)를 다시 읽었다(조율 C-03 기준).
- 결과: 지적 15개. 반영 14, 부분 반영 1, 미반영 0.

| 번호 | 요지 | 판정 | 이유 / 반영 위치 |
|---|---|---|---|
| 1 | `demo-watch`와 M-08의 `docker compose -p smart-factory ps`에 `.work/composition.env`가 없어 `${*_REV:?}` 치환에서 실패 (high) | 반영 | 맞다. `demo-watch`를 도구 명령으로 바꿔 공통 명령 생성기를 쓰게 했고, M-08 확인은 compose가 필요 없는 `docker ps --filter label=com.docker.compose.project=smart-factory`로 바꿨다. `01-stack.md` 7절, `03-harness.md` 2절, `06-verification.md` 6절 |
| 2 | `--keep` 뒤 다음 실행이 포트 확인에서 먼저 실패 (medium) | 반영 | 순서를 바꿔 `sf-e2e`를 먼저 `down -v`한 뒤 포트를 확인한다. `03-harness.md` 4절 2단계, `01-stack.md` 6절 |
| 3 | HUM-1(`owner: human`)을 닫는 기록 경로가 없음. `agent.py`는 사람 task를 시작하지 않음 (high) | 반영 | `agent.py`에서 확인했다. factory-simulator HUM-1·HUM-2 선례(책임자 채팅 보고 → `docs/reviews/HUM-1.md`와 `agent/tasks/HUM-1.yaml` `status: done`·`checks`, 조율 C-18과 같은 방식)를 그대로 절차로 적었다. `06-verification.md` 7절, `HUMAN.md` H-2 |
| 4 | QoS 0 유실이 구독자마다 달라 E1.4(관찰기 수신 chunk 전부의 DB 행)와 K-07이 거짓 실패 가능 (high) | 반영 | E1.4를 집합 일치 대신 "구간 행 190개 이상, 겹치는 행의 `seq` 일치, 모든 행 `fault_level == 0`"으로 바꾸고 차이를 `measured`에 둔다. K-07은 이미 관찰 공백을 제외했지만 관찰기 수신 메시지 사이의 관계만 본다는 점과 이유를 명시했다. `05-scenarios.md` 3절, `04-contract.md` 5절 |
| 5 | E2.4가 Product Created → Vision Result 수신 순서를 가정 (medium) | 반영 | Shared는 Topic 사이 순서를 보장하지 않는다. `product_id`로 짝짓고 `t(VR) ≤ t(PC) + 2초`로 바꿔 역전을 허용했다. `05-scenarios.md` 4절 |
| 6 | E3.11이 `LSr` 뒤 "처음 받은" PR을 보므로 늦게 온 이전 PR로 거짓 실패 가능 (medium) | 반영 | `window_start ≥ LSr.ts − 100 ms`인 첫 PR을 판정하고 늦게 온 이전 PR은 warning으로 둔다. `05-scenarios.md` 6절 |
| 7 | P-3 Vision 반영 조건에서 operations 4.1절의 `production.inspected` 증가 조건이 빠짐 (medium) | 반영 | operations `08-verification.md` 4.1절 표와 대조해 맞다. 두 조건을 함께 쓴다. `06-verification.md` 3.3절 |
| 8 | `product_id` 증가 검사가 QoS 1 중복 재수신과 충돌 (medium) | 반영 | 같은 Payload 반복을 먼저 합치고 각 `product_id`의 첫 수신 순서로 증가를 본다. `04-contract.md` 2절 K-05 |
| 9 | 사람 확인 M-05의 "2초 안에 화면" 기준이 DB 요약 2초·polling 1초 주기와 맞지 않음 (medium) | 반영 | 화면 기준은 Broker 이벤트보다 늦다. simulator 정지는 약 3초, Dashboard 표시는 5초(과제 기준)로 나눴고 M-03·M-04·M-06도 5초로 맞췄다. `06-verification.md` 6절 |
| 10 | P-3 자동 판정은 렌더링을 재지 않으므로 "화면 5초"를 혼자 입증하지 못함 (medium) | 부분 반영 | 사실이다. 다만 operations 방법(D-34, headless 브라우저 없음)을 따르는 것이 결정이라 측정 방식은 바꾸지 않았다. P-3을 "API 반영 + 렌더링 예산"으로 부르고, 화면 기준 판정은 P-3과 사람 확인 M-07을 함께 만족할 때라고 명시했다. `06-verification.md` 3.3절, `00-overview.md` C-05 |
| 11 | `record`가 결과의 `integration_commit` 이후 검사 코드·compose 변경을 거르지 못해 이전 `pass`로 거짓 통과 가능 (medium) | 반영 | `record`와 S-5가 `integration_commit` 이후 `src`, `compose.yaml`, `docker`, `Makefile`, 의존 파일, `pyproject.toml` 변경이 없는지 확인한다. CI checkout을 `fetch-depth: 0`으로 했다. `02-composition.md` 5·7절, `06-verification.md` 5절 |
| 12 | S-3이 `DATABASE_URL`·`POSTGRES_*`를 두 서비스 중 어디에 있어도 통과시킴 (medium) | 반영 | 서비스별 환경 변수 이름 목록이 `01-stack.md` 1절 표와 정확히 같은지로 바꿨다. `02-composition.md` 7절 S-3 |
| 13 | 구간 E의 300초 측정과 제품 150개(330초까지)가 같은 구간이 아님 (medium) | 반영 | 측정 구간 `[t_E0, t_E0 + 300초]`(P-1 개수만)와 흐름 구간(renderer 종료까지, 330초 제한)을 나눠 적었다. `05-scenarios.md` 7절 |
| 14 | Shared MESSAGE 게시 조건이 `02-composition.md`(요청 시)와 `AGREEMENTS.md` I-06(실패하면 게시)에서 다름 (low) | 반영 | `AGENTS.md` Shared 절에 맞춰 "재현 근거를 남기고 조율 agent에 알림, 게시는 요청 시"로 통일했다. `AGREEMENTS.md` I-06 |
| 15 | README에 BOOT-1 라우팅 없음, Vision Result "키 10개"가 필수 9개 + 선택 1개와 다름 (low) | 반영 | BOOT-1 행을 추가했고 "필수 키 9개(`schema_version` 포함)"로 고쳤다. `README.md` 2절, `04-contract.md` 3절 |

## 이 리뷰 뒤 확인한 것

- spec 작성 중 조율 agent 통지로 Shared PR #7 merge(`cb6dc3c`)를 반영했다. 기준 commit을 원격에서 다시 조회해 `d0c997c`와의 차이(INTERFACES의 PdM Result·PdM Spectrum·Alarm Event 확정, ARCHITECTURE 4.2 예시·5.1 Topic 그림)를 확인했고, 계약 검사 기준을 처음부터 `cb6dc3c`로 두었다(`DECISIONS.md` D-04). Codex 리뷰는 이 기준으로 했다.
- `compose.yaml` 전문은 2026-09-27 이 맥에서 `docker compose config --format json`으로 해석되는 것을 확인했다(빌드 context 없이 변수만으로 통과, 마운트 `read_only`·포트 `host_ip` 필드). private 저장소 읽기는 `git -c credential.helper=… gh auth git-credential ls-remote`로 확인했다.

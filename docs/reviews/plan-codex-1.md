# 계획 리뷰 기록 1 (Codex)

- 날짜: 2026-09-27
- 리뷰어: Codex CLI `codex-cli 0.155.0-alpha.16.4`, `codex exec -m gpt-6-sol -c model_reasoning_effort="high" -s read-only --skip-git-repo-check -C <이 저장소> -o <scratch 파일> "<요청>"`(조율 결정 C-03). 파일 수정 금지를 지시했고, 실행 뒤 `git status`가 깨끗한 것을 확인했다.
- 대상: `docs/plan/**`와 계획 파일의 yaml 블록을 모은 후보 PLAN(등록 전 `agent/PLAN.yaml` 사본, scratch 파일) (branch `docs/plan`, commit `a0fa6d4`). 기준: `docs/spec/**`, `agent/config.yaml`, `agent/core/process/20-plan.md`, `agent/core/tools/agent.py`·`validate.py`의 실제 동작, `COORDINATION_DECISIONS.md`(C-22·C-23·C-25 등).
- 요청 요지: spec 요구 중 어느 task에도 없는 것, 완료 정의 C-01~C-08과 acceptance 대응 누락, 의존 순서 오류, 실행 불가능하거나 약한 acceptance(항상 통과, 이 맥에서 못 돌림, 거짓 통과·실패), scope 누락·과다, 너무 큰 task, 병렬 규칙의 scope 충돌, 계획 파일과 후보 PLAN 불일치, toy 범위에 비해 과한 계획, 다른 Component 착수 조건 누락·오류. D-01~D-03은 논쟁 대상에서 뺐다.
- Codex 확인 사항: 후보 PLAN과 계획 파일 yaml 블록이 모두 일치하고, command acceptance가 `/bin/sh -n` 구문 검사를 통과하며, `depends_on` 순서와 저장소 안 병렬 금지 규칙에 충돌이 없다.
- 판정 방법: 지적마다 spec 절과 도구 코드를 다시 읽었다. 바꾼 acceptance는 모두 `/bin/sh -n`과 Python `ast.parse`로 확인했고, INT-7 A6은 합성 `COMPOSITION.json`·결과 파일·`VALIDATION.md`로 통과·실패 두 경우를, INT-5B A3은 세 포트를 점유하는 가짜 도구로 실행해 봤다.
- 결과: 지적 6개. 반영 4, 부분 반영 1, 미반영 1.

| 번호 | 요지 | 판정 | 이유 / 반영 위치 |
|---|---|---|---|
| 1 | INT-7 A1(`make static` S-5)은 결과 파일의 `full`·`pass`·조합 일치만 보고, 기록한 조합의 결과에 R·K·E·EE·P 검사가 모두 있는지와 P-4 기록을 확인하지 않음. `result: pass`는 존재하는 check만으로 정해짐 (high) | 반영 | 맞다. INT-5B·INT-6B는 후보 조합에서 확인할 뿐이다. INT-7에 A6을 추가해 `COMPOSITION.json`과 같은 조합의 `validation/*.json`에 R-1~R-7, K-01~K-13, E1.1~E3.13, EE.1~EE.4, P-1~P-3이 모두 통과로 있고 `metrics.P-4`가 있으며 `VALIDATION.md` 첫 절이 그 `run_id`이고 P-1~P-4 값을 적는지 본다. 조합 갱신 task도 A1~A6. `docs/plan/02-composition.md` INT-7 A6·3절, `00-overview.md` 3절 |
| 2 | spec 06 3.4절은 P-4의 p50·p95·max를 `VALIDATION.md`에 적으라는데 spec 02 5절 서식은 p95만. 두 절이 충돌하고 담당 task·acceptance가 없음 (medium) | 반영 | 사실이다. 3.4절을 따르기로 하고 이 PR에서 spec 02 5절 서식에 P-4 줄(세 값 × p50/p95/max, `record`가 채움)을 넣었다. INT-6A 단계 4(VALIDATION 렌더링, `test_validation_section`)가 만들고 INT-7 A6이 첫 절의 P-4를 확인한다. `docs/spec/02-composition.md` 5절, D-28, `docs/plan/06-verification.md` INT-6A |
| 3 | INT-5B A3이 21883만 점유하고 bind 성공을 확인하지 않아, 다른 준비 오류로 종료 코드 2가 나도 통과. spec은 세 포트 확인 (medium) | 반영 | 세 포트를 차례로 점유하고(준비 파일로 bind 성공 확인, 실패하면 acceptance 실패), 각각 종료 코드 2, 출력에 그 포트 번호, `sf-e2e` 컨테이너 없음을 본다. 단계 개요 1에 "사용 중인 포트를 출력"을 더했다. `docs/plan/03-harness.md` INT-5B A3 |
| 4 | 정리 검사가 `test -z "$(docker ps …)"`라 Docker 조회가 실패해도 빈 출력으로 통과 (medium) | 반영 | 조회 결과를 변수에 받고 명령이 실패하면 실패로 바꿨다. INT-5B A4, INT-6B A4, INT-3B A3. `docs/plan/03-harness.md`, `06-verification.md`, `01-stack.md` |
| 5 | INT-5B는 준비·구간 A~D·수집·결과를 묶어 steps 8개를 넘길 가능성이 큼 (medium) | 부분 반영 | task를 더 나누면 `run`을 부분만 실행하는 spec 밖 모드가 필요하다(acceptance `make e2e-functional`은 전체 실행이어야 의미가 있다). 대신 조회 부품을 앞 task로 옮겼다: 서비스 로그·이미지 ID·Infra digest·`docker stats` 조회는 INT-3B `stack.py`, `latency_report` 파이프·재조회는 INT-5A `probes.py`, 결과 파일·P 계산은 INT-6A. INT-5B 단계 개요를 조립 중심 7단계로 다시 썼다. 실제로 8개를 넘으면 `20-plan.md`대로 멈춘다. `docs/plan/03-harness.md` INT-5B 단계 개요, `01-stack.md` INT-3B 단계 2 |
| 6 | `README.md` 머리말·7절이 PLAN 등록과 BOOT-1 완료를 과거형으로 적지만 현재 PLAN에 새 task가 없고 BOOT-1은 A3 pending (low) | 미반영 | 리뷰는 등록 전 commit을 봤다. 등록은 같은 PR의 다음 commit(`agent/PLAN.yaml`, `agent/tasks/BOOT-1.yaml` `done`)에서 하고, merge 시점에는 문장이 사실이다(simulator·PdM 계획 PR과 같은 방식). 등록 뒤 `agent.py next`가 INT-1을 가리키는지 확인했다(PR 본문) |

# Integration 구현 계획

> 상태: Codex 리뷰 반영(`docs/reviews/plan-codex-1.md`), 이 계획 PR의 등록 commit에서 `agent/PLAN.yaml`에 등록했다(2026-09-27, 책임자 채팅 승인 spec D-02, 조율 결정 C-01·C-25). 진행: M1~M4(INT-1~INT-8) merge 완료. 첫 검증 조합은 INT-7의 `20260926T224823Z`(`VALIDATION.md`). 남은 task는 사람 task HUM-1(M5)이다.
> 읽어야 할 때: task를 시작·실행·merge할 때, 다음 task를 고를 때, 스택을 띄우기 전, 계획을 바꿀 때. 무엇을 만드는지는 `docs/spec/README.md`부터.

## 1. 읽는 규칙

1. 이 폴더는 `docs/spec/`과 파일 이름이 같다. 영역 NN을 작업하면 `docs/spec/NN-*.md`와 `docs/plan/NN-*.md`를 같이 읽는다. 어느 파일인지는 2절 표.
2. 계획 파일은 사람이 읽는 원본이고, `agent/PLAN.yaml`은 도구(`agent.py`)가 실행하는 사본이다. 두 곳의 task 블록(id, milestone, type, owner, title, why, depends_on, contract, scope, acceptance, size)과 milestone 블록은 같아야 한다.
3. 다르면 **PLAN.yaml이 이긴다**. 발견한 agent는 작업을 계속하고 PR 본문에 차이를 적는다. 조율 agent가 계획 파일을 PLAN.yaml에 맞게 고친다.
4. 계획 파일의 단계 개요와 "읽을 spec"은 PLAN.yaml에 없다. `20-plan.md`에서 `SESSION.yaml` steps를 쓸 때 출발점으로 쓴다(8개 이하).
5. 설계 결정은 `docs/spec/DECISIONS.md` 하나에 둔다. 이 계획의 결정은 D-27(task 분해와 단계 재구성, 스택 실행 허가)과 D-28(VALIDATION 절의 P-4, Codex 리뷰 반영)이다. 구현 중 추가된 결정은 D-29(P-3 폴러 종료 시점과 `t_seen`, INT-6A), D-30(`composition.env`가 없을 때의 `down -v`, INT-3B), D-31(실행 끝 검증 포트 bind 대기, INT-5B)이고, 해당 task 절에 적었다. 절차 근거는 spec D-01~D-05와 조율 결정 C-01·C-05·C-06·C-07·C-09·C-11·C-15·C-22~C-25다.

## 2. task → 계획 파일 → spec

| task | 계획 파일 | 읽을 spec(모두 `docs/spec/`, 절은 계획 파일의 "읽을 spec") |
|---|---|---|
| BOOT-1 | 7절 | `00-overview.md` 1·4·5절, `03-harness.md` 2·3절, `06-verification.md` 4절 (이 계획 PR에서 완료) |
| INT-1 | `02-composition.md` | `02-composition.md` 6절, `04-contract.md` 1절, `agent/core/process/90-shared.md` 1절 |
| INT-2 | `03-harness.md` | `03-harness.md` 1~3절, `02-composition.md` 1~3절, `06-verification.md` 1·2·4절 |
| INT-3A | `01-stack.md` | `01-stack.md` 1~3·6절, `02-composition.md` 1·5·7절, `06-verification.md` 4·5절 |
| INT-4 | `04-contract.md` | `04-contract.md`, `03-harness.md` 3·6절, `06-verification.md` 2절, Shared INTERFACES·CONVENTIONS(`contract_ref`) |
| INT-5A | `05-scenarios.md` | `05-scenarios.md`, `03-harness.md` 5절, `06-verification.md` 2절 |
| INT-6A | `06-verification.md` 3절 | `06-verification.md` 3절, `03-harness.md` 7절, `02-composition.md` 5절 |
| INT-3B | `01-stack.md` | `01-stack.md` 4·5·7·8절, `02-composition.md` 2·3절, `03-harness.md` 2절 |
| INT-5B | `03-harness.md` | `03-harness.md` 4~7절, `05-scenarios.md` 1~6절, `01-stack.md` 6·8절 |
| INT-6B | `06-verification.md` 3절 | `05-scenarios.md` 7절, `06-verification.md` 3절, `03-harness.md` 4·7절 |
| INT-7 | `02-composition.md` | `02-composition.md` 1·2·4·5·7절, `03-harness.md` 7절 |
| INT-8 | `06-verification.md` 4절 | `03-harness.md` 2절, `06-verification.md` 4절, `00-overview.md` 3절 |
| HUM-1 | `06-verification.md` 5·6절 | `06-verification.md` 6·7절, `00-overview.md` 3절, `HUMAN.md` |
| verify 추가 시점, acceptance 규칙, 포트 | `06-verification.md` 1·2절 | `06-verification.md` 4절, `01-stack.md` 6절 |
| 단계, 의존, 다른 Component 착수 조건, C-xx 대응, 위험 | `00-overview.md` | `00-overview.md` |
| 환경(Docker·인터넷·`gh`·메모리) 시점 | `HUMAN.md` | `HUMAN.md` |

모든 task는 `DECISIONS.md`의 관련 항목과 `AGENTS.md`를 따른다. 다른 Component의 실행 조건은 `AGREEMENTS.md` I-01~I-06이다. 계약 검사 기준은 Shared `cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8`(INT-1이 채택)이고 INT-4만 `contract` 필드로 그 본문을 읽는다.

## 3. 단계(phase)와 milestone

단계 = milestone M1~M5(M0은 BOOT-1). 결과, 종료 조건, task, 완료 정의 대응은 `00-overview.md` 1~3절. 조율 agent는 phase마다 새 subagent를 띄운다(조율 결정 C-07).

| phase | task(순서) | 새 verify | 필요한 환경 | 다른 Component 착수 조건 | verify 한 번(추정, 이 맥) |
|---|---|---|---|---|---|
| M1 계약과 골격 | INT-1 → INT-2 → INT-3A | `unit`, `static` | `gh` 로그인, 인터넷(첫 `make venv`), Docker CLI(`docker compose config`, 컨테이너 없음) | 없음. 지금 시작할 수 있다(조율 결정 C-25) | 1분 미만 |
| M2 판정 로직 | INT-4 → INT-5A → INT-6A | 없음 | 없음(venv) | 없음. M1 뒤 바로 | 1분 미만 |
| M3 스택 실행 | INT-3B → INT-5B → INT-6B | 없음 | Docker Desktop(VM 약 3.8 GiB), 인터넷(첫 빌드), `gh`, 디스크 | PdM RUN-1, operations OPS-9A(INT-3B), + operations OPS-10(INT-5B). 스택 실행마다 조율 agent 허가(5절) | acceptance 포함 INT-3B 첫 실행 약 15분, INT-5B 약 5분, INT-6B 약 10분 |
| M4 첫 검증 조합 | INT-7 → INT-8 | `e2e` | M3과 같음 | 네 Component의 모든 agent 구현 task(`00-overview.md` 2절 표). 측정 허가(5절) | INT-7 task 안 `make e2e` 약 9분, INT-8 뒤 verify 약 5분 (실측: `make e2e` 6분 55초, verify 전체 약 2분) |
| M5 사람 확인 | HUM-1 | 없음 | 책임자, 맥북 Chrome 두 창, 시연 스택 | INT-8 merge | 사람 약 15분 |

- 시간은 spec의 추정(`06-verification.md` 4절: `e2e-functional` 약 4분, `e2e` 약 9분, 첫 빌드 10분 이상)이다. 각 task는 실제 시간을 PR 본문에 적는다.
- phase 사이 의존: M2는 M1 뒤. M3은 M2 뒤(INT-5B가 INT-6A를 쓴다. INT-3B만은 INT-3A 뒤면 된다). M4는 M3 뒤, M5는 M4 뒤.
- M1·M2(6 task)는 다른 Component를 기다리지 않는다. M3·M4는 다른 Component merge를 기다리므로, 그동안 M1·M2를 끝내 둔다.

## 4. 실행 순서와 병렬

기본은 **한 번에 task 하나, PLAN 순서**다(`00-overview.md` 2절 표 순서). task 하나 = 브랜치 하나 = PR 하나이고, 다음 task는 앞 PR이 merge된 최신 main에서 시작한다. `agent.py start`는 `depends_on`이 모두 `done`일 때만 시작한다.

이 저장소 안에서는 병렬로 돌리지 않는다(병렬 가능한 조합이 없다):
- INT-2~INT-6B는 모두 `src/**`·`tests/**`를 scope로 갖는다(`fnmatch`, `*`는 `/`를 포함). 서로 겹친다.
- scope가 겹치지 않는 INT-1·INT-7·INT-8·HUM-1은 선행 관계로 이어져 있다(INT-1은 모든 구현 task의 선행, INT-7 → INT-8 → HUM-1).
- M3부터는 스택을 띄우므로 같은 맥에서 두 검증을 겹치지 않는다(5절).
- 다른 Component와는 병렬이다(조율 결정 C-06). M1·M2는 다른 Component의 구현과 동시에 돌려도 된다(Docker 컨테이너를 띄우지 않는다).

순서를 바꿔도 되는 곳(조율 agent가 `agent.py start <ID>`로 직접 지정):
- INT-3B는 선행이 INT-3A뿐이다. M3 착수 조건(PdM RUN-1, operations OPS-9A)이 M2보다 먼저 충족되면 M2 task 사이에 끼워 실행할 수 있다(첫 빌드를 일찍 해 두는 이득). M2 subagent가 하거나 M3 subagent를 먼저 띄운다.

## 5. 스택 실행 규칙 (조율 agent 허가)

M3 이후 task는 Docker 이미지 빌드와 여섯 컨테이너 스택을 돌리고, P-1(PdM 추론 최댓값 100 ms)·P-3(Dashboard 5초) 같은 최댓값을 판정한다. 다른 Component의 무거운 작업(이미지 빌드, PdM 학습·RUN-2 측정, smoke)과 겹치면 서로의 측정이 흔들리고 고정 포트(1883·8000·8080)가 부딪힌다(조율 결정 C-22·C-23).

| 대상 | 허가를 받아야 하는 명령 |
|---|---|
| INT-3B | 첫 `make fetch`·`make demo-up`(첫 빌드, 기본 포트) |
| INT-5B | `make e2e-functional`, A3(포트 확인), `agent.py verify` |
| INT-6B | `make e2e`, `agent.py verify` |
| INT-7 | `make e2e` |
| INT-8과 그 뒤 모든 task | `agent.py verify`(verify `e2e`) |

절차:
1. 코드·문서 변경을 commit·push한 뒤(작업 트리 깨끗하게) **멈추고** 조율 agent에 보고한다: task ID, 실행할 명령, 예상 시간, 쓰는 포트·compose 프로젝트(`sf-e2e` 또는 `smart-factory`).
2. 조율 agent는 다른 Component의 빌드·학습·smoke·측정이 돌고 있지 않은지 확인하고, 필요하면 그 작업이 끝날 때까지 기다린 뒤 실행을 지시한다. 그동안 다른 Component에 새 무거운 작업을 시키지 않는다.
3. 지시를 받으면 실행한다. 같은 허가 안에서 실패 원인을 고치고 다시 실행하는 것은 된다(같은 verify 항목 3회 한도).
4. 끝나면(통과·실패와 무관하게, 스택을 내린 뒤) 조율 agent에 끝났다고 알린다. `docker ps`에 `sf-e2e`·`smart-factory` 프로젝트 컨테이너가 남지 않았는지 확인한다.

- 이 멈춤은 `agent.py block`이 아니다(task는 진행 중). 세션을 끝내지 않고 조율 agent의 메시지를 기다린다.
- 시연(`smart-factory`)과 검증(`sf-e2e`)을 동시에 띄우지 않는다(spec 01 6절). 검증 도구는 `sf-e2e`만 정리한다.
- 컨테이너·볼륨은 compose 프로젝트 이름으로만 정리한다. 넓은 패턴의 `pkill`·`docker rm $(docker ps -aq)`를 쓰지 않는다(조율 결정 C-11).

## 6. task 하나 실행하기 (실행 agent)

실행 agent는 조율 agent가 띄운 subagent 하나이고 phase 안의 task를 하나씩 한다. 먼저 `AGENTS.md`, `agent/core/process/00-session.md`를 읽는다.

```sh
git switch main && git pull --ff-only
git switch -c agent/<ID>
python3 agent/core/tools/agent.py next            # 지정 실행이 아니면 <ID>가 나와야 한다
python3 agent/core/tools/agent.py start <ID>
# plan: 20-plan.md. 계획 파일의 단계 개요로 SESSION.yaml steps 작성(do, check, done: false)
git add agent/SESSION.yaml && git commit -m "<ID>: 계획"
python3 agent/core/tools/agent.py phase execute
# execute: 30-execute.md. step마다 check 실행 → done: true → commit "<ID>: <한 일>"
# 스택을 띄우는 task는 5절 절차로 조율 agent의 허가를 받는다
python3 agent/core/tools/agent.py verify           # 40-verify.md. 실패하면 고치고 commit 뒤 다시(같은 항목 3회까지)
python3 agent/core/tools/agent.py finish
git add agent/tasks/<ID>.yaml agent/SESSION.yaml && git commit -m "<ID>: 완료 기록"
python3 agent/core/tools/validate.py --remote
git push -u origin agent/<ID>
gh pr create --base main --head agent/<ID> --title "<ID>: <title>" --body-file <본문 파일>
gh pr checks <번호> --watch                        # 실패하면 고치고 push
```

- 회고(`agent.py retro`)는 책임자가 요청할 때만 쓴다. 요청이 없으면 verify 다음에 바로 finish.
- commit 메시지: `<ID>: <한 일>`(00-session.md). 서명 줄은 실행 환경이 정한 규칙을 따른다.
- `agent/config.yaml`을 바꾸는 task(INT-2, INT-3A, INT-8)는 추가할 명령을 먼저 직접 실행해 통과를 확인한다.
- 임시 파일은 `<scratchpad>/integration/<task ID>/` 아래에만 둔다. 검증 실행 로그는 도구가 `.work/runs/`(git 무시)에 쓴다. 자기 프로세스는 PID로만 종료한다(조율 결정 C-11).
- 다른 저장소는 읽기만 한다. 작업 공간의 인접 폴더(`../factory-operations` 등)에서 작업 트리·HEAD를 바꾸는 git 명령을 쓰지 않는다. 다른 Component 소스가 필요하면 도구의 `fetch`(`.work/src/`)나 `gh api`로 읽는다(조율 결정 C-24).
- spec을 고쳐야 하면 자기 scope의 spec 영역 파일과 `DECISIONS.md`만 고친다. 새 결정은 `DECISIONS.md`에 새 ID로 추가한다(spec README 1절 4). `00-overview.md`, `06-verification.md`, `AGREEMENTS.md`, `README.md`, `HUMAN.md`는 고치지 않는다. 영역 파일이라도 판정 기준(제한 시간, 허용 범위, 성능 기준)과 다른 Component에서 온 값(서비스 환경 변수·마운트·포트, Topic, QoS)은 고치지 않는다.
- Agent는 PR을 merge하지 않는다. merge는 조율 agent가 한다(spec D-01).

PR 본문:

```markdown
## <ID>: <title>
계획: docs/plan/<파일> · spec: <읽은 spec 절> · contract_ref: <SHA>

### acceptance
| ID | 결과 | 증거 요약(명령 출력 마지막 줄, 측정값) |

### 공통 verify
| name | 결과 | 걸린 시간 |
evidence commit: <SHA> (agent/tasks/<ID>.yaml)

### 바꾼 spec과 새 결정
- docs/spec/…: <무엇을, 왜> / D-xx: <한 줄>

### 계획과 다르게 한 점
- step note 요약. PLAN.yaml과 계획 파일의 차이를 발견했으면 여기에

### 스택 실행과 측정값 (M3 이후)
- 사용한 조합(각 Component 7자리 commit), 실행 허가·종료 알림 시각
- 빌드·기동·실행 시간, 결과 파일 경로(`.work/runs/<run_id>/result.json`)와 요약, P-1·P-3 최댓값, `docker stats`

### 다른 Component에 알릴 것
- 재현 근거(검사 ID, 조합, `detail`, 로그 발췌). 없으면 "없음"
```

멈출 때(`80-escalate.md`). 이 계획에서 예상되는 경우:

| stops | 예 |
|---|---|
| scope | 다른 Component 코드·DDL·Dockerfile을 고쳐야 통과함, INT-7에서 검증 도구를 고쳐야 함, 어느 task든 `00-overview.md`·`06-verification.md`·`AGREEMENTS.md` 변경이 필요함 |
| ambiguity | spec 두 곳이 모순, 테스트 기대값이 spec 식·표와 맞지 않음(기대값을 바꾸지 않는다), 다른 Component 실제 동작이 그 Component AGREEMENTS와 다름 |
| contract | Shared `cb6dc3c` 본문이 spec 04와 뜻이 다름(INT-1, INT-4), 결과 파일에서 Component가 계약을 어김(K 검사 실패의 원인이 생산자) |
| repeated-failure | 같은 verify 항목 3회, 같은 step 3회 실패. 예: P-1 > 100 ms, P-3 > 5초, `--wait` 180초 초과, `check_timeout` 1800초 초과 |
| tool | Docker·네트워크·`gh`를 쓸 수 없음(H-1), 컨테이너 `OOMKilled`(메모리 부족, `HUMAN.md`), 디스크 부족, 고정 버전(paho-mqtt 2.1.0, pytest 9.1.1)을 설치할 수 없음 |

절차: 변경을 commit → `python3 agent/core/tools/agent.py block --reason "<stops>: <무엇이 막혔나>" --unblock-when "<해제 조건>" --owner "<조율 agent 또는 책임자>"` → commit(`<ID>: block`) → push → draft PR 본문에 질문·선택지·재현 근거 → 조율 agent에 보고. 다른 task로 넘어가지 않는다(다음 task는 조율 agent가 고른다). 다른 Component의 결함이면 그 저장소를 고치지 않는다. Shared MESSAGE 게시는 조율 agent가 요청할 때만 한다(spec 02 4절).

## 7. 조율 agent

- phase 시작 전: `00-overview.md` 2절의 착수 조건(다른 Component merge)과 `HUMAN.md`의 H-1 조건을 확인한다. M1·M2는 조건이 없다. M3은 PdM RUN-1·operations OPS-9A(INT-5B부터 OPS-10도), M4는 네 Component의 모든 agent 구현 task merge.
- 스택 실행 허가: 5절. M3 이후 subagent가 멈추고 알리면 다른 Component의 무거운 작업이 없을 때 실행을 지시하고, 끝났다는 알림을 받은 뒤 다른 작업을 재개한다.
- merge 조건(spec D-01): PR에 `agent/tasks/<ID>.yaml`이 `status: done`으로 있고, CI `Validate Component / validate`가 통과했고(INT-3A PR부터는 `Integration Static / static`도), PR 본문의 acceptance·verify가 모두 pass다. 조합 task(INT-7, `COMP-n`)는 S-5가 PR에 포함된 결과 파일로 통과한다.
- merge 방식은 merge commit(`gh pr merge <번호> --merge`)이다. squash·rebase는 쓰지 않는다: `agent/tasks/<ID>.yaml`의 `commit`(evidence commit)이 main 이력에 남아야 한다(조율 결정 C-01).
- block을 받으면: 해제 조건을 해결한다(계획 수정 PR, FIX task 추가, spec 수정 task, 다른 Component에 전달). 해결되면 `agent/tasks/<ID>.yaml`을 지워 다시 연다.
- FIX task: integration의 결함은 해당 영역의 `type: fix` task(ID `FIX-<번호>`, 결함이 드러난 milestone, scope는 그 영역, acceptance는 command)로 추가한다. `proposed` 없이 넣는다(spec D-02). 다른 Component의 결함은 그 Component에 전달한다.
- 조합 갱신: INT-7 뒤 Component main이 바뀌어 시연·검증 조합을 바꿀 때 `COMP-<번호>` task를 추가한다(`02-composition.md` 3절).
- 사람 task: INT-8 merge 뒤 책임자에게 HUM-1을 요청하고, 결과를 `06-verification.md` 6절대로 기록하게 한다. HUM-1이 통과하면 integration 완료다(spec 00 2절 C-01~C-08).

### 등록 (완료: 이 계획 PR에 포함)

책임자의 채팅 지시(spec D-02, 조율 결정 C-01·C-25)를 근거로 계획과 같은 PR에서 했다. 바꾼 파일은 `agent/PLAN.yaml`, `agent/tasks/BOOT-1.yaml`, `.github/CODEOWNERS`.

1. `agent/PLAN.yaml`: 머리 주석에 승인 근거. M0은 그대로 두고 M1~M5를 `00-overview.md` 1절 블록으로 추가한다. task 블록을 `00-overview.md` 2절 표 순서로 붙인다(INT-1, INT-2, INT-3A, INT-4, INT-5A, INT-6A, INT-3B, INT-5B, INT-6B, INT-7, INT-8, HUM-1). 모두 `proposed` 없음.
2. `agent/tasks/BOOT-1.yaml`: 이 계획 PR에서 도구 절차로 실행했다(`agent.py start BOOT-1` → steps 2개(COMPONENT.md 작성, verify `agent-files` 추가) → `verify`(A1·A2·`agent-files` pass, A3 pending) → `finish`(`status: verifying`)). 등록 commit에서 `status: done`, A3 `pass`, `finished_at` 추가. `commit`은 그대로. 근거 spec D-02, 조율 결정 C-09(simulator·PdM 선례). BOOT-1 PLAN 블록은 바꾸지 않는다.
3. `.github/CODEOWNERS`: `* @<component-책임자>`를 `* @dltndn`으로(조율 결정 C-15).
4. `python3 agent/core/tools/validate.py --remote`와 `python3 agent/core/tools/agent.py next`(INT-1이 나와야 한다).

## 8. 계획 바꾸기

- 계획 변경은 계획 파일과 `agent/PLAN.yaml`을 같은 PR에서 고친다. 결정이면 `docs/spec/DECISIONS.md`에 새 ID를 추가한다.
- 실행 agent는 승인된 task의 acceptance·check·scope를 바꾸지 않는다(`20-plan.md`). 필요하면 멈추고, 조율 agent가 계획 변경 PR을 올린다.
- 새 task는 `proposed` 없이 넣는다(spec D-02).
- 다른 Component의 실행 조건(그 저장소 AGREEMENTS)이 바뀌면 spec `01-stack.md`·`AGREEMENTS.md`를 고치는 task와 조합 갱신 task를 함께 넣는다(spec README 6절).

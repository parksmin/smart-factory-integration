# 사람이 할 일의 시점

> 목적: spec `HUMAN.md`의 H-1·H-2가 계획의 어느 시점에 필요한지 적는다. 방법과 건너뛸 때의 영향은 spec `HUMAN.md`가 원본이다(여기서 반복하지 않는다).
> 읽어야 할 때: 조율 agent가 다음 phase를 시작하기 전, 책임자가 언제 무엇을 해야 하는지 볼 때.

| ID | 계획에서의 시점 | 필요한 task | 준비가 안 됐을 때 |
|---|---|---|---|
| 등록 | 이 계획 PR(등록 포함, `README.md` 7절)의 merge. INT-1 전 | 모든 task | 이 PR이 main에 merge되어야 `agent.py next`가 INT-1을 고른다 |
| H-1 | 계속. 특히 아래 표의 task를 시작하기 전 | 아래 표 | 해당 task의 acceptance·verify가 실패해 task가 멈춘다(`80-escalate.md` tool). 잘못 통과하지는 않는다 |
| H-2 | INT-8 merge 뒤(M5) | HUM-1 | C-08 미충족 |

## H-1이 특히 필요한 시점

| 시작 전 task | 필요한 것 | 이유 |
|---|---|---|
| INT-1 | `gh auth status` 로그인 | Shared 원격 조회(90-shared 1절), `validate.py --remote` |
| INT-2 | 인터넷(pip), `gh` 로그인 | 첫 `make venv`, `make candidate`(네 private 저장소의 main 조회) |
| INT-3A | Docker CLI(Compose v2). 데몬 위 컨테이너는 쓰지 않는다 | `make static`의 `docker compose config` |
| INT-3B | Docker Desktop 실행, 인터넷(베이스 이미지, pip, npm), `gh` 로그인, 디스크(네 이미지 + 소스 checkout) | private 저장소 clone, 첫 이미지 빌드 |
| INT-5B, INT-6B, INT-7, INT-8과 그 뒤 모든 task | Docker Desktop 실행, VM 메모리 | 여섯 컨테이너 스택. INT-8 뒤로는 모든 task의 verify가 스택을 띄운다 |
| 모든 task | `gh auth status` 로그인 | push, PR, `validate.py --remote` |

## Docker Desktop 메모리 (H-1)

이 맥의 Docker Desktop VM은 8 CPU·약 3.8 GiB다(2026-09-27 `docker info`, spec 01 8절). 여섯 컨테이너(Mosquitto, TimescaleDB, 네 Component)를 함께 띄운 실제 사용량은 INT-3B가 처음 `docker stats --no-stream`으로 재고, 이후 모든 검증 결과 파일(`environment.stats`)에 남는다.

- 컨테이너가 `OOMKilled`로 끝나거나 `up --wait` 180초를 넘는 원인이 메모리로 보이면 agent는 실패로 기록하고 멈춰 조율 agent에 알린다. 조율 agent가 책임자에게 Docker Desktop의 메모리 할당을 늘려 달라고 요청한다(조율 결정 C-25: 실제로 부족이 확인될 때만).
- 늘린 뒤에는 실패한 task를 같은 브랜치에서 다시 실행한다. 판정 기준이나 서비스 구성을 바꿔 통과시키지 않는다.

## H-2의 기록

`06-verification.md` 5·6절(HUM-1 블록, 준비와 순서, 결과 문서 형식, 완료 기록 방법). 책임자는 결과를 채팅으로 알리면 되고, 기록은 agent가 한다(조율 결정 C-25).

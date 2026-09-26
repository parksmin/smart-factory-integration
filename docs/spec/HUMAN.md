# 사람이 할 일

> 목적: 이 저장소 완료까지 책임자(사람)만 할 수 있는 일을 최소로 모은다. 그 밖의 결정·작업은 agent가, merge는 조율 agent가 한다(`DECISIONS.md` 1절).
> 읽어야 할 때: 책임자가 무엇을 언제 해야 하는지 볼 때, 계획 작업이 사람 task를 만들 때.

| ID | 무엇 | 언제 |
|---|---|---|
| H-1 | agent 작업 환경 유지 | 구현 기간 내내 |
| H-2 | 시스템 5분 시연 확인(HUM-1) | M4(첫 검증 조합) 마지막 task INT-8 merge 뒤 |

## H-1 agent 작업 환경 유지

- 방법: 맥북에서 Docker Desktop을 켜 두고, `gh auth status`가 로그인 상태이게 한다(다른 Component private 저장소 clone·fetch에 `gh auth git-credential`을 쓴다, `01-stack.md` 5절). 첫 빌드에 인터넷이 필요하다(베이스 이미지, npm, pip).
- 검증 실행에서 컨테이너가 메모리 부족으로 종료되었다고 agent가 알리면 Docker Desktop의 메모리 할당을 늘린다(현재 약 3.8 GiB, `01-stack.md` 8절).
- 건너뛰면: `e2e` 검증과 조합 기록이 실패해 해당 task가 멈춘다(잘못 통과하지는 않는다, `06-verification.md` 1절).

## H-2 시스템 5분 시연 확인 (HUM-1)

- 방법: `06-verification.md` 6절 M-01~M-08을 `00-overview.md` 3절 순서대로 확인하고 task 결과에 항목별 통과/실패와 메모를 남긴다. 약 15분.
- vision-inspection(사람 확인 생략, 조율 C-17)과 predictive-maintenance(사람 task 없음)의 시스템 수준 확인이 이 한 번에 들어 있다.
- 결과는 채팅으로 알리면 된다. 기록(`docs/reviews/HUM-1.md`, `agent/tasks/HUM-1.yaml`)은 agent가 한다(`06-verification.md` 7절).
- 실패 항목이 있으면 그 내용만 적는다. agent가 원인 Component를 찾아 수정 task를 만들고(다른 Component면 조율 agent에 알림), 수정 뒤 그 항목만 다시 본다.
- 건너뛰면: 네 Component를 함께 띄운 시연이 사람 눈으로 확인되지 않은 채 남고 완료 정의 C-08을 만족하지 못한다.

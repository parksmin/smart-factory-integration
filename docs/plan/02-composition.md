# 02 조합과 계약 계획 (M1 INT-1, M4 INT-7)

> 목적: INT-1(`contract_ref` 채택)과 INT-7(첫 검증 조합 기록)의 PLAN 정의와 단계 개요, 이후 조합 갱신 task의 형식.
> 읽어야 할 때: INT-1·INT-7이나 조합 갱신 task를 실행하거나 등록할 때. 같이 읽을 spec: `docs/spec/02-composition.md`.

## 1. 요약

| task | 선행 | 착수 조건 | size | 내용 |
|---|---|---|---|---|
| INT-1 | BOOT-1 | Shared PR #7 merge(`cb6dc3c`, 충족) | S | `SHARED_CONFIG.json` `contract_ref`, `docs/ARCHITECTURE.md` 0절, `docs/COMPONENT.md` 외부 의존 절 |
| INT-7 | INT-6B | 네 Component의 모든 agent 구현 task merge(`00-overview.md` 2절 표), 조율 agent의 실행 허가(측정, `README.md` 5절) | S | `COMPOSITION.json`, `make e2e`, `record`로 `validation/<run_id>.json`·`VALIDATION.md` |

- INT-1은 `contract` 필드를 두지 않는다. plan 단계(`20-plan.md` 1번)에서는 `contract_ref`가 아직 null이라 90-shared 1절로 읽을 수 없기 때문이다(predictive-maintenance CONTRACT-1과 같은 처리). 대신 A2가 채택 뒤 그 절차로 세 문서를 읽는다.
- INT-1은 spec 00 6절의 scope에 `docs/COMPONENT.md`를 더했다. BOOT-1이 쓴 "현재 `contract_ref`는 null" 문장을 같은 PR에서 고쳐야 COMPONENT.md가 사실과 맞기 때문이다(D-27).
- INT-7은 조합 갱신 PR이라 `COMPOSITION.json`, `VALIDATION.md`, `validation/**` 밖을 바꾸지 않는다(spec 02 4절, Shared 19.1). 검증 도구나 문서 변경이 필요하면 멈춘다.

## 2. task

### INT-1 `contract_ref` 채택

```yaml
  - id: INT-1
    milestone: M1
    type: chore
    title: Shared cb6dc3c를 contract_ref로 채택
    why: 계약 검사(K-01~K-13)·조합·결과 파일이 여덟 Interface가 모두 확정된 Shared commit 하나를 기준으로 삼아야 한다 (C-06, spec D-04, 조율 결정 C-05·C-20)
    depends_on: [BOOT-1]
    scope: [SHARED_CONFIG.json, docs/ARCHITECTURE.md, docs/COMPONENT.md]
    acceptance:
      - id: A1
        text: SHARED_CONFIG.json의 contract_ref가 cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8이고 repository·component·process_ref는 바뀌지 않았다
        check:
          type: command
          run: |
            test "$(jq -r .contract_ref SHARED_CONFIG.json)" = cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8 || exit 1
            test "$(jq -r '.repository + " " + .component + " " + .process_ref' SHARED_CONFIG.json)" = 'dltndn-personal-project/smart-factory-shared-repository integration 6bcd2aad8e374a7e96f816051585a49cb5e30f86'
      - id: A2
        text: 90-shared.md 1절 명령으로 contract_ref의 docs/ARCHITECTURE.md·CONVENTIONS.md·INTERFACES.md를 읽을 수 있고, INTERFACES Interface 목록의 factory/ Topic 행 여덟 개가 모두 확정이다
        check:
          type: command
          run: |
            repo=$(jq -er '.repository | strings | select(test("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"))' SHARED_CONFIG.json) || exit 1
            sha=$(jq -er '.contract_ref | strings | select(test("^[0-9a-fA-F]{40}$"))' SHARED_CONFIG.json) || exit 1
            f=$(mktemp) || exit 1
            for d in ARCHITECTURE CONVENTIONS INTERFACES; do
              gh api --method GET "repos/$repo/contents/docs/$d.md" -f ref="$sha" -H 'Accept: application/vnd.github.raw+json' > "$f" && test -s "$f" || exit 1
            done
            n=$(grep -cE '^\| [^|]+ \| `factory/[^`]+` \|.*\| 확정 \|$' "$f")
            echo "confirmed topics: $n"
            test "$n" -eq 8
      - id: A3
        text: docs/ARCHITECTURE.md 0절 표와 docs/COMPONENT.md 외부 의존 절이 채택한 commit을 적고, contract_ref가 null이라는 문장이 두 파일에 남아 있지 않다
        check:
          type: command
          run: |
            grep -qF cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8 docs/ARCHITECTURE.md || exit 1
            ! grep -qF '`null` (계약 미채택)' docs/ARCHITECTURE.md || exit 1
            grep -qF cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8 docs/COMPONENT.md || exit 1
            ! grep -qF '현재 `contract_ref`는 null' docs/COMPONENT.md
      - id: A4
        text: 저장소 검사가 원격 비교까지 통과한다
        check: {type: command, run: "python3 agent/core/tools/validate.py --remote"}
    size: S
```

단계 개요:
1. `SHARED_CONFIG.json`의 `contract_ref`만 바꾸고 commit한다. → A1
2. `agent/core/process/90-shared.md` 1절 명령으로 Shared `docs/INTERFACES.md`·`CONVENTIONS.md`·`ARCHITECTURE.md`를 읽고, spec `04-contract.md` 1절 표(Topic·생산자·QoS·retain)와 INTERFACES Interface 목록이 같은지 본다. 다르면 멈춘다(`README.md` 6절 멈춤 표 contract). → A2
3. `docs/ARCHITECTURE.md` 0절 표의 `contract_ref` 행을 채택 사실로 바꾸고(한 줄), `docs/COMPONENT.md` 외부 의존 절의 `contract_ref` 문장을 채택 사실로 바꾼다. 본문의 다른 절은 고치지 않는다(ARCHITECTURE는 배경 문서). → A3
4. `validate.py --remote`. → A4

읽을 spec: `02-composition.md` 6절, `04-contract.md` 1절, `DECISIONS.md` D-04, `agent/core/process/90-shared.md` 1절.

- `SHARED_ISSUE_STATUS.yaml`은 바꾸지 않는다. Shared Issue 검토는 사용자가 명시적으로 요청할 때만 한다(AGENTS.md Shared 절, 조율 결정 C-18과 같은 처리).
- `src/sf_integration/contract.py`의 `CONTRACT_REF`는 INT-3A가 만든다(아직 코드가 없다). 같은 값인지는 그때부터 `make static` S-1이 검사한다.

### INT-7 첫 검증 조합

```yaml
  - id: INT-7
    milestone: M4
    type: chore
    title: 첫 검증 조합 COMPOSITION.json과 검증 기록
    why: main의 COMPOSITION.json이 make e2e를 통과한 조합의 기록이어야 시연·복구 기준이 된다. 조합 갱신 PR은 조합과 기록만 담는다 (C-07, spec 02 1·4·5절, D-18, Shared 19.1)
    depends_on: [INT-6B]
    scope: [COMPOSITION.json, VALIDATION.md, validation/**]
    acceptance:
      - id: A1
        text: make static이 통과한다. S-4(R-1~R-3)와 S-5(COMPOSITION.json과 같은 조합의 mode full·result pass·contract_ref 일치 결과 파일, 그 integration_commit 이후 판정 파일 변경 없음, VALIDATION.md 첫 절이 그 run_id이고 자리표시 없음)를 포함한다
        check: {type: command, run: "make static"}
      - id: A2
        text: COMPOSITION.json이 있다
        check: {type: artifact, path: COMPOSITION.json}
      - id: A3
        text: VALIDATION.md가 있다
        check: {type: artifact, path: VALIDATION.md}
      - id: A4
        text: 저장소 검사가 원격 비교까지 통과한다 (COMPOSITION.json 형식, VALIDATION.md 존재)
        check: {type: command, run: "python3 agent/core/tools/validate.py --remote"}
      - id: A5
        text: 조합의 각 Component revision이 그 저장소 main의 조상이고, 그 revision에 각 Component의 마지막 agent 구현 task 완료 기록(agent/tasks/<ID>.yaml status done)이 있다
        check:
          type: command
          run: |
            python3 - <<'PY'
            import json, subprocess, sys, yaml
            done = {"factory-simulator": ["RUN-2"], "predictive-maintenance": ["RUN-2", "CONTRACT-1"], "vision-inspection": ["VIS-4", "SHARED-5"], "factory-operations": ["OPS-9B", "OPS-10"]}
            ok = True
            for comp in json.load(open("COMPOSITION.json"))["components"]:
                repo, rev = comp["repository"], comp["revision"]
                cmp = subprocess.run(["gh", "api", "repos/%s/compare/%s...main" % (repo, rev), "--jq", ".status"], capture_output=True, text=True)
                ok = ok and cmp.returncode == 0 and cmp.stdout.strip() in ("ahead", "identical")
                for task in done[comp["name"]]:
                    r = subprocess.run(["gh", "api", "-X", "GET", "repos/%s/contents/agent/tasks/%s.yaml" % (repo, task), "-f", "ref=" + rev, "-H", "Accept: application/vnd.github.raw+json"], capture_output=True, text=True)
                    status = (yaml.safe_load(r.stdout) or {}).get("status") if r.returncode == 0 else None
                    ok = ok and status == "done"
                    print(comp["name"], rev[:12], cmp.stdout.strip(), task, status)
            sys.exit(0 if ok else 1)
            PY
      - id: A6
        text: COMPOSITION.json과 같은 조합의 validation 결과 파일에 R-1~R-7, K-01~K-13, E1.1~E1.5, E2.1~E2.8, E3.1~E3.13, EE.1~EE.4, P-1~P-3이 모두 통과로 있고 metrics.P-4가 있으며, VALIDATION.md 첫 절이 P-1·P-2·P-3·P-4 값을 적는다 (C-03~C-05를 기록한 조합 자체에서 확인)
        check:
          type: command
          run: |
            python3 - <<'PY'
            import glob, json, re, sys
            comp = json.load(open("COMPOSITION.json"))
            need = ({"R-%d" % i for i in range(1, 8)} | {"K-%02d" % i for i in range(1, 14)} | {"E1.%d" % i for i in range(1, 6)}
                    | {"E2.%d" % i for i in range(1, 9)} | {"E3.%d" % i for i in range(1, 14)} | {"EE.%d" % i for i in range(1, 5)} | {"P-1", "P-2", "P-3"})
            hits = [f for f in sorted(glob.glob("validation/*.json")) if json.load(open(f)).get("composition") == comp]
            if not hits:
                sys.exit("no validation file for COMPOSITION.json")
            r = json.load(open(hits[-1]))
            checks = {c["id"]: c["passed"] for c in r["checks"]}
            text = open("VALIDATION.md", encoding="utf-8").read()
            first = re.split(r"^## ", text, flags=re.M)[1] if "\n## " in "\n" + text else ""
            ok = (r["mode"] == "full" and r["result"] == "pass" and all(checks.get(i) is True for i in need)
                  and all(checks.values()) and bool(r["metrics"].get("P-4"))
                  and first.startswith(r["run_id"]) and all(k in first for k in ("P-1", "P-2", "P-3", "P-4")))
            print(hits[-1], "missing:", sorted(i for i in need if checks.get(i) is not True))
            sys.exit(0 if ok else 1)
            PY
    size: S
```

단계 개요:
1. 착수 조건을 확인한다: A5 스크립트를 각 Component `main`의 현재 commit으로 돌려 보면 된다(`make candidate` 뒤 `.work/composition.candidate.json`으로). 완료 기록이 없는 Component가 있으면 시작하지 않고 멈춘다.
2. `make candidate` 결과를 `COMPOSITION.json`으로 복사하고 commit한다(도구 형식 그대로, spec 02 1절). `agent/SESSION.yaml`까지 commit해 작업 트리를 깨끗하게 둔다(`integration_dirty`가 false여야 `record`가 받는다, spec 03 7절). → A2, A5
3. **멈추고 조율 agent에 알린다**(`README.md` 5절). 허가를 받으면 `make e2e`(약 9분)를 실행한다. 실패하면 `COMPOSITION.json`을 main에 올리지 않는다: 실패한 검사 ID, `result.json`의 `detail`, 재현 명령을 draft PR과 조율 agent 보고에 적고 멈춘다(spec 02 4절, stops `repeated-failure` 또는 원인이 다른 Component면 조율 agent가 판단). 끝나면 조율 agent에 끝났다고 알린다.
4. `python -m sf_integration record .work/runs/<run_id>/result.json`(= `PYTHONPATH=src .venv/bin/python -m sf_integration record …`)으로 `validation/<run_id>.json`과 `VALIDATION.md` 첫 절을 만든다. → A3, A6
5. `VALIDATION.md` 절의 자리표시 두 개를 채운다: "연관 Shared Issue"는 `SHARED_ISSUE_STATUS.yaml`에 기록된 ID(없으면 "없음"), "실패 시 복구"는 "없음(첫 검증 조합)". commit. → A1
6. `make static`, `validate.py --remote`. → A1, A4

읽을 spec: `02-composition.md` 1·2·4·5·7절, `03-harness.md` 7절, `06-verification.md` 3·5절.

- 결과 파일의 P-1 최댓값, P-3 최댓값, P-4, `docker stats`를 PR 본문 "측정값"에 옮긴다.
- merge 조건에 CI `Integration Static / static`의 S-5 통과가 들어 있다(spec 06 5절). CI는 `fetch-depth: 0`으로 `integration_commit`을 읽는다.

## 3. 조합 갱신 task (INT-7 뒤)

Component의 새 main commit을 조합에 넣을 때, `contract_ref`를 바꿀 때, 교차 Component 문제의 수정을 확인할 때 조율 agent가 추가한다(spec 02 4절). 형식은 INT-7과 같다: ID `COMP-<번호>`, milestone M4(HUM-1 수정 확인이면 M5), `type: chore`, 선행은 직전 조합 task, scope `[COMPOSITION.json, VALIDATION.md, validation/**]`, acceptance는 INT-7의 A1~A6(A5의 task 목록은 그 시점 각 Component의 마지막 agent task로 바꾼다). 단계 5의 "실패 시 복구"에는 직전 검증 조합의 integration commit과 `run_id`를 적는다.

`contract_ref`를 바꾸는 갱신은 spec 02 6절 (1)~(4)를 한 task·한 PR에서 한다(`SHARED_CONFIG.json`, `CONTRACT_REF`, `COMPOSITION.json` `shared_contract.revision`이 하나라도 따로 바뀌면 S-1·S-4가 실패한다). scope는 `SHARED_CONFIG.json`, `src/**`, `tests/**`, `docs/spec/04-contract.md`, `docs/spec/DECISIONS.md`, `COMPOSITION.json`, `VALIDATION.md`, `validation/**`이고, 검사 코드 변경을 모두 commit한 뒤 `make e2e`를 실행해야 `record`가 받는다(spec 02 5절 1번). 조합 갱신 PR에 검사 코드가 섞이는 유일한 경우이며 spec 02 6절이 정한 것이다.

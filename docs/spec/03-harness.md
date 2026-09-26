# 03 검증 도구

> 목적: 검증 도구(`src/sf_integration/`)의 구조, 명령과 `Makefile`, 검증 실행 순서, 관찰기, 자극·조회 수단, 결과 파일 형식을 정한다. 무엇을 판정하는지는 `04-contract.md`(계약), `05-scenarios.md`(E2E), `06-verification.md` 3절(성능)이다.
> 읽어야 할 때: INT-2~INT-6, 결과 파일을 읽거나 쓸 때.

## 1. 원칙

- 호스트 Python 3.12 venv에서 실행한다(`DECISIONS.md` D-06). 컨테이너를 하나 더 만들지 않는다.
- **관찰자**다. Runtime Topic에 발행하지 않는다. 자극은 simulator 보조 HTTP(`PUT /api/fault-level`, 컨테이너 안 `scripts/fake_renderer.py`)와 Operations `POST /api/conveyor`(운영자 경로)로만 준다(조율 C-14). 이 두 경로는 검증 보조이며 Runtime 계약이 아니다.
- DB는 읽기 전용 트랜잭션의 SELECT만 한다(5절). Image Storage는 컨테이너 안에서 읽기만 한다.
- 시간 비교는 검증 도구 자신의 단조 시계(`time.monotonic()`)로만 한다. 다른 호스트·컨테이너의 시계를 서로 빼지 않는다. Payload의 `timestamp`끼리의 비교(같은 Simulator 시계)는 한다.
- 런타임 의존은 `paho-mqtt`뿐이다. HTTP는 `urllib.request`, JSON·정규식·JPEG 확인은 표준 라이브러리, Docker·git·gh는 `subprocess`로 부른다(shell 문자열을 만들지 않고 인자 목록으로).
- Docker·`gh`·네트워크가 없으면 해당 명령은 **실패**한다. 건너뛰어 통과로 만들지 않는다.

## 2. 명령과 `Makefile`

진입점은 `python -m sf_integration <명령>`(`PYTHONPATH=src`)이다.

| 명령 | 하는 일 |
|---|---|
| `candidate [--out PATH]` | `02-composition.md` 2절. 기본 `.work/composition.candidate.json` |
| `fetch [--composition PATH]` | `01-stack.md` 5절 checkout, `.work/composition.env` 작성, `merge-base --is-ancestor` 확인 |
| `build [--composition PATH]` | fetch 후 `docker compose … build`(프로젝트 `sf-e2e`) |
| `run --mode functional\|full [--composition PATH] [--keep]` | 4절 검증 실행. `--keep`이면 끝나도 스택을 내리지 않는다(디버깅용, 판정에는 영향 없음) |
| `record RESULT_JSON` | `02-composition.md` 5절 |
| `check-static` | `02-composition.md` 7절 |
| `demo-up [--composition PATH]`, `demo-down`, `demo-watch` | `01-stack.md` 7절. 모든 compose 호출은 `stack.py`의 명령 생성기(`01-stack.md` 6절 형식)를 쓴다 |

저장소 루트 `Makefile`(macOS 기본 GNU Make 3.81, 레시피는 탭, 모든 대상 `.PHONY`). `COMPOSITION ?= COMPOSITION.json`, `PY = PYTHONPATH=src .venv/bin/python`.

| 대상 | 하는 일 |
|---|---|
| `venv` | `.venv/.installed`가 `requirements.txt`·`requirements-dev.txt`보다 오래됐거나 없으면: `python3 -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'`(아니면 실패) → `python3 -m venv .venv && .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements-dev.txt && touch .venv/.installed` |
| `test` | `venv` 후 `.venv/bin/python -m pytest -q` |
| `static` | `venv` 후 `$(PY) -m sf_integration check-static` |
| `candidate` | `venv` 후 `$(PY) -m sf_integration candidate` |
| `fetch`, `build` | `venv` 후 `$(PY) -m sf_integration <대상> --composition $(COMPOSITION)` |
| `e2e-functional` | `venv` 후 `$(PY) -m sf_integration run --mode functional --composition $(COMPOSITION)` |
| `e2e` | `venv` 후 `$(PY) -m sf_integration run --mode full --composition $(COMPOSITION)` |
| `demo-up`, `demo-down` | `venv` 후 `$(PY) -m sf_integration demo-up --composition $(COMPOSITION)` / `demo-down` |
| `demo-watch` | `venv` 후 `$(PY) -m sf_integration demo-watch` |

의존 파일(직접 의존만 `==` 고정, `DECISIONS.md` D-06):

| 파일 | 내용 |
|---|---|
| `requirements.txt` | `paho-mqtt==2.1.0` |
| `requirements-dev.txt` | `-r requirements.txt`, `pytest==9.1.1` |

`pyproject.toml`은 pytest 설정만: `[tool.pytest.ini_options]` `pythonpath = ["src"]`, `testpaths = ["tests"]`, `addopts = "--strict-markers"`. 두 버전은 predictive-maintenance·vision-inspection이 2026-09-27 이 맥(Python 3.12.13, arm64)에서 설치를 확인한 것과 같다.

`.gitignore`: `.venv/`, `**/__pycache__/`, `.pytest_cache/`, `.work/`, `.env`.

## 3. 패키지 구조

```text
src/sf_integration/
  __init__.py
  __main__.py      # argparse 하위 명령(2절), 종료 코드
  timefmt.py       # CONVENTIONS timestamp 정규식, parse_ms(str) -> int(epoch ms), iso_ms(epoch ms) -> str
  composition.py   # 읽기·R-1~R-4 검증, candidate, composition.env 작성, 저장소 이름 표
  stack.py         # compose 명령 구성(01 6절), 포트 확인, fetch·build·up·down·logs, 이미지·digest 조회
  observer.py      # MQTT 관찰기(6절)
  contract.py      # CONTRACT_REF, Topic 표, K-01~K-13 검사 함수(04)
  jpeg.py          # JPEG 구조 확인(04 K-09)
  probes.py        # HTTP(simulator·Operations), DB 조회, Image Storage 읽기, fake renderer 실행(5절)
  scenarios.py     # 구간 A~D·EE.4 E2E 판정 함수(05)
  run.py           # 검증 실행 run(4절): 준비, 구간 A~E 실행, 수집, 결과 파일 작성
  perf.py          # P-1~P-4(06 3절), 스냅숏 폴러
  report.py        # 결과 파일(7절), VALIDATION 절 생성, record
  static.py        # check-static(02 7절)
tests/
  conftest.py      # fixture 로더
  fixtures/        # Shared cb6dc3c 예시 Payload(04 4절), 스냅숏·로그 예시
  test_*.py
```

- 판정 함수(`contract.py`, `scenarios.py`의 판정 부분, `perf.py`의 계산 부분)는 기록된 메시지 목록과 조회 결과만 받는 순수 함수다. Docker 없이 단위 테스트한다(`06-verification.md` 2절).
- 검사 하나의 결과는 `Check(id: str, name: str, passed: bool, detail: str, measured: dict)`다. `id`는 K-xx, E1.x, E2.x, E3.x, P-x, R-x(준비 단계).

## 4. 검증 실행 (`run`)

| 순서 | 단계 | 제한·판정 |
|---|---|---|
| 1 | `run_id` = 시작 UTC `YYYYMMDDTHHMMSSZ`. `.work/runs/<run_id>/` 생성. 조합 읽기·검증(R-1~R-3) | 실패면 종료 코드 2 |
| 2 | 먼저 `sf-e2e` 프로젝트 `down -v`(이전 실행이나 `--keep`의 잔여 정리), 그다음 포트 21883·28000·28080이 비었는지 확인 | 포트 사용 중이면(다른 프로세스) 종료 코드 2 |
| 3 | fetch, build. 빌드 시간은 기록만 한다 | 실패면 R-1 실패 |
| 4 | `up -d --wait --wait-timeout 180` | 180초 초과·컨테이너 종료면 R-2 실패(C-02) |
| 5 | 관찰기 연결, `factory/#` 구독 SUBACK | 10초 |
| 6 | Operations `GET /readyz` 0.5초 간격 | 200까지 60초(R-3, C-02). `/healthz`의 `commit`이 조합의 factory-operations revision과 같다(R-4) |
| 7 | 안정 상태 대기: Line Status `online: true`·`conveyor: RUNNING`·`fault_level: 0`과 PdM Result 하나 이상 | 30초(R-5) |
| 8 | 스냅숏 폴러 시작(P-3, 0.2초 간격) | |
| 9 | 구간 A~D(`05-scenarios.md`), `full`이면 구간 E | 각 단계 제한 시간 |
| 10 | retained 확인(K-13): 새 client(`integration-retained-<pid>`)가 `factory/#`을 구독하고 3초 동안 받은 retained 메시지 | |
| 11 | 수집: PdM 로그 집계(P-1), 컨테이너 로그를 `.work/runs/<run_id>/<service>.log`로, 이미지 ID·Infra digest, `docker stats --no-stream`, P-2 파일 | |
| 12 | 판정·결과 파일 `.work/runs/<run_id>/result.json` 작성, 요약 출력 | 모든 검사 통과면 `result: "pass"` |
| 13 | `--keep`이 아니면 성공·실패와 무관하게 `down -v`(finally). 이어서 세 검증 포트가 `SO_REUSEADDR` 없이 bind될 때까지 최대 60초 기다린다(호스트 `TIME_WAIT`, `DECISIONS.md` D-31) | 60초 넘으면 `warnings` |

- 스냅숏 폴러(8단계)는 마지막 구간이 끝난 뒤에도 대상 구간의 이벤트가 모두 반영되거나 마지막 이벤트 수신 뒤 10초가 지날 때까지 돈다(`perf.p3_pending`, `DECISIONS.md` D-29). 그 뒤 10단계로 간다.
- 종료 코드: 모두 통과 0, 판정 실패 1, 준비 오류(조합·포트·도구) 2.
- 실행 이미지 확인(R-6): `docker compose ps --format json`의 각 Component 컨테이너 이미지가 `<name>:<revision>`이다.
- 예외나 Ctrl-C에도 13단계를 실행하고, 그때까지의 검사로 결과 파일을 쓴다(`result: "fail"`, `aborted: <이유>`).

## 5. 자극과 조회 수단

compose 명령 앞부분은 `01-stack.md` 6절 형식이다(아래에서 `DC`).

| 수단 | 방법 | 기대 |
|---|---|---|
| Fault Level | `PUT http://127.0.0.1:28000/api/fault-level`, 본문 `{"value": n}`, `Content-Type: application/json` | 200 (simulator 06-internal-api 3절) |
| 제품 흐름 | `DC exec -T factory-simulator python scripts/fake_renderer.py --url http://127.0.0.1:8000 --count N --timeout T` | 종료 코드 0, stdout 마지막 줄 `{"product_ids": [...]}`(simulator 10-verification 3.6절) |
| 운영자 명령 | `POST http://127.0.0.1:28080/api/conveyor`, 본문 `{"command": "START"}` | 202 `{"command_id", "command", "timestamp", "judged_state"}`(operations 06 2절) |
| 준비·상태 | `GET /readyz`, `GET /healthz`, `GET /api/snapshot`(포트 28080) | operations 06 2·3절 |
| DB 조회 | `DC exec -T -e PGOPTIONS=-c\ default_transaction_read_only=on db psql -X -q -v ON_ERROR_STOP=1 -U <DB_USER> -d <DB_NAME> -tA -c "SELECT coalesce(json_agg(t), '[]'::json) FROM (<SELECT 문>) t"` (인자 목록으로 넘기므로 `PGOPTIONS` 값은 `-c default_transaction_read_only=on` 한 문자열) | JSON 배열 한 줄. 서버가 읽기 전용 트랜잭션으로 실행하므로 쓰기 SQL은 오류가 난다 |
| 볼륨 파일 | `DC exec -T factory-simulator cat /data/<상대 경로>` | 파일 바이트 |
| PdM 추론 시간 | `DC logs --no-log-prefix predictive-maintenance`의 stdout을 `DC exec -T predictive-maintenance python -m pdm.latency_report`의 stdin으로 | JSON 한 줄(PdM 06 6.1절) |

- SELECT 문은 코드 상수다. 넣는 값(`product_id`, `command_id`, `alarm_id`, timestamp)은 각 정규식(`^P-[0-9]{8}$`, `^[A-Za-z0-9._:-]{1,64}$`, UUID, CONVENTIONS timestamp)으로 확인한 뒤에만 SQL 문자열 리터럴로 넣는다.
- DB 조회는 결과가 조건을 만족할 때까지 0.5초 간격으로 다시 조회하고, 제한 시간(기본 5초, operations A-08 "수신 뒤 5초 안")이 지나면 마지막 결과로 실패를 판정한다. 볼륨 파일도 같은 방식(제한 2초)이다.

## 6. 관찰기 (`observer.py`)

- paho-mqtt 2.1.0, `CallbackAPIVersion.VERSION2`, MQTT 3.1.1, client id `integration-e2e-<pid>`(시스템에서 유일, vision V-07), clean session, keepalive 30초, 인증 없음. `127.0.0.1:21883`에 연결하고 `factory/#`을 QoS 1로 구독한다(받은 QoS가 발행 QoS와 같게 보이도록, K-13).
- 받은 메시지마다 `Msg(seq, rx_mono, rx_wall, topic, qos, retain, payload, parsed, error)`를 기록한다. `seq`는 수신 순번, `parsed`는 UTF-8 JSON 객체(실패하면 None, `error`에 이유).
- 메모리: Sensor Vibration은 초당 약 250 KB라 원문을 모두 들고 있지 않는다. 수신 콜백에서 `contract.check_sensor`(K 검사의 메시지 단위 부분)를 실행하고, 배열 세 개를 `{"len": n, "finite": bool, "decimals_ok": bool}` 요약으로 바꿔 저장한다. PdM Spectrum도 배열을 같은 요약 + 길이로 바꿔 저장한다. 나머지 Topic은 원문을 둔다.
- 콜백에서 무거운 일을 하지 않는다(센서 검사 1 ms 이하). 수신 목록은 lock으로 보호하고, 시나리오 코드는 `wait_for(pred, timeout)`으로 조건을 기다린다(0.05초 간격 확인).
- 관찰기는 끝까지 연결을 유지한다. 도중에 끊기면(`on_disconnect`) 그 시각을 기록하고 R-7 실패로 둔다(관찰 공백이 있으면 판정을 믿을 수 없다).

## 7. 결과 파일 (`result.json`)

UTF-8 JSON, 2칸 들여쓰기. `record`가 이 파일을 그대로 `validation/<run_id>.json`으로 복사한다.

```json
{
  "schema_version": 1,
  "run_id": "20261001T120000Z",
  "mode": "full",
  "started_at": "2026-10-01T12:00:00.000Z",
  "finished_at": "2026-10-01T12:09:30.000Z",
  "integration_commit": "<이 저장소 HEAD 40자리>",
  "integration_dirty": false,
  "contract_ref": "cb6dc3cc6900e9f129b2a06688c5e5e5f75fd0b8",
  "composition": {"shared_contract": {}, "components": []},
  "environment": {
    "host": "Apple M1, 8589934592 bytes", "os": "Darwin 25.5.0", "python": "3.12.13",
    "docker": "28.3.0", "compose": "v2.38.1-desktop.1", "docker_ncpu": 8, "docker_mem_bytes": 4109803520,
    "stats": {"<service>": {"cpu_percent": 0.0, "mem_bytes": 0}}
  },
  "images": {"<service>": {"image": "<name>:<rev>", "id": "sha256:…"}},
  "infra": {"mosquitto": "eclipse-mosquitto@sha256:…", "db": "timescale/timescaledb@sha256:…"},
  "build_seconds": 0.0,
  "phases": [{"name": "A", "start_wall": "…", "end_wall": "…", "fault_levels": [0]}],
  "checks": [{"id": "K-01", "name": "…", "passed": true, "detail": "…", "measured": {}}],
  "metrics": {"P-1": {}, "P-2": {}, "P-3": {}, "P-4": {}},
  "warnings": [],
  "aborted": null,
  "result": "pass"
}
```

- `integration_dirty`: 실행 시 `git status --porcelain`에 `COMPOSITION.json`, `VALIDATION.md`, `validation/` 밖의 변경(추적 안 된 파일 포함, `.work/`·`.venv/`는 git 무시)이 있으면 true. 조합 갱신 PR은 이 세 경로만 바꾸므로 commit 전에 실행해도 false다. `record`는 true인 결과를 거부한다(결과를 만든 검증 도구가 `integration_commit` 그대로임을 보장하기 위해).
- `composition`은 실행에 쓴 조합 파일 내용 그대로다.
- `checks`는 준비 R-x, 계약 K-xx, E2E E1.x~E3.x, 성능 P-x를 모두 담는다. `result`는 `checks`가 모두 `passed`이고 `aborted`가 null일 때만 `pass`다. P-4는 참고값이라 `checks`에 넣지 않고 `metrics`에만 둔다.
- `mode: functional` 결과에는 구간 E가 없어 P-1의 개수 조건(구간 E 590개 이상)과 P-4가 빠진다(`06-verification.md` 3절). 그래서 `record`는 `full`만 받는다.

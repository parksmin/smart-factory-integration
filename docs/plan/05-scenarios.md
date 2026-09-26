# 05 E2E 시나리오 계획 (M2 INT-5A)

> 목적: INT-5A(자극·조회 수단과 구간 A~D·EE.4 판정 함수)의 PLAN 정의와 단계 개요. 구간을 실제로 실행하는 순서는 INT-5B(`03-harness.md`), 구간 E 실행은 INT-6B(`06-verification.md`)다.
> 읽어야 할 때: INT-5A를 실행하거나 등록할 때, E2E 판정 기준을 바꿀 때. 같이 읽을 spec: `docs/spec/05-scenarios.md`, `docs/spec/03-harness.md` 5절.

## 1. 요약

| task | 선행 | 착수 조건 | size | 내용 |
|---|---|---|---|---|
| INT-5A | INT-4 | 없음 | M | `probes.py`(HTTP 자극, DB 읽기 전용 조회, 볼륨 파일, fake renderer, PdM 로그 집계 명령, 재조회), `scenarios.py`의 판정 함수(E1.1~E3.13, EE.4) |

- spec 00 6절의 INT-5를 스택 없이 끝나는 판정·수단(INT-5A)과 실제 실행(INT-5B)으로 나눴다(D-27). 판정 함수는 관찰기 기록(`Msg` 목록)과 조회 결과, 자극 시각을 인자로 받는 순수 함수이고, `probes`는 subprocess·HTTP 실행 함수를 주입받아 인자 목록만 단위 테스트한다(spec 06 2절).
- 구간 E의 EE.1~EE.3(자극·흐름)은 INT-6B가 실행과 함께 만든다. EE.4(구간 E에 `CRITICAL` 없음)는 순수 판정이라 여기서 만든다.

## 2. task

### INT-5A 자극·조회 수단과 E2E 판정

```yaml
  - id: INT-5A
    milestone: M2
    type: feature
    title: 자극·조회 수단 probes와 구간 A~D·EE.4 판정 함수
    why: E2E-1~3의 모든 단계를 제한 시간·경계값까지 스택 없이 단위 테스트로 확인해 두어야 실제 스택 실행(INT-5B)에서 실패 원인을 판정 로직과 Component 동작으로 나눌 수 있다 (C-04, spec 05 1~7절, 03 5절, D-13·D-14·D-23·D-26)
    depends_on: [INT-4]
    scope: [src/**, tests/**, docs/spec/05-scenarios.md, docs/spec/03-harness.md, docs/spec/DECISIONS.md]
    acceptance:
      - id: A1
        text: make test가 통과한다
        check: {type: command, run: "make test"}
      - id: A2
        text: spec 06 2절 test_scenarios 항목(개수 경계, 2.0/2.1초, previous_state, E3 제한 시간·window_start 경계, 900 ms·−100 ms, EE.4)과 probes 인자·값 검증 테스트가 이름대로 있고 통과한다
        check:
          type: command
          run: |
            .venv/bin/python -m pytest -q \
              tests/test_scenarios.py::test_e1_counts \
              tests/test_scenarios.py::test_e1_db_rows \
              tests/test_scenarios.py::test_e2_vision_deadline \
              tests/test_scenarios.py::test_e2_warning_alarm_previous_state \
              tests/test_scenarios.py::test_e2_db_rows \
              tests/test_scenarios.py::test_e3_interlock_deadlines \
              tests/test_scenarios.py::test_e3_no_publish_while_stopped \
              tests/test_scenarios.py::test_e3_restart_window \
              tests/test_scenarios.py::test_ee4_no_critical \
              tests/test_probes.py::test_db_query_read_only_args \
              tests/test_probes.py::test_sql_values_validated \
              tests/test_probes.py::test_fake_renderer_args \
              tests/test_probes.py::test_http_stimulus_requests \
              tests/test_probes.py::test_poll_until_deadline
      - id: A3
        text: 검증 도구가 MQTT로 발행하지 않고 테스트에 건너뛰기가 없다 (spec AGREEMENTS I-06, 06 1절)
        check: {type: command, run: "! grep -rnE '\\.publish\\(' src/sf_integration && ! grep -rnE 'pytest\\.skip|mark\\.skip|skipif|importorskip' tests"}
    size: M
```

단계 개요:
1. `probes.py` HTTP: `PUT /api/fault-level`(200), `POST /api/conveyor`(202 본문), `GET /readyz`·`/healthz`·`/api/snapshot`. `urllib.request`, 주입 가능한 opener, 응답 시간 측정(P-3 `r`). → A2
2. `probes.py` 컨테이너 명령: DB 조회(`PGOPTIONS` 한 문자열, `json_agg`, 인자 목록), 볼륨 `cat`, fake renderer(`--url http://127.0.0.1:8000 --count N --timeout T`, stdout 마지막 줄), PdM `latency_report` 파이프. SQL에 넣는 값은 정규식 확인 뒤에만(spec 03 5절). 재조회 헬퍼(0.5초 간격, DB 5초·볼륨 2초 기본). → A2
3. SELECT 문 상수(spec 05 3·4·5·6절 조회, timestamp는 `to_char(... AT TIME ZONE 'UTC', ...)`). → A2
4. `scenarios.py` 판정: 구간 A(E1.1~E1.5), B(E2.1~E2.8). 각 단계가 실패하면 뒤 단계를 "실행 안 됨(앞 단계 실패)"으로 표시하는 규칙(D-26)을 함수 반환값으로 표현한다. → A2
5. 구간 C·D(E3.1~E3.13)와 EE.4. `t(X)`는 `Msg.rx_mono`, timestamp 비교는 `timefmt.parse_ms`. → A2
6. 합성 타임라인 fixture로 `tests/test_scenarios.py`, 주입 실행 함수로 `tests/test_probes.py`. `make test`. → A1, A3

읽을 spec: 05 전체, 03 5절, 04 1절(`sensor_id`, Topic), 06 2절(`test_scenarios.py` 행), `AGREEMENTS.md` I-01·I-04, `DECISIONS.md` D-13·D-14·D-23·D-26.

- 제한 시간·허용 범위는 spec 05 값 그대로 코드 상수로 둔다. 바꾸려면 spec 변경이다(`README.md` 6절 멈춤 표 ambiguity).

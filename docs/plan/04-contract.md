# 04 계약 준수 검사 계획 (M2 INT-4)

> 목적: INT-4(관찰기, 계약 검사 K-01~K-13, JPEG 확인, Shared 예시 fixture)의 PLAN 정의와 단계 개요.
> 읽어야 할 때: INT-4를 실행하거나 등록할 때, 계약 검사를 새 Shared commit으로 바꿀 때. 같이 읽을 spec: `docs/spec/04-contract.md`, `docs/spec/03-harness.md` 6절.

## 1. 요약

| task | 선행 | 착수 조건 | size | 내용 |
|---|---|---|---|---|
| INT-4 | INT-3A | 없음 | M | `observer.py`(수신 기록·요약·`wait_for`·끊김), `contract.py`(Topic 표, K-01~K-13), `jpeg.py`, `tests/fixtures/shared/`, 단위 테스트 |

- 이 task만 `contract` 필드를 쓴다. INT-1이 `contract_ref`를 채택한 뒤라 `20-plan.md` 1번에서 90-shared 1절로 Shared INTERFACES·CONVENTIONS를 그 commit에서 읽을 수 있다. spec 04는 그 본문을 검사 규칙으로 옮긴 것이고, 다르면 Shared가 맞다(spec 04 머리말).
- 관찰기의 paho 연결 자체(Broker 접속)는 INT-5B가 실제 스택에서 쓴다. 여기서는 수신 콜백에 가짜 메시지 객체를 넣어 기록·요약·끊김 처리를 단위 테스트한다.
- K-10(볼륨 파일)과 K-12(실행 정의)는 조회 결과를 인자로 받는 함수다. K-12는 INT-3A `static.py`의 S-3 함수를 그대로 쓴다.

## 2. task

### INT-4 관찰기와 계약 검사

```yaml
  - id: INT-4
    milestone: M2
    type: feature
    title: MQTT 관찰기, 계약 검사 K-01~K-13, JPEG 확인, Shared 예시 fixture
    why: 검증 실행 중 받은 모든 메시지와 볼륨 파일이 Shared 계약을 지키는지 기록된 메시지만으로 판정해야 하고, 판정 로직은 스택 없이 단위 테스트로 확인되어야 한다 (C-01, C-03, spec 04, 03 6절, D-20·D-21·D-22)
    depends_on: [INT-3A]
    contract: [docs/INTERFACES.md, docs/CONVENTIONS.md]
    scope: [src/**, tests/**, docs/spec/04-contract.md, docs/spec/DECISIONS.md]
    acceptance:
      - id: A1
        text: make test가 통과한다
        check: {type: command, run: "make test"}
      - id: A2
        text: spec 06 2절의 계약·JPEG 확인 항목과 관찰기 기록 규칙 테스트가 이름대로 있고 통과한다
        check:
          type: command
          run: |
            .venv/bin/python -m pytest -q \
              tests/test_contract.py::test_shared_examples_pass \
              tests/test_contract.py::test_shared_reject_examples_fail \
              tests/test_contract.py::test_missing_field_and_wrong_type_fail \
              tests/test_contract.py::test_ground_truth_fields \
              tests/test_contract.py::test_unregistered_topic_fails \
              tests/test_contract.py::test_product_id_order_and_duplicates \
              tests/test_contract.py::test_pdm_state_boundaries \
              tests/test_contract.py::test_pdm_result_chunk_correspondence \
              tests/test_contract.py::test_vision_timestamp_mismatch_fails \
              tests/test_contract.py::test_image_and_ground_truth_records \
              tests/test_contract.py::test_conveyor_control_result_deadline \
              tests/test_contract.py::test_qos_and_retained \
              tests/test_jpeg.py::test_minimal_jpeg_size \
              tests/test_jpeg.py::test_malformed_jpeg_fails \
              tests/test_observer.py::test_sensor_summary \
              tests/test_observer.py::test_disconnect_marks_gap
      - id: A3
        text: tests/fixtures/shared/에 Shared cb6dc3c 예시 여덟 개(Sensor Vibration·PdM Spectrum은 스칼라 원문 + seed 고정 배열)가 schema_version 1인 JSON 객체로 있다 (spec 04 8절)
        check:
          type: command
          run: |
            for f in sensor_vibration product_created pdm_result pdm_spectrum vision_result alarm_event conveyor_control line_status; do
              jq -e 'type == "object" and .schema_version == 1' "tests/fixtures/shared/$f.json" >/dev/null || { echo "bad $f"; exit 1; }
            done
            jq -e '(.vibration_x | length) == 1000 and (.vibration_y | length) == 1000 and (.vibration_z | length) == 1000' tests/fixtures/shared/sensor_vibration.json >/dev/null
      - id: A4
        text: 검증 도구가 MQTT로 발행하지 않고, runtime 의존이 paho-mqtt 하나이며(Pillow·JSON Schema 없음), 테스트에 건너뛰기가 없다 (spec AGREEMENTS I-06, D-06, D-22, 06 1절)
        check: {type: command, run: "! grep -rnE '\\.publish\\(' src/sf_integration && test \"$(grep -v '^[[:space:]]*$' requirements.txt)\" = 'paho-mqtt==2.1.0' && ! grep -rnE 'pytest\\.skip|mark\\.skip|skipif|importorskip' tests"}
    size: M
```

단계 개요:
1. `90-shared.md` 1절로 Shared `docs/INTERFACES.md`·`docs/CONVENTIONS.md`를 `contract_ref`에서 읽고 spec 04 3~6절 표와 대조한다. 뜻이 다른 곳이 있으면 멈춘다(`README.md` 6절 멈춤 표 contract). 표현 차이는 PR 본문에 적는다.
2. `tests/fixtures/shared/`: INTERFACES 예시 JSON 여덟 개(배열 설명 문자열은 seed 고정 난수 배열로, 소수 4자리, Spectrum은 0 이상, 길이 `floor(500 / freq_step_hz) + 1`), 거부 예시(PdM Result·PdM Spectrum·Alarm Event)는 `tests/fixtures/shared/reject/`. 만든 방법을 `tests/conftest.py` 주석이나 생성 함수로 남긴다. → A3
3. `contract.py`: Topic 표(1절), 메시지 단위 검사 K-01~K-04·K-08·K-09, 필드 표(3절), 값 관계 K-06(4절). `check_sensor`(관찰기 콜백에서 쓰는 1 ms 이하 부분). → A2
4. 메시지 사이 검사: K-05(QoS 1 중복 합치기, `product_id` 순서, `alarm_id` 중복, `seq`), K-07(5절, 관찰 공백 제외·`warnings`), K-11(2초), K-13(QoS, retained 목록), K-10(조회 결과 인자), K-12(S-3 재사용). 각 결과는 `Check`, 실패 `detail`은 처음 5건과 총 건수. → A2
5. `jpeg.py`(spec 04 7절)와 `tests/test_jpeg.py`(손으로 만든 최소 JPEG 바이트). → A2
6. `observer.py`: `Msg` 기록, 센서·Spectrum 배열 요약, lock, `wait_for(pred, timeout)`, `on_disconnect` 시각 기록(R-7 근거), client id `integration-e2e-<pid>`, 구독 QoS 1. `tests/test_observer.py`(가짜 메시지 객체). → A2, A4
7. `make test`. → A1, A4

읽을 spec: 04 전체, 03 3·6절, 06 2절(`test_contract.py`, `test_jpeg.py` 행), `DECISIONS.md` D-20·D-21·D-22, Shared `docs/INTERFACES.md`·`docs/CONVENTIONS.md`(`contract_ref`).

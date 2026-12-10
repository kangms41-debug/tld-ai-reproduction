# Phase 5 — 블라인드 평가와 합성 검증

기준선량 공개 전에 예측을 동결하고, 공개 후 같은 배지·선량량 키에서 결과를 비교하는 평가 도구입니다.[^plan]

## 합성 예시

```bash
python -m pip install numpy matplotlib
python phase5_demo.py ./synthetic_run
```

합성 기준 및 예측 CSV, 지표 JSON, 확인 로그와 그래프를 생성합니다. 합성 예시는 난수 시드 20261210을 사용합니다.[^demo]

## 실측 기준 공개 후

```bash
python phase5_evaluate.py "/local/reference.csv" \
  --prediction vendor "/local/vendor.csv" \
  --prediction baseline "/local/baseline.csv" \
  --prediction study "/local/study.csv" \
  --level 0.95 --out "/local/metrics.json"
```

- 기준 CSV 헤더는 `badge_id,quantity,category,reference_msv`입니다.
- 예측 CSV 헤더는 `badge_id,quantity,prediction_msv,lower_msv,upper_msv`입니다. 예측구간이 없으면 양 끝점을 모두 비웁니다. 구간을 제공할 때 `--level`에는 사전 선언한 명목수준을 입력합니다.
- 선량 단위는 mSv이며 `quantity`는 `Hp(10)` 또는 `Hp(0.07)`입니다. 모든 방법이 동일한 배지·선량량 키를 제출해야 합니다. 적용되지 않는 선량량으로 행을 만들지 않습니다.
- 기준값이 0이면 절대오차에는 포함하고 상대오차에서는 제외합니다. 보고서에는 구간 제출 건수와 포함 건수를 함께 기록합니다.[^metrics]

[^plan]: 2026-10-23 연구 지도메모 6절 블라인드 검증 계획, 로컬 `blind_protocol.txt` 및 `report_phase_5.docx`.
[^demo]: `phase5_demo.py`가 생성하는 합성 배지 45개와 선량량별 75건. 실측 및 공식 성능 판정은 별도입니다.
[^metrics]: `phase5_evaluate.py`의 `evaluate`와 `summarize`. 범주·선량량별 B, 표본 SD, MAE, RMSE, 포함률과 구간 폭을 집계합니다.

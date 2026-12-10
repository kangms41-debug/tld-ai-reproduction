# Phase 4 — 2회차 TLD 조사 설계

조사 조건표와 검증 그래프를 생성합니다. 배지 배정과 혼합 성분선량은 설계·계산 시나리오입니다.[^memo][^mix]

```bash
python -m pip install numpy scipy matplotlib
python phase4_design.py --out ./design --mix-total-msv 2
python phase4_followup.py ./design --out ./followup
```

- `phase4_design.py`는 전체안·최소안 CSV, 요약 JSON, 배지 배정·혼합 시나리오 그래프를 생성합니다. 각도군의 목표선량 및 부호는 기관 확인 항목입니다.[^memo]
- `phase4_followup.py`는 생성한 두 CSV에서 선질별 선량 수준을 세고, 고정 시드 합성 데이터로 직선 적합결여 계산을 확인합니다. 가정한 최소 Cs 성분선량을 바꿔 필요한 총량도 계산합니다.[^followup]

[^memo]: 2026-10-23 연구 지도메모 6절의 2회차 전체안·최소안, 반복·선형성·혼합·각도·대조군 구성. 추가 선질은 기관 확인 이후 반영합니다.
[^mix]: 이수혁 석사학위논문, 인쇄 35쪽, 식 (18)과 지도메모 6절. X선–Cs는 Hp(10), Sr/Y–Cs는 Hp(0.07)의 성분선량 비를 사용합니다. 총 2 mSv는 실행 예시입니다.
[^followup]: 로컬 `report_phase_4.docx`의 추가 검증 절. SD 구간은 독립·정규 가정의 카이제곱 구간입니다. 적합결여 예제는 독립·등분산 정규 오차를 가정한 코드 확인이며, 기관의 최소 전달선량이나 실측 결과는 확인이 필요합니다.

# Phase 2 배경 신호와 불확도

Python 코드는 Phase 1의 원자료 검증을 먼저 실행하고, 배경 후보 89건의 분포와 정규성, 소자 간 공분산, 보정 방법, 3σ 참고값 및 불확도 예산을 산출합니다. JavaScript 코드는 Python 출력으로 결과 엑셀을 생성합니다.

```bash
python -m pip install numpy scipy matplotlib openpyxl
python p2_analyze.py "/local/first_round.xlsx" "/local/questions.xlsx" --out "/local/phase2"
node p2_workbook.mjs "/local/phase2"
```

Node.js 실행에는 모듈로 해석 가능한 로컬 `@oai/artifact-tool`이 필요합니다. 두 번째 엑셀은 질문목록 시트와 Q11을 포함해야 합니다. 원자료, 중간 JSON, 결과 엑셀은 로컬에서 관리합니다. 고시 LLD 수치는 입력 검증이 남아 있어 산출하지 않았습니다.

## 출처

배경 후보 분석과 3σ·고시 LLD 검토에 사용한 근거입니다.[^p2]

[^p2]: 1회차 원본 DATA!P2:V132, 질문목록!A12:H12(Q11), 연구 지도메모 2.1절 및 원자력안전위원회고시 제2023-1호 제2조·제4조.

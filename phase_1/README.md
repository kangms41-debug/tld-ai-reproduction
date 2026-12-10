# Phase 1 원자료 검증

- 원자료 131건 분류, E1 고정참조 대조, E2–E4 및 업체 선량 비교는 [Phase 2 분석 코드](../phase_2/p2_analyze.py)의 첫 부분에서 함께 수행합니다. 이전 Phase 1 단독 파일은 현재 재현에 사용하지 않았습니다.
- [research_audit.py](research_audit.py)는 이수혁 학위논문 표 9와 조사 기록을 일대일 대조하고 선질별 소자 CV를 산출합니다. 로컬에 학위논문 PDF, 1회차 판독 원본 및 Day 10·11·14 CSV가 있어야 합니다. 파일명과 폴더 구조는 코드의 입력 탐색 규칙을 따릅니다.

```bash
python -m pip install numpy openpyxl pypdf
python research_audit.py "/local/research" --out "/local/audit.json"
```

입력 파일과 결과 JSON은 로컬에서 관리합니다. 논문 표 9의 업체 판독값과 조사성적서의 기준선량은 별도 자료입니다.

## 출처

원자료 분류 및 논문 표 대조의 근거입니다.[^p1]

[^p1]: 1회차 판독 원본 DATA!J2:J132 및 P2:U132, 판독결과!C2:J19. 이수혁 학위논문 인쇄 60쪽 표 9. 원자료는 별도 승인된 로컬 환경에서 사용합니다.

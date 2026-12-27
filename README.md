# 배당락사이클연구소

장기 연구 대상: 삼성증권(016360), 삼성카드(029780), 삼성화재(000810).

- 차트: 배당락 20거래일 전부터 다음 배당락 당일까지. D0 종가를 기준으로 비교하며 다음 배당락일 미확인 시 마지막 확보 거래일까지 표시한다.
- 연구 매매 구간: D0부터 다음 배당락 전 거래일까지. D0~D+4 5거래일 종가에 총 투자금 20%씩 분할매수한다. 평균 매수단가=투자금/취득 수량(소수 수량 가정, 5개 종가의 조화평균). 5회 완료 다음 거래일 D+5부터 평균 매수가 +30% 목표가(호가단위 올림)에 장중 고가가 도달하면 목표가 또는 더 높은 시가로 전량 매도 가정. 최고 고가는 D+5부터, 최고 종가는 D+4 종가부터 관찰한다. 매도 목표 미도달 시 마지막 거래일 종가로 평가. 진행 중 또는 5회 매수 미완료 사이클은 완결 성과 통계에서 제외한다. 수수료·세금·배당 및 실제 체결은 반영하지 않는다.
- 배당락일 원자료가 없으면 추정하지 않는다. 이전 20거래일이 부족하면 확보된 거래일만 표시한다. 배당 자료의 상태는 원문 그대로 보존한다.
- Google Sheets의 **일별주가·배당이력** 두 탭만 동기화한다. 나머지 통계와 최신 거래일은 홈페이지에서 원자료 기반 자동 계산한다. 구글시트는 읽기 전용이며, 기존 기업은행 과거 자료는 제거 전 Git 커밋에 보존된다.
- 기존 자동 동기화는 매주 일요일 02:00 KST 및 수동 실행. 불완전하거나 이력이 줄어드는 동기화는 `validate_history.py`로 차단한다.

## 검증

```sh
node --check scripts/dashboard.js
node scripts/test_research.js
python3 scripts/validate_history.py data.js data.js
python3 -m py_compile scripts/sync_sheet.py scripts/validate_history.py
```

Google Sheets 원자료: https://docs.google.com/spreadsheets/d/17n6Je1q_XR_PfhKAs_CaawG0Rwmvt3UfMpACo__bOY0/edit

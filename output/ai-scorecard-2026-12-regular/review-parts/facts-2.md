---
reviewer_agent: fact-checker
session: facts2-regular-2026-12
reviewed_at: 2026-12-23
---
검토자: fact-checker
결과: needs_fix

## 요약

- 판정 칸과 입력 `note` 에서 미확인 계열 문장 785개를 뽑았습니다(① 330, ② 99, ③ 46, ④ 43, ⑤ 129, ⑥ 1, ⑦ 52, ⑧ 80, ⑨ 5). 회사 요약은 뺐습니다. 검토 사본은 시작 시점의 `judgments.json` 이고, 아래 발견의 문장은 보고 직전의 현재 파일에도 남아 있습니다.
- 답이 이미 저장된 원문이나 근거에 있는데 쓰지 않은 것은 여섯 건입니다. 점수, 순위, 총점을 바꾸는 것은 없습니다. 모두 사실이 틀린 문장이라 고쳐야 합니다.

## 발견 (needs_fix)

### 1. Amazon ① `aws` 의 가격 칸에 쓸 공시가 있습니다

- 지금 문장은 "그 밖의 서비스 단가 변화와 그 뒤 매출을 이은 근거가 확정 근거에 없다"이고 `pricing` 은 `unknown`(1.6)입니다.
- 10-Q(`amzn-20260630.htm`, `amzn-20260930.htm`)의 AWS 매출 설명은 "The sales growth primarily reflects increased customer usage, partially offset by pricing changes primarily driven by long-term customer contracts" 입니다. 2분기와 3분기에 같은 문장이 있습니다. 가격 변화가 매출 증가를 깎는 쪽이었다는 회사 설명입니다. `evidence.json` 에는 "pricing changes" 가 없습니다.
- 같은 회사 원인 설명으로 가격 인하를 읽은 잣대(Starlink 소비자 `declined_or_cut`)를 대면 `declined_or_cut`(0)입니다. 근거 카드를 더한 뒤 칸과 문장을 고칩니다.
- 점수 영향은 메모리에서 계산 코드로 확인했습니다. B 가 1.6 에서 0 이 되고 Amazon ① 은 9, 총점은 28 그대로입니다.

### 2. Alphabet ⑧ 약정의 12개월 몫과 단기 리스가 10-Q 에 있습니다

- 지금 문장은 "12개월 안에 낼 몫과 이행 기간은 … 발췌에 없어(미확인) 적지 않았고, 단기 리스 약정도 확정 근거에 없어 더하지 않았다"이고 `commitment.note` 에도 같은 말이 있습니다.
- `goog-20260930.htm` 「Future Cash Commitments」는 구매 약정 $924.4B 가운데 "$213.4 billion is due within 12 months" 라고 적고, 장기 약정의 "significant majority" 가 2031년까지 이행된다고 적습니다. 이 값은 확정 근거 EV-alphabet-133 에도 있습니다.
- 같은 문서의 리스 주석 각주는 2026-06 에 맺고 09월에 고친 단기 리스의 남은 해지 불가 약정이 약 $6.0B 라고 적습니다.
- 고칠 값은 12개월 안 $213.4B(최근 1년 매출의 약 0.45배, 계산), 이행은 대부분 2031년까지입니다. $6.0B 를 더해도 (924.4 + 130.5 + 6.0) ÷ 471.098 = 약 2.25배로 −2 칸이 같습니다. 점수 영향은 없습니다.

### 3. NVIDIA ⑧ 약정의 연도별 지급 일정이 10-Q 주석 10 에 표로 있습니다

- 지금 문장은 "약정의 연도별 지급 일정은 확정 근거에 없어 …(미확인)"이며 판정 칸 두 곳과 `commitment.note` 에 있습니다.
- `nvda-20261025.htm` Note 10 「Future commitments by fiscal year」의 합계는 2027 회계연도 남은 분기 $82B, 2028 $222B, 2029 $103B, 2030 $22B, 2031 $16B, 2032 이후 $73B, 총 $518B 입니다. 지분 투자($5B·$11B·$2B·$2B)를 빼면 2027 남은 분기와 2028 회계연도 합이 $288B 입니다(계산).
- 12~24개월 부담은 표시와 민감도에만 쓰므로(규칙 ⑧) 1.38배와 −2 칸은 같습니다. 점수 영향은 없습니다.

### 4. Apple ⑧ 의 2026 회계연도 연간 Greater China 매출이 10-K 에 있습니다

- 지금 문장은 "2026 회계연도 연간 Greater China 매출은 확정 근거에 없다(미확인)"와 "연간 지역별 매출은 근거 카드가 없어 9개월 값을 쓴다"(9개월 $64,839M, 약 18%)입니다.
- `aapl-20260926.htm` 부문 실적 표는 Greater China 가 2026 회계연도 $82,378M(전년 $64,377M, +28%), 총매출이 $478,834M 이라고 적습니다. 비중은 약 17.2% 입니다(계산). 같은 총매출 $478.8B 는 Apple ⑦ 이 이미 쓰고 있습니다.
- 9개월 값을 연간 값으로 바꾸고 근거 카드를 더합니다. 비중 구간이 같아 지정학 칸과 점수는 같습니다.

### 5. Alphabet ⑤ PriceRunner 판결은 항소 중입니다

- 지금 문장은 "항소 여부는 이 실행 확정 근거의 발췌에 없어(미확인) 진행 중 전선으로 세지 않았다"입니다.
- `goog-20260930.htm` 소송 주석은 "We appealed the decision, which remains pending." 이라고 적습니다. 6월 말 10-Q 에도 "We appealed the decision." 이 있습니다. EV-alphabet-140 은 같은 10-Q 를 가리키지만 발췌에 이 문장이 빠져 있습니다.
- 진행 중인 스웨덴 비용형 전선으로 넣고 발췌를 더합니다. 관할이 이미 셋 이상이라 판단 문장 스스로 적은 대로 적대 값과 점수는 같습니다.

### 6. Palantir ⑦ 의 3분기 누적액이 10-Q 에 있습니다

- 지금 문장은 "3분기 10-Q 의 누적액은 확정 근거에 없다(미확인)"입니다.
- `pltr-20260930.htm` 은 "As of September 30, 2026, the cumulative amount of revenue recognized from Strategic Commercial Contracts was $325 million, of which $4 million was recognized by us during the nine months ended September 30, 2026." 라고 적습니다. 계약 총액은 $326M 이고 남은 선택권은 없습니다.
- 누적 $325M(9개월 $4M)으로 바꿉니다. 매출에 견줘 작다는 판정과 점수는 같습니다.

## 본 범위

- ①~⑨ 의 문장 785개를 읽었습니다. ① 의 산식 반복 문장(사업별 합산식, D·E 미확인, 전환비용·가격 미확인 한 줄)은 화면에서 걸러 사실 문장만 읽었습니다.
- 검색은 `evidence.json` 의 발췌와 `data/_sec/docs`, `data/_web` 저장 원문 1,045개를 회사별 낱말로 뒤지는 방식이었습니다. 문장 하나마다 그 회사의 모든 최근 제출본을 연 것은 아닙니다.

### 답이 없어 미확인이 맞다고 본 것

- 고객 몫. Oracle·SpaceX 의 Google 비중, NVIDIA 10% 고객의 이름, TSMC 최대 고객 이름, Amazon·Alibaba·Tesla 의 10% 고객 문장은 원문에서 찾지 못했습니다. TSMC 20-F 의 19%·17% 는 이미 쓰고 있습니다.
- Microsoft 상업 RPO 의 OpenAI 몫은 2026-09-30 값이 없습니다. 앞 분기 자료(EV-microsoft-046·048)로 추론한 값을 이미 씁니다.
- Amazon 의 Rivian 보유(2026년 10-Q 에 이름 없음), Meta 의 EssilorLuxottica 지분, Microsoft 의 G42 지분은 2026년 제출본에서 찾지 못했습니다.
- Meta AI 월간 사용자의 2026년 값, Oracle NetSuite AI 고객의 1년 전 값은 없습니다. Alphabet 모델 ③ 의 2025년 2분기 분당 토큰도 확정 근거에서 찾지 못했습니다.
- TPU 의 MLPerf v6.1 순위는 저장된 MLCommons 글에 Google 의 DeepSeek-R1 집중 설명만 있고 칩 이름과 순위가 없습니다.
- TSMC 의 Texas 특허 소송 처분, Anthropic 해지권 $186.2B 에 SpaceXAI 계약이 드는지, Starlink 해지율, SpaceX 10-Q 의 2026년 연방정부 매출 비중은 찾지 못했습니다.
- SpaceX 완충 잠식은 자료가 아니라 규칙 정의(C-06)가 대기라 발견이 아닙니다.

### 깊이 보지 않은 것

- ① 의 "격차를 잰 독립 측정은 없다"와 참여자 효과 문장(대부분 D·E 시장표가 없는 작은 사업 포함)은 저장 원문을 사업마다 검색하지 않았습니다. 대체 공급 칸은 대부분 이미 `ships_unmeasured` 라 독립 측정을 새로 찾아야만 칸이 바뀝니다.
- ④ 의 줄 안 구성 금액 미공시와 ⑤ 의 상업 관계 조건(수수료 분배 등)은 점수에 닿지 않는 것을 판단 문장이 밝힌 경우 다시 검색하지 않았습니다.

## 체크리스트 (맡은 번호와 결과·근거)

| 번호 | 결과 | 근거 |
| --- | --- | --- |
| Q05 | pass | 이해상충 표기는 지침에 따라 점검하지 않았습니다. 이번 발견은 근거 등급 문제가 아니라 원문에 있는 값을 없다고 적은 것입니다. |

## 다음 실행 과제

1. Alphabet 의 "products built on our gen AI models" 매출 배수가 저장된 실적 통화(`web:alphabet-earnings-q4-2025` 약 400%, `q1-2026` 약 800%)에 있습니다. 2026년 2·3분기 값은 찾지 못해 이번 ③ 클라우드의 단계 c 는 유지됩니다. 다음 실행에서 최근 분기 값을 먼저 찾습니다.
2. TSMC 성숙 공정 가격 인상(EV-tsmc-157, 다음 분기 약 10% 계획 보도)은 실행 뒤에 ① 가격 칸을 다시 봅니다.
3. 근거를 확정할 때 소송 주석의 항소 문장과 약정 표처럼 판단이 묻는 칸의 문장을 발췌에 함께 담습니다.

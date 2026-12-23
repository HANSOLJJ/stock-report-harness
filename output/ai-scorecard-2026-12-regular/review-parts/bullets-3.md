---
reviewer_agent: evidence-editor
session: bullets-3-regular-2026-12
reviewed_at: 2026-12-23
---
검토자: evidence-editor
결과: needs_fix

## 요약

openai 150줄, anthropic 131줄, spacex-xai 169줄, tesla 149줄, palantir 109줄, 합계 708줄의 올릴·내릴 근거를 근거 발췌와 대조했다.
점수·순위·체크리스트 판정을 바꾸는 발견은 없다.
문장 자체가 원문보다 앞서 나갔거나 틀린 발견이 16건이고, 모두 문장만 고치면 된다.
문장은 맞지만 발췌나 표지가 다 받치지 않는 발견 23건과 방향·형식 지적은 「다음 실행 과제」에 적었다.
줄 번호는 `.agents/plans/regular-2026-12/work/notes/lines/<회사>.md` 의 줄 번호다.

## 발견 (needs_fix)

아래 16건은 모두 점수 영향이 없다.

### openai

1. F4 D4 (16줄). 지금 문장은 "Stargate 부지의 하드웨어는 SoftBank 와 Oracle 이 소유한다." 이다. EV-openai-078 은 2025년 발표에 근거해 앞으로 소유할 것이라고 정리한 2차 자료라 계획을 현재 사실로 적었다. 고칠 문장은 "Epoch AI 는 2025년 발표를 바탕으로 Stargate 부지 가운데 Milam County 와 Ohio 의 하드웨어는 SoftBank 가, 나머지 부지의 하드웨어는 Oracle 이 소유하게 된다고 정리했다(2차 자료)." 이다.
2. F5 U13 (34줄). 지금 문장은 "법원은 2026-05-20 자문 배심의 평결(Musk 의 재판 청구가 시효로 막힘)을 채택했다." 이다. EV-openai-175 의 05-20 명령은 앞선 채택을 다시 확인한 것이다. 고칠 문장은 "법원은 Musk 의 재판 청구가 시효로 막혔다는 자문 배심의 평결을 채택했고 2026-05-20 명령에서 이를 다시 확인했다." 이다.
3. F5 D29 (65줄). 지금 문장은 "NVIDIA 10-K 는 OpenAI 와 투자·파트너십 계약을 맺는다는 보장이 없다고 적는다." 이다. 2026년 2월 시점의 문언이고 NVIDIA 는 그 뒤 $30B 를 투자했으므로(EV-nvidia-043, EV-openai-038) 현재형이면 틀린 상태를 말한다. 고칠 문장은 "NVIDIA 는 2026년 2월 10-K 에 OpenAI 와 투자·파트너십 계약을 맺는다는 보장이 없다고 적었다." 이다.
4. F7 U1 (80줄). 지금 문장은 "…유료 구독 1억 건 이상을 두어 매출이 많은 이용자에게 퍼져 있다(CFO 발언, 2차 보도)." 이다. 매출이 퍼져 있다는 것은 CFO 발언이 아니라 판정자의 해석이다. 고칠 문장은 "ChatGPT 는 주간 이용자 12억 명과 유료 구독 1억 건 이상을 둔다(CFO 발언, 2차 보도)." 이다.
5. F9 D3 (122줄). 지금 문장은 "2026년 3분기 영업손실은 $10.9B 로 2분기 $10.1B 보다 커졌다(2차 보도)." 이다. 같은 ⑨ 의 D 줄은 2분기 영업손실을 $12.3B(주식보상 포함, EV-openai-066)로 적어 서로 어긋나 읽힌다. EV-openai-191 의 $10.9B 와 $10.1B 는 조정 영업이익률 −109%·−150% 에 분기 매출을 곱한 값과 맞지만 기사는 손실의 기준을 적지 않았다. 고칠 문장은 "Dataconomy 는 영업손실이 2분기 $10.1B 에서 3분기 $10.9B 로 커졌다고 보도했고, 주식보상 포함 여부는 적지 않아 $12.3B 와 같은 기준으로 견주지 않는다(2차 보도)." 이다.

### anthropic

6. F4 D2 (15줄). "출하한 칩이 없다"는 EV-anthropic-024, -077 에 없는 추론이다. 고칠 문장은 "Anthropic 은 Claude 용 칩을 설계할 사내 팀을 꾸린다고 확인했으며, 출하한 칩은 확인하지 못했다." 이고, 뒷절은 판정 칸의 미확인으로 옮긴다.
7. F7 D3 (62줄). "조달 의존 고객이 사는 Claude 양이 늘고 있다"는 사용 비중에서 구매량을 추론한 결론이다. 고칠 문장은 "Grok Build 안에서 Grok 의 몫은 2026-08 약 39% 에서 11월 약 19% 로 내려갔고 개발자 대부분이 Claude 로 옮겼다는 보도가 있다(2차 보도)." 이다.
8. F8 D5 (77줄). "상대방의 중대한 위반 말고는 해지할 수 없다"는 Microsoft 약정에서 틀렸다. EV-anthropic-251 은 인도되지 않은 일부 트랜치의 트랜치별 해지도 예외로 둔다. 고칠 문장은 끝을 "…실제 사용량과 무관하게 내야 한다. 해지는 상대방의 중대한 위반 때만 되고, Microsoft 약정은 인도되지 않은 일부 트랜치를 트랜치 단위로 해지할 수도 있다." 로 바꾼다. Google·Amazon 의 해지 조건은 EV-anthropic-252, -254 의 문언을 따른다.
9. F8 D10 (82줄). EV-anthropic-231 은 "회사가 쓰는 칩"이 아니라 세계의 첨단 칩 생산 능력 대부분이 대만에 몰려 있다고 적는다. 고칠 문장은 "S-1 은 세계의 첨단 칩 생산 능력 대부분이 대만, 주로 TSMC 에 집중돼 있어 지진·태풍, 대만·중국 긴장, 전력·수도 중단, 무역 규제의 위험에 노출된다고 적는다." 이다.
10. F8 D11 (83줄). "금융이 무산돼"는 틀렸다. EV-anthropic-283 은 Anthropic 이 Nscale 에 2027-02 까지 조달을 마치라고 시한을 주었다고 적고, 저장 원문(futurism.com)은 자금 조달 문제로 공사가 멈췄다고 적는다. 고칠 문장은 "Nscale 의 웨스트버지니아 데이터센터는 건물 일부가 무너지고 자금 조달 문제로 공사가 멈췄으며 Anthropic 은 2027-02 까지 조달을 요구한다는 보도가 있어, 받기로 한 용량이 늦어지거나 사라질 수 있다(2차 보도)." 이다. 발췌에는 원문의 "Nscale was forced to shut down the construction due to financing problems" 를 더한다.
11. F9 U4 (91줄). EV-anthropic-242 의 순수입은 추정치인데 확정액처럼 적었다. 고칠 문장은 "424B4 는 공모와 동시 사모의 순수입을 약 $104.8B(초과배정 옵션을 전부 행사하면 약 $117.0B)로 추정한다." 이다.

### spacex-xai

12. F9 D3 (107줄). "회전여신 한도 $5,000M 에서 신용장 $1,470M 을 뺀 미인출 여신 $3,530M" 은 원문에 없는 차감이다. EV-spacex-xai-107 은 신용장이 제한 현금을 담보로 한다고 적고 여신 인출이 없다고 적으며, EV-spacex-xai-106 은 $5,000M 을 빌릴 수 있다고 적는다. 고칠 문장은 "완충을 보수적으로 잡은 $54,824M(2026-09-30 현금및현금성자산 $51,294M + 미인출 여신 하한 $3,530M, 하한은 판정에서 한도 $5,000M 에서 신용장 $1,470M 을 뺀 값)을 최근 1년 소진액 $39,198M 으로 나눈 런웨이는 1.40년이며, 한도 전액을 넣어도 1.44년이다(계산)." 이다. 게이트 3 은 −3.20 에서 −3.13 이 되고 최종 점수는 −11.68 을 반올림해 −12 로 같다. 관측 `spacex-xai.undrawn_credit.q3a` 의 값은 다음 실행에서 다시 본다.
13. F7 U2 (55줄)와 F8 D3 (84줄). "각 계약을 어느 쪽이든 90일 서면 통지로 해지할 수 있다"는 EV-spacex-xai-141 의 해지 불가 기간을 빠뜨렸다. 고칠 문장은 "2027년 1월과 3월에 끝나는 최초 해지 불가 기간 뒤에는 각 계약을 어느 쪽이든 90일 서면 통지로 해지할 수 있다고 공시한다." 를 각 줄의 해지 절에 넣는다. 두 판단의 판정 칸은 이 기간을 이미 반영했으므로 점수는 같다.
14. F7 D2 (68줄)와 F8 D3 (84줄), F1 ai D2 (192줄). "모든 용량이 인도되는 2026-12 뒤"는 예정을 확정으로 적었다. 원문은 인도를 2026년 12월로 예상한다고 적는다. 고칠 문구는 "모든 용량이 인도된 뒤(2026년 12월 예상)" 이다.

### palantir

15. F5 D9 (37줄)와 F1 commercial D4 (127줄). "시위했다"는 틀린 시제다. EV-palantir-094 는 2026-12-01 에 낸 12월 2일 시위 예고문이고 실제 개최를 적은 근거는 없다. 고칠 문장은 "HCA 소속 간호사들은 HCA 의 Palantir 계약 종료를 요구하는 시위를 2026-12-02 Tampa 에서 열겠다고 발표했다(간호사 노조 발표)." 이다.
16. F3 data_platform D4 (88줄). "Oracle 과 Microsoft 는 기업용 소프트웨어를 여러 해 계약으로 팔며 서로 직접 겨룬다." 는 EV-oracle-024 가 Oracle 의 여러 해 계약을 말하지 않는다. Palantir 와의 관계도 없어 내릴 근거로 읽히지 않는다. 고칠 문장은 "Oracle 은 Microsoft 등 대형 회사와 직접 겨룬다고 적고 Microsoft 는 여러 해 볼륨 라이선스 계약을 두어, 대형 소프트웨어 회사가 기존 기업 계약을 가진 시장에서 Palantir 가 경쟁한다." 이며, 뒷절이 근거에 없다고 보면 줄을 판정 칸으로 옮긴다.

## 본 범위

- 다섯 회사 파일의 올릴·내릴 근거 708줄을 모두 읽고 표지의 발췌와 대조했다.
- 의심이 간 사실은 저장 원문(`data/_web`, `data/_sec/docs`)에서 확인했다. 새로 받은 원문은 없고 접근이 막힌 것도 없다.
- 점수 영향은 SpaceX ⑨ 를 `score.py spacex-xai F9 --path` 의 계산 경로와 런웨이 구간 산식으로 확인했다. SpaceX ⑦·⑧ 과 OpenAI ⑧ 은 판단의 판정 칸이 해당 조건을 이미 반영하는지 확인했다.
- 다른 회사의 점수를 근거로 인용한 줄, 매수·매도 지시나 수익 보장 표현은 찾지 못했다.

## 체크리스트 (맡은 번호와 결과·근거)

맡은 Q 번호는 없다. 이 영역은 근거 줄과 발췌의 대응만 본다.

## 다음 실행 과제

### 발췌나 표지가 문장을 다 받치지 않는 줄 (점수 영향 없음, 23건)

- openai F4 D1. EV-openai-164 발췌에 직함이 없다. 원문 제목의 "OpenAI VP Hardware" 를 더한다.
- openai F5 D32, anthropic F5 D15. EV-alphabet-166 발췌에 "독립 검증 없는"과 "연방"이 없다. 원문의 "Stop the development and release of high-risk systems unless an unconflicted third-party verifies" 와 "filed in federal court in Rhode Island" 를 더한다. spacex F5 D11 도 같은 근거다.
- openai F8 D9. 약 $6,259억은 SB Energy 수주잔고의 절반 $2,195억을 하한으로 넣은 가정값인데 줄에 가정이 없다. "AWS $1,380억, Azure $2,500억, CoreWeave 최대 $184억, SB Energy 수주잔고 $4,390억의 절반을 더한 가정값(계산)"을 적는다. 배수는 SB Energy 몫을 빼도 3배를 넘어 점수는 같다.
- openai F8 D19. EV-oracle-109 발췌에 "OpenAI 용"과 "두 번째"가 없다. 원문의 "Oracle and OpenAI's Project Jupiter" 와 "its second delay" 를 더한다.
- anthropic F4 D3, F8 U5. EV-anthropic-186 발췌에 TPU 와 AMD GPU 가 없다. 원문의 "AWS Trainium, Google TPUs, NVIDIA GPUs, and AMD GPUs" 를 더한다.
- anthropic F5 U6, U8. 매입 완료는 EV-anthropic-244, -245 의 "will purchase" 가 아니라 8-K 가 받친다. EV-anthropic-240 표지를 더하고 그 발췌에 Item 3.02 의 인수자 목록을 넣는다.
- anthropic F8 D1, F9 D4. EV-anthropic-249 발췌에 "해지할 수 없는"이 없다. 원문 표 각주의 "our non-cancelable purchase commitments with a remaining term in excess of one year" 를 더한다.
- anthropic F9 U6. EV-anthropic-174 는 영업비용만 받친다. 매출과 견주므로 EV-anthropic-232 표지를 더한다.
- anthropic F2 model D1. EV-alphabet-172 발췌의 59 는 코딩 에이전트 지수 값이다. 원문 첫 부분의 "Gemini 4 Carbon scores 59 on Intelligence Index v5" 를 더한다.
- spacex F4 D6. EV-spacex-xai-075 발췌에 "subject to separate negotiations and agreements" 를 더한다.
- spacex F5 D4. EV-spacex-xai-087 발췌에 "first quarterly report" 문장을 더하고, 분기 점검을 받치지 못하면 그 절을 뺀다.
- spacex F5 D8. EV-spacex-xai-152 발췌에 자살 관련 질문에 답했다는 원고 주장 문장을 더한다.
- spacex F7 D6. 영업손익 네 값은 EV-anthropic-232 발췌에 없다. 표지를 EV-anthropic-293 으로 바꾼다.
- spacex F8 D7. EV-spacex-xai-105 발췌에 SI 인프라와 제3자 클라우드 용량을 적은 문장을 더한다.
- spacex F1 starlink_enterprise_government D2. EV-spacex-xai-147 발췌가 기사 제목뿐이라 5.7 의 본문 발췌 조건을 어긴다. 원문의 "LEO Operations: Delivered €70.9 million, reflecting a 30.1% increase year-over-year" 로 바꾼다.
- tesla F5 U2, U3. EV-tesla-143, -144 발췌에 "감독형(Assisted Driving)" 이름과 날짜를 적은 원문 문장을 더한다.
- tesla F7 D2. $2,865M 은 EV-tesla-115 발췌에 없다. 같은 주석 표의 "SpaceX equity investment (1) 2,865" 를 더하고 600자를 넘지 않게 각주를 줄인다.
- tesla F3 power D2. 3.4% 의 분모(에너지 매출 $12,771M = 12,270 + 501)가 EV-tesla-089 에 없다. EV-tesla-077 표지를 더한다.
- palantir F3 data_platform D3. EV-palantir-096 발췌에 "Unity Ontology" 가 없다. 원문의 "introducing Unity Ontology" 를 더한다.
- palantir F8 D8. 최근 1년 매출 $72.88억은 EV-palantir-083 에 없다. EV-palantir-085, EV-palantir-043 표지를 더한다.

### 방향 칸과 형식

- spacex F5 D16(Tesla 의 $2.00B 지분)은 그 사실만으로 점수를 내리지 않으므로 판정 칸으로 옮긴다.
- openai F6 D4(분기 매출 $1B 에서 월 $2B)는 성장을 보이는 값이라 내릴 칸보다 판정 칸의 분모 설명에 맞는다. F6 D3 의 매출 수준도 같다.
- anthropic F5 D4(임시 면제 권한 보도)는 그 사실만으로는 올릴 방향이다. 금지가 유지된다는 사실을 앞에 두거나 판정 칸으로 옮긴다. F9 D3(RPO $13.8B)도 계약된 매출이라 내릴 방향이 아니다.
- openai F4 D7, spacex F5 D3, F1 ai D6 처럼 방향이 분명하지 않은 줄은 판정 칸으로 옮긴다.
- spacex F5 U1~U9 와 F9 U1, palantir F5 D16 의 "전선으로 세지 않는다"처럼 결론을 적은 절은 판정 칸에 둔다.
- spacex F5 D2 의 60·90 근무일 요구에는 2025-12-05 날짜를 넣고, D3 의 조치 계획 수용과 함께 읽히게 한다. openai F7 U2 의 "2026년 말" 길 전망에는 발표 시점을 넣고, D11 의 $1.4조에는 2025년 11월을 넣는다.
- 계산값에 "(계산)"이 빠진 줄은 anthropic F3 U3·F8 U7, spacex F4 U1, palantir F4 U1 이다.
- openai F1 chatgpt_api D3 의 "가격으로 대응한다"는 기자의 해석이므로 CFO 발언과 나눠 적는다. openai F2·F3 의 "Plus·Pro 는 광고를 끌 수 있다"는 "Plus·Pro 에는 광고가 없다"(EV-openai-150)로 적는다.
- anthropic F7 D2 와 spacex F8 D16·D18 의 Grok 보도에는 "(2차 보도)"를 붙인다.
- spacex F5 D15 의 82% 성장은 기업용 AI 인프라 하나가 아니라 AI 솔루션·AI 인프라·핵심 GCP 가 함께 이끌었다고 EV-alphabet-011 을 따라 적는다.

---
area: rules
reviewer_agent: rules-consistency-reviewer (Claude Code 서브에이전트, 판단 세션과 별도 세션)
model: opus
session: claude-12q3-review-2026-12-16
reviewed_at: 2026-12-16
---

검토자: 규칙 일관성 리뷰어(opus, 판단 세션과 별도 세션). 갱신 범위 판단 전수, 같은 층 경쟁사 잣대 비교, 사건 교차표·미확인 방향표·근거 등급표를 봤다.
결과: needs_fix

## RESULT

needs_fix 다. 점수·순위나 체크리스트 판정을 바꾸는 발견이 둘이고 모두 Amazon 이다.

- R-1. Amazon ③ 클라우드 층은 Ergo 가 Bedrock 에 들었는지를 판단 문장 스스로 미확인이라 적으면서 별도 수익모델을 '회수 장치 있음'(4)으로 매겼다. 미확인을 가점 쪽으로 푼 것이라 Q13 이 fail 이다. Alphabet ③ 클라우드 층의 Gemma 도 같은 상태다. 점수 영향은 미확인(2.4)으로 고치면 두 회사 모두 없다(추정).
- R-2. Amazon ⑤ 는 3분기 신규 AWS 계약 상대인 Oracle 을 '조건이 공시되지 않은 판매'로 빼고 전선으로 세지 않았다. 같은 실행의 Oracle ⑤ 는 조건이 공시되지 않은 Google 의 신규 OCI 계약을, SpaceX ⑤ 는 Google 을 '구조형인지 미확인'인 전선으로 센다. 같은 자료 상태를 회사마다 다르게 읽어 Q03 이 fail 이다. 점수 영향은 Amazon ⑤ 11 → 10, 합계 25 → 24, 순위 4(공동) → 5(공동, Apple 과)다(추정).

그 밖의 갱신 범위 판단은 규칙 표와 맞다. 조정자가 맞춘 교차 사건 일곱 건(EU DMA, Qwen–Apple, OpenAI–SpaceX 새 계약과 TRG-112, Anthropic 상장과 동시 사모, Oracle GPU 클러스터 미갱신, 원격 접속 규칙·H200, 다중 모델 라우터)은 읽기가 갈리는 자리마다 관계의 종류로 이유를 적었고 자료 유무로 갈린 자리는 R-2 하나다. Microsoft 의 새 매출 줄 여덟 개와 ① 사업 여덟 개는 하나씩 맞물리고 지운 세 판단의 매출은 새 줄에 흡수됐다. 사용자 결정 대기 항목은 발견으로 올리지 않고 아래 표에 대기로 적었다.

검토 범위. `scope` 출력의 갱신 회사 열 곳(alphabet, amazon, apple, microsoft, nvidia, oracle, palantir, alibaba, tsmc, anthropic) 전 항목, 닿은 항목(meta ⑧, openai ⑤⑦, spacex-xai ①⑤⑦⑧), 선언 항목(spacex-xai ④)을 전부 열었다. 비교는 `results.json`·`judgments.json` 을 이전 실행 `ai-scorecard-2026-10-q3c` 와 스크립트로 나란히 놓고, 점수가 움직인 칸과 같은 층 경쟁사 칸의 재료를 판단 문장과 근거 발췌로 대조했다. 실행 폴더의 파일은 고치지 않았다.

## FINDINGS

### R-1. Amazon ③ 클라우드 층 별도 수익모델 — 회수 장치 미확인을 4 로 셈 (needs_fix, Q13)

- 회사·항목·판단 ID: Amazon ③, `amazon.F3.cloud`. 같은 상태로 Alphabet ③, `alphabet.F3.cloud`.
- 문제: 규칙 ③ 별도 수익모델의 4 는 '회수 구조와 장치가 있으나 회수 매출 미확인'이다. Amazon 판단은 전략을 "Ergo 를 무료로 공개하고 그 모델과 여러 회사 모델을 돌리는 Bedrock·연산 사용으로 거둔다"로 적고 4 를 줬지만, 같은 판단의 판정 칸이 "Ergo 가 Bedrock 에 들었는지는 확정 근거의 발췌에 없고… (미확인)"이라 적는다. 확정 근거 EV-amazon-133(About Amazon 2026-12-01)은 개방 가중치 공개와 자체 벤치마크만 담고, EV-amazon-122(8-K Ex.99.1)는 Bedrock 이 개방 가중치 모델을 판다는 일반 문장과 다른 회사 모델 목록뿐이라 Ergo 를 담지 않는다. 회수 장치가 이 무료 배포에 붙었는지가 미확인인데 '장치 있음'으로 둔 것은 미확인을 가점 쪽으로 푼 것이고, Q13('회수 장치 없는 무료 배포를 ③ 으로 세기')의 경계에 걸린다.
- 같은 층 대조: Microsoft 는 Phi-4 를 Azure AI Foundry 에 냈다는 확정 근거(EV-microsoft-106)가 있고, Alibaba 는 Qwen 을 Model Studio 로 판다는 근거(EV-alibaba-098 등)가 있어 장치가 확인된다. Alphabet 은 Gemma 4 의 Apache 2.0 공개(EV-alibaba-022)와 Vertex AI 가 "제3자·오픈 모델 200개 넘게"를 판다는 일반 문장(EV-alphabet-081)뿐이고, 확정 근거에서 Gemma 를 Vertex 에서 판다는 문장은 Amazon Bedrock 쪽(EV-amazon-024)에만 있다. Alphabet 도 Amazon 과 같은 상태다.
- 원문 위치: `judgments.json` 의 `amazon.F3.cloud` 판정 셋째 문장(별도 수익모델 문단), EV-amazon-133 locator 'About Amazon Ergo 소개 페이지 첫 문단·성능 문단', EV-amazon-122 locator '8-K Ex 99.1 — AWS 불릿'.
- 고칠 방향(판단 재료): 둘 가운데 하나다. (가) Ergo 가 Bedrock(또는 SageMaker)에서 팔린다는 원문(AWS 1차 발표·Bedrock 모델 목록)을, Alphabet 은 Gemma 가 Vertex AI Model Garden 에서 팔린다는 원문을 찾아 근거로 확정하면 4 가 선다. (나) 찾지 못하면 `revenue_model` 을 미확인으로 두어 2.4 를 받는다. 미확인을 '장치 없음'(2)으로 내리지도 않는다.
- 점수 영향(추정): (나)로 고치면 Amazon 클라우드 층 7 → 5.4, ③ 7.89 → 7.57 로 8 그대로다. Alphabet 클라우드 층 7 → 5.4, ③ 6.18 → 5.86 으로 6 그대로다. '장치 없음'(2)으로 내리면 Amazon ③ 이 7.49 로 7 이 되지만 이는 미확인을 감점 쪽으로 푼 값이라 권하지 않는다. 점수는 바뀌지 않아도 Q13 판정이 이 발견에 달려 needs_fix 로 둔다.

### R-2. Amazon ⑤ — 클라우드를 파는 신규 고객 Oracle 을 전선에서 뺌 (needs_fix, Q03)

- 회사·항목·판단 ID: Amazon ⑤, `amazon.F5`.
- 문제: Amazon ⑤ 판정 칸은 "3분기에 새로 맺은 Meta·NVIDIA·Salesforce·Oracle·Qualcomm 등의 AWS 계약은 조건이 공시되지 않은 판매라 세지 않는다"고 적는다(근거 EV-amazon-122 'Signed new AWS agreements with Meta, NVIDIA, OpenAI, Salesforce, Oracle, Qualcomm'). 이 가운데 Oracle 은 OCI 로 연산을 파는 클라우드 회사라, AWS 에서 사는 것의 대체품을 스스로 낸다. 같은 실행의 Oracle ⑤ 는 조건·금액이 공시되지 않은 Google 의 신규 OCI 계약(EV-meta-140 과 같은 8-K 문장)을 "Google 은 Google Cloud 로 같은 연산을 파는… 대체품을 스스로 낸다. 두 고객이 '주요 고객'인지는… 확정하지 못했다"며 `structural_unknown` 전선으로 세고, 그것이 SpaceX ⑤ 가 Google 을 세는 것과 같은 잣대라고 적는다. Amazon 도 고객별 매출을 공시하지 않아(⑧ 고객 축 미공시) Oracle 이 주요 고객인지 미확인이다. 자료 상태가 같은데 Oracle ⑤ 는 나쁜 쪽에서 40% 간 값을, Amazon ⑤ 는 전선 없음(좋은 쪽 끝)을 받아 미확인을 감점 완화 쪽으로 풀었다. 사건 교차표의 '자료 유무 차이'에 해당해 Q03 fail 이다.
- 남는 다른 상대: Meta·Salesforce·Qualcomm 은 클라우드 연산을 팔지 않는다. NVIDIA·OpenAI 는 ④ 보유표의 클라우드 칸이 없음이고 Oracle ⑤ 도 "OpenAI·NVIDIA·AMD 는 자체 클라우드를 팔지 않는다"고 읽는다. 그래서 이 잣대가 닿는 상대는 Oracle 하나다.
- 원문 위치: `amazon.F5` 판정 칸 '받은 투자와 조달은 세지 않는다…' 문단 넷째 문장, `oracle.F5` 판정 칸 '구조형인지 미확인인 전선은 둘이다' 문단.
- 고칠 방향(판단 재료): `amazon.F5.inputs.fronts` 에 'AWS 신규 고객 Oracle 의 OCI 연산 판매'(nature `structural_unknown`, status ongoing, 근거 EV-amazon-122)를 넣고 판정 칸에 Oracle ⑤ 와 같은 잣대라고 적는다. 계약이 연산 구매가 아니라는 원문(예를 들어 Oracle 이 AWS 에 파는 쪽이거나 마켓플레이스 판매 계약)을 찾으면 그 근거로 전선에서 뺄 수 있고, 그때는 그 이유를 판정 칸에 적는다. 계약 내용이 미확인이라는 사실만으로 빼지 않는다. Oracle 쪽에서 이 계약이 ⑧ 공급 축에 닿는지도 함께 적는다(Alphabet ⑧ 이 Oracle 을 공급자이자 경쟁자로 읽는 것과 같은 방향).
- 점수 영향(추정): 지금 H 는 비용형 −2, 구제 조치 진행 −2, 관할 셋(US·EU·UK) −2 로 −6 이다. 구조형 하나로 세면 −8 이라 `calc_qual._hostility` 대로 −8 + 0.4 × 2 = −7.2 다. ⑤ 는 12 + 5 − 7.2 = 9.8 로 11 → 10, 합계 25 → 24, 순위는 Microsoft 25 단독 4위 뒤로 Apple 과 24 공동 5위다(추정).

## 경쟁사 쌍 비교

점수가 다른 칸마다 이유를 한 줄로 적는다. 한 줄로 못 쓴 칸은 위 발견이다.

### 클라우드 (Alphabet · Microsoft · Amazon · Oracle, 참고 Alibaba · SpaceX)

| 회사 | ② 층 | ② 재료 | ③ 층 | ③ 재료(수익모델 / 모방 / 가속도) | ⑤ | ⑧ |
|---|---|---|---|---|---|---|
| Alphabet | 10 | Google Cloud 줄 2.03배 | 7 | Gemma 장치 4(R-1) / copied 0 / c 3 | 13 | −8 |
| Microsoft | 10 | Foundry 매출 3배 초과 | 7 | Phi-4·Foundry 장치 4 / copied 0 / c 3 | 11 | −12 |
| Amazon | 10 | AWS AI 연 환산 매출 2.0배(하한) | 7 | Ergo 장치 4(R-1) / copied 0 / c 3 | 11(R-2) | −8 |
| Oracle | 10 | 클라우드 인프라 줄 2.461배 | 3 | same 0 / copied 0 / c 3 | 7 | −12 |
| Alibaba | 10 | Model Studio 고객 8배 | 8.39 | Qwen·Model Studio 장치 4 / copied 0 / b 4.39 | 10 | −8 |
| SpaceX(범위 밖, 클라우드 층 이월) | 10 | SI 줄 19.56배 | 3 | same 0 / copied 0 / c 3 | 5 | −12 |

- ② 는 다섯 곳 모두 '두 배 이상'이다. 채택 지표로 AI 제품만의 배수를 공시한 회사는 그 값을, 없는 회사는 그 제품이 든 매출 줄을 쓴다는 한 잣대로 이어진다. 계약 금액·RPO·토큰 사용량을 채택 배수로 쓴 곳은 없다.
- ③ Oracle 3 과 나머지 7 의 차이는 Oracle 에 무료 배포 전략이 없어서다. Oracle 은 OCI Enterprise AI 의 다중 모델 판매만 있어 '같은 방식'(0)이다. 다른 네 곳은 개방 가중치 모델을 무료로 내고 자기 클라우드로 거두는 전략이 있다(R-1 은 그 장치의 확인 문제).
- ③ Alibaba 가 더 높은 것은 가속도 단계 b(AI 관련 제품 매출 배수, 연속 세 자릿수 성장)로 3 위를 받아서다. 나머지는 클라우드 전체 매출 대리 지표(단계 c, 최고 3)다.
- 모방자 수. Alphabet·Microsoft·Alibaba 판단의 모방자 목록에는 Amazon 이 없고 Amazon 판단은 Amazon 을 뺀 네 곳을 적는다. 모방자가 둘 이상이면 0 이라 점수는 같다(다음 실행 과제).
- 다중 모델 라우터 관점은 네 클라우드 모두 '같은 방식, 이미 따라 함'으로 읽어 값을 바꾸지 않았다(사용자 결정 대기 항목과 같은 해석).
- ⑤ Alphabet 13 은 Anthropic 지분·편입(13.4%)과 Apple 상업 동맹이, Oracle 7 은 구조형 미확인 전선 둘(xAI·Google)이 가른다. Amazon 은 R-2 를 고치면 10 이다.
- ⑧ Microsoft·Oracle −12 와 Alphabet·Amazon −8 의 차이는 약정 배수 칸(Oracle 4.49배, Microsoft 약정 축)과 공급 축이다. Amazon 약정 배수 0.34 → 0.53 은 9월 말 표에서 설비 취득 약정이 따로 나와 더한 결과이고 0.5 이상이라 −2 칸이다.

### 모델 (OpenAI · Anthropic · SpaceX-xAI)

| 회사 | ② 모델 | ③ 모델 | ⑤ | ⑦ | ⑧ |
|---|---|---|---|---|---|
| Anthropic | 15(도약 1위 6 + 적응 5 + MCP 4) | 0(same / copied / 가속도 비 0.836 → 0) | 11 | 0(small, no) | −16 |
| OpenAI(⑤⑦ 만 범위) | 12(2위권 4 + 적응 5 + API 규격 3) | 8.4 | 5 | −8(large, no) | −12 |
| SpaceX-xAI(①⑤⑦⑧ 범위) | 모델 층 무게 0 | — | 5 | −8(large, no) | −12 |

- ② 성능 도약. Anthropic 은 2026-12-15 Artificial Analysis 판에서 종합 지능·에이전트 실무 두 축 1위, Alphabet 은 코딩 한 축 1위라 2위권이다. 같은 날 판을 두 회사에 같이 댔다. OpenAI ② 는 범위 밖이라 2026-10-08 판에 머무는데 12-15 판에서도 종합 지수 2위(64)·코딩 3위라 2위권 칸이 같다(추정). 새 잣대가 아니라 새 자료라 `scope --add` 를 요구하지 않는다.
- ⑤ Cursor. OpenAI 는 2026-12-02 새 계약으로 Grok Build(옛 Cursor) 공급을 이어 가 TRG-112 조건대로 '구조형인지 미확인' 전선을 유지했다. Anthropic 은 424B4 가 2026년 1~9월 10% 초과 고객이 없다고 적어 공개 제출본으로 주요 고객이 아님을 확인했다. 갈림의 이유는 공시의 유무지만 이 읽기는 사용자 결정 대기 항목이라 발견으로 올리지 않는다.
- ⑦ OpenAI 와 SpaceX 는 서로를 조달 의존 고객으로 두어 둘 다 가로축 '큼'이다. SpaceX ⑤⑦ 은 OpenAI 모델 공급을 조달로, ⑧ 공급 축에서 −1 로 읽어 '공급자가 곧 경쟁자' 위험을 ⑧ 에만 둔다(Q21).
- ⑧ Anthropic 약정 배수 18.46 → 21.94 는 424B4 의 SpaceXAI 계약 최대 $120.5B 가 더해진 결과이고 20 이상이라 −4 칸이다. SpaceX ① 은 같은 계약을 올릴 근거(EV-spacex-xai-141), 90일 통지 해지를 내릴 근거(EV-spacex-xai-140)로 나눠 방향이 맞다.

### 칩·기기 (NVIDIA · TSMC · Apple · Alibaba)

- NVIDIA ③ 10 → 6.1 은 칩 설계 층 가속도 비 0.970 으로 곡선 값이 내려간 결과이고 재료 해석의 변화가 없다. TSMC ③ 3 은 파운드리 층 같은 방식·모방됨이라 변화 없음.
- 원격 접속 규칙·H200. NVIDIA 는 파는 시장이 막혀 ⑤ 비용형(구제 조치 진행), Alibaba 는 사 오는 공급이 막혀 ⑧ 지정학 −2 로 읽고 판정 칸에 관계의 종류를 적었다. Alibaba 의 1260H 등재는 ⑤ 비용형에만, 칩 금지는 ⑧ 지정학에만 둬 겹쳐 세지 않았다(Q01).
- Qwen–Apple. Alibaba ⑤ 는 Apple 을 상업 동맹(중국 승인 모델이 필요해 떠나기 어려움)으로, Apple ⑤ 는 Qwen 을 사 오는 조달로 읽는다. Alphabet–Apple Gemini 와 같은 방향의 관계 종류 차이다.
- Apple ① 웨어러블 B 0 과 Mac B 1.6. 웨어러블은 인상 뒤 첫 분기 매출 감소로 '올린 뒤 매출 감소'(0), Mac 은 인상 뒤 한 분기만 늘어 '2개 분기 모두 증가'(3)를 채우지 못해 미확인이다. 규칙 문언 그대로이고 두 미확인 모두 가점 쪽으로 풀지 않았다.
- Alibaba ① 클라우드 B 1.6 → 3 은 2026-04-18 가격 인상 뒤 6월·9월 두 분기 모두 1년 전보다 늘고 가른 설명이 없어 3 이다. 규칙 문언과 맞다.

### 광고 (Meta · Alphabet)

- Meta ③ 사용자 플랫폼 6.4(회수 장치 있음, CFO 가 광고 매출을 비서에 돌리지 않음)와 Alphabet 6(회수됨 6 + 가속도 0)의 차이는 Alphabet 의 회수 매출 확인과 Gemini 사용자 가속도 미확인 처리(사용자 결정 대기)다.
- Oracle 의 신규 OCI 계약 $42B 를 Meta ⑧ 은 공급자가 경쟁자가 아닌 관계로 −1 칸 유지, Alphabet ⑧ 은 공급자가 곧 경쟁자로 읽었다. 이유는 관계의 종류(사는 쪽이 공급자와 같은 시장에서 겨루는가)로 적혀 있다. Meta ⑧ 은 $42B 전부를 Meta 몫으로 더해도 약정 배수 3.53 으로 칸이 같음을 나쁜 쪽으로 시험했다.

## 사건 교차표

| 사건 | 회사·항목 | 읽은 성격 | 점수 방향 | 갈림의 이유 |
|---|---|---|---|---|
| EU DMA 클라우드 게이트키퍼 지정 | Amazon ⑤ | 비용형, 구제 조치 진행 아님, EU 관할 | 관할 셋(US·EU·UK) −2 에 기여 | — |
| 같은 사건 | Microsoft ⑤ | 비용형, 구제 조치 진행 아님, EU 관할 | 관할 셋(US·EU·이탈리아) | 같은 성격. 맞음 |
| Qwen 의 Apple Intelligence 탑재 | Alibaba ⑤ | 상업 동맹(Apple) | A + | 관계의 종류(파는 쪽) |
| 같은 사건 | Apple ⑤ | 조달 | 0 | 관계의 종류(사는 쪽). 맞음 |
| OpenAI–SpaceX 새 계약(Grok Build 공급 유지, 2026-12-02) | OpenAI ⑤ | Cursor 전선 구조형 미확인 유지 | H 유지 | TRG-112 조건대로 |
| 같은 사건 | OpenAI ⑦ | 조달 의존 고객 큼(미확인 → 나쁜 쪽) | 유지 | — |
| 같은 사건 | SpaceX ⑤⑦⑧ | ⑤ 조달, ⑦ 큼, ⑧ 공급 −1 | 유지 | 관계의 종류. 맞음 |
| Anthropic 상장·동시 사모 | Alphabet ⑤ | 지분·편입(13.4%) | A 유지 | — |
| 같은 사건 | Amazon ⑤ | 지분·편입(14.6%) | A 유지 | — |
| 같은 사건 | Microsoft ⑤ | 지분(Class N 약 $1.0B) | A + | — |
| 같은 사건 | NVIDIA ⑤ | 지분(약 $10.0B), 지분 칸 이미 포화 | 0 | 포화. 맞음 |
| 같은 사건 | TSMC ⑤ | 지분(약 $500M), 지분 칸 이미 둘 이상 | 0 | 포화. 맞음 |
| 같은 사건 | Anthropic ⑤⑦⑨ | 받은 투자는 이정표 조건부 출자 증거가 있는 Amazon·Google·AMD 만 지분 동맹, ⑦ 작음, ⑨ G4 계산 | ⑨ −16 → −15 | 받은 투자 규칙(rules.md 469행)대로 |
| Oracle GPU 클러스터 Microsoft 미갱신 | Oracle ⑤ | 끝난 관계라 전선 아님 | 0 | — |
| 같은 사건 | Oracle ⑧ | 약정 축 서술(재임대 수요), 칸은 배수로 | 0 | — |
| 같은 사건 | Microsoft ⑤⑧ | ⑤ 아님, ⑧ 약정 축의 재료 | 0 | Oracle 문장은 'Microsoft ⑧ 공급 축'으로 가리킴. 문장 어긋남(다음 실행 과제) |
| 원격 접속 규칙·H200 중국 출하 중단 | NVIDIA ⑤ | 비용형, 구제 조치 진행 | H 유지 | 관계의 종류(파는 쪽) |
| 같은 사건 | Alibaba ⑧ | 지정학 −2 | 유지 | 관계의 종류(사는 쪽). 맞음 |
| 다중 모델 라우터 | Microsoft·Alphabet·Amazon·Oracle ③ 클라우드 | 같은 방식·이미 따라 함 | 값 불변 | 같은 성격. 맞음 |
| Oracle 신규 OCI 계약 $42B(Google·Meta 등) | Oracle ⑤ | Google 구조형 미확인 전선 | H − | — |
| 같은 사건 | Alphabet ⑧ | 공급자가 곧 경쟁자 | ⑧ − | 관계의 종류 |
| 같은 사건 | Meta ⑧ | 공급자, 경쟁자 아님, −1 유지 | 0 | 관계의 종류 |
| 클라우드를 파는 회사가 고객으로 맺은 신규 계약 | Oracle ⑤(Google), SpaceX ⑤(Google) | 구조형 미확인 전선 | H − | — |
| 같은 성격의 사건 | Amazon ⑤(Oracle 의 신규 AWS 계약) | 조건 미공시 판매로 뺌 | 0 | **자료 상태가 같은데 다르게 읽음. R-2, Q03 fail** |

## 미확인 방향표

| 회사·항목 | 미확인인 것 | 처리 | 방향 판정 |
|---|---|---|---|
| Amazon ③ 클라우드 | Ergo 가 Bedrock 에 들었는가 | 회수 장치 있음(4) | 가점 쪽. R-1 |
| Alphabet ③ 클라우드 | Gemma 를 Vertex 에서 파는가(확정 근거 없음) | 회수 장치 있음(4) | 가점 쪽. R-1(점수 영향 없음) |
| Amazon ⑤ | Oracle 이 주요 고객인가, 계약이 연산 구매인가 | 전선에서 뺌 | 감점 완화 쪽. R-2 |
| Oracle ⑤ | xAI·Google 이 주요 고객인가 | 구조형 미확인 40% | 맞음 |
| SpaceX ⑤ | Google 이 주요 고객인가 | 구조형 미확인 40% | 맞음 |
| OpenAI ⑤ | Cursor 가 주요 고객인가 | 구조형 미확인 유지 | 맞음 |
| OpenAI ⑦ | 조달 의존 고객 비중 | 큼(나쁜 쪽) | 맞음 |
| Alphabet ③ 사용자 플랫폼 | Gemini 앱 10억 사용자의 정의 | 가속도 낮은 쪽 | 사용자 결정 대기 |
| Apple ① 웨어러블 | 매출 감소가 인상한 제품에서 났는가 | 0 유지 | 맞음 |
| Apple ① Mac | 인상 뒤 둘째 분기 | B 미확인 1.6 | 맞음 |
| Microsoft ① Industry solutions | 갱신률·가격 실측·대체 공급·시장 | 각 40% | 맞음 |
| Meta ⑧ | Oracle 계약 중 Meta 몫 | 전부 더해도 칸 같음을 시험 | 맞음 |
| Oracle ⑧ | 2026-11-30 약정 | 늘어난 매출로 나눠도 칸 같음을 시험 | 맞음 |
| Alibaba ⑧ 고객 축 | 10% 고객 문구 | 정책 기본값 | 맞음 |
| NVIDIA 국면 지표 | 공급자 지원 비중 정의 | 점수 밖 | 사용자 결정 대기 |
| Microsoft ④ | AI 무관 이익률(회사 전체 47.1%) | 회사 전체 값 | 사용자 결정 대기 |

## 근거 등급표

| 입력 | 회사 | 근거 등급 | 같은 입력에 같은 등급인가 |
|---|---|---|---|
| 고객 집중(⑤ 주요 고객, ⑧ 고객 축) | Anthropic | 424B4 공시 | 예 |
| 같은 입력 | NVIDIA | 10-K·10-Q 익명 고객 비중 | 예 |
| 같은 입력 | Oracle·Amazon·Alibaba·OpenAI | 미공시 → 미확인 | 예(R-2 는 미확인 처리 방향의 문제) |
| Oracle 신규 OCI 계약 | Oracle·Alphabet·Meta | Oracle 8-K Ex.99.1 | 예 |
| Amazon 신규 AWS 계약 | Amazon | Amazon 8-K Ex.99.1 | 예 |
| Anthropic 상장 지분 | Alphabet·Amazon·Microsoft·NVIDIA·TSMC·Anthropic | 424B4, TSMC 6-K | 예 |
| OpenAI–SpaceX 새 계약 | OpenAI(EV-openai-190)·SpaceX(EV-spacex-xai-142) | 2차 보도(Quartz), 1차 발표 미열람을 양쪽 모두 적음 | 예 |
| 원격 접속 규칙·H200 | NVIDIA·Alibaba | NVIDIA 10-Q, Alibaba 6-K | 예 |
| EU DMA 지정 | Amazon·Microsoft | 같은 근거 묶음(EV-amazon-128, EV-microsoft-127) | 예 |
| Oracle 클러스터 재임대 | Oracle·Microsoft | 회사 임원 발언 | 예 |
| 모델 성능(② 도약) | Alphabet·Anthropic | Artificial Analysis 2026-12-15 판 | 예. OpenAI 는 범위 밖이라 10-08 판 |
| 비상장 매출 | OpenAI(범위 밖 이월)·SpaceX(10-Q) | 등급을 적음 | 예 |

## Microsoft 매출 줄 ↔ ① 사업 대조

기간은 2025-10-01~2026-09-30 으로 여덟 줄이 같다.

| 매출 줄 | 금액($M) | 층 | ① 사업 |
|---|---|---|---|
| azure | 112,719 | cloud | server_cloud |
| m365_cloud | 104,383 | application | m365_commercial(소비자 Personal·Family 포함) |
| productivity_server_licensing | 37,014 | data_platform | productivity_server_licensing |
| search_advertising | 25,447 | user_platform | search_advertising(LinkedIn Marketing·Premium 포함) |
| xbox | 21,661 | user_platform | xbox |
| industry_solutions | 20,788 | application | dynamics(Dynamics·Power Platform·LinkedIn Talent·Sales) |
| windows_devices | 16,087 | user_platform | windows_devices |
| enterprise_partner_services | 8,346 | outside | enterprise_partner_services |

- 여덟 줄이 여덟 사업에 하나씩 맞물리고, 지운 `m365_consumer`·`linkedin`·`other` 의 매출은 m365_cloud·search_advertising·industry_solutions 에 들어갔다. 줄이 붙은 판매 층(cloud·application·data_platform·user_platform·outside)마다 ②③ 판단이 있다.
- Industry solutions ① 의 A 가 2 → 4 로 오른 것은 LinkedIn Talent·Sales 가 이 줄로 와서 '일부에 한정된 참여자 효과'(4)가 선 결과이고, 옛 LinkedIn 사업의 A 6(줄 전체)과 같은 근거를 좁혀 쓴 것이라 잣대가 같다.
- ② 10 → 9, ③ 8 → 7 은 새 데이터 플랫폼 층(무게 0.107, ② 4·③ 2.4)이 생긴 결과다. Productivity and server licensing 을 데이터 플랫폼 층에 둔 것은 사용자 결정 대기 항목이다.
- 사업 ID `dynamics`·`m365_commercial` 이 새 줄 이름과 다르다. 점수에는 닿지 않는다(다음 실행 과제).

## 사용자 결정 대기 (발견으로 올리지 않음)

- Microsoft FY2027 재편으로 국면 탭의 Microsoft 클라우드 이익률이 6월 분기에 멈춤.
- NVIDIA 공급자 지원 비중 정의의 한계.
- Alphabet ③ 'Gemini 앱 10억 사용자' 정의 미확인(낮은 쪽 6), Network ① B 가격 실측 0.
- Anthropic ⑨ G4 `coverage_comparable: yes`.
- Microsoft ④ 이익률(회사 전체 47.1%)과 Productivity and server licensing 의 데이터 플랫폼 층 배정.
- 다중 모델 라우터를 ③ 카운터 포지셔닝으로 읽는 해석.
- ⑤⑦ Cursor 읽기(Anthropic 은 공개 제출본으로 구조형 아님, OpenAI 는 미확인), ③ 가속도 미확인 처리.

## CHECKLIST

| Q | 결과 | 근거 |
|---|---|---|
| Q01 | pass | Alibaba 칩 금지는 ⑧ 지정학, 1260H 는 ⑤ 에만 둔다. NVIDIA 수출 통제는 ⑤ 비용형이고 ⑧ 지정학 칸은 대만 공급이 정한다. SpaceX 는 OpenAI 공급 위험을 ⑧ 에만 둔다. |
| Q02 | pass | ① D·E 는 회사 몫 시장 자료만 쓰고 줄이 시장보다 넓으면 50% 반영했다. 시장 전체 성장률을 ① 에 넣은 곳이 없다. |
| Q03 | fail | R-2. Amazon ⑤ 가 클라우드를 파는 신규 고객 Oracle 을 Oracle ⑤·SpaceX ⑤ 와 다른 잣대로 뺐다. 그 밖의 쌍 비교는 위 표대로 이유가 선다. |
| Q04 | not_applicable | ⑥ 밸류에이션은 재무 계산 영역에서 본다. 이 영역에서 시총 크기를 판단 재료로 쓴 문장은 찾지 못했다. |
| Q05 | pass | 이해당사자 출처를 1차 근거로 쓴 자리는 등급을 적었다(벤더 자체 벤치마크는 성능 판정에 쓰지 않음). 표기 누락은 fail 사유로 삼지 않는다. |
| Q06 | pass | Bedrock 토큰 17배는 사용량이라 채택 배수에서 뺐고, 토큰 처리량은 모델 층 가속도로만 썼다. |
| Q07 | pass | 모델을 안 만든 것을 ③ 으로 센 곳이 없다. Oracle ③ 클라우드는 same 0 이다. |
| Q08 | pass | ⑤ 는 전선의 성격(비용형·구조형·미확인)으로 세고 수로 세지 않았다. |
| Q09 | pass | Ergo·Gemma 의 회수 매출, Alibaba 클라우드 성장 목표, Oracle 선지급 계획은 점수에 넣지 않았다. |
| Q10 | pass | ③ 가속도는 두 기간 배수의 비로 쟀다. 누적 성과를 가속도로 쓴 곳이 없다. |
| Q11 | not_applicable | ⑨ 게이트 계산은 재무 계산 영역에서 본다. 규칙상 Anthropic 은 손실 곡선 뒤 G4 를 계산했고 실격으로 쓰지 않았다. |
| Q12 | pass | 모방 불가능성 8 없이 층 16점 이상을 받은 곳이 없다. 최고 ③ 층은 Microsoft 응용 10. |
| Q13 | fail | R-1. Amazon ③ 클라우드(와 같은 상태의 Alphabet)가 회수 장치가 미확인인 무료 배포를 '장치 있음'으로 셌다. |
| Q14 | pass | 문 닫힘 증거(`door_closed_at`)를 받은 층이 없다. |
| Q15 | pass | 파생모델 수·개발자 수를 ⑤ 동맹으로 센 곳이 없다. Bedrock 의 다른 제공사 모델은 떠날 수 있어 동맹에서 뺐다. |
| Q16 | pass | Microsoft 여덟 줄과 여덟 사업이 맞물리고, 각 판매 층에 ②③ 이 있다. Apple 웨어러블을 iPhone 묶음에 넣지 않은 이유가 적혀 있다. |
| Q17 | pass | 표준 선점 0 인 층도 성능 도약·적응 경로를 함께 봤다. |
| Q18 | pass | 관계사(Ant Group 등)를 독립 동맹으로 센 곳이 없다. |
| Q19 | pass | Anthropic 이 받은 투자는 이정표 조건부 추가 출자 약정이 있는 상대만 지분 동맹으로 셌다. NVIDIA·TSMC·Microsoft 의 Anthropic 출자는 출자한 쪽에서만 센다. |
| Q20 | pass | Apple 의 Qwen·Gemini, Oracle 의 Gemini·Grok 탑재, Amazon 의 NVIDIA GPU 구매는 조달로 뺐다. |
| Q21 | pass | 상대가 떠날 수 있나(⑤)와 내가 떠날 수 있나(⑧)를 나눴다. Oracle 신규 OCI 계약은 Oracle ⑤ 와 Alphabet·Meta ⑧ 에서 서로 다른 속성으로 읽었다. |
| Q22 | pass | 지분 평가이익을 ⑦ 에 넣은 곳이 없다. ⑦ 은 열네 곳 모두 조달 의존 비중과 내 돈의 회귀 두 칸으로만 정했다. |
| Q23 | pass | Coding Agent Index 는 회사별 에이전트 제품(벤더 하네스)끼리 견주는 표이고 Alphabet·Anthropic 에 같은 표를 댔다. |
| Q24 | pass | 끝난 사건(Oracle 개인정보 합의 지급, Microsoft 클러스터 미갱신, VA 청문)을 전선으로 세지 않았고, MCP 는 2년 안 새 지원 날짜로 셌다. |
| Q25 | pass | 모델 순위를 클라우드·사용자 플랫폼 층의 성능 도약으로 옮기지 않았다. 무료 모델 전략은 돈을 거두는 클라우드 층에서 셌고, 매출 줄 없는 개발 플랫폼 규격은 무게 0 층에 둔다. |

## 다음 실행 과제

점수·순위·체크리스트 판정에 닿지 않는 지적이다.

- Alphabet·Microsoft·Alibaba ③ 클라우드 층의 모방자 목록에 Amazon(Ergo)을 넣어 네 판단의 목록을 맞춘다. 모방자가 둘 이상이라 점수는 같다.
- Oracle ⑤·⑧ 판정 칸은 Microsoft 클러스터 미갱신을 'Microsoft ⑧ 공급 축에서 읽는다'고 쓰지만 Microsoft ⑤·⑧ 은 이를 약정 축 재료로 다룬다. 한쪽 문장을 실제 칸에 맞춘다.
- Oracle ① OCI 전환비용 '계약 기간 동안만 묶임'(2)은 Microsoft 가 계약 끝에 떠난 사례와 맞는 칸이다. 이탈이 여러 고객으로 관측되면 0 칸을 다시 본다.
- Microsoft ② 데이터 플랫폼 층의 올릴 근거 줄이 Fabric(클라우드 층에서 센 제품)을 가리킨다. 문장 정리.
- Microsoft ① 사업 ID `dynamics`·`m365_commercial` 이 새 매출 줄 이름(Industry solutions, Microsoft 365 Cloud)과 다르다. 다음 정기 실행에서 ID 를 줄 이름에 맞출지 정한다.
- Apple ① 가격 실측은 감소를 인상 뒤 한 분기로, 증가를 두 분기로 판정해 비대칭으로 읽힌다. 규칙 문언대로지만 다음 정기 실행 때 규칙에 '감소도 2개 분기'인지 한 줄로 밝힌다.
- 범위 밖 OpenAI·Meta ② 성능 도약은 2026-10-08 판에 머문다. 2026-12-15 판으로도 칸이 같지만(추정) 다음 정기 실행에서 같은 날 판으로 다시 댄다.

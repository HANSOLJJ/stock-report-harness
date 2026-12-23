---
reviewer_agent: evidence-editor
session: bullets-1-regular-2026-12
reviewed_at: 2026-12-23
---
검토자: evidence-editor
결과: needs_fix

## 요약

alphabet 276줄, meta 163줄, apple 171줄, nvidia 155줄, 모두 765줄을 근거 발췌와 대조했다. 표본 추출은 하지 않았다.

발견은 46건이다. 문장이 틀렸거나 잘못 읽히는 것이 9건(가), 문장의 사실이 표지가 가리키는 발췌에 없는 것이 37건(나)이다. 점수·순위를 바꾸는 발견은 0건이다. 알파벳 ⑨ 는 계산 경로가 FCF 마진이라 가, 1번의 금액을 읽지 않고, 나머지는 판정 입력값을 바꾸지 않는다.

줄 번호는 `.agents/plans/regular-2026-12/work/notes/lines/<회사>.md` 의 줄 번호이고 U·D 번호는 그 파일의 항목별 번호다.

## 발견 (needs_fix)

### 가. 틀렸거나 잘못 읽히는 문장 (점수 무영향)

### 가-1. alphabet · F9 · U3 (줄 129)

- 지금 문장. 2026-06 보통주 공모와 Berkshire Hathaway 계열사 사모로 순수입 $19.0B 를 모았다. [EV-alphabet-144]
- 틀린 이유. $19.0B 는 의무전환우선주 순수입 하나다. 10-Q 는 공모 순수입 $20.5B, Berkshire Hathaway 계열사 사모 $10.0B, 의무전환우선주 순수입 $19.0B 를 따로 적는다. 발췌가 두 절을 …로 이어 붙여 이 혼동이 생겼다.
- 고칠 문장. 2026-06 보통주 공모 순수입 $20.5B, Berkshire Hathaway 계열사 사모 $10.0B, 의무전환우선주 순수입 $19.0B 를 모았다. [EV-alphabet-144]
- 발췌 추가. "The net proceeds received by the company were $20.5 billion from the public offering and $10.0 billion from the private placement" 와 의무전환우선주 "Aggregate net proceeds were $19.0 billion"

### 가-2. alphabet · F5 · U2 (줄 33)

- 지금 문장. Google 은 2026-03 맺은 Anthropic 출자 약정(한도 $30.0B, 2030-12-31 까지) 아래 2026-05 Series H 우선주에 $10.0B 를 넣어 잔액이 $20.0B 다(Anthropic S-1). [EV-alphabet-127]
- 틀린 이유. 잔액 $20.0B 는 낡은 값이다. 424B4 는 2026-11-20 동시 사모의 옵션 행사가 종결되면 잔액이 $20.0B 에서 $10.0B 로 준다고 적는다. 같은 구역 U3 과 어긋난다.
- 고칠 문장. Google 은 2026-03 맺은 Anthropic 출자 약정(한도 $30.0B, 2030-12-31 까지) 아래 2026-05 Series H 우선주에 $10.0B 를 넣었고, 2026-11-20 사모 $10.0B 뒤 남은 출자 한도는 $10.0B 다. 표지에 [EV-alphabet-156] 을 더한다.
- 발췌 추가. "The exercise of the option will reduce the remaining amount available for issuance under the Google 2026 NPA from $20.0 billion to $10.0 billion upon the closing of the concurrent private placement."

### 가-3. alphabet · F1 consumer_subscriptions · D1 (줄 313)

- 지금 문장. 회사는 소비자 AI 요금제의 가입자 수나 매출을 따로 내지 않는다. [EV-alphabet-089]
- 틀린 이유. 발췌에 이 진술이 없고 근거 메모는 확인하지 못했다는 뜻이다. 미확인을 발행사 비공시처럼 적었고, 미확인을 방향 칸에 두었다(guide 5.6).
- 고칠 문장. 내릴 근거에서 빼고 판정 칸에 "소비자 AI 요금제의 가입자 수·매출은 확인하지 못했다(미확인)" 로 쓴다.

### 가-4. alphabet · F5 · D20 (줄 76)

- 지금 문장. FTC 는 Google 이 Gemini 를 13세 미만에게 기본으로 켠 건에 $1B 벌금과 행위 명령안을 연방법원에 냈다. [EV-alphabet-165]
- 틀린 이유. Google 이 $1B 를 내기로 한 합의라는 사실이 빠져, 부과가 확정 전 일방 청구인 것처럼 읽힌다. 판정 칸은 합의라고 적는다.
- 고칠 문장. FTC 는 Google 이 Gemini 를 13세 미만에게 기본으로 켠 건에 Google 이 $1B 벌금을 내는 합의(행위 명령안 포함)를 연방법원에 냈다(법원 승인 전). [EV-alphabet-165]
- 발췌 추가. "Google will pay a record $1 billion to settle Federal Trade Commission charges"

### 가-5. meta · F7 · U5 (줄 74)

- 지금 문장. Meta 는 2026-07 텍사스 데이터센터 캠퍼스를 함께 개발하는 합작을 세워 지분 20% 를 갖고, 합작에 대한 임대 약정 $18.48B 와 잔존가치 보증 최대 $41.49B 는 지급 가능성이 높지 않아 부채로 잡지 않았다. [EV-meta-112]
- 틀린 이유. 10-Q 표의 임대 약정 $18.48B·보증 $41.49B 는 루이지애나와 텍사스 두 합작의 합계다. 텍사스 합작 하나의 값으로 읽힌다. 또 "지급 가능성이 높지 않다" 는 보증에만 해당한다.
- 고칠 문장. Meta 는 2026-07 텍사스 데이터센터 합작을 세워 지분 20% 를 갖는다. 2026-09-30 루이지애나·텍사스 두 합작 합계 임대 약정은 $18.48B, 잔존가치 보증 최대액은 $41.49B 이고, 보증은 지급 가능성이 높지 않아 부채로 잡지 않았다. [EV-meta-112]
- 발췌 추가. "the following table summarizes our maximum exposure to loss in the unconsolidated data center ventures" 와 두 합작(Louisiana, Texas)을 밝히는 문장. 근거 제목의 "텍사스" 도 두 합작으로 고친다.

### 가-6. meta · F1 other_revenue · D3 (줄 181)

- 지금 문장. 기업용 메시지 채널 RCS for Business 는 미국·영국·독일을 비롯한 11개국 브랜드가 쓸 수 있게 팔리고 있다. [EV-meta-154]
- 틀린 이유. 발췌의 11개국은 Klaviyo 서비스의 제공 범위이지 Google RCS for Business 전체의 판매 범위가 아니다.
- 고칠 문장. 기업용 메시지 채널 RCS for Business 는 Klaviyo 를 통해 미국·영국·독일을 비롯한 11개국에 보내는 브랜드가 쓸 수 있다. [EV-meta-154]

### 가-7. apple · F8 · D5 (줄 68)

- 지금 문장. 첨단 공정의 다른 파운드리는 아직 대량 공급 단계가 아니다. Samsung 2나노 수율은 약 60% 수준으로 보도됐고 Intel 의 외부 고객용 18A-P 는 2026년 6월 위험 생산에 들어갔다. [EV-tsmc-032, EV-tsmc-072]
- 틀린 이유. "다른 파운드리는 아직 대량 공급 단계가 아니다" 는 근거에 없는 결론이다. EV-tsmc-072 는 Intel 18A 가 자사 제품용 대량 생산 중이라고 적고, 위험 생산은 외부용 18A-P 만이다. Samsung 근거는 수율뿐이다.
- 고칠 문장. Samsung 2나노 수율은 약 60% 수준으로 보도됐고, Intel 의 외부 고객용 18A-P 는 2026년 6월 위험 생산에 들어갔다. 표지는 그대로 둔다. 결론은 판정 칸에 "다른 파운드리가 첨단 공정을 외부에 대량 공급한다는 근거는 확인하지 못했다" 로 둔다. nvidia ⑧ 공급 축 note 의 같은 문장도 함께 고친다.

### 가-8. nvidia · F4 · D4 (줄 16)

- 지금 문장. AI 클라우드 약정은 AI 클라우드가 NVIDIA 장비를 사는 대신 NVIDIA 가 용량을 되사는 약정이고, 연산 인프라를 빌려주는 NVIDIA 의 매출은 없다. [EV-nvidia-087]
- 틀린 이유. "연산 인프라를 빌려주는 NVIDIA 의 매출은 없다" 는 EV-nvidia-087 발췌에 없고, EV-nvidia-088 발췌는 조건을 채우면 수익 배분이 매출이 될 수 있다고 적는다. 추론을 사실로 적었다.
- 고칠 문장. AI 클라우드 약정은 AI 클라우드가 NVIDIA 장비를 사고 NVIDIA 가 클라우드 서비스를 사기로 약정하는 구조다. [EV-nvidia-087] 뒷부분은 판정 칸으로 옮긴다.

### 가-9. nvidia · F5 · U1 (줄 23)

- 지금 문장. NVIDIA 는 2026-01 NVIDIA 기술로 데이터센터를 짓는 거래와 함께 CoreWeave 에 $2B 를, AI 인프라 배치·추론·AI 공장 설계 계약과 함께 Nebius 에 $2B 를 넣었다. [EV-nvidia-045]
- 틀린 이유. 근거 기사는 CoreWeave 투자만 1월로 적고 Nebius 투자에는 날짜를 적지 않는다. 지금 문장은 두 건 모두 2026-01 로 읽힌다.
- 고칠 문장. NVIDIA 는 2026-01 CoreWeave 에 NVIDIA 기술로 데이터센터를 짓는 거래와 함께 $2B 를 넣었다. Nebius 에도 AI 인프라 배치·추론·AI 공장 설계 계약과 함께 $2B 를 넣었다. [EV-nvidia-045]

### 나. 발췌에 없는 사실 (점수 무영향, guide 5.7)

문장은 그대로 두고 발췌(600자 이내)나 표지를 고친다. 원문을 다시 열어 확인하지 못한 문구는 반영할 때 원문과 대조한다.

| 번호 | 회사·항목·줄 | 지금 문장 | 틀린 이유 | 고칠 내용 |
|---|---|---|---|---|
| 나-1 | alphabet F5 U3 (줄 34) | Google 은 2026-11-20 Anthropic 상장과 동시에 열린 사모에서 Class N 보통주 120,481,927 주를 약 $10.0B 에 사 출자 약정의 옵션을 전부 행사했고, 이 매입은 출자 약정의 남은 한도를 줄인다. [EV-alphabet-156, EV-anthropic-246] | 날짜 2026-11-20 이 156·246 발췌에 없다 | EV-anthropic-240 원문 "On November 20, 2026, immediately subsequent to the closing of the IPO, the Company completed the private placement". F7 D5 도 같다 |
| 나-2 | alphabet F5 D22 (줄 78) | 한국 방송미디어통신위원회는 Google 에 과징금 429억 원을 매기고 외부 결제 링크 허용과 수수료 구조 변경을 명령 수령 뒤 3개월 안에 이행하게 했다. [EV-alphabet-180, EV-alphabet-181] | 429억 원이 180·181 발췌에 없다 | 181 에 "fines of 42.9 billion won on Google" |
| 나-3 | alphabet F5 D23 (줄 79) | Google 은 한국 명령을 따르겠다며 2026-12-31 부터 Google Play 의 외부 링크 결제를 허용하고 수수료 구조를 바꿀 계획이다(계획). [EV-alphabet-182] | 따르겠다는 말이 182 발췌에 없다 | 182 에 "will faithfully comply with the ... corrective order" |
| 나-4 | alphabet F7 D3 (줄 90) | Anthropic 은 2028~2031 에 Google 을 포함한 TPU 공급자에게서 추산 $125.0B~$150.0B 의 추가 TPU 컴퓨트를 사기로 약정했다(Anthropic 424B4). [EV-anthropic-253] | $125.0B~$150.0B 가 EV-anthropic-253 발췌에서 잘렸다 | "approximately $125.0 billion to $150.0 billion" |
| 나-5 | alphabet F7 D7 (줄 94) | Anthropic 의 2026년 상반기 재무활동 현금흐름 $1,107.74억은 거의 전부 우선주 발행 순수입 $1,104.32억에서 왔다(Anthropic S-1). [EV-anthropic-191] | $1,107.74억이 191 발췌에 없다($110.8B 만 있다) | 현금흐름표 "Financing activities ... 110,774" |
| 나-6 | alphabet F7 D12 (줄 99) | Anthropic 의 최근 1년(2025-10-01~2026-09-30) 영업손익은 분기 값 −$2,836M·−$1,667M·+$974M·−$567M 을 더한 −$4,096M 이다(계산, Anthropic 424B4 분기 손익표). [EV-anthropic-232] | 영업손익 분기 값이 232 발췌에서 잘렸다(424B4 원문에서 네 값을 확인했다) | "Operating income (loss) (935) (1,200) (3,089) (2,836) (1,667) 974 (567)" |
| 나-7 | alphabet F2 model U3 (줄 182) | Gemini 4 Carbon 은 2026-10-28 종합 지수 v5 에서 59 로 1위였다. [EV-alphabet-172] | 종합 지수 v5 59 1위가 172 발췌에 없다(코딩 지수만 있다) | "Gemini 4 Carbon is the new #1 on the Artificial Analysis Intelligence Index v5 ... scores 59" |
| 나-8 | alphabet F3 user_platform U6 (줄 199) | Google 은 2026년 12월 Gmail·캘린더·사진과 묶인 소비자용 Gemini 에이전트를 미국·캐나다·호주·한국에 사용 한도 안에서 무료로 냈다. [EV-alphabet-164] | Gmail·캘린더·사진이 164 발췌에 없다 | "tightly integrated with Google services including Gmail, Google Calendar, Google Photos" |
| 나-9 | alphabet F3 cloud U6 (줄 218) | Google Cloud 는 Gemma 4 26B 를 관리형 서비스로 100만 토큰당 입력 $0.15·출력 $0.60 에 팔고, 고객이 Vertex AI 에서 연산 자원을 사서 직접 배포하게도 한다. [EV-alphabet-169, EV-alphabet-170] | "100만 토큰당" 단위가 169 발췌에 없다(apple·nvidia 의 같은 인용도 해당) | 요금표 열 머리글 "Price (/1M tokens)" |
| 나-10 | alphabet F8 U5 (줄 107) | Antigravity 는 같은 추론 모델 선택 목록에 Gemini 모델을 함께 싣고 사용자가 메뉴에서 고르게 한다. [EV-alphabet-121] | Gemini 모델이 121 발췌에 없다(Claude 줄만 있다) | 표지에 [EV-alphabet-120] 을 더한다 |
| 나-11 | apple F5 D16 (줄 47) | 중국 Apple Intelligence 의 Qwen 은 기본 꺼짐이라 설정에서 켜고 로그인해야 하며 복잡한 요청은 독립 Qwen 앱으로 보낸다(2차 보도). [EV-apple-128, EV-alibaba-164] | "복잡한 요청은 독립 Qwen 앱" 이 128 발췌에 없다 | 128 에 "For more complex requests ... users are redirected to the standalone Qwen app." |
| 나-12 | apple F7 U2 (줄 54) | 2026-09-26 매출채권의 10% 이상을 차지한 고객은 한 곳(13%)이고 이동통신사 합계는 33% 다. [EV-apple-108] | 33% 가 108 발췌에 없다(10-K 주석에서 확인했다). F8 D17 도 같다 | "third-party cellular network carriers accounted for 33% ... of total trade receivables" |
| 나-13 | apple F4 D6 (줄 20) | Siri AI 와 Apple Intelligence 는 지원 기기에서 무료이고, 돈을 받는 것은 서버 모델 기능의 한도를 늘릴 때다. [EV-apple-132] | "무료" 가 132 발췌에 없다 | "available for free for users with a supported device" |
| 나-14 | apple F8 U4 (줄 61) | Apple Intelligence 서버 기능은 하루 한도까지 무료이고 200GB 이상 유료 iCloud+ 요금제가 한도를 늘려 준다. [EV-apple-132, EV-apple-037] | "200GB 이상" 이 132·037 발췌에 없다. F1 iphone_services U14 도 같다 | "upgrade to an iCloud+ plan with at least 200 GB of storage" |
| 나-15 | apple F8 D7 (줄 70) | 10-K 는 첨단 반도체·메모리·저장장치의 수급 불균형으로 공급 제약과 비용 상승을 겪고 메모리·저장장치 추세가 심해질 것으로 본다. [EV-apple-107] | 공급 제약 문장이 107 발췌에 없다 | "supply constraints ... industry supply-demand imbalances ... advanced semiconductors, storage (NAND) and memory (DRAM)" |
| 나-16 | apple F8 D19 (줄 82) | Apple 은 자체 셀룰러 모뎀용 메모리를 Micron 의 미국 공장에서 사는 약 $8.5B 약정을 발표했고 생산은 2028년에 시작될 예정이다. [EV-apple-130] | "셀룰러 모뎀용" 이 130 발췌에 없다 | "memory for Apple cellular modems" |
| 나-17 | apple F9 D2 (줄 90) | Apple 은 2026-11-09 만기 2028~2036년 선순위 사채 합계 $7.5B 를 발행했다. [EV-apple-115] | 만기 범위(2036)와 합계가 115 발췌에서 잘렸다(8-K 의 종류별 금액 합 $7.5B 를 확인했다) | 2031·2033·2036년 만기 종류의 금액 나열. 문장에 "(계산)" 을 붙인다 |
| 나-18 | apple F2 device D4 (줄 102) | Apple 은 Apple Watch 의 Siri Recap·Live Rewind 기능을 개인정보 논란으로 무기한 연기했다(보도). [EV-apple-126] | "Siri Recap·Live Rewind" 가 126 발췌에 없다. F3 device D5, F1 wearables D4 도 같다 | 원문 "The capabilities — called Siri Recap and Live Rewind —" |
| 나-19 | apple F3 user_platform U6 (줄 131) | 제3자 앱이 쓰는 Private Cloud Compute 모델을 포함해 서버 모델의 사용 한도를 늘리려면 iOS 27.3 부터 조건에 맞는 유료 iCloud+ 요금제가 필요하다. [EV-apple-132] | "제3자 앱이 쓰는 PCC 모델 포함" 이 132 발췌에 없다 | 표지에 [EV-apple-051] 을 더한다 |
| 나-20 | meta F8 D1 (줄 82) | 2026-09-30 개시 전 리스는 약 $3,557.3억이고 2026년 남은 기간부터 2036년까지 개시한다. [EV-meta-111] | 2026~2036년 개시가 111 발췌에서 …로 잘렸다 | "which will commence during the remainder of 2026 through 2036" |
| 나-21 | meta F3 device D1 (줄 147) | 2026년 2분기 XR 헤드셋·안경 출하에서 RayNeo·Alibaba·XREAL·Xiaomi 가 Meta 다음으로 기기를 판다(IDC 블로그 글). [EV-meta-101] | "2026년 2분기" 가 101 발췌에 없다. F1 reality_labs D2 도 같다 | IDC 원문 "Global shipments of XR headsets and glasses rose 35.3% year over year in the second quarter of 2026" |
| 나-22 | meta F8 D11 (줄 92) | Google TPU 는 TSMC N3P 공정으로 만들고 Broadcom 위탁 웨이퍼의 약 95% 를 TSMC 가 만든다. [EV-tsmc-033, EV-anthropic-126] | Ironwood 를 가리키는 이름이 EV-tsmc-033 발췌에 없어 대상이 TPU 인지 확인되지 않는다 | 원문의 "named Ironwood" 문장 |
| 나-23 | meta F4 U21 (줄 26) | 2025-09-30 미국에서 판매를 시작한 Meta Ray-Ban Display 의 Meta Neural Band 는 근전도 신호를 기기 안의 기계학습으로 처리하고 명령만 안경에 보낸다(회사 1차 발표). [EV-meta-104] | 판매 시작일 2025-09-30 이 104 발췌와 저장한 Meta 글에 없다. 근거 날짜는 09-17 인데 발췌는 "today" 다 | 원문에서 날짜를 확인하지 못했다. 문장에서 "2025-09-30" 을 빼거나 날짜가 있는 원문을 더한다 |
| 나-24 | nvidia F7 U1 (줄 57) | 2027 회계연도 3분기 매출 $115,844M 가운데 하이퍼스케일이 $60,136M, Edge Computing 이 $8,234M 이다. [EV-nvidia-134] | 백만 달러 단위 값이 134 발췌에 없다. F7 D1, F9 U1, F1 data_center U4, F4 U1·D1, F3 chip_design D1 도 같은 표에 기댄다 | 10-Q 표 "Data Center $107,610 $51,215; Hyperscale 60,136; ACIE 47,474; Edge Computing 8,234 5,791; Total revenue $115,844 $57,006" |
| 나-25 | nvidia F7 U3 (줄 59) | 네오클라우드 클라우드 서비스 약정은 제3자 고객이나 NVIDIA 연구개발이 용량을 쓰는 만큼 줄고, 네오클라우드가 공급을 멈추고 제3자에게 팔 수 있다. [EV-nvidia-141] | "네오클라우드가 공급을 멈추고 제3자에게 팔 수 있다" 가 141 발췌에 없다 | "which the neoclouds can unilaterally stop providing to us and sell to third-party customers" |
| 나-26 | nvidia F7 D11 (줄 71) | 2026-10-25 현재 보증 최대 총노출은 네오클라우드 $3.5B, SB Energy $105.0B, 전력·시스템 $9.5B 로 합계 $118.0B 다. [EV-nvidia-139] | 네오클라우드 $3.5B 와 합계 $118.0B 가 139 발췌에 없다 | 보증 표 "neoclouds $3.5 ... SB Energy 105.0 ... Power and systems 9.5 ... Total $118.0" |
| 나-27 | nvidia F7 D16 (줄 76) | NVIDIA 는 투자등급 고객의 대규모 데이터센터 구축을 돕기 위해 지급 조건을 90일에서 최대 1년까지 늘려 준 사례가 있고, 매출채권 회수일수는 64일로 직전 분기 60일보다 늘었다. [EV-nvidia-148] | 회수일수 64일·60일이 148(10-Q) 발췌에 없다. 값은 8-K 의 CFO 해설에 있다 | CFO 해설을 근거로 더해 "64 days sales outstanding (DSO), up from 60 days sequentially" 를 싣는다 |
| 나-28 | nvidia F8 U1 (줄 81) | 2027 회계연도 3분기 직접 고객 최대 비중은 14%, 9개월은 13% 로 2026 회계연도 22% 보다 낮다. [EV-nvidia-137] | 2026 회계연도 22% 가 137 발췌에 없다 | 표지에 [EV-nvidia-069] 를 더한다 |
| 나-29 | nvidia F8 D4 (줄 91) | 2026-10-25 공급·용량 약정은 직전 분기 $279B 에서 $390B 로 늘었고 공급자 선급 자산은 $8B 이며, 클라우드 서비스 $28B·미개시 데이터센터 리스 $74B·지분 투자 $20B·설비투자 $6B 를 더한 약정 합계는 $518B 다. [EV-nvidia-147] | 직전 분기 $279B 와 $28B·$74B·$20B·$6B·$518B 가 147 발췌에 없다 | 약정 표의 합계 행들. $279B 는 2026-07-26 10-Q "from $119 billion last quarter to $279 billion" 근거를 더한다 |
| 나-30 | nvidia F8 D13 (줄 100) | 3분기 중국 본사 고객 매출은 $11,050M 이고, 2026-11 H200 의 중국 출하를 멈췄으며, 2026-11-19 효력의 원격 접속 수출 통제가 브라질·인도네시아·말레이시아·싱가포르·태국 수출에 면허를 요구한다. [EV-nvidia-143] | $11,050M 과 5개국 면허 요건이 143 발췌에 없다 | 지역 표 "China (including Hong Kong) 11,050" 와 "Brazil, Indonesia, Malaysia, Singapore and Thailand" 문장 |
| 나-31 | nvidia F8 D14 (줄 101) | 회사는 대만 인도분 중 한 고객의 수출 규정 위반 가능성을 검토 중이고 벌금이 중대할 수 있다고 적는다. [EV-nvidia-144] | 대만 인도분 검토와 벌금이 144 발췌에 없다 | "We continue to review certain Taiwan deliveries ... involving one customer" 와 "could be material" |
| 나-32 | nvidia F8 D16 (줄 103) | NVIDIA 가 네오클라우드에 수출 통제 위반 신고와 하위 이용자 확인을 요구하기 시작했고 일부 출하가 늦어질 것으로 예상된다는 보도가 있다(2차 보도). [EV-nvidia-170] | "하위 이용자 확인" 과 "출하 지연 예상" 이 170 발췌에 없다 | "vet companies that access computing power downstream" 와 "expect the additional compliance checks to delay some Nvidia chip shipments" |
| 나-33 | nvidia F5 D20 (줄 50) | SEC·법무부·상무부·여러 주 당국이 Megaspeed·수출 통제 준수·내부 통제·공시를 조사 중이고 증권 집단소송과 주주 대표소송이 제기됐다. [EV-nvidia-144] | SEC·법무부·상무부·주 당국 조사가 144 발췌에 없다 | "Government entities, including the SEC, the U.S. Departments of Justice and Commerce, and multiple state authorities, are investigating" |
| 나-34 | nvidia F9 U2 (줄 107) | 최근 1년 영업현금흐름은 $158.9B, 설비투자는 $10.1B 이고, 2026-10-25 현재 현금·시장성 채무증권 $53.5B·장기 차입금 $32.4B 로 상업어음 발행 잔액은 없다. [EV-nvidia-146] | 영업현금흐름·설비투자·장기 차입금이 146 발췌에 없다. 최근 1년 값은 계산값이다(9개월 122,675·8,856, 전년 9개월 66,530·4,758, 2026 회계연도 값) | 현금흐름표와 "Long-term debt 32,371" 을 싣고 문장에 "(계산)" 을 붙인다. 2026 회계연도 현금흐름 근거도 표지에 더한다 |
| 나-35 | nvidia F9 D2 (줄 111) | 2027 회계연도 4분기 매출총이익률 전망은 71.0~72.0% 로 3분기 74.8% 보다 낮다. [EV-nvidia-150] | 3분기 74.8% 가 150 발췌에 없다. F1 data_center D6 도 같다 | CFO 해설 "Gross margin 74.8%" |
| 나-36 | nvidia F9 D3 (줄 112) | S&P 는 사업과 재무의 기초는 강하지만 수출 통제 위반 가능성과 진행 중인 조사가 신용 위험이라고 보고 장기 신용등급을 한 단계 내렸다. 등급은 점수에 넣지 않는다. [EV-nvidia-160] | "한 단계 내렸다" 가 160 발췌에 없다 | 원문의 AA 에서 AA- 로 내렸다는 문장 |
| 나-37 | nvidia F1 edge_computing U5 (줄 173) | 2026년 3분기 데스크톱 그래픽카드 출하의 약 89% 가 NVIDIA 제품이다(Jon Peddie Research 집계, 2차 보도). [EV-nvidia-173] | "2026년 3분기" 가 173 발췌에 없다 | 원문 "they dropped 9.9% quarter over quarter to 11.2 million in Q3" |

## 본 범위

- alphabet·meta·apple·nvidia 의 올릴·내릴 근거 줄 765개 전부와 그 표지가 가리키는 발췌.
- 발췌에 없는 값은 저장한 원문(`data/_sec/docs`, `data/_web/docs`)에서 확인했다. 모든 항목을 원문까지 확인한 것은 아니며, 표의 "고칠 내용" 중 원문 문구를 옮긴 것은 반영 때 다시 대조한다.
- `page-get` 으로 Yahoo 의 Unity 기사(EV-alphabet-072)는 차단되어 열지 못했다. 우회하지 않았다.
- 점수 영향은 alphabet ⑨, apple ⑧, nvidia ⑤⑦⑧ 의 `score.py --path` 출력과 판정 입력값으로 판단했다.

## 체크리스트 (맡은 번호와 결과·근거)

맡은 체크리스트 번호는 지시에 없다. 줄 대응 점검에서 본 것만 적는다.

- 문장의 사실과 발췌의 대응은 fail 이다(위 가·나).
- 다른 기업의 점수를 근거로 인용한 줄, 매수·매도 지시나 수익 보장 표현은 보이지 않았다.
- 발행사 비공시와 미확인의 혼용은 가-3 한 건이다.

## 다음 실행 과제

- 방향 칸에 결론·저울질이 있다. alphabet F5 U24("Unity 가 떠날 수 있어 동맹으로 세지 않는다"), meta F5 U6, apple F5 U7~U9 의 "세지 않는다·점수에 넣지 않는다" 는 판정 칸으로 옮긴다.
- 그 사실만으로 점수가 오르거나 내리지 않는 줄이 있다. alphabet F5 U17(Anthropic 은 경쟁 모델사), nvidia F5 U7(AMD 워런트 미베스팅, 2026-06-27 값), F5 U8(Groq 소송 피고), F5 D21(CEO 사임·복직은 적대 관계가 아니다), F3 chip_design U5(상대의 토큰 가격).
- 계산값에 "(계산)" 표시가 없다. alphabet F4 U1·D1, F2 user_platform D6, F3 application D5, F3 model U1, meta F4 U1·F9 D2, apple 의 계산 줄, nvidia F4 U1·U3·D1, F7 D1, F2 chip_design U3.
- 2차 보도 표시가 빠진 줄이 있다. meta F4 D2, nvidia F7 D8, F5 D19, F8 U6 의 "두 회사 확인이 없는" 은 원문 확인이 필요하다. alphabet 의 "역사상 가장 큰 계약" 줄도 같다.
- 시점이 낡았거나 범위가 좁다. alphabet F5 D7(2026-03 의 iOS 27 계획 보도, iOS 27 은 출시됐다), D14 "올해", meta F4 U11(1분기 MTIA 확대 계획), meta F5 D6(일부 사건에만 적용되는 재판 일정).
- 용어. alphabet F7 D8 "매출 주주 몫" 은 "구주를 판 주주 몫" 으로, F8 D16 "빌린다" 는 계획이므로 "빌릴 것이라고 밝혔다" 로 쓴다. F2 systems U4 "2025년 3분기" 와 nvidia F5 D7 "2026년 3분기" 는 Broadcom 회계 분기임을 밝힌다.
- alphabet F3 user_platform D2 에 Cyber Monday 단서가 없다.
- apple F3 device D7 은 방향이 읽히지 않는다. "IDC 2026년 3분기 집계에서 Lenovo·HP·Dell 이 PC 를 팔고 있다" 처럼 쓴다.
- meta F4 D8·F3 U4 의 "공시되지 않았다·밝혀지지 않았다" 는 보도를 근거로 한 말이라 "확인하지 못했다" 와 구분해 쓴다.

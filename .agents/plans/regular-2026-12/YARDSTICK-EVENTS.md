# 2026년 12월 정기 실행의 사건 교차표와 잣대표

기준일은 2026-12-23 이다. 14개 회사의 ① 해자, ⑤ 동맹·적대, ⑦ 순환금융, ⑧ 의존, ⑨ 생존 판단에 같은 잣대를 대기 위한 표다. 점수 변화는 실제 계산 코드에 입력을 메모리에서만 바꿔 넣어 쟀다. 근거 번호는 앞의 `EV-` 를 뺐다. "비용형"은 `cost`, "구조형 미확인"은 `structural_unknown`, "구제"는 `remedy_in_progress` 다. 새 전선의 `status` 는 따로 적지 않으면 `ongoing` 이다.

## 1. 회사마다 바꿀 것

"① 몇 사업"은 5.2 표대로 `substitutes` 를 `ships_unmeasured` 로 바꾸는 일이고 모두 48개다. 점수가 적히지 않은 항목은 점수가 그대로다.

| 회사 | 바꿀 것 |
|---|---|
| alphabet | ⑤ 전선 셋을 더한다(4개 주 소송, 이탈리아 Gemini 조사, 한국 앱 장터 시정명령). FTC Gemini 아동 건도 비용형·미국·구제 no 로 더한다. ① 다섯 사업. ⑨ 문장을 최근 1년 FCF÷매출 4.19%, −2 로 쓴다. |
| apple | ① `mac` 의 가격 칸은 3 이다(5.3). ⑤ 전선 둘을 더한다(한국 시정명령, OpenAI 반소). "OpenAI 반소는 확정 근거에 없다"를 지운다. ① 세 사업을 바꾸면 14에서 13이 되고, `mac` 가격 칸까지 넣으면 14다. |
| tsmc | ⑤ `relations` 에 Anthropic 지분을 더한다. ① 네 사업. smartphone 도 `ships_unmeasured` 다(5.3). |
| spacex-xai | ⑤ 전선 둘을 더한다(4개 주 소송, OpenAI 반소). Tesla 결합을 검토 중이라는 문장과 "OpenAI 가 공급 종료를 통지했다"를 고친다. ⑧ 지정학 칸을 −1 에서 −2 로, 약정에 새 금융리스를 넣는다. ① 세 사업. |
| anthropic | ⑤ 에 4개 주 소송을 더한다. ⑧ 에 Nscale 공사 중단을 적되 약정 칸은 둔다. ⑦⑨ 의 FCF·매출을 투자설명서 분기표 하나로 맞춘다. |
| amazon | ⑤ 에서 Oracle 전선을 빼고 Rivian 지분을 지분 동맹으로 세면 10에서 12가 된다. NLRB 고발을 더한다. ① 여섯 사업을 바꾸면 10에서 9가 된다(`other` 도 바꾼다). |
| microsoft | ⑤ 전선 하나를 더하고(영국 CMA 지정안), 이탈리아 전선에 Game Pass 조사를 더한다. ① 일곱 사업. `productivity_server_licensing` 과 `windows_devices` 의 전환비용은 `stay_unmeasured` 로 한다. |
| meta | ⑤ 전선 셋을 더한다(4개 주 소송, 영국 CMA 잠정 조치, Muse 개인정보 소송). ① 세 사업. ⑨ 문장은 FCF÷매출 11.9%, 0 이다. |
| nvidia | ⑤ `relations` 에 Anthropic 지분을 더한다. 뉴욕주 소환장은 기존 미국 당국 조사 전선에 합친다. ① `edge_computing`. |
| oracle | ⑤ 에 첨단 연산 서비스 규칙 전선을 더하고 xAI 전선을 빼면 7에서 9가 된다. "10-Q 가 제출되지 않았다"를 모두 지우고 ⑧⑨ 를 2026-11-30 값으로 바꾼다. ① 세 사업. |
| tesla | ⑤⑦ 의 SpaceX 결합 검토 문장을 끝난 일로 고친다. EU 전선은 집행위 공표 전까지 둔다. ① 네 사업. `services_other` 의 가격 칸은 미확인이다(5.3). ⑨ 문장은 FCF÷매출 3.19%, −3 이다. |
| palantir | ① `commercial` 을 바꾸면 12에서 11이 된다. `government` 도 바꾼다. ⑧ 고객 축은 `not_disclosed` 로 한다. |
| alibaba | ⑤ 에 4개 주 소송을 더한다. ① 일곱 사업을 바꾸면 9에서 8이 된다. |
| openai | ⑤ 에 4개 주 소송을 더한다. ⑨ `buffer_erosion` 을 `no` 에서 `unknown` 으로 바꾼다. ⑦⑧ 에 Broadcom 보증 보도를 넣지 않는다. |

모두 반영한 ①⑤ 점수는 다음과 같다. ① 은 apple 14(바꾸기 전과 같음), amazon 9, palantir 11, alibaba 8 이고 ⑤ 는 amazon 12, oracle 9 다.

## 2. 사건 교차표

### 2.1 단계를 읽는 공통 기준

- 구제 yes 는 매각·판매 금지·승인 거부·구제 명령이 **지금 효력을 갖거나 이행 기한이 걸린** 때다. 판결 전 청구, 법원 승인 전 명령안, 지정안, 의무가 시작되지 않은 지정은 no 다.
- 조사 개시와 소장 제출은 전선이다. 면담 방침, 의원 서한, 정보 요청, 정식 조사 전 문의, 구매 공고는 전선이 아니다.
- 경쟁사가 자기 플랫폼에서 한 상업적 차단은 막힌 쪽의 ⑤ 전선이 아니다. 규제기관이 막은 쪽에 건 조치만 전선이다.
- 효력이 생길 때 세고 효력이 생길 때 뺀다. 의회 통과·위원회 가결만으로는 더하지도 빼지도 않는다.
- 출자는 맺은 쪽에서 그 자체로 지분 동맹이다. 받은 쪽은 묶임 증거(독점, 주력 편입, 이정표에 걸린 추가 출자)가 있을 때만 센다. 이 차이는 관계의 방향 때문이다.
- 맺은 출자는 가장 최근 연차 보고서나 그 뒤의 자료가 보유나 매입을 적고 처분했다는 근거가 없으면 센다. Amazon 의 Rivian 은 2025-12-31 10-K(amazon-105)가 적고 2026-09-30 13F 신고서도 보유를 적어 센다. Microsoft 의 G42(2024-04 발표)와 Palantir 의 MSP Recovery(2025-04 신고)는 가장 최근 10-K 와 그 뒤 자료가 적지 않아 세지 않는다. 이 잣대로 점수가 달라지는 회사는 Amazon 뿐이다.

### 2.2 규제와 소송

| 사건 | 단계 | 근거 | 닿는 회사와 읽기 |
|---|---|---|---|
| 켄터키·로드아일랜드·뉴멕시코·뉴햄프셔의 고위험 모델 개발 금지 소송 | 2026-12-17 보도. 신속 예비 금지명령을 청구했고 법원 판단은 없다. 금전 제재는 구하지 않는다 | alphabet-166 | alphabet·openai·anthropic·meta·spacex-xai·alibaba ⑤ 모두 새 전선, 비용형·US·구제 no. OpenAI 의 8개 주 소송, Meta 의 플로리다 청구와 같은 단계다. 금지명령이 나오면 구제 yes 로 다시 본다 |
| 이탈리아 경쟁 당국의 구독 조사 | 2026-12 조사 개시 | alphabet-167, microsoft-142 | alphabet(Gemini 사용 한도)은 새 전선, microsoft(Game Pass 시간 제한)는 기존 이탈리아 전선에 합친다. 둘 다 비용형·Italy·구제 no |
| 영국 CMA 의 Microsoft 전략적 시장 지위 지정안 | 잠정 결정. 최종 기한 2027-02-13 | microsoft-141 | microsoft ⑤ 비용형·UK·구제 no. 같은 발표의 AWS·Azure 협의는 정식 지정 절차 밖의 자율 이행이라 amazon·microsoft 모두 전선이 아니다 |
| EU 디지털시장법의 AWS·Azure 지정 | 2026-12-08 지정. 의무는 6개월 뒤 | amazon-128, amazon-134, microsoft-127 | amazon·microsoft ⑤ 비용형·EU·구제 no 로 이미 같다 |
| FTC 의 Gemini 13세 미만 기본 사용 건 | $1B 벌금과 행위 명령안. 법원 승인 전 | alphabet-165 | alphabet ⑤ 비용형·US·구제 no. Amazon 의 Prime 명령은 승인돼 이행 중이라 yes 다. 갈리는 이유는 단계다 |
| 한국의 앱 장터 결제 시정명령 | 명령이 나왔고 Apple 의 이행 기한은 2027-02-23 | apple-134 | apple·alphabet ⑤ 둘 다 비용형·Korea·구제 yes. apple-134 의 원문은 위원회가 Apple 과 Google 에 과징금과 시정명령을 함께 내렸다고 적는다. 지금 발췌에는 Apple 만 있어, alphabet 은 alphabet-180~182(과징금 429억 원, 외부 결제 링크 허용과 수수료 구조 변경, 명령을 받은 뒤 3개월 안 이행)를 인용한다 |
| WhatsApp 의 외부 AI 비서 배제 | 영국은 잠정 조치 시행, EU 는 임시 조치, 인도는 면담 방침 | meta-145, meta-146 | meta ⑤ 에 영국 전선을 비용형·UK·구제 yes 로 더한다. EU 임시 조치와 같은 성격이다. 인도는 세지 않는다. 막힌 쪽(openai·anthropic·spacex-xai)은 전선 없음 |
| Muse 의 개인정보 접근 소송 | 2026-12 제기 | meta-148 | meta ⑤ 비용형·US·구제 no |
| Amazon 의 Muse 차단과 Instinct 연동 | 시행 중 | meta-147, amazon-140 | meta·amazon ⑤ 전선 없음. Instinct 는 떠날 수 있는 연동이라 상업 동맹 아님 |
| Google Workspace 의 외부 에이전트 접속 제한 | 2027-02-01 시행 예정 | alphabet-168 | 막히는 meta·openai·anthropic·spacex-xai 의 ⑤⑧ 불변. alphabet 전선 아님 |
| OpenAI 와 Apple 의 맞소송 | OpenAI 반소 12건, Apple 의 기각 신청 계류 | openai-196, openai-197 | openai 는 기존 Apple 소송 전선. apple 은 새 전선, 비용형·US·구제 no |
| Musk·X.AI 와 OpenAI 의 소송 | 남은 반독점 청구와 OpenAI 반소 진행 | openai-177, openai-178 | openai 는 기존 전선. spacex-xai 는 반소의 피고라 새 전선, 비용형·US·구제 no. Apple 이 받은 반소와 같은 잣대다. 반소의 청구 내용은 기록 목록으로만 확인된다 |
| 언론사 저작권 소송 | 약식판결 서면 종결, 판결 없음 | openai-198, meta-118, anthropic-266 | openai·microsoft·meta·anthropic(음악 출판사) 모두 비용형·US·구제 no 로 이미 같다. 모델 폐기 청구도 판결 전이다 |
| 국방부의 Anthropic 지정 | 지정 효력 유지, 재심 계류 | anthropic-285 | anthropic ⑤ 비용형·US·구제 yes 유지. Alibaba 의 국방부 목록 등재와 같은 성격이다 |
| EU 의 X 조치 계획 승인 | 2026-07-16 승인, 여섯 달 안 이행 | spacex-xai-151 | spacex-xai ⑤ 구제 yes 유지. "수용 여부 미확인" 문장을 지운다. Grok 답변 소송(spacex-xai-152)은 기존 미국 Grok 전선에 합친다 |
| Tesla 운전 보조의 EU 승인 | 2026-12-15 위원회 가결, 독일은 12-22 허용, 집행위 공표 전 | tesla-143, tesla-144 | tesla ⑤ EU 전선은 공표 전까지 ongoing·구제 no. 공표되면 끝난 일이 되어 관할이 둘로 줄고 점수는 6에서 8이 된다 |
| 캘리포니아 차량국의 허위 광고 결정 | 법원의 잠정 판결이 결정을 유지 | tesla-145 | tesla ⑤ 구제 yes 유지. Cybercab 충돌(tesla-146)은 정보 요청 단계라 전선 아님 |
| NLRB 의 배송 기사 공동 사용자 고발 | 고발장(Teamsters 발표) | amazon-145 | amazon ⑤ 비용형·US·구제 no |
| NVIDIA 를 향한 조사 | 뉴욕주 소환장, EU 의 기업결합 심사 | nvidia-164, nvidia-165, nvidia-166 | 소환장은 기존 미국 당국 조사 전선에 합친다. Hugging Face 심사는 거부·조건이 나오기 전까지 전선 아님. 싱가포르 조치(nvidia-163)는 고객 Megaspeed 가 대상이다 |
| Palantir 의 유럽 계약 이탈과 미국 서한 | 독일 후보 제외, 프랑스·노르웨이 비갱신, 상원의원 서한 | palantir-097, palantir-103, palantir-105 | palantir ⑤ 유럽 구조형 전선의 근거로만 쓰고 새 전선을 만들지 않는다. ① 전환비용을 내릴 근거이기도 하다. 서한은 전선 아님 |

### 2.3 수출 통제

| 사건 | 단계 | 근거 | 닿는 회사와 읽기 |
|---|---|---|---|
| 첨단 연산 서비스 제한 규칙 | 2026-11 시행 | oracle-098, oracle-099, nvidia-143, alibaba-126 | **읽기가 갈려 있었다.** nvidia ⑤ 는 비용형·US·구제 yes 로 세는데 oracle ⑤ 에는 없었다. 둘 다 파는 길이 막힌 쪽이고 Oracle 은 계약 취소와 환불을 공시했으므로 oracle 에도 같은 전선을 더한다. alibaba 는 사는 쪽이라 ⑧ 공급·지정학에서 읽는다. amazon·microsoft·alphabet·spacex-xai 는 자사 계약에 닿았다는 공시가 없어 미확인이고 전선을 더하지 않는다 |
| 수출통제현대화법(S.6088) | 양원 통과, 서명 전 | nvidia-157, nvidia-158, nvidia-159, alibaba-160 | 어느 회사에도 점수로 넣지 않는다. 서명·시행을 트리거로 둔다. oracle 과 다른 클라우드 회사의 원격 접속 매출에도 같은 트리거가 닿는다 |
| 중국용 칩 네 종 출하 중단 | 보도 | nvidia-161, alibaba-159 | nvidia ⑤ 기존 수출 통제 전선의 보강, alibaba ⑧ 의 보강. 칸 변화 없음 |
| 후면 전력 공급 기술 허가 요건 | 2026-12-15 시행 | tsmc-152, tsmc-162 | tsmc ⑤ 비용형·US·구제 no 유지. TSMC 는 도구를 사는 쪽이고 거부·공급 중단이 확인되지 않았다. NVIDIA·Oracle 은 파는 쪽이고 출하·계약이 실제로 멈췄다. 갈리는 이유는 관계와 단계다 |
| Intel 칩 구매 약속 | 확정 주문 없음 | nvidia-169, alibaba-161 | 두 회사 모두 넣지 않는다 |

### 2.4 투자, 계약, 금융

| 사건 | 단계 | 근거 | 닿는 회사와 읽기 |
|---|---|---|---|
| Anthropic 의 Class N 사모 | 종결. NVIDIA 약 $10.0B, TSMC Partners 약 $500M | nvidia-155, tsmc-154, tsmc-160 | 맺은 쪽 alphabet·microsoft·nvidia·tsmc 는 지분 동맹(`equity`)이다. nvidia·tsmc 는 `relations` 에 빠져 있어 더한다. anthropic 쪽은 묶임 증거가 있는 Amazon·Google·AMD 만 센다. ⑦ 은 두 회사 모두 불변이다 |
| NVIDIA 의 대금 지급 유예 | FT 의 익명 보도. Amazon 364일, Meta 90일 | nvidia-162, amazon-142, nvidia-148 | nvidia ⑦ 세로축의 방증이고 이미 −12 다. 10-Q 도 투자등급 고객의 연장 지급을 적는다. amazon·meta 는 자기 영업이익으로 내는 고객이라 조달 의존 고객이 아니고, 유예액을 ⑨ 완충에 넣지 않는다 |
| Broadcom 의 OpenAI 칩 금융 보증 | FT 보도, 공시 확인 없음 | openai-194 | openai 는 보증을 받는 쪽이라 ⑦ 입력이 아니다. ⑧ 약정 배수와 ⑨ 에도 넣지 않는다. NVIDIA 의 SB Energy 보증(nvidia-139, nvidia-140)은 공시된 공급자 보증이라 nvidia ⑦ 에서 센다 |
| Oracle 의 RPO 감액과 선수금 환불 | 10-Q 공시 | oracle-097, oracle-098, oracle-099 | oracle ⑦ 가로축과 ⑧ 고객 축 칸은 불변이다. 감액 고객과 금액은 공시되지 않았고 Tencent 계약(oracle-108)은 보도다. 환불할 $13.3B 는 완충에서 빼지 않고 문장에 적는다 |
| Oracle 과 Google·Meta·Microsoft 의 연산 계약 | 분기 신규 계약 $42B, Microsoft 계약은 끝남 | oracle-096, oracle-104, oracle-105, oracle-106 | oracle 은 파는 쪽, 셋은 사는 쪽이다. 동맹이 아니다. $42B 를 한 회사에 다 넣어도 alphabet 약정은 약 2.33배, meta 는 약 3.53배로 칸이 같다 |
| SpaceX 의 GPU 금융리스 | 2026-12-01 체결, 최대 $51.3B | spacex-xai-143 | spacex-xai ⑧ 약정에 넣는다. 약 2.83배로 칸 −2 유지. ⑦ 입력은 아니다. ⑨ 게이트 4 는 2026-09-30 잔액끼리 견주므로 넣지 않고 문장에 적는다 |
| Tesla 와 SpaceX 의 결합 협의 | 끝남, 두 특별위원회 해산 | tesla-142, spacex-xai-144 | 두 회사 ⑤⑦⑧ 어디에도 세지 않는다. 이미 실행된 투자 $2.0B 와 Megapack 매출은 tesla ⑦ 에 그대로 둔다. Harrison 의 SpaceX 이사 사임(spacex-xai-145)은 alphabet 지분 동맹과 긴장 판정을 바꾸지 않는다 |
| Anthropic 용 Nscale 공사 중단 | FT 보도, 2027-02 까지 조달 요구 | anthropic-283 | anthropic ⑧ 약정에서 빼지 않는다. 약 $31B 를 빼도 약 21배로 −4 다. Macquarie 임차(anthropic-282)는 총액 미공시라 합계에 넣지 않는다 |
| OpenAI 와 SpaceX 의 새 모델 공급 계약 | 2026-12-02 체결 | openai-190, spacex-xai-142, anthropic-286 | openai ⑤ 의 Cursor 전선과 spacex-xai ⑧ 공급 메모에서 "공급 종료"를 "새 계약으로 유지"로 고친다. Cursor 는 여전히 경쟁사가 소유한 고객이라 전선은 구조형 미확인으로 둔다. spacex-xai 공급 칸 −1 도 둔다 |
| 미출시 모델 유료 접근 | OpenAI 시작, Anthropic 구상 | openai-199 | 단순 판매라 동맹 아님 |
| 국방부 DIU 시제품 계약 | Palantir·Anduril·SpaceX 가 함께 받음 | palantir-100 | palantir·spacex-xai 모두 정부 동맹으로 세지 않는다. FAA 의 구매 계획(palantir-099)도 계약 전이라 세지 않는다 |

## 3. ⑤ 잣대

### 3.1 구조형을 가르는 두 질문

첫째, **고객이 내게서 사는 것의 대체품을 스스로 내는가.** OpenAI 와 Anthropic 은 연산을 빌려주지 않으므로 amazon·microsoft·alphabet 의 구조형 전선이 아니다. 둘째, **그 고객이 주요 고객인가.** 공시된 가장 최근 창의 회사 전체 인식 매출 10% 이상을 주요 고객으로 읽는다. anthropic ⑤ 가 이 잣대로 Cursor 를 뺐으므로 다른 회사에도 댄다.

| 파는 회사 | 고객 | 공시로 좁힐 수 있는가 | 읽기 |
|---|---|---|---|
| anthropic | SpaceX(Cursor) | 2026년 1~9월 10% 초과 고객 없음(anthropic-260) | 전선 아님. 유지 |
| oracle | SpaceX(xAI) | 2024~2026 회계연도에 10% 이상 고객 없음(oracle-043). xAI 는 그 창 안의 고객이다 | **전선에서 뺀다** |
| oracle | Google | 계약이 그 창 뒤에 맺어졌다 | 구조형 미확인 유지 |
| amazon | Oracle | Amazon 최근 1년 매출의 10%(약 $79.7B)가 Oracle 의 최근 1년 매출 $77.8B 보다 크다. 최근 1년으로 재면 Oracle 이 매출을 다 써도 닿지 않는다. 최근 분기만 보면 Oracle 매출 $22.1B 가 Amazon 매출의 10%($20.2B)를 넘지만 분기 영업비용은 $14.7B 로 못 미친다 | **전선에서 뺀다** |
| spacex-xai | Google | 고객 A·B 가 익명이다 | 구조형 미확인 유지 |
| nvidia | Alphabet·Amazon·Microsoft·Meta·OpenAI | 직접 고객 셋이 14%·11%·11% 이나 익명이다(nvidia-137) | 다섯 모두 구조형 미확인 유지 |
| openai | SpaceX(Cursor) | 고객 비중 미공시. Anthropic 은 10% 넘는 고객이 없음이 투자설명서로 확인됐고 OpenAI 는 미확인이라, 구조형으로 센 나쁜 쪽부터 40% 로 계산한다 | 구조형 미확인 유지 |

분모를 회사 전체 매출로 잡은 것은 10% 고객 공시가 그 기준이기 때문이다. AWS 매출만 분모로 잡으면 Oracle 의 몫을 공시로 좁힐 수 없다.

정치적·윤리적 반대는 회사의 사업 자체가 부당하다며 고객에게 떠나라고 요구하면 구조형이다. palantir 의 두 전선이 그렇다. 특정 모델·기능·행위를 다투면 비용형이다.

### 3.2 회사별 결과

| 회사 | 동맹 | 적대 | 지금 점수 | 반영 뒤 | 정하는 것 |
|---|---|---|---|---|---|
| alphabet | 7 | −6 | 13 | 13 | 구제 yes 와 관할 셋 이상이 이미 차 있다 |
| apple | 3 | −6 | 9 | 9 | 같다 |
| tsmc | 5 | −2 | 15 | 15 | 미국 한 관할, 구제 no |
| spacex-xai | 0 | −7.2 | 5 | 5 | 비용형 −6 과 Google 전선 |
| anthropic | 3 | −4 | 11 | 11 | 관할이 미국·EU 둘이다. 셋이 되면 9 다 |
| amazon | 5 에서 6 | −7.2 에서 −6 | 10 | 12 | Oracle 전선 제거, 지분 동맹 두 곳(OpenAI·Anthropic 중 하나와 Rivian) |
| microsoft | 5 | −6 | 11 | 11 | 영국이 더해져 관할이 넷이다 |
| meta | 4 | −6 | 10 | 10 | 이미 차 있다 |
| nvidia | 4 | −9.12 | 7 | 7 | 구조형 미확인 다섯 |
| oracle | 3 | −7.52 에서 −6.4 | 7 | 9 | 규칙 전선을 더하면 비용형 −4, Google 하나를 구조형으로 세면 −8, 나쁜 쪽부터 40% |
| tesla | 0 | −6 | 6 | 6 | EU 공표가 나면 8 |
| palantir | 3 | −10 | 5 | 5 | 구조형 둘 |
| alibaba | 4 | −6 | 10 | 10 | 이미 차 있다 |
| openai | 2 | −8.8 | 5 | 5 | 구조형 미확인 둘 |

oracle 에 규칙 전선만 더하고 xAI 를 두면 적대는 −8.32, 점수는 7 이다.

## 4. ⑦⑧⑨ 잣대

### 4.1 조달 의존 고객

| 고객 | 읽기 | 같은 읽기를 댈 회사 |
|---|---|---|
| Anthropic | 최근 1년(2025-10~2026-09) 영업손실 $4,096M, 매출 $35,282M. 잉여현금흐름은 +$5,011M(영업현금흐름 5,956 − 설비투자 945)로 플러스지만, 약 $765.0B 의 확정 약정은 자기 영업이익이 아니라 조달로 감당한다 | alphabet, amazon, microsoft, spacex-xai |
| OpenAI | 영업손실과 진행 중인 자금 조달(openai-191, openai-192 보도) | microsoft, amazon, oracle, nvidia |
| SpaceX(xAI·Cursor) | 최근 1년 FCF 가 음수이고 금융리스로 GPU 를 산다 | oracle, tesla, anthropic, openai |
| Amazon·Meta·Google·Microsoft | 자기 영업이익으로 낸다. 지급 유예가 있어도 같다 | nvidia, oracle |

가로축은 조달 의존 고객이 확인되고 그 몫이 작다는 공개 제출본이 없으면 `large` 다. 넓히는 쪽에는 2차 보도를 쓸 수 있고, 좁히는 쪽에는 공시와 회사 1차 발표만 쓴다. ⑦ 칸은 14개 회사 모두 그대로다. oracle ⑦ 의 "Alphabet 은 Anthropic 약정 연 $40B·9.0%"는 alphabet 판단의 최소 약정 연 $16.5B·3.5% 로 맞춘다.

### 4.2 같은 계약의 파는 쪽과 사는 쪽

| 계약 | 두 회사가 함께 쓸 값 | 근거 |
|---|---|---|
| Anthropic 과 Google | 최소 $121.3B, 연 약 $16.5B | anthropic-252 |
| Anthropic 과 AWS | 최소 $110.0B, 2026-05~2036-04, 연 약 $11B | anthropic-254 |
| Anthropic 과 Azure | 최소 $47.2B, 연 약 $7.1B | anthropic-251 |
| Anthropic 과 SpaceXAI | 최대 $120.5B, 월 약 $3.1B. 처음에는 해지할 수 없는 기간(2027년 1월·3월까지)이 있고 그 뒤에 90일 통지로 해지한다(투자설명서 180쪽). spacex-xai 고객 축에는 넣고(연환산 116%) anthropic 약정 배수에는 넣지 않는다. 갈리는 이유는 고객 축이 의존을, 약정 축이 해지할 수 없는 의무를 재기 때문이다 | anthropic-255, spacex-xai-141 |
| OpenAI 와 AWS | $38.0B 와 8년 $100.0B | amazon-111 |
| OpenAI 와 Oracle | "5년 $3,000억을 넘는 협력"은 지급 의무 금액이 아니다. 두 회사 모두 ⑧ 배수에서 빼고 oracle ⑦ 가로축을 넓히는 데만 쓴다 | openai-082 |

### 4.3 ⑧ 축별로 맞출 곳

| 회사와 축 | 지금 | 맞출 값 | 이유 |
|---|---|---|---|
| palantir 고객 | `absent_disclosed` | `not_disclosed` | 10% 이상 매출 고객은 없지만 고객별 계약 잔고가 공시되지 않았다. alphabet·anthropic 과 같은 상태다 |
| spacex-xai 지정학 | −1 | −2 | 2025년 매출 약 5분의 1 이 미국 연방정부에서 나왔다. 미국 정부 약 42% 를 −3 으로 읽은 palantir 와 같은 축에서 잰다 |
| spacex-xai 약정 | 1.23배 | 약 2.83배, 칸 −2 | (39,467+51,300)÷32,043(백만 달러) |
| oracle 약정 | 옛 분기 값 | 약 4.18배, 칸 −3 | (미개시 리스 $263.0B+구매 의무 $62.196B)÷$77.808B. oracle-100, oracle-101 |
| meta 약정 | 현재 값 | 칸 유지 | Applied Digital $7.5B(meta-144)를 더해도 약 3.38배다. 9월 말 약정에 이미 들었는지는 미확인이다 |
| openai 고객 | 문장 | 문장만 고침 | "Anthropic 도 확인되지 않았다"가 틀렸다. Anthropic 은 10% 초과 고객이 없다고 공시했다 |
| tsmc 지정학 | −4 | 유지 | 텍사스 공장은 계획이다(tsmc-155) |

네 회사의 변경을 모두 넣어도 ⑧ 점수는 그대로다. 약정 축에는 해지할 수 없는 약정과 기준일 전에 체결·공시된 리스를 넣고, 보증·양해각서·조건부 금액은 뺀다.

### 4.4 ⑨ 입력 기준

| 입력 | 기준 | 맞출 곳 |
|---|---|---|
| `bep_retreat` | 회사가 밝힌 흑자 전환 시점이 뒤로 밀린 근거가 있으면 yes | openai 만 yes. 지금 계산 경로에서는 점수에 닿지 않는다 |
| `buffer_erosion` | 비상장·적자 회사에서 완충이 실제로 줄었는지 공시로 보이지 않으면 `unknown` | openai 는 문장이 "확인되지 않았다"인데 입력이 `no` 다. spacex-xai 처럼 `unknown` 으로 한다. 점수 불변 |
| `direction_A`, `direction_B` | 필요한 분기가 다 공시돼 계산되면 pass·fail, 한 분기라도 비면 `unknown` | anthropic A `unknown`·B `pass`, spacex-xai A `fail`·B `unknown` 유지. |
| `coverage_comparable` | 계약 수입과 미개시 약정이 같은 제출본, 같은 날짜, 해지할 수 없는 금액이면 yes | anthropic·amazon·spacex-xai·oracle yes. alibaba yes 는 분자가 공시되지 않음이 확인된 경우다. openai 는 공시가 없어 no. 나머지는 `unknown` |

**완충에 넣는 것.** 현금및현금성자산과, 조건이 확인된 확정 미인출 여신이다. 공급자 여신과 장비 담보 여신은 모든 회사에서 뺀다. oracle 의 공급사 여신 $15.7B(oracle-102), amazon·meta 의 지급 유예가 여기에 든다. 고객 선수금은 제한 현금이 아니면 어느 회사에서도 빼지 않는다.

**게이트 4 의 날짜.** 수입과 약정을 같은 날짜로 잰다. oracle 은 638.0÷325.2=약 1.96배(2026-11-30)다. 측정일 뒤 계약은 spacex-xai·anthropic·amazon 모두 넣지 않는다.

**게이트 2 의 문장.** 추세로 설명한 문장을 지우고 최근 1년 FCF÷매출로 쓴다. 지금 ⑨ 점수는 alphabet −2, meta 0, microsoft 0(17.3%), tesla −3, amazon −8, alibaba −11, oracle −12 다.

## 5. ① 대체 공급과 그 밖의 칸

### 5.1 칸을 정하는 기준

- `narrow` 는 독립 측정에서 차이가 작거나, **같은 물건을 다른 회사도 파는 것**이 확인될 때다. 같은 NVIDIA GPU 와 같은 모델을 파는 클라우드 여섯(google_cloud, aws, server_cloud, oci, alibaba cloud, ai_solutions_infrastructure)이 뒤쪽이고, claude 와 chatgpt_api 가 앞쪽이다.
- `gap_remains` 는 독립 측정에 차이가 남거나, 경쟁 제품이 기존 코드·응용을 그대로 돌리지 못하는 것이 확인될 때다. nvidia data_center 와 oracle software, tsmc hpc 가 여기에 든다.
- `ships_unmeasured` 는 경쟁 제품이 팔리고 있다는 근거가 있고 차이를 잰 자료가 없을 때다. 다른 용도의 제품을 잰 자료와 고객의 선택은 차이를 잰 자료로 쓰지 않는다. tsmc smartphone 이 여기에 든다. 출하 점유율은 시장 순위 칸의 재료라 차이를 잰 자료로 쓰지 않는다.
- `unknown` 은 팔리고 있는지조차 확인하지 못했을 때만 쓴다. 48개를 모두 옮긴다.

### 5.2 `unknown` 이던 48개 사업

모두 `ships_unmeasured` 로 한다.

| 회사 | 사업 | 출하 근거 |
|---|---|---|
| alphabet | search | openai-105, openai-151, meta-150 |
| alphabet | youtube_ads | alphabet-161, meta-122 |
| alphabet | network | alphabet-162 |
| alphabet | consumer_subscriptions | alphabet-161, openai-150, apple-049 |
| alphabet | other_bets | alphabet-119, amazon-084 |
| apple | iphone_services | apple-063, apple-136 |
| apple | mac | apple-065, apple-066 |
| apple | wearables_home_accessories | apple-137 |
| tsmc | iot | tsmc-158 |
| tsmc | automotive | tsmc-158 |
| tsmc | dce | tsmc-159 |
| tsmc | others | tsmc-159 |
| spacex-xai | starlink_consumer | spacex-xai-149(Amazon Leo 는 소비자 미출시, spacex-xai-148) |
| spacex-xai | starlink_enterprise_government | spacex-xai-147 |
| spacex-xai | x_advertising | spacex-xai-150 |
| meta | advertising | meta-150, meta-151 |
| meta | other_revenue | meta-154 |
| meta | reality_labs | meta-152, meta-153 |
| amazon | online_store | amazon-136 |
| amazon | third_party_seller | amazon-136, amazon-137 |
| amazon | advertising | amazon-136 |
| amazon | subscriptions | amazon-138 |
| amazon | physical_stores | amazon-136, amazon-103(실물 소매 경쟁자) |
| amazon | other | amazon-146(이 줄의 정의), amazon-147(UPS, 배송 서비스만 덮는다) |
| microsoft | m365_commercial | alphabet-086, alphabet-087, microsoft-003 |
| microsoft | dynamics | microsoft-135 |
| microsoft | windows_devices | apple-104, microsoft-134 |
| microsoft | search_advertising | alphabet-131, openai-151 |
| microsoft | xbox | microsoft-137 |
| microsoft | enterprise_partner_services | microsoft-136, microsoft-083 |
| microsoft | productivity_server_licensing | microsoft-138, microsoft-134 |
| oracle | cloud_applications | oracle-110 |
| oracle | hardware | oracle-111 |
| oracle | services | oracle-112 |
| nvidia | edge_computing | nvidia-172(nvidia-173 은 점유율) |
| tesla | vehicles | tesla-151 |
| tesla | services_other | tesla-149(충전만 덮는다) |
| tesla | energy | tesla-148 |
| tesla | regulatory_credits | tesla-150 |
| palantir | government | palantir-106(프랑스 정보기관이 ChapsVision 을 선정해 계약) |
| palantir | commercial | palantir-096 |
| alibaba | cn_ecom_cmr | alibaba-151 |
| alibaba | cn_ecom_direct | alibaba-149 |
| alibaba | cn_wholesale | alibaba-154(산업용 조달만 덮는다) |
| alibaba | intl_retail | alibaba-152 |
| alibaba | intl_wholesale | alibaba-153 |
| alibaba | quick_commerce | alibaba-150 |
| alibaba | all_others | alibaba-149(물류만 덮는다) |

한 줄에 여러 사업이 섞이면 그 가운데 하나라도 대체재가 팔리는 것이 확인되면 `ships_unmeasured` 로 하고, 판정 칸에 덮는 범위를 적는다.

### 5.3 이미 잰 칸과 전환비용·가격 칸

| 사업 | 정할 칸 | 이유 |
|---|---|---|
| tsmc smartphone | `ships_unmeasured` | Samsung SF2 가 Exynos 2600 으로 출하된다(tsmc-105). tsmc-091 은 PC 용 Intel 18A 분석이고 tsmc-092 는 고객의 선택이라, 스마트폰 칩 대체재의 차이를 잰 자료가 없다. tsmc ① 은 14 그대로다 |
| apple mac | 가격 3 | 6월 분기(가격 유지)와 9월 분기(6월 25일 인상 뒤) 매출이 29%, 24% 늘었다(apple-055·104·090). 가격과 구성을 가른 설명이 없어 4 는 아니다. microsoft m365_commercial 과 같은 잣대다 |
| tesla services_other | 가격 미확인 | 매출은 두 분기 늘었으나 가격을 올리거나 유지했다는 근거가 없다(tesla-082·111). meta 의 기타 매출·Reality Labs 와 같은 잣대다 |
| nvidia data_center | `gap_remains`, 전환비용 `stay_unmeasured` 유지 | 같은 코드에서는 Blackwell 이 앞섰다(nvidia-168). AI 가 짠 코드로 AMD 비용이 낮아진 시험과 Helios 도입(nvidia-167, AMD 발표)은 내릴 근거로 적는다 |
| openai chatgpt_api, anthropic claude | `narrow` 유지 | 문장의 순위를 2026-12-23 측정(anthropic-277, anthropic-278)으로 맞춘다. 두 회사가 같은 날짜, 같은 지수를 쓴다 |
| microsoft productivity_server_licensing, windows_devices | 전환비용 `stay_unmeasured` | CMA 가 PC 운영체제, 생산성, 보안, 서버 운영체제, 관계형 데이터베이스에서 전환 장벽을 확인했다고 밝혔다(microsoft-141). dynamics 는 조사 범위 밖이라 그대로 둔다. 점수 불변 |
| amazon aws, 다른 클라우드 사업 | aws 가격 `declined_or_cut`, azure·google_cloud·oci·spacex AI 인프라는 미확인, alibaba 클라우드는 3 유지 | 회사가 공시의 최근 두 분기 매출 설명에서 가격 변화가 매출 증가를 깎았다고 적으면 장기 계약 할인이어도 인하로 읽는다(amazon-104·110). 규칙이 인하의 이유를 가리지 않기 때문이다. 가격을 말하지 않으면 미확인이다. 줄의 일부만 내렸고 그 몫이 공시되지 않으면 줄 전체의 칸을 정하지 않는다 |
| microsoft 의 Copilot Credits 인상, tsmc 의 성숙 공정 인상 | 가격 칸 불변 | 2027년에 시행할 계획이거나 보도다(microsoft-143, tsmc-157). 시행 뒤 두 분기 매출로 잰다 |
| apple wearables_home_accessories | 가격 `declined_or_cut` 유지 | HomePod·Apple TV 인상 뒤 이 줄 매출이 8% 줄었다. Watch 시작가 유지(apple-137)는 줄 전체의 칸을 바꾸지 않는다. 문장에 함께 적는다 |

### 5.4 ① 시장 점유율은 2026년 3분기 값으로 쓴다

실행의 관측을 3분기 값으로 갱신했다. 문장에 2분기 값이 남아 있으면 아래 값으로 다시 쓴다. 순위는 모두 그대로이고 방향만 달라진 곳이 있다.

| 시장 | 2026년 3분기(1년 전) | 닿는 사업 | 근거 |
|---|---|---|---|
| 클라우드 인프라 | Amazon 26%(29%), Microsoft 19%(20%), Google 16%(13%) | aws, server_cloud, google_cloud, 상위 3곳 밖인 oci·alibaba cloud·ai_solutions_infrastructure | amazon-148 |
| 파운드리 | TSMC 74.0%(71.0%), 삼성 5.4%(6.8%) | tsmc 의 여섯 사업 | tsmc-163 |
| 순수 전기차 | BYD 17%(16%), Tesla 11%(13%) | tesla vehicles | tesla-153 |
| 태블릿 | Apple 36%(38.2%) | apple iphone_services 의 iPad 부분 | apple-138 |
| 웨어러블 | Apple 16.9%(18.9%) | apple wearables_home_accessories | apple-139 |

TV 시청 시간은 측정 방법이 2026년 9월에 바뀌어 2분기 값을 그대로 쓴다.

## 6. 정하지 못한 것

1. **Tesla 의 EU 전선이 끝난 날.** 위원회는 가결했고 독일은 배포를 허용했으나 집행위 공표일이 확인되지 않았다. 공표 전까지 두기를 권한다. 끝난 것으로 보면 ⑤ 는 8 이다.
2. **amazon–Oracle 의 분모.** 회사 전체 매출을 권한다. AWS 매출을 분모로 고르면 전선이 남아 ⑤ 는 10 이다.
3. **Oracle 의 최근 고객 비중.** 10% 고객 공시의 창은 2026-05-31 에 끝난다. 그 뒤 xAI 의 비중은 공시되지 않았다. 다음 제출본이 10% 고객을 적으면 전선을 다시 넣는다.
4. **SpaceX 금융리스의 겹침과 이자.** 9월 말 약정에 일부가 이미 들어 있는지, 이자를 더한 임대료 총액이 얼마인지 공시되지 않았다. 3배를 넘어 칸이 −3 이 되어도 고객 축과 같아 ⑧ 점수는 −12 다.
5. **Oracle 이 취소한 계약의 고객과 금액.** 10-Q 에 없다.
6. **2026-11 규칙이 다른 클라우드 회사 계약에 닿았는지.** amazon·microsoft·alphabet·spacex-xai 의 다음 제출본에서 확인한다.
7. **한국 시정명령에서 Google 의 이행 기한 날짜.** 명령을 받은 뒤 3개월 안이라는 내용만 확인했다. 점수는 같다.
8. **영국의 Google·Apple 전략적 시장 지위.** 확정 근거에 없어 두 회사 전선에 넣지 않았다. 넣어도 점수는 같다.
9. **palantir `government` 의 대체재.** ChapsVision 계약은 확인됐으나 제품 이름은 원문에 없다. palantir ① 은 어느 칸이든 11 이다.
10. **완충 잠식의 기계 정의.** 규칙의 미결 항목(C-06)이다. 지금 입력에서는 점수에 닿지 않는다.

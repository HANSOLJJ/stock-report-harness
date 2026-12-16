---
area: facts
reviewer_agent: fact-checker
model: sonnet
session: claude-12q3-review-2026-12-16
reviewed_at: 2026-12-16
---
검토자: fact-checker(사실·출처, Sonnet). 갱신 범위 판단 166건의 올릴·내릴 근거 줄과 판정 문장의 숫자를 전수로 대조했다.
결과: pass

## RESULT

점수·순위·체크리스트 판정을 바꾸는 사실 오류는 찾지 못했다. 발견 6건은 모두 점수에 닿지 않아 「다음 실행 과제」로 넘긴다. 이 가운데 F-1(Anthropic 3분기 영업손익을 "미확인"으로 적은 두 문장)은 확정 근거가 이미 있는데 쓰지 않은 것이라 문장을 고치는 편이 좋다. 코디네이터가 같은 묶음에서 고치기로 하면 판단 두 건의 판정 칸만 다시 쓰면 된다.

기계 점검 결과는 다음과 같다.
- 관측 `source_id`, 판단 `source_ids`, 근거 `source_id`, 트리거 178건의 `evidence_ids`·`source_ids` 는 모두 `sources.json` 과 근거 장부에 있다(위반 0).
- `published_at_utc` 가 `info_cutoff`(2026-12-15) 를 넘는 근거는 0건이다.
- 근거 2,039건이 모두 `confirmed` 이고 `reviewer`·`reviewed_at` 이 있다. `status: new` 판단이 `candidate` 근거를 인용한 경우는 없다.
- URL 이 `null` 인 출처 11건은 모두 이전 실행에서 이어진 것(기준선 문서, SEC-FACTS-F6, YF 묶음, Anthropic·OpenAI 자금 조달 보도자료)이고 `note` 가 있다.
- 갱신 판단 약 1,794 개 올릴·내릴 줄의 `[EV-…]` 표지는 모두 확정 근거를 가리킨다. 줄의 수치 212곳(연도·한 자리 정수 제외)을 발췌·`locator`·원문과 맞췄고, 어긋남은 아래 발견 외에 없다. 원문에만 있고 발췌에 없는 값(Amazon 10-Q 주석 8 표의 온라인·3P·오프라인 행, NVIDIA 10-Q 표 값, Palantir 13G/A 13.4%, Alphabet 10-Q 의 EC 항소 문장, TSMC VIS 152,000천주, Anthropic 424B4 Micron $1.0B, Apple 8-K 채권 합계 $7.5B)은 `locator` 로 원문에서 찾았고 guide 5.7 대로 허용된다.
- 늦게 확정한 다섯 근거를 원문과 맞췄다. EV-openai-190·EV-spacex-xai-142(qz.com 기사 본문)는 첫 문단과 두 인용이 같다. EV-anthropic-275(GDPval-AA 표)는 1~3위(Opus 5.5 1866·Kimi K3.1 Pro 1860·Muse Wonder Full 1857)와 오차 ±26·27·25 가 같고 Google 첫 모델이 15위(1733)라 3위 안에 없다는 줄도 맞다. EV-anthropic-276·EV-alphabet-159(코딩 에이전트 지수 표)는 순서와 59/58/55/54/53 이 같다.
- 신규 관측 172건 가운데 NVIDIA `supplier_customer_investments.2026-07-26.12q3`(집행 $99B + 약정 $25B = $124B)은 7월 분기 10-Q 의 "equity investments of $99 billion and equity investment commitments of $25 billion as of July 26, 2026" 와 같다. 같은 날 `.12q3` 보증 합계 $118.0B(3.5+105.0+9.5)와 SB Energy $105B 도 10월 분기 10-Q 주석과 같다. Microsoft `net_income_ttm.12q3` 은 36,629 + 133,749 − 27,747 = 142,631(백만 달러)이고 구성 값 연도·누계 기간 축이 맞다. 소유 범위 `parent_attributable` 근거는 "NetIncomeLoss 태그이고 비지배지분 항목이 없다" 인데 Microsoft 는 비지배지분 줄이 없는 회사라 사실과 합치한다.

## FINDINGS

| ID | 회사·항목·판단 ID | 문제 | 원문 위치 | 고칠 방향 | 점수 영향 |
|---|---|---|---|---|---|
| F-1 | alphabet ⑦ `alphabet.F7`, spacex-xai ⑦ `spacex-xai.F7` | 두 판정 문장이 Anthropic "2026년 3분기 영업손익은 … 미확인" 이라 적는다. Anthropic 424B4 분기 손익표(EV-anthropic-232·233 으로 이미 확정)에 3분기 영업손실 $(567)M 이 있다. 열 수 있는 원문을 쓰지 않은 미확인이다. 같은 묶음에서 amazon `amazon.F7`·microsoft `microsoft.F7` 은 424B4 의 1~9월 영업현금흐름 +$6,569M 과 1~9월 영업손실 $1,260M 을 쓰므로 같은 사실을 회사마다 다른 시점(S-1 상반기 vs 424B4)으로 읽었다. | `data/_sec/docs/d9963e337ebb3739-anthropicpbc-424b4.htm` 의 분기 연결손익계산서(2026년 3분기 열) | 판단 재료 아닌 문장 수정. 두 판정 칸의 입력을 424B4 로 맞추고 EV-anthropic-232·233 표지를 단다. | 없음(추정). Anthropic 이 조달 의존 고객이라는 ⑦ 가로축 읽기와 두 회사의 "작음" 칸은 그대로다. |
| F-2 | palantir ④ `palantir.F4`, ⑨ `palantir.F9` | 올릴 근거 줄은 EV 가 가리키는 2025-07-01~2026-06-30 창(영업이익률 42.8%, FCF +$3.36B)이고 판정 문장은 2026-09-30 창 값(45.6%, FCF +$4,054M)을 쓴다. 후자는 관측 `palantir.operating_income_ttm.12q3`·`palantir.fcf_ttm.12q3` 에서 오며 3분기 10-Q 손익계산서·현금흐름표를 가리키는 새 근거가 없다. | 관측 구성 값은 3분기 10-Q 에서 계산한 파생값이라 추적은 되나 EV 표지가 없다. | 3분기 10-Q 손익계산서·현금흐름표 발췌를 확정 근거로 더하고 줄에 표지를 단다. | 없음. 두 값 모두 임계 위라 칸이 같다. |
| F-3 | microsoft ① `microsoft.F1.m365_commercial`, ④ `microsoft.F4` | 값(27,778 / 합계 233,726 / 67.46%)은 재계산이 맞지만 EV-microsoft-065(8-K 재작성본)만 인용한다. Q1 FY27 10-Q 의 제품·서비스별 매출 표를 직접 가리키는 근거가 없다. | 출처 `SRC-EDGAR-000119312526436133` 제품별 매출 표 | 10-Q 표 발췌를 확정 근거로 더한다. | 없음. |
| F-4 | openai·anthropic 근거 장부(EV-openai-190, EV-anthropic-275) `relevance` 문구 | EV-openai-190 의 `relevance` 에 "Astra 모델 접근도 넓힌다" 가 있으나 qz.com 원문에 없다. EV-anthropic-275 의 `relevance` 에 있는 "OpenAI 첫 모델 39위(GPT-5.6 Sol 1622)" 는 상위 15위 표에서 확인하지 못했다. 두 문장을 인용한 판단은 없다. | qz.com 기사, Artificial Analysis GDPval-AA 표 | `relevance` 문장을 원문에 있는 것만 남기거나 근거를 더해 다시 쓴다. | 없음. |
| F-5 | alibaba ⑧ `alibaba.F8` | "약 0.25배" 는 2,621.53 ÷ 10,236.70 = 0.256 이라 "약 0.26배" 가 맞다. | 판정 문장 계산 | 반올림 수정. | 없음. 구간이 같다. |
| F-6 | openai ②·③, meta ②, spacex-xai ② | 범위 누락 후보. 2026-12-15 Artificial Analysis 읽기(종합 지수 Fable 5.2 65 · GPT-6.3 Astra 64, GDPval 상위 3, 코딩 에이전트 지수)는 Anthropic ①②, Alphabet ② 에 쓰였다. OpenAI ②③(`openai.F2.model`)은 2026-10-08 읽기(GPT-6 Astra 53)에 머물러 있고 Meta·SpaceX-xai ② 성능 도약도 다시 읽지 않았다. 이들은 갱신 범위 밖이지만 같은 사건이 닿는 회사다. | Artificial Analysis 2026-12-15 | 규칙 일관성 리뷰어가 같은 층 경쟁사 교차표에서 판단한다. 필요하면 `scope --add`. | 알 수 없음(추정조차 못 함). OpenAI ② 가 움직이면 순위 변동 가능. |

확인하지 못한 것.
- Oracle 의 2026-11-30 분기 10-Q 가 12-15 까지 제출되지 않았다는 사실을 SEC 에서 직접 확인하지 않았다. 판단은 미제출을 전제로 8-31 값을 쓰고 날짜 불일치를 문장에 밝혔다.
- 관측 `tsmc.income_tax_ttm.12q3` 의 구성 값(NT$326,266,060천 / 239,318,192천 / 418,345,489천)과 `alibaba.net_cash.12q3` 의 차입금 합 267,209백만 위안은 캐시된 원문 매핑이 어긋나 문서에서 직접 못 찾았다. TSMC 설비투자 관측은 EV-tsmc-137 본문으로 확인했다. 두 관측의 합계 산식은 맞다.

미확인 표기 점검. 미확인·찾지 못했다 계열 문장 419개 중 약 240개를 읽었다. 확정 근거에 없음이나 발행사 미공시를 `not_disclosed_confirmed` 와 `unverified` 로 구분한 표기는 대체로 일관한다. 확인된 미공시로 쓴 곳의 대표 사례인 alibaba ⑨ 게이트 4 의 "계약 수입 미공시" 는 EV-alibaba-051(20-F 가 1년 이하 계약 간편법을 선언하고 문서 전문에 잔여 수행의무 금액이 없음)이 같은 원문에서 받치므로 확인된 미공시로 인정한다. NVIDIA 공급자 지원 비중의 정의 한계, Microsoft ④ 마진·플랫폼 칸 배치 등 사용자 결정 대기 항목은 발견으로 올리지 않았다. 남은 약 180문장은 전수로 읽지 못했다.

## CHECKLIST

| Q | 결과 | 사유 |
|---|---|---|
| Q01 | not_applicable | 감점 중복은 규칙 일관성 영역에서 판정한다. |
| Q02 | not_applicable | 지표와 칸 정의의 맞음은 규칙 일관성 영역에서 판정한다. |
| Q03 | not_applicable | 회사 간 잣대는 규칙 일관성 영역에서 판정한다. 사실 면에서 F-1(같은 Anthropic 사실의 시점 차이)과 F-6(Artificial Analysis 재읽기 범위)을 그쪽 판정 재료로 넘긴다. |
| Q04 | not_applicable | 밸류에이션 판정은 규칙 일관성 영역이다. |
| Q05 | pass | 이번 실행에서 1차 근거가 이해당사자 조사기관 수치만으로 서는 판단을 찾지 못했다. 출처 장부의 이해상충 표기는 점검 대상이 아니다. |
| Q06 | not_applicable | 볼륨·가치 구분은 규칙 일관성 영역이다. 인용한 토큰 수치의 값은 원문과 같다. |
| Q07 | not_applicable | 규칙 일관성 영역이다. |
| Q08 | not_applicable | 규칙 일관성 영역이다. |
| Q09 | pass | 계획·미개시 항목을 현재 사실로 적은 줄이 없다. Oracle 의 미제출 10-Q 는 8-31 값과 날짜 불일치를 문장에 밝혔다. |
| Q10 | not_applicable | 규칙 일관성 영역이다. |
| Q11 | not_applicable | 규칙 일관성 영역이다. |
| Q12 | not_applicable | 규칙 일관성 영역이다. |
| Q13 | not_applicable | 규칙 일관성 영역이다. |
| Q14 | not_applicable | 규칙 일관성 영역이다. |
| Q15 | not_applicable | 규칙 일관성 영역이다. |
| Q16 | not_applicable | 규칙 일관성 영역이다. |
| Q17 | not_applicable | 규칙 일관성 영역이다. |
| Q18 | not_applicable | 규칙 일관성 영역이다. |
| Q19 | not_applicable | 규칙 일관성 영역이다. |
| Q20 | not_applicable | 규칙 일관성 영역이다. |
| Q21 | not_applicable | 규칙 일관성 영역이다. |
| Q22 | not_applicable | 규칙 일관성 영역이다. |
| Q23 | pass | 비교한 Artificial Analysis 점수는 같은 지수 표 안의 값이다. 한쪽만 벤더 하네스인 비교를 쓴 줄은 보지 못했다. |
| Q24 | not_applicable | 규칙 일관성 영역이다. |
| Q25 | not_applicable | 규칙 일관성 영역이다. |

## 다음 실행 과제

- F-1 처리. 424B4 분기 손익표로 Anthropic 3분기 영업손익을 두 판단에 반영하고 다섯 회사가 같은 시점·같은 표를 쓰게 맞춘다.
- F-2·F-3. 갱신 판단의 숫자가 관측에서만 오는 줄(Palantir 3분기 창, Microsoft 10-Q 제품별 표)에 확정 근거를 더한다. 값은 맞다.
- F-4·F-5. `relevance` 문구와 반올림 정리.
- F-6. 같은 층 경쟁사 비교에서 OpenAI·Meta·SpaceX-xai ② 가 2026-12-15 읽기와 맞는지 규칙 일관성 리뷰가 본다.
- 미확인 문장 나머지 약 180개와 TSMC·Alibaba 관측 구성 값은 다음 실행에서 전수로 확인한다.

사용자 결정 대기(발견이 아님). Microsoft FY2027 부문 개편으로 Intelligent Cloud 클라우드 마진 칸이 6월에 묶인 것, NVIDIA 공급자 지원 비중의 정의 한계, Alphabet ③ "Gemini 앱 10억" 정의와 Network B 가격 0 읽기, Anthropic ⑨ G4 `coverage_comparable: yes`, Microsoft ④ 마진(전사 47.1%)과 데이터 플랫폼 층의 Productivity·서버 라이선스 배치, 다중 모델 라우터의 ③ 카운터 포지셔닝 여부, ⑤⑦ Cursor 전선 읽기와 ③ 가속 미확인 처리.

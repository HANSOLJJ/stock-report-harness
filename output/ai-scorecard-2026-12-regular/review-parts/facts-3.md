---
reviewer_agent: fact-checker
session: facts-3-regular-2026-12
reviewed_at: 2026-12-23
---
검토자: fact-checker
결과: needs_fix

## 요약

- 맡은 81건은 모두 현재 판단이 인용합니다. 인용되지 않는 근거는 없습니다.
- 확인됨 55건, 원문은 막혔거나 모자라지만 다른 근거·원문이 받침 9건, 확인할 수 없고 받치는 근거도 없음 15건, 원문과 어긋남 2건입니다.
- 점수와 순위를 바꾸는 발견은 없습니다. `needs_fix` 는 기준일 현재 사실과 다른 문장 두 가지 때문입니다.

## 발견 (needs_fix)

### 1. OpenAI ① `openai.F1.chatgpt_api`, EV-openai-053 (함께 인용한 EV-openai-147)

- 지금 문장은 올릴 근거의 "Pro 200 은 월 $200 을 유지하고 새 가입분의 포함 사용량을 이전보다 줄였다"와, 판정 칸의 "Pro 200 의 포함 사용량을 줄인 것은 올리는 쪽"입니다.
- 도움말 원문(2026-12-23 에 받음, "Updated: yesterday")은 2026년 10월에 9월 29일 메일로 알린 Pro 200 감축을 취소했고, 신규 가입자와 기존 가입자의 포함 사용량이 같다고 적습니다("we canceled the reduction announced in the September 29 email"). 발췌의 감축 문장은 지금 원문에 없습니다.
- 고칠 값은 올릴 근거의 그 줄을 빼고 판정 칸의 Pro 200 구절을 지우는 것입니다. EV-openai-053 의 발췌와 relevance 도 다시 써야 합니다. `draft.md` 의 같은 문장도 다시 렌더링해야 합니다.
- 점수 영향은 없습니다. ① 가격 실측은 `declined_or_cut` 이고 이 줄은 올리는 쪽이었습니다.

### 2. OpenAI ⑨ `openai.F9`, EV-openai-047

- 지금 문장은 판정 칸과 내릴 근거의 "2026년 손실 전망은 비GAAP 약 $14B 에서 GAAP 약 $62B 까지"입니다.
- 원문(futuresearch.ai, "Updated November 26, 2026")은 GAAP 전망을 $65B(p10 $53.3B, p90 $90.7B)로 적고 10월의 $63B 에서 올렸다고 밝힙니다. 기준일 현재 $62B 는 옛 값입니다.
- 고칠 값은 $65B 이고, 근거 발췌도 새 문장으로 바꿔야 합니다.
- 점수 영향은 없습니다. 같은 판정 칸이 적듯 비상장 경로에서는 이 값이 점수에 닿지 않습니다.

## 확인할 수 없고 받치는 근거도 없음 (15건)

점수 영향 열에서 ⑤ 전선은 `work/score.py <회사> F5 --path` 로 봤습니다. alibaba·meta·microsoft·tesla 는 `band: cost` 라 비용형 전선 하나가 빠져도 감점이 같고, openai 의 `structural_unknown` 은 이 전선들이 아닌 두 전선(Cursor, Musk 영리 전환 청구)에서 나옵니다. 다른 칸은 판정 입력이 이 근거의 값에 기대지 않는지를 입력 칸으로 확인했습니다. 점수에 닿는 것은 없습니다.

| 근거 | 회사·항목·줄 | 확인하지 못한 것과 이유 | 점수 |
| --- | --- | --- | --- |
| tesla-034 | tesla ⑧ 올릴 근거 "AI5 는 파운드리마다 두 변형" | 기사가 개정돼 그 문장이 없습니다. 지금 원문은 TSMC 와 삼성이 AI5 를 만든다고만 적습니다. 두 변형을 받치는 다른 근거가 없습니다. | 닿지 않음 |
| alibaba-106 | alibaba ⑤ 내릴 근거, 중국 전선 | 본문이 회원 전용입니다. 제목(2026-09-20, Meituan·Alibaba 계열사의 반독점 위반 가능성 조사)만 보입니다. Hangzhou Taomei, 베이징 지국, 부정경쟁 혐의는 확인하지 못했고 제목은 반독점이라고 적습니다. | 닿지 않음 |
| alphabet-037 | alphabet ②(user_platform) 올릴 근거, amazon ③(user_platform) 내릴 근거 | Yahoo 주소가 404 입니다. 검색 위 AI 답변은 alphabet-107 이 AI Mode 로 받치지만 지도·Gmail·Chrome 각 10억 명은 받치는 근거가 없습니다. | 닿지 않음 |
| alphabet-114 | alphabet ①(search) 올릴·내릴 근거, ③(user_platform) 내릴 근거 | TheStreet 403. Bank of America 설문을 받치는 다른 근거가 없습니다. | 닿지 않음 |
| apple-083 | apple ④ 기기 칸, ②(device) 올릴 근거, ③(device) 올릴 근거 | Business Wire 가 403·접근 거부입니다. 새 Apple TV 4K 의 Siri AI 발표를 받치는 다른 근거가 없습니다(apple-068 은 제품 존재만). 기기 칸 `sold` 와 ③ 가속도 `none` 은 그대로입니다. | 닿지 않음 |
| meta-008 | meta ⑤ 내릴 근거, 영국 Ofcom 전선 | Reuters 차단. | 닿지 않음 |
| meta-052 | meta ⑤ 내릴 근거, 플로리다 전선 | Reuters 차단. Meta 10-Q(2026-09-30)는 플로리다 검찰총장 사건이 합의에서 빠졌다는 것만 받치고 임시 금지명령의 내용은 적지 않습니다. | 닿지 않음 |
| microsoft-042 | microsoft ⑤ 내릴 근거, 이탈리아 전선 | Economic Times 는 브라우저 도구가 접근을 거부했습니다. 뒷절(Xbox 클라우드 이용 시간 조사)은 microsoft-142 가 받칩니다. 앞절(게임 내 가상화폐 조사)은 받치는 근거가 없습니다. | 닿지 않음 |
| nvidia-132 | nvidia ⑧ 올릴 근거, 삼성전기 2.6조 원 | Reuters 차단. | 닿지 않음 |
| openai-009 | openai ⑤ 내릴 근거, 'Astra' 상표 전선 | Reuters 차단. | 닿지 않음 |
| openai-060 | openai ⑤ 내릴 근거, 캘리포니아 소환장 전선 | Security Boulevard 봇 확인 화면. | 닿지 않음 |
| openai-168 | openai ⑤ 내릴 근거, LASST 전선 | Politico 는 브라우저 도구가 사유를 요구해 열지 않았습니다. | 닿지 않음 |
| palantir-028 | palantir ⑤ 내릴 근거 뒷절, ①(government) 내릴 근거 | FT 는 브라우저 도구가 사유를 요구해 열지 않았습니다. ⑤ 앞절은 palantir-063 이 받칩니다. 주택·지역사회부의 자체 시스템 이전은 받치는 근거가 없습니다. | 닿지 않음 |
| palantir-065 | palantir ⑧ 올릴 근거, ④ 모델 칸 | MarketBeat 봇 확인 화면. palantir-040 은 제3자 LLM 접속만 받치고 다섯 회사 이름은 받치지 않습니다. | 닿지 않음 |
| tesla-127 | tesla ⑤ 내릴 근거, Cybercab 전선 | Reuters 차단. 10-Q(2026-09-30)에 NHTSA 조사 문장이 없고 다른 근거도 없습니다. | 닿지 않음 |

## 원문은 막혔지만 다른 근거·원문이 받침 (9건)

| 근거 | 받치는 것 |
| --- | --- |
| alphabet-050 | alphabet-009(Reuters 전재) |
| alphabet-113 | alphabet-138(10-Q). 항소 사실은 alphabet-005(확인됨) |
| anthropic-046 | anthropic-002(Reuters 전재) |
| apple-028 | alphabet-140(10-Q, 법무부·주 검찰 항소) |
| apple-082, apple-092 | apple-135(Apple 매장 판매), apple-124(협력사 프로그램). LG·Schneider 와 함께 설계했다는 구절은 135 의 LG 제품명 말고는 받치는 문장이 없습니다. |
| meta-010 | meta-116, meta-096(10-Q, FTC 항소) |
| tesla-124 | tesla-117($20B 초과). 직전 "$25B 초과"는 Tesla 10-Q(2026-06-30, `data/_sec/docs/785d7141a650f1da-tsla-20260630.htm`)에 있고 근거 번호는 없습니다. |
| tesla-125 | tesla-022(2분기 55% 초과), tesla-106 과 같은 3분기 주주 자료의 "nearly twenty percentage point sequential increase" |

## 확인됨 (55건)

tesla-032, tesla-033, openai-026, anthropic-101, nvidia-066, alphabet-005, alibaba-018, alibaba-060, alibaba-105, alphabet-044, alphabet-048, alphabet-064, alphabet-072, amazon-060, anthropic-012, anthropic-229, apple-020, apple-027, apple-042, apple-045, apple-084, meta-129, meta-130, meta-138, nvidia-079, nvidia-083, openai-069, openai-070, openai-105, openai-178, openai-180, openai-181, oracle-052, oracle-053, oracle-054, oracle-055, oracle-068, oracle-070, oracle-071, oracle-076, oracle-090, oracle-092, oracle-093, oracle-094, palantir-008, spacex-xai-017, spacex-xai-120, spacex-xai-122, spacex-xai-123, tesla-061, tesla-062, tsmc-096, tsmc-119, tsmc-128, tsmc-129.

- openai-026 은 페이지가 2026-11-01 에 갱신돼 509k·421MW 가 1,019k·824MW 로 바뀌었습니다. 판단이 쓰는 "칩은 Oracle 소유, OpenAI 사용"은 그대로입니다.
- tesla-032, tesla-033 은 기사가 개정돼 인용문 글자는 다르지만 "약 5배"와 "Optimus·슈퍼컴퓨터용" 뜻은 있습니다.
- anthropic-101 은 Max 카드 문구만 바뀌었고 Pro·Max 요금제는 그대로입니다.

## 본 범위

`facts.md` 38행의 10건과 41행의 71건입니다. 저장본 대조, `page-get`, 앱 안 브라우저로 봤고 User-Agent 를 바꾸거나 봇 확인 화면을 넘지 않았습니다. 긴 발췌는 핵심 낱말과 숫자를 원문에서 찾아 대조했고 모든 글자를 맞추지는 않았습니다. Reuters 는 2개 주소(alphabet-050, tesla-127)에서 401 "Access is temporarily restricted" 가 나와 나머지 Reuters 주소는 다시 시도하지 않았습니다.

## 체크리스트 (맡은 번호와 결과·근거)

| 번호 | 결과 | 근거 |
| --- | --- | --- |
| Q05 | pass | 맡은 근거의 2차 보도 등급이 판단 문장에 적혀 있습니다. 이해상충 표기는 점검하지 않았습니다. |

## 다음 실행 과제

1. Morningstar 가 2026-12-21 에 Alibaba 의 해자 등급을 점유율 하락을 이유로 Narrow 로 내렸다는 노트 제목이 alibaba-060 페이지에 있습니다. 본문은 읽지 않았습니다. alibaba-060(2025-02-21)보다 새 자료입니다.
2. 막히는 매체(Reuters, Business Wire 등)의 근거는 확정할 때 본문을 저장하거나 전재본·1차 자료를 함께 답니다.
3. 갱신되는 페이지(OpenAI 도움말, FutureSearch, Epoch, Tech Insider)는 확정할 때의 본문을 보존하고 다음 실행에서 다시 읽습니다.

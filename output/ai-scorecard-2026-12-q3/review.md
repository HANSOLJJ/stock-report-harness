---
slug: ai-scorecard-2026-12-q3
report_type: ai_scorecard
status: pass
created_at: 2026-12-15
plan_source: output/ai-scorecard-2026-12-q3/plan.md
research_source: output/ai-scorecard-2026-12-q3/research.md
draft_source: output/ai-scorecard-2026-12-q3/draft.md
results_hash: 5b813e3724e5bff2cd4a8cb4c2149fc1dc6ba91d70e7b8db7fbb84df65402066
draft_hash: a195fc969dad63c017faba23ae42806e9bd62c5c4428ca07aced313f953074ea
review_type: separate-session-4way
review_execution: separate_subagent_sessions
reviewers:
  - "fact-sources: fact-checker (Sonnet) — pass"
  - "financial-calc: 재무 계산 리뷰어 (Sonnet) — needs_fix → 확인 리뷰 pass"
  - "rule-consistency: 규칙 일관성 리뷰어 (Opus high) — needs_fix → 확인 리뷰 pass"
  - "output-readability: report-designer (Sonnet) — needs_fix → 확인 리뷰 pass"
---
# 리뷰 — 2026-12 3분기 실적과 Anthropic 상장 반영

각 영역은 가능하면 독립 세션에서 검토하고 실제 수행자·결과를 남긴다. 수행하지 않은 검토를 pass 로 표시하지 않는다.

## 검토 영역

| 영역 | 검토 대상 | 검토자 | 결과 | 요약 |
| --- | --- | --- | --- | --- |
| 사실·출처 | 숫자·기업 귀속·기준 시점·공시·뉴스·부재 주장 | fact-checker (Sonnet, 별도 세션) | pass | 갱신 범위 판단 166건의 올릴·내릴 근거 줄과 판정 숫자를 전수로 대조했다. F-1(Anthropic 3분기 영업손익을 미확인으로 둠)은 수정 묶음에서 424B4 분기표로 고쳤고, F-5 는 리뷰어가 다른 매출로 나눈 것이라 그대로 둔다. review-parts/facts.md |
| 재무 계산 | EPS·환율·ADR·TTM·FCF·런웨이·약정·단위·부호 | 재무 계산 리뷰어 (Sonnet, 별도 세션) · 확인 리뷰 (Opus high) | pass | 1차 needs_fix 1건(⑥ 이익 조정이 평가손익 구성 태그 중복으로 건너뛰어짐)을 관측 네 건의 구성 성분 태그로 고쳤다. Alphabet ⑥ −4 → −1, Amazon ⑥ −6 → −4. 확인 리뷰가 풀림을 확인했다. review-parts/finance.md, confirm.md |
| 규칙 일관성 | factor 정의·상하한·예외·중복 속성·정성 승계·전 기업 동일 기준 | 규칙 일관성 리뷰어 (Opus high, 별도 세션) · 확인 리뷰 (Opus high) | pass | 1차 needs_fix 2건(R-1 Q13, R-2 Q03)을 판단 재료로 고쳤다. Amazon ⑤ 11 → 10. 사건 교차표·미확인 방향표·근거 등급표는 review-parts/rules.md 에 있고, 확인 리뷰가 수정 뒤 잣대를 다시 대조했다. review-parts/confirm.md |
| 출력·가독성 | 표·카드·근거·차트·이력 일치, 낡은 비교 문장, 모바일·단일 HTML | report-designer (Sonnet, 별도 세션) · 확인 리뷰 (Opus high) | pass | 1차 needs_fix 5건(O-1 낡은 보증 설명, O-2 미인출 여신 중복, O-3·O-4 트리거 옛 값, O-5 범위 밖 카드 표시)을 렌더러(cf5a4c6)·트리거 문장으로 고쳤고 확인 리뷰가 draft 에서 확인했다. HTML 검사는 빌드 뒤 --require-html 로 본다. review-parts/output.md, confirm.md |

결과는 pass / needs_fix / blocked 중 하나. 네 영역이 모두 pass 이고 체크리스트에 fail 이 없을 때만 frontmatter `status: pass`.
**승계 판단 예외(AGENTS.md 리뷰 범위 · 기업 추가 실행에만, rules.md 2.9)** — 정기 실행에서는 체크리스트 fail 이 하나라도 있으면 `status: pass` 가 아니다. 기업 추가 실행에서는 체크리스트 fail 의 사유가 `carried_score` 로 승계한 판단의 기존 논리이고, 이번 실행이 그 판단에 쓰인 잣대를 바꾸지 않았으며, 규칙 파일 `open_tensions` 에 재검토 시점과 함께 등록됐다면 `status: pass` 를 막지 않는다. 이때 해당 fail 과 **긴장 번호**(예: `TEN-RC-02`)를 근거 칸에 그대로 적는다. 이번 실행이 바꾼 잣대가 닿는 승계 판단은 이 예외가 아니다 — 한 회사에 새 잣대를 댔으면 같은 잣대가 닿는 모든 회사에 대야 한다(Q03).

## 체크리스트

| ID | 검사 초점 | 결과 | 근거 |
| --- | --- | --- | --- |
| Q01 | 이 감점, 다른 칸에서 이미 셌나? | pass | Alibaba 칩 금지는 ⑧ 지정학, 1260H 는 ⑤ 에만 둔다. NVIDIA 수출 통제는 ⑤ 비용형이고 ⑧ 지정학 칸은 대만 공급이 정한다. SpaceX 는 OpenAI 공급 위험을 ⑧ 에만 둔다. |
| Q02 | 이 지표가 이 칸의 정의에 맞나? | pass | ① D·E 는 회사 몫 시장 자료만 쓰고 줄이 시장보다 넓으면 50% 반영했다. 시장 전체 성장률을 ① 에 넣은 곳이 없다. |
| Q03 | 회사마다 같은 잣대인가? | pass | 1차 리뷰 R-2(Amazon ⑤ 가 클라우드를 파는 신규 고객 Oracle 을 다른 잣대로 뺌)는 Amazon ⑤ 에 같은 성격의 전선을 더해 풀었다. 확인 리뷰가 Amazon·Oracle·SpaceX·Microsoft·Alphabet 다섯 곳의 클라우드 판매 고객 읽기를 사건 교차표로 대조했다(review-parts/confirm.md). 그 밖의 쌍 비교는 review-parts/rules.md 표대로 이유가 선다. |
| Q04 | 시총 크기를 밸류에이션으로 착각했나? | not_applicable | ⑥ 밸류에이션은 재무 계산 영역에서 본다. 이 영역에서 시총 크기를 판단 재료로 쓴 문장은 찾지 못했다. |
| Q05 | 출처가 이해당사자인가? | pass | 이해당사자 출처를 1차 근거로 쓴 자리는 등급을 적었다(벤더 자체 벤치마크는 성능 판정에 쓰지 않음). 표기 누락은 fail 사유로 삼지 않는다. |
| Q06 | 볼륨인가 가치인가? | pass | Bedrock 토큰 17배는 사용량이라 채택 배수에서 뺐고, 토큰 처리량은 모델 층 가속도로만 썼다. |
| Q07 | "안 만든 것"을 카운터 포지셔닝으로 셌나? | pass | 모델을 안 만든 것을 ③ 으로 센 곳이 없다. Oracle ③ 클라우드는 same 0 이다. |
| Q08 | 적대세력을 수로 셌나, 성격으로 셌나? | pass | ⑤ 는 전선의 성격(비용형·구조형·미확인)으로 세고 수로 세지 않았다. |
| Q09 | 미래 계획을 현재 점수에 넣었나? | pass | Ergo·Gemma 의 회수 매출, Alibaba 클라우드 성장 목표, Oracle 선지급 계획은 점수에 넣지 않았다. |
| Q10 | 거리를 가속도로 착각했나? | pass | ③ 가속도는 두 기간 배수의 비로 쟀다. 누적 성과를 가속도로 쓴 곳이 없다. |
| Q11 | 순적자를 실격 사유로 썼나? | not_applicable | ⑨ 게이트 계산은 재무 계산 영역에서 본다. 규칙상 Anthropic 은 손실 곡선 뒤 G4 를 계산했고 실격으로 쓰지 않았다. |
| Q12 | ③ 세 기준을 동등하게 쟀나? | pass | 모방 불가능성 8 없이 층 16점 이상을 받은 곳이 없다. 최고 ③ 층은 Microsoft 응용 10. |
| Q13 | "공짜로 뿌린다"를 곧바로 카운터 포지셔닝으로 셌나? | pass | 1차 리뷰 R-1(Amazon·Alphabet ③ 클라우드가 회수 장치 미확인인 무료 배포를 '장치 있음'으로 셈)은 두 층의 별도 수익모델을 미확인(2.4)으로 바꿔 풀었다. Microsoft Phi-4·NVIDIA Nemotron·Alibaba Qwen 은 회수 장치 근거가 있음을 확인 리뷰가 대조했다. |
| Q14 | 아직 안 끝난 승부를 끝난 것처럼 쟀나? | pass | 문 닫힘 증거(`door_closed_at`)를 받은 층이 없다. |
| Q15 | ⑤에서 "공짜 사용자"를 아군으로 셌나? | pass | 파생모델 수·개발자 수를 ⑤ 동맹으로 센 곳이 없다. Bedrock 의 다른 제공사 모델은 떠날 수 있어 동맹에서 뺐다. |
| Q16 | ①을 사업마다, ②③을 층마다 나눠 쟀나? | pass | Microsoft 여덟 줄과 여덟 사업이 맞물리고, 각 판매 층에 ②③ 이 있다. Apple 웨어러블을 iPhone 묶음에 넣지 않은 이유가 적혀 있다. |
| Q17 | ②를 "표준 없음"만으로 깎았나? | pass | 표준 선점 0 인 층도 성능 도약·적응 경로를 함께 봤다. |
| Q18 | ⑤에서 관계사를 독립 동맹으로 셌나? | pass | 관계사(Ant Group 등)를 독립 동맹으로 센 곳이 없다. |
| Q19 | ⑤에서 "받은 투자"를 곧바로 지분 동맹으로 셌나? | pass | Anthropic 이 받은 투자는 이정표 조건부 추가 출자 약정이 있는 상대만 지분 동맹으로 셌다. NVIDIA·TSMC·Microsoft 의 Anthropic 출자는 출자한 쪽에서만 센다. |
| Q20 | 조달을 동맹으로 셌나? | pass | Apple 의 Qwen·Gemini, Oracle 의 Gemini·Grok 탑재, Amazon 의 NVIDIA GPU 구매는 조달로 뺐다. |
| Q21 | 동맹이자 의존인 관계를 한쪽에서만 셌나, 또는 같은 속성을 양쪽에서 셌나? | pass | 상대가 떠날 수 있나(⑤)와 내가 떠날 수 있나(⑧)를 나눴다. Oracle 신규 OCI 계약은 Oracle ⑤ 와 Alphabet·Meta ⑧ 에서 서로 다른 속성으로 읽었다. |
| Q22 | 지분 평가이익을 ⑦ 순환금융 증거로 셌나? | pass | 지분 평가이익을 ⑦ 에 넣은 곳이 없다. ⑦ 은 열네 곳 모두 조달 의존 비중과 내 돈의 회귀 두 칸으로만 정했다. |
| Q23 | 벤치마크를 서로 다른 하네스끼리 비교했나? | pass | Coding Agent Index 는 회사별 에이전트 제품(벤더 하네스)끼리 견주는 표이고 Alphabet·Anthropic 에 같은 표를 댔다. |
| Q24 | 끝난 싸움을 ② 표준 선점·③·⑤ 적대에 셌나? | pass | 끝난 사건(Oracle 개인정보 합의 지급, Microsoft 클러스터 미갱신, VA 청문)을 전선으로 세지 않았고, MCP 는 2년 안 새 지원 날짜로 셌다. |
| Q25 | 매출 몫이 없는 층의 강점을 옮겨 셀 때 원칙을 지켰나? | pass | 모델 순위를 클라우드·사용자 플랫폼 층의 성능 도약으로 옮기지 않았다. 무료 모델 전략은 돈을 거두는 클라우드 층에서 셌고, 매출 줄 없는 개발 플랫폼 규격은 무게 0 층에 둔다. |

결과는 pass / fail / not_applicable. not_applicable 도 근거가 필요하다.

## 발견 사항

- 1차 리뷰(2026-12-16, 네 영역 별도 세션): 사실 pass, 재무·규칙·출력 needs_fix. 발견 원문은 `review-parts/facts.md`·`finance.md`·`rules.md`·`output.md` 에 있다.
- 수정 묶음 한 번: ⑥ 평가손익 관측 네 건의 구성 성분 태그, Amazon·Alphabet ③ 클라우드 층 별도 수익모델 미확인(R-1), Amazon ⑤ Oracle 전선(R-2), Alphabet·SpaceX ⑦ 의 Anthropic 최근 1년 창(F-1), NVIDIA 7월 공급자 지원 관측 정의 문구, 트리거 일곱 건(TRG-058·070·162·163·280·400·401) 문장, 렌더러 세 곳(cf5a4c6), 점수가 바뀐 네 회사 요약(PRP-015~018).
- 확인 리뷰(Opus high, 별도 세션) pass: 1차 needs_fix 여덟 건이 모두 풀렸고 점수·순위·체크리스트를 바꾸는 새 발견이 없다. 점수에 닿지 않는 여덟 건은 `review-parts/confirm.md` 「다음 실행 과제」에 있다.
- 실적 반영 실행의 범위 밖 불변은 `scorecard_cli.py diff ai-scorecard-2026-12-q3 --against ai-scorecard-2026-10-q3c` 로 갈음한다(1층·2층 통과, 종료 코드 0, 수정 묶음 뒤 다시 돌림).

## 판정

- results_hash `5b813e3724e5bff2…` · draft_hash `a195fc969dad63c0…` 기준 검토. 자료·규칙·판단·초안이 바뀌면 이 리뷰는 무효다(D-10).
- **두 해시의 뜻이 다르다.** `results_hash` 는 `results.json` 에서 `results_hash` 키를 뺀 내용의 정렬 JSON 해시이고(`engine.sha256_obj`) **파일 바이트 sha256 과 다르다.** `draft_hash` 는 초안 **파일 바이트 sha256** 이다. 대조할 때 섞지 않는다.

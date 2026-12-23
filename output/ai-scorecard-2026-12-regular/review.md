---
slug: ai-scorecard-2026-12-regular
report_type: ai_scorecard
status: blocked
created_at: 2026-12-23
plan_source: output/ai-scorecard-2026-12-regular/plan.md
research_source: output/ai-scorecard-2026-12-regular/research.md
draft_source: output/ai-scorecard-2026-12-regular/draft.md
results_hash: 1182ccf2bbca5599b462d29b38f21114aa26bd0526b25289078156433ec730c7
draft_hash: 94493fec9588cfd6c76fbc2dc09183157be59d529e4fa5a6ee654b4be26bc770
review_type: separate-session-4way
review_execution: separate_subagent_sessions
reviewers:
  - "fact-sources: fact-checker·evidence-editor (Sonnet) — needs_fix → 수정, 확인 리뷰에서 문장 두 건 남음"
  - "financial-calc: 재무 계산 리뷰어 (Sonnet) — pass"
  - "rule-consistency: 규칙 일관성 리뷰어 (Opus high) — needs_fix → 수정, 확인 리뷰에서 Q03 fail 한 건 남음"
  - "output-readability: report-designer (Sonnet) — needs_fix → 확인 리뷰 pass"
---
# 리뷰 — 2026년 12월 정기 채점

각 영역은 가능하면 독립 세션에서 검토하고 실제 수행자·결과를 남긴다. 수행하지 않은 검토를 pass 로 표시하지 않는다.

1차 리뷰의 발견을 한 묶음으로 고치고 확인 리뷰를 한 번 했다. 확인 리뷰에서 점수를 바꾸는 발견 한 건(C-1)과 문장 두 건(C-2, C-3)이 남아 `blocked` 로 둔다.

## 검토 영역

| 영역 | 검토 대상 | 검토자 | 결과 | 요약 |
| --- | --- | --- | --- | --- |
| 사실·출처 | 숫자·기업 귀속·기준 시점·공시·뉴스·부재 주장 | fact-checker (Sonnet, 별도 세션 셋) · evidence-editor (Sonnet, 별도 세션 셋) · 확인 리뷰 (Opus high) | needs_fix | 올릴·내릴 근거 2,379줄과 판정 칸의 미확인 문장 785개를 전수로 봤다. 글자 대조에서 어긋난 21건은 표 형식이나 갱신되는 페이지 때문이었고 값이 틀린 것은 찾지 못했다. 원문에 값이 있는데 미확인으로 적은 문장 6건, 출처가 갱신돼 낡은 문장 2건, 발췌가 받치지 않는 줄을 고쳤다. 남은 것은 TRG-094(취소된 Pro 200 사용량 축소를 시행 중으로 적음)와 Alibaba ②③ 의 '같은 정의로 잰'이다. 원문이 막혀 다시 확인하지 못한 근거 15건은 점수에 닿지 않는다. facts.md, facts-2.md, facts-3.md, bullets-1~3.md, confirm.md |
| 재무 계산 | EPS·환율·ADR·TTM·FCF·런웨이·약정·단위·부호 | 재무 계산 리뷰어 (Sonnet, 별도 세션 둘) | pass | ⑥·⑨ 계산 경로, Microsoft 와 Apple 의 ④ 매출 줄 13개, 새 점유율 관측 52건을 원문과 맞췄다. finance.md, finance-2.md |
| 규칙 일관성 | factor 정의·상하한·예외·중복 속성·정성 승계·전 기업 동일 기준 | 규칙 일관성 리뷰어 (Opus high, 별도 세션 둘) · 확인 리뷰 (Opus high) | blocked | 1차 발견을 고쳐 Apple ① 14, OpenAI ② 12, Microsoft ③ 8, Amazon ⑤ 12, Alibaba ② 10 이 됐다. 확인 리뷰에서 Q03 fail 한 건(C-1)이 남았다. 클라우드를 AI 제품 매출로 재는 잣대를 Microsoft 에만 대고, 같은 지표를 2025년 4분기와 2026년 1분기에 밝힌 Alphabet 에는 대지 않았다. rules-layers.md, rules-events.md, confirm.md |
| 출력·가독성 | 표·카드·근거·차트·이력 일치, 낡은 비교 문장, 모바일·단일 HTML | report-designer (Sonnet, 별도 세션) · 확인 리뷰 (Opus high) | pass | 숫자 559건이 모두 맞았다. 부외 약정 칸, Anthropic P/S 칸, 변동 원인 분류의 발견 세 건은 렌더러에서 고쳤고 확인 리뷰가 초안과 미리보기에서 확인했다. output.md, confirm.md |

결과는 pass / needs_fix / blocked 중 하나. 네 영역이 모두 pass 이고 체크리스트에 fail 이 없을 때만 frontmatter `status: pass`.
**승계 판단 예외(AGENTS.md 리뷰 범위 · 기업 추가 실행에만, rules.md 2.9)** — 정기 실행에서는 체크리스트 fail 이 하나라도 있으면 `status: pass` 가 아니다. 기업 추가 실행에서는 체크리스트 fail 의 사유가 `carried_score` 로 승계한 판단의 기존 논리이고, 이번 실행이 그 판단에 쓰인 잣대를 바꾸지 않았으며, 규칙 파일 `open_tensions` 에 재검토 시점과 함께 등록됐다면 `status: pass` 를 막지 않는다. 이때 해당 fail 과 **긴장 번호**(예: `TEN-RC-02`)를 근거 칸에 그대로 적는다. 이번 실행이 바꾼 잣대가 닿는 승계 판단은 이 예외가 아니다 — 한 회사에 새 잣대를 댔으면 같은 잣대가 닿는 모든 회사에 대야 한다(Q03).

## 체크리스트

| ID | 검사 초점 | 결과 | 근거 |
| --- | --- | --- | --- |
| Q01 | 이 감점, 다른 칸에서 이미 셌나? | pass | 대만 생산 집중은 ⑧ 지정학에서만, 수출 통제는 파는 쪽 ⑤ 와 사는 쪽 ⑧ 에서만 셌다. 개시된 리스는 ⑨ 약정에서 빠지고 ⑥ 순현금에 잔액으로만 들어간다. |
| Q02 | 이 지표가 이 칸의 정의에 맞나? | pass | 1차 fail 이던 Microsoft ② 응용(소비자용이 섞인 5.0배)은 업무용 제품만의 10배로, TSMC 스마트폰의 대체 공급은 격차를 재지 않은 칸으로 고쳤고 확인 리뷰가 맞다고 봤다. |
| Q03 | 회사마다 같은 잣대인가? | fail | C-1. AI 제품 매출로 재는 잣대와 마지막 공개 값을 쓰는 잣대를 Microsoft 에 대고 Alphabet 클라우드에는 대지 않았다. 맺은 출자, 조사기관 배수, 가격 칸, 대체 공급 칸은 같은 잣대다(confirm.md 의 Q03 표). |
| Q04 | 시총 크기를 밸류에이션으로 착각했나? | pass | ⑥ 은 성장 조정 PER 과 기업가치 ÷ 매출로만 계산했고 시가총액 크기를 감점 이유로 쓰지 않았다. |
| Q05 | 출처가 이해당사자인가? | pass | 2차 보도와 회사 발표의 근거 등급이 판단 문장에 적혀 있다. 이해상충 표기는 점검 대상이 아니다. |
| Q06 | 볼륨인가 가치인가? | pass | 점유율은 정의표의 시장 구성 줄로 쟀고 토큰·사용자 수를 매출 점유율로 읽은 곳이 없다. |
| Q07 | "안 만든 것"을 카운터 포지셔닝으로 셌나? | pass | 모델을 만들지 않은 것을 ③ 으로 센 회사가 없다. Oracle 클라우드의 별도 수익모델은 0 이다. |
| Q08 | 적대세력을 수로 셌나, 성격으로 셌나? | pass | 비용형 전선이 열여섯인 OpenAI 와 셋인 Oracle 이 모두 비용형 −4 다. 전선 수는 점수에 닿지 않는다. |
| Q09 | 미래 계획을 현재 점수에 넣었나? | pass | Tesla 반도체 제조, OpenAI 칩 배치, Terafab, 영국 게이트키퍼 지정안을 지금 점수에 넣지 않았다. |
| Q10 | 거리를 가속도로 착각했나? | pass | 가속도는 모두 두 기간 배수의 비로 쟀고 한 구간 값뿐이면 자료 없음이다. |
| Q11 | 순적자를 실격 사유로 썼나? | pass | ⑨ 는 손실률·현금흐름·런웨이·커버리지로 계산했고 순손실만으로 실격시킨 곳이 없다. |
| Q12 | ③ 세 기준을 동등하게 쟀나? | pass | 모방 불가능성이 모든 층에서 0 이고 ③ 의 최고 층 점수는 12 라 16 이상이 없다. |
| Q13 | "공짜로 뿌린다"를 곧바로 카운터 포지셔닝으로 셌나? | pass | 별도 수익모델 4 와 6 은 모두 회수 장치가 있고 6 은 회수 매출이 확인된 세 층뿐이다. |
| Q14 | 아직 안 끝난 승부를 끝난 것처럼 쟀나? | pass | 문 닫힘을 인정한 층이 없고 ③ 20점도 없다. |
| Q15 | ⑤에서 "공짜 사용자"를 아군으로 셌나? | pass | 모델 채택, 규격 채택, 오픈웨이트 사용을 동맹에서 뺐다. |
| Q16 | ①을 사업마다, ②③을 층마다 나눠 쟀나? | pass | 1차 fail 이던 응용 층 배수에서 소비자용이 섞인 값을 뺐다. ② 응용과 사용자 플랫폼이 각각 자기 층의 제품으로 재진다. |
| Q17 | ②를 "표준 없음"만으로 깎았나? | pass | 표준이 없는 층도 성능 도약과 채택을 따로 쟀다. |
| Q18 | ⑤에서 관계사를 독립 동맹으로 셌나? | pass | Tesla 와 SpaceX 를 서로 동맹으로 세지 않았다. Ant Group 은 같은 지배주주 아래가 아니라는 이유를 적고 셌다. |
| Q19 | ⑤에서 "받은 투자"를 곧바로 지분 동맹으로 셌나? | pass | 받은 투자는 묶임 증거가 있는 Anthropic 의 세 상대만 셌다. |
| Q20 | 조달을 동맹으로 셌나? | pass | Microsoft 의 Claude 구매, Google 의 SpaceX 컴퓨트 구매, OpenAI 가 공급자에게서 받은 워런트를 동맹에서 뺐다. |
| Q21 | 동맹이자 의존인 관계를 한쪽에서만 셌나, 또는 같은 속성을 양쪽에서 셌나? | pass | Anthropic 의 클라우드 약정은 파는 쪽 ⑤ 에서 떠날 수 없음으로, 사는 쪽 ⑧ 에서 의존으로 나누어 셌다. |
| Q22 | 지분 평가이익을 ⑦ 순환금융 증거로 셌나? | pass | ⑦ 의 두 축 입력에 지분 평가이익이 없다. 평가손익은 ⑥ 의 이익 조정에만 쓰였다. |
| Q23 | 벤치마크를 서로 다른 하네스끼리 비교했나? | pass | 성능 도약은 같은 기관의 같은 판 측정끼리 견줬고 회사 자체 측정은 쓰지 않았다. |
| Q24 | 끝난 싸움을 ② 표준 선점·③·⑤ 적대에 셌나? | pass | 끝난 사건 셋(TSMC–Marlin ITC, Apple–X·SpaceXAI, Palantir–런던 경찰)을 계산에서 뺐고, 점수를 준 두 규격의 새 채택일은 2년 안이다. |
| Q25 | 매출 몫이 없는 층의 강점을 옮겨 셀 때 원칙을 지켰나? | pass | 매출 몫이 없는 Alphabet 모델·칩의 강점을 다른 층의 성능 도약으로 옮기지 않았고, 공짜 전략은 공짜로 주는 층에서 셌다. |

결과는 pass / fail / not_applicable. not_applicable 도 근거가 필요하다.

## 발견 사항

- **C-1 (점수에 닿음, 사람의 선택이 필요하다).** Alphabet 은 생성형 AI 제품 매출이 2025년 4분기에 400% 가까이, 2026년 1분기에 800% 가까이 늘었다고 실적 발표 글에 적었고, 2·3분기에는 같은 지표를 밝히지 않았다. `alphabet.F3.cloud` 와 `microsoft.F3.cloud` 는 이 지표가 공시되지 않는다고 잘못 적었다.
  - 가. 마지막으로 공개된 두 기간을 쓰면 Alphabet ③ 6 → 7, 총점 46 → 47 이다. 1위 그대로이고 Meta(43)와 순위 묶음이 갈린다. 확인 리뷰가 권한 읽기다. 이번 실행의 Microsoft ③ 응용과 Alphabet ③ 응용이 이미 이 방식이다.
  - 나. 최근 두 분기의 값만 쓰면 Microsoft ③ 8 → 7, 총점 27 → 26 이다. 5위 그대로이고 Apple(23)과 같은 묶음이 된다. Alphabet 총점은 46 그대로다.
- **C-2 (점수 무영향).** TRG-094 의 observation·condition·recheck 를 Pro 200 사용량 축소가 취소된 사실로 고친다.
- **C-3 (점수 무영향).** Alibaba ②③ 사용자 플랫폼의 "같은 정의로 잰"을 "집계한"으로 바꾸고, 두 시점의 정의가 같은지는 미확인으로 적는다. 1.67억 명은 2026년 5월 값이라고 적고 EV-alibaba-155 줄에 "(2차 보도)"를 단다.
- **사람이 알고 확인할 읽기.** Alibaba 7위와 NVIDIA 8위는 Alibaba ② 채택 배수에 조사기관(QuestMobile) 값을 인정한 결과다. 인정하지 않으면 Alibaba 는 14점 8위, NVIDIA 는 15점 7위다. Anthropic ⑤ 는 Cursor 를 주요 고객이 아닌 것으로 읽었고(투자설명서에 매출 10% 를 넘는 고객이 없음), 반대로 읽으면 −13점이며 13위 그대로다.

## 판정

- `blocked`. C-1 의 읽기를 사람이 정하면 C-1~C-3 을 한 번에 고치고, 다시 계산한 뒤 바뀐 곳만 확인한다.
- results_hash `1182ccf2bbca5599…` · draft_hash `94493fec9588cfd6…` 기준 검토. 자료·규칙·판단·초안이 바뀌면 이 리뷰는 무효다(D-10).
- **두 해시의 뜻이 다르다.** `results_hash` 는 `results.json` 에서 `results_hash` 키를 뺀 내용의 정렬 JSON 해시이고(`engine.sha256_obj`) **파일 바이트 sha256 과 다르다.** `draft_hash` 는 초안 **파일 바이트 sha256** 이다. 대조할 때 섞지 않는다.

---
area: confirm
reviewer_agent: confirm-reviewer (Claude Code 서브에이전트, 1차 리뷰·수정 묶음과 별도 세션)
model: opus
session: claude-12q3-confirm-2026-12-16
reviewed_at: 2026-12-16
---
검토자: 확인 리뷰어 1명(opus, 별도 세션). 실행 폴더는 읽기만 했고 이 파일 하나만 썼다. 읽기 전용 명령 `diff`·`status` 만 돌렸다.
결과: pass

## RESULT

pass 다. 1차 리뷰의 needs_fix 발견 여덟 건(재무 F-01, 규칙 R-1·R-2, 출력 O-1~O-5)은 모두 수정 묶음으로 풀렸다. 사실 F-1 도 풀렸고, F-5 를 고치지 않은 조율자 판단은 맞다. 수정이 점수·순위·체크리스트 판정을 바꾸는 새 결함을 만들지 않았다. 남은 지적은 모두 문장 정리라 「다음 실행 과제」에 둔다.

- 지금 결과는 Alphabet 44(1위), Meta 41(2위), TSMC 36(3위), Amazon 26(4위), Microsoft 25(5위), Apple 24, NVIDIA 18, Alibaba 13, Palantir 12, Oracle 2, Tesla −1, SpaceX + xAI −3, OpenAI −7, Anthropic −14 다. `results.json` 의 `ranking`, draft 순위표(110~114행), 개요(24행)가 같다. draft frontmatter 의 `results_hash` 5b813e37… 은 `results.json` 과 같다.
- `scorecard_cli.py diff ai-scorecard-2026-12-q3 --against ai-scorecard-2026-10-q3c` 를 다시 돌렸다. 판정은 통과(범위 밖이 움직이지 않음)이고 종료 코드는 0 이다. 2층 허용 목록에는 Alphabet F6 −3 → −1, Amazon F5 11 → 10 처럼 갱신 회사 점수만 있다.
- 렌더러 변경(커밋 cf5a4c6) 뒤 조율자의 단위 테스트 출력(`pytest_out3.txt`, 1900건 OK, 01:03)을 봤다. 실행 폴더에 쓸 위험이 있어 테스트를 다시 돌리지는 않았다.

## 발견별 확인 (발견 ID · 풀림/안 풀림 · 근거)

| 발견 | 판정 | 근거 |
|---|---|---|
| 재무 F-01 (⑥ 이익 조정 꺼짐) | 풀림 | 네 관측 `equity_investment_gains_ttm.12q3` 는 모두 태그마다 한 항목이고 분기 값은 `quarters`, Microsoft 는 `parts` 에 들어 있어 `.v21` 관측과 모양이 같다. 성분 합은 Alphabet 129,584 = 분기 합, Amazon 746 + 63,250 = 63,996, Microsoft −5 + 4,364 − (−582) = 4,941, NVIDIA 30,966 = 분기 합(백만 달러)으로 `value` 와 같다. `results.json` 은 네 회사 모두 `earnings_adjustment.applied: true` 이고 "태그가 겹친다" 경고가 없다. P4 는 `nonop_share_skipped`(P1 이 평가손익을 뺐다)로 조건을 보지 않는다. ⑥ 은 Alphabet P1 −0.753 + P2 0 → −1, Amazon P1 −4.274 + P2 0 → −4, Microsoft −1.425 − 0.460 → −2, NVIDIA 0 − 0.012 → 0 이고 1차 리뷰의 재계산값과 같다. Q03 은 이 건으로 fail 이 아니다. |
| 규칙 R-1 (③ 클라우드 층 회수 장치 미확인을 4 로 셈) | 풀림 | `amazon.F3.cloud`·`alphabet.F3.cloud` 의 `revenue_model` 이 `unknown` 이고 계산은 `unknown_parts: [revenue_model]`, 2.4 + 0 + 3 = 5.4 다. ③ 은 Amazon 0.202371 × 5.4 + 0.760044 × 8.4 + 0.037585 × 2.4 = 7.57 → 8, Alphabet 0.197792 × 5.4 + 0.798949 × 6 = 5.86 → 6 이다. 판정 칸은 "확정 근거에 없다 … 미확인을 가점 쪽으로 풀지 않아 만점의 40%" 로 두 회사를 같은 문장으로 맞췄다. Q13 은 이 건으로 fail 이 아니다. 같은 잣대가 닿는 회사는 아래 「R-1 잣대 대조」에 적었다. |
| 규칙 R-2 (Amazon ⑤ 에서 Oracle 을 뺌) | 풀림 | `amazon.F5.inputs.fronts` 에 "AWS 신규 고객 Oracle 의 OCI 연산 판매"(structural_unknown, EV-amazon-122·EV-oracle-032)가 있다. 계산은 `H_if_structural` −8, `H_if_not_front` −6, H = −8 + 0.4 × 2 = −7.2, 12 + 5 − 7.2 = 9.8 → 10 이다. 판정 칸의 "중립점 12 + 동맹 5 + 적대 −7.2 = 9.8" 과 비용형 −2·구제 조치 −2·관할 셋 −2 = −6 의 구성이 계산과 같다. 내릴 근거 두 줄의 표지(EV-amazon-122 "Signed new AWS agreements with … Oracle", EV-oracle-032 Synergy 의 2군 클라우드 목록)가 발췌와 맞는다. 아래 사건 교차표대로 Q03 은 이 건으로 fail 이 아니다. |
| 사실 F-1 (Anthropic 3분기 영업손익 미확인) | 풀림 | `alphabet.F7`·`spacex-xai.F7` 판정 칸이 3분기 영업손실 $5.67억과 2025-10-01~2026-09-30 영업손익 −$28.36억 − $16.67억 + $9.74억 − $5.67억 = −$40.96억을 쓰고, 내릴 근거 줄에 EV-anthropic-232(424B4 분기 손익표 p.165)를 단다. 최근 1년 매출 $352.82억은 EV-anthropic-232 발췌의 분기 매출 2,040 + 4,731 + 11,555 + 16,956 = 35,282 와 같고, `anthropic.revenue_ttm` 이 쓰는 값과도 같다. SpaceX 의 연 $372억 ÷ $352.82억 = 1.054 도 맞다. 판정(Alphabet ⑦ −4 작음, SpaceX ⑦ −8 큼)은 그대로다. |
| 사실 F-5 (Alibaba ⑧ "약 0.25배") | 고치지 않은 판단이 맞음 | 판정 문장의 분모는 "최근 1년(2025-10-01~2026-09-30) 매출 RMB10,686.95억"이고 관측 `alibaba.revenue_ttm.12q3` 의 `original_value` 1,068,695M 과 같다. 2,621.53 ÷ 10,686.95 = 0.2453 이라 "약 0.25배" 이고 `inputs.commitment.multiple` 0.25 와도 같다. 1차 사실 리뷰는 회계연도 매출 RMB10,236.70억으로 나눠 0.256 을 얻었다. 그 값은 같은 판단의 다른 문장(VIE·Ant Group 비중)의 분모라 섞인 것이다. |
| 출력 O-1 (공급자 지원 비중 설명) | 풀림 | draft 62행은 "2026-07-26 보증 $3.5B 는 그 분기 말 유효분이고, 분기 뒤 2026-08-17 서명한 SB Energy Corp. guarantees $105.0B 는 2026-10-25 보증 $118.0B 에 들어 있다. 두 시점 비중의 차이에는 이 보증이 들어온 몫이 섞여 있다" 로 지금 표(보증 $118.0B, 78.5%, 직전 54.0%)와 부딪히지 않는다. 관측 `nvidia.supplier_customer_investments.2026-07-26.12q3` 의 `basis.definition` 은 $99B·$25B 로 `value` 124B 와 같다. |
| 출력 O-2 (확정 미인출 여신 목록) | 풀림 | draft 6008~6015행은 회사마다 한 줄이고 기준일이 가장 늦은 관측이다(Alibaba 2026-03-31, Oracle 2026-05-31, 나머지 2026-09-30). Amazon 줄은 $20.0B(2026-09-30) 하나이고 "6월 공시 기준" 문장이 없다. ⑨ 카드(1916행)의 완충 $557.83억 + $200억 = $757.83억, 1.62년과 맞는다. 관측 ID 노출은 조율자가 다음 실행 과제로 뒀다. |
| 출력 O-3 (트리거 여섯 건의 낡은 현재 값) | 풀림 | TRG-058 "⑦ −12, ⑧ −12, ⑨ −12", TRG-400 "⑨ 는 −12(게이트 4 커버리지 약 1.98배)", TRG-401 "버티는 기간 약 1.0년" 은 Oracle F9 계산(G4 1.980, G3 1.0165년, −11.97 → −12)과 같다. TRG-280 "적대가 약 −7.52 이고 ⑤ 는 7" 은 Oracle F5 계산(H −7.52, 점수 7)과 같다. TRG-162 "약 $774.2B … 21.94배라 −4 칸" 은 Anthropic F8 약정 축(21.94, −4)과 같다. TRG-163 "지분 세 곳으로 3" 은 Anthropic F5 `assignment`(AMD·Amazon·Google 지분, 3.0)과 같다. |
| 출력 O-4 (TRG-070 Cursor 차단) | 풀림 | TRG-070 은 2026-12-02 새 계약으로 Grok Build(옛 Cursor)에 공급을 이어 간다고 적고 EV-openai-190 을 단다. 문구 하나는 아래 다음 실행 과제 5 에 적었다. |
| 출력 O-5 (범위 밖 회사의 다시 매긴 항목) | 풀림 | 카드 제목이 Meta "반영 기준 2026-10-22(⑧ 은 2026-12-15 에 다시 매김)", SpaceX + xAI "(①④⑤⑦⑧ 은 …)", OpenAI "(⑤⑦ 은 …)" 이고 Tesla 는 덧붙임이 없다. `research.md` 갱신 범위(meta ⑧, openai ⑤⑦, spacex-xai ①·④·⑤·⑦·⑧)와 같다. 개요 30행 끝에 "(카드에 적은 항목은 이 기준일에 다시 매겼다)" 가 붙었다. |
| 기업 요약 넷(PRP-015~018) | 맞음 | 네 제안 모두 `accepted` 이다. Alphabet 과점 61·함정 −17(⑧ −8, ⑦ −4, ⑨ −4, ⑥ −1)·44점 1위, Meta 57·−16·41점 2위, Microsoft 55·−30(⑧ −12, ⑦ −12, ⑥ −2, ⑨ −4)·25점 5위, Amazon 53(④ 17, ⑤ 10)·−27(⑨ −11, ⑧ −8, ⑥ −4, ⑦ −4)·26점 4위로 `results.json` 과 같다. Alphabet ⑤ 의 "Anthropic 편입과 SpaceX·Jio Platforms 지분 동맹" 은 F5 `assignment` 와, Amazon ⑨ 의 −$46.9B·1.62년은 F9 계산과 같다. draft 133·652·1462·1935행에 새 문장이 실렸다. |
| 사실 F-6·규칙 다음 실행 과제(범위 밖 ② 의 12-15 판) | 판단 맞음 | OpenAI ② 는 모델 층 무게가 1 이고 성능 도약 4(2위권)다. 규칙 ② 의 "1위는 두 축 이상 1위" 에 비춰 12-15 판에서 OpenAI 는 종합 지수 2위(64, 1위 65)이고 에이전트 실무·코딩 1위가 아니어서 2위권 그대로다. Meta·SpaceX + xAI 는 `results.json` 의 ② 층 무게에서 모델 층이 0 이라 벤치마크 판이 바뀌어도 점수에 닿지 않는다. `scope --add` 가 없어도 점수·순위는 같다. |

### R-1 잣대 대조 (Q03·Q13)

"공짜로 낸 모델이 그 회사의 회수 경로에서 팔린다는 사실이 확정 근거(발췌나 locator 가 가리키는 원문)에 있는가" 를 다섯 곳에 같이 댔다.

| 회사·층 | 회수 장치 근거 | 판정 | 맞는가 |
|---|---|---|---|
| Microsoft 클라우드(Phi-4) | EV-microsoft-106 "Phi-4 is available on Azure AI Foundry" | 4 | 맞음 |
| Alibaba 클라우드(Qwen) | EV-alibaba-098 locator 문단(6-K 2026-05-13 p.5). 발췌는 "…" 로 줄였지만 캐시 원문(`data/_sec/docs/f3f941b57ffe73f2-tm2614494d1_ex99-1.htm`)의 같은 문단에 "an expanded lineup of state-of-the-art models such as Qwen3.6-Plus" 가 Model Studio 제공물로 적혀 있다 | 4 | 맞음(guide 5.7 대로 locator 로 원문에서 찾아짐) |
| NVIDIA 칩 설계(Nemotron) | EV-nvidia-089 "open AI models which enterprises … can leverage to develop and run applications on our platform" | 4 | 맞음 |
| Alphabet 클라우드(Gemma 4) | EV-alphabet-081 은 Vertex 가 "open models" 를 판다는 일반 문장이고, Gemma 를 Vertex 에서 판다는 문장은 확정 근거와 캐시 원문(Alphabet 10-K·10-Q)에 없다. Gemma 4 가 팔린다는 원문은 Amazon Bedrock 쪽(EV-amazon-024)뿐이다 | 미확인 2.4 | 맞음 |
| Amazon 클라우드(Ergo) | EV-amazon-133 은 개방 가중치 공개만, EV-amazon-122 는 Ergo 공개(12-01) 전 분기 보도자료다. 캐시한 Amazon 제출본에 "Ergo" 가 없다 | 미확인 2.4 | 맞음 |

### 사건 교차표 (R-2 잣대: 내 컴퓨트 고객이 같은 연산을 파는 회사인가)

| 회사·항목 | 클라우드를 파는 컴퓨트 고객 | 읽기 | 맞는가 |
|---|---|---|---|
| Amazon ⑤ | Oracle(새 AWS 계약, OCI 판매) | structural_unknown 전선 | 맞음 |
| Oracle ⑤ | xAI(SpaceX 클라우드 판매)·Google(Google Cloud 판매) | structural_unknown 전선 둘 | 맞음 |
| SpaceX + xAI ⑤ | Google(Google Cloud 판매) | structural_unknown 전선 | 맞음 |
| Microsoft ⑤ | 확정 근거에 이름이 나온 Azure 고객은 OpenAI·Anthropic 이고 둘 다 남에게 컴퓨트를 팔지 않는다 | 전선 없음 | 맞음 |
| Alphabet ⑤ | Anthropic 은 컴퓨트를 팔지 않는다. Meta 칩 임차는 Meta 가 클라우드를 팔지 않는다. TPU 시스템 고객은 이름이 공시되지 않는다. Crux AI 는 10-Q 에 데이터센터·에너지 합작법인으로만 적혀 있고 컴퓨트를 판다는 원문이 없다 | 전선 없음 | 맞음 |

다섯 곳 모두 "고객이 같은 연산을 판다는 원문이 있으면 구조형 미확인 전선, 없으면 세지 않는다" 를 같은 잣대로 썼다. 주요 고객인지가 미확인인 사정도 Amazon·Oracle·SpaceX 가 같다.

### 체크리스트 판정 변화

| Q | 1차 | 지금 | 근거 |
|---|---|---|---|
| Q03 | fail(재무 F-01, 규칙 R-2) | pass | 이익 조정이 일곱 회사 모두에 적용됐고, 클라우드를 파는 고객 전선을 다섯 곳에 같은 잣대로 댔다. |
| Q13 | fail(규칙 R-1) | pass | 회수 장치가 확정 근거에 없는 Ergo·Gemma 를 미확인 40% 로 셌고, 근거가 있는 Phi-4·Qwen·Nemotron 은 4 다. |
| 출력 고정 점검 C-19(낡은 비교 문장) | fail(O-1~O-5) | pass | 위 표대로 다섯 자리가 지금 값으로 바뀌었다. |

나머지 문항은 1차 네 영역의 판정 그대로다.

## 새 발견 (있으면. 점수 영향 포함)

점수·순위·체크리스트 판정을 바꾸는 새 발견은 없다.

- 수정한 판단 여섯 건(`amazon.F3.cloud`·`alphabet.F3.cloud`·`amazon.F5`·`alphabet.F7`·`spacex-xai.F7`·`oracle.F5`)과 요약 넷에서 버전 표기·변경 표시·작업 번호·다른 판을 가리키는 표현을 기계로 찾았다(`v숫자.숫자`, 이모지, 취소선, `superseded`, `FIX-`·`IMPL-`·`PRP-`·`TRG-`, "리뷰"·"이전 판"·"고쳤"·"정정"·"위 줄" 등). 걸린 것은 `amazon.F5` 내릴 근거의 "연방법원은 2026-09 배상 명령을 고쳤고" 하나이고, 법원이 한 일을 적은 사실 문장이라 금지 표현이 아니다.
- 수정 묶음 뒤 draft 에 ⑥ 의 "이익 조정 불가"·"태그가 겹친다"·"영업외 비중 보정" 문장이나, Amazon ⑤ 11·Alphabet ⑥ −4·Amazon ⑥ −6 을 지금 값으로 적은 문장이 남아 있지 않다. 감시 중 트리거에서 Amazon·Alphabet·Microsoft·Meta 의 점수를 적은 문장도 지금 값과 맞는다.

## 다음 실행 과제

점수·순위·체크리스트 판정에 닿지 않는 지적이다. 1차 리뷰의 다음 실행 과제는 다시 올리지 않았다.

1. `amazon.F3.cloud`·`alphabet.F3.cloud` 판정 칸 둘째 문장 "거둘 장치가 있는 공짜 전략이 있어 그 전략으로 매긴다" 가 셋째 문장 "별도 수익모델은 미확인이다" 와 부딪힌다. "거둘 경로(Bedrock·Vertex AI)가 있는 공짜 전략이라 그 전략으로 매기고, 그 경로에서 이 모델이 팔리는지는 미확인이다" 처럼 한 문장으로 맞춘다.
2. NVIDIA·Alibaba ③ 판정 칸의 모방자 목록이 Alphabet 을 "Gemma 4 를 … Google Cloud 로 거두는" 회사로 센다. Alphabet 자기 판단은 이제 회수 장치를 미확인으로 둔다. 모방자는 둘 이상이면 0 이고 Alphabet 을 빼도 두 곳이 남아 점수는 같다. 미확인 모방자를 세는 것은 감점 쪽이라 방향 문제는 아니지만, 목록 문장을 "같은 방식을 쓰는 것으로 보이는(회수 장치 미확인)" 처럼 상태에 맞춘다.
3. `alphabet.F7` 내릴 근거에 2025-07-01~2026-06-30 영업손익 −$66.18억(S-1) 줄과 최근 1년(2025-10-01~2026-09-30) −$40.96억(424B4) 줄이 함께 있다. 판정 칸은 새 창을 쓰고 `spacex-xai.F7` 에는 옛 창 줄이 없다. 옛 창 줄을 빼 두 판단의 근거 줄을 맞춘다.
4. 규칙 R-2 의 고칠 방향이 함께 적으라고 한 Oracle ⑧ 공급 축 문장에 AWS 신규 계약이 없다. Alphabet ⑧ 은 Oracle 을 공급자이자 경쟁자로 적는다. Oracle ⑧ 공급 축은 이미 `supplier_is_competitor: yes`, −1 칸이라 점수는 같다. 계약이 연산 구매인지 확정 근거에 없다는 점과 함께 한 줄 적는다.
5. TRG-070 의 "2026-11-12 로 예고한 Cursor 공급 차단을 미룬 뒤" 에서 "미룬" 은 원문에 없는 추론이다. EV-openai-190 은 "reverses OpenAI's earlier plan" 과 "keeps its models available" 만 적는다. OpenAI ⑦ 카드(draft 5565행)의 "통지했다가 … 새 계약을 맺어 공급을 이어 가기로 해" 와 같은 문구로 맞춘다.
6. SpaceX + xAI 카드 제목의 "①④⑤⑦⑧ 은 2026-12-15 에 다시 매김" 에서 ① 은 SI 사업 하나만 다시 매겼다. 카드 Factor 표 상태 칸도 다시 매긴 줄과 이어받은 줄을 가르지 않는다(O-5 고칠 방향의 남은 몫). 렌더러가 ① 처럼 사업 단위로 일부만 다시 매긴 항목을 "①(SI 사업)" 처럼 적게 한다.
7. EV-oracle-032(Synergy)는 Amazon ⑤ 가 Oracle 을 클라우드 판매 회사로 읽는 근거인데, 같은 발췌가 OpenAI·Anthropic 도 2군 클라우드 회사로 든다. Amazon·Microsoft·Alphabet·Oracle·SpaceX 의 ⑤ 는 두 회사를 "남에게 컴퓨트를 팔지 않는다" 로 같게 읽어 회사 사이 잣대는 같다. Synergy 가 두 회사를 클라우드 회사로 센 까닭(모델 API 매출을 세는 정의인지)을 원문에서 확인해 판정 칸에 한 줄 둔다. 확인 전에는 사실을 단정하지 않는다.
8. TRG-205 는 "2026년 1·2분기 10-Q 는 Rivian 이름을 적지 않아" 라고 적고 `amazon.F5` 판정 칸은 "2026년 1~3분기 10-Q" 라고 적는다. 트리거 문장을 3분기 10-Q 까지로 맞춘다.

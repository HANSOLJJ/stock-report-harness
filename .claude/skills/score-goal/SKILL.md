---
name: score-goal
description: 종단 간 scorecard 파이프라인. 자연어 요청 하나로 plan → collect → research → calculate → draft → review 를 한 턴에 실행하고 확인 대기(awaiting_user)에서 멈춘다. 확인은 사람이 확인 페이지에서 하고, 확인하면 빌드가 곧바로 돈다.
---

# 채점 목표 스킬

```
plan → collect → research → calculate → draft → review → (사람) 확인 → build
```

모든 산출물은 `output/<run_id>/` 한 폴더에 쌓인다.

## 규칙

1. review 까지는 한 턴에서 연속 실행한다. 중간 보고로 턴을 끊지 않는다.
2. `Skill` 도구로 하위 스킬을 호출하지 않는다. 각 `score-*` SKILL.md 의 절차를 인라인으로 수행한다.
3. 규칙 결정(C-xx)이 필요하면 사용자에게 묻지 말고 미결 상태 그대로 계산한다. 미완료 기업은 순위에서 제외되며 preview.md 에 필요한 결정이 남는다.
4. collect 가 만든 근거는 후보 상태로 남는다. 에이전트가 원문을 확인하고 `confirm` 으로 확정하기 전까지 `status: new` 판단은 그 근거를 인용하지 않는다(2026-10-07 사용자 지시: 사람은 최종 승인만 한다).
5. review 가 needs_fix 면 발견을 한 묶음으로 고치고 확인 리뷰를 **한 번** 한다. 확인 리뷰에서도 점수·순위·체크리스트 판정을 바꾸는 발견이 남으면 더 돌지 않고 blocked 로 보고한다(2026-10-06, 리뷰는 1차 리뷰·수정 한 묶음·확인 리뷰 1회로 끝낸다).
   - needs_fix 의 원인이 정성 판단 입력이면 에이전트는 고칠 수 없다. 제안(`propose`)을 한 묶음으로 올리고 **"제안 반영 대기"에서 멈춘다.** 사람이 확인 페이지에서 반영한 뒤 `research → calculate → draft → 확인 리뷰` 를 한 번 돌린다.
6. review pass 뒤 **`awaiting_user` 에서 멈춘다**. 확인은 사람 행위이고 에이전트는 확인하지 않는다. build 는 사람이 확인 페이지에서 확인할 때 곧바로 돈다.

## 세션 나누기 (2026-12-23 사용자 승인, 토큰 절감)

9월~12월 입력 토큰 비용의 약 80%는 새 자료가 아니라, 도구를 부를 때마다 앞 대화를 다시 읽는 데 들었다. 차례당 맥락이 조율 세션 45만, 판단·리뷰 세션 23만~31만 토큰이었다. 그래서 세션을 짧게 끊고 상태는 파일로 넘긴다. `score-update`·`score-collect`·`score-research`·`score-review` 도 이 절을 따른다.

1. **조율 세션은 원자료를 읽지 않는다.** `judgments.json`·`observations.json`·`evidence/*.json`·`draft.md`·`research.md` 를 직접 열지 않고, 단계 명령의 출력과 하위 세션의 보고만 본다. 수집 원문 읽기·판단·리뷰는 하위 세션(Agent)이 한다.
2. **하위 세션 하나에 맡기는 양.**

   | 일 | 한 세션의 몫 | 처음에 읽는 것 |
   | --- | --- | --- |
   | 근거 확정·조사 | 회사 한둘 | 그 회사의 후보, `brief <run_id> --company <id>` |
   | 판단 | 회사 하나를 둘로 나눈다. ④②③ 세션이 끝난 뒤 ①⑤⑦⑧ 세션 | `brief <run_id> --company <id> --factor F4,F2,F3 --rules`, 같은 층 경쟁사는 `brief --company a,b,c --factor F3` |
   | 리뷰 | 영역 하나 | `check <run_id>`, 필요한 회사·항목의 `brief` |

3. **도구 호출 60번 안팎에서 끊는다.** 남은 일이 있으면 어디까지 했는지 적고 끝내고, 조율 세션이 새 세션을 띄워 잇는다. 끝난 세션에 다음 일을 이어서 시키지 않는다. 옛 맥락을 다시 읽는 비용이 붙는다.
4. **읽기는 한 메시지에 묶고, 쓰기는 겹치지 않게 한다.** `brief`·`check`·파일 읽기처럼 서로 독립인 읽기는 한 메시지에서 함께 부른다. `propose`·`proposal`·`confirm`·`page-get`·`sec-get` 은 같은 파일을 고치므로 동시에 부르지 않는다. `page-get` 과 `confirm` 은 한 번에 여러 건을 받는다.
5. **보고는 열 줄 안쪽으로 한다.** 결론, 막힌 것, 쓴 파일 경로만 적는다. 표와 근거는 `review-parts/`·제안 장부에 이미 있다.
6. **진행 상태는 그 작업의 `.agents/plans/<이름>/checklist.md`·`context-notes.md` 에 적는다.** 단계가 끝날 때마다 고친다. 확인 대기를 보고하면 그 조율 세션의 일은 끝이다. 다음 실행이나 코드 작업은 새 세션에서 이 두 파일을 읽고 시작하도록 사용자에게 알린다.

## 완료 보고 (review 후 한 번)

- 산출물 목록(`output/<run_id>/` 의 plan, run 입력, evidence·triggers, research, results/preview, draft, review)
- 순위 요약과 미완료 기업·사유
- 필요한 규칙 결정 목록(C-xx, 선택지, 영향 기업)
- 후보 상태로 남은 근거 수
- 다음 행동: "확인 대기" 를 보고한다. 사람이 `node server.js --approvals` 로 확인 페이지(`http://127.0.0.1:3000/approve/<run_id>`)를 열어 확인하면 곧바로 빌드된다.

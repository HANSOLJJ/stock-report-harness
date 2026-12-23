# 리뷰 공통 지시 (2026년 12월 정기 실행)

실행 이름은 `ai-scorecard-2026-12-regular`, 규칙은 v3.2, 기준일은 2026-12-23, 가격은 2026-12-22 종가다. 이전 실행은 `ai-scorecard-2026-12-q3` 다.
작업 폴더는 현재 워크트리 루트다. 다른 폴더로 이동하지 않고 git 명령을 쓰지 않는다. 점수·판단·근거·초안을 고치지 않는다. 쓰는 파일은 맡은 영역의 `output/ai-scorecard-2026-12-regular/review-parts/<영역>.md` 하나다.

## 먼저 읽을 것

1. `.claude/skills/score-review/SKILL.md` 의 「한 번에 끝낸다」와 맡은 영역의 항목, 「규칙 v3.0 실행」 절
2. `docs/scorecard/rules.md` 에서 맡은 영역에 필요한 절
3. `.agents/plans/regular-2026-12/context-notes.md` (이 실행에서 내린 결정과 이유)

## 읽는 방법

- 판단·근거·관측은 `uv run --frozen python -X utf8 scripts/scorecard_cli.py brief ai-scorecard-2026-12-regular --company <id> [--factor F1,F5] [--excerpts]` 로 읽는다. 같은 층 경쟁사는 `--company a,b,c --factor F3` 처럼 나란히 읽는다. 그 밖의 큰 파일은 스크립트나 grep 으로 필요한 부분만 읽는다.
- 서로 독립인 읽기는 한 메시지에서 함께 부른다. 도구 호출은 60번 안팎에서 끝낸다.
- 원문은 이미 저장된 것을 먼저 쓴다. 저장 위치는 `E:/sourcecode/01_side_project/stock-report-harness/data/_sec/docs`(SEC)와 `data/_web` 이다. SEC 공시 원문은 `scorecard_cli.py sec-get <SEC 주소>` 로만 받고 SEC 요청이나 User-Agent 를 직접 만들지 않는다. 그 밖의 원문은 `scorecard_cli.py page-get` 으로 받는다. 환경 변수 `SCORECARD_DATA_ROOT=E:/sourcecode/01_side_project/stock-report-harness/data` 를 붙인다. 접근이 막히면 우회하지 않고 막혔다고 적는다.
- 글자와 산수는 코드가 먼저 봤다. 결과는 `review-parts/check.txt`(이번에 더한 근거)와 `review-parts/check-all.txt`(이어받은 근거까지)에 있다. '일치'와 '맞음'은 다시 대조하지 않는다.

## 판정 기준

- `needs_fix` 는 점수, 순위, 체크리스트 판정을 바꾸는 발견과 사실이 틀린 문장에만 쓴다. 나머지는 「다음 실행 과제」 절에 적는다.
- 표본을 보지 않고 맡은 범위 전체를 본다. 발견은 한 번에 모두 적는다.
- 발견마다 회사, 항목, 지금 문장이나 값, 틀린 이유와 근거(파일이나 근거 번호, 원문 위치), 고칠 값이나 문장, 점수 영향을 적는다. 점수 영향은 추측하지 않고 `uv run --frozen python -X utf8 .agents/plans/regular-2026-12/work/score.py <회사> <항목> --path` 의 계산 경로와 규칙표로 정한다.
- 출처 장부의 이해상충 표기는 점검 대상이 아니다.
- 규칙 자체를 바꾸자는 의견은 발견이 아니라 「다음 실행 과제」다.

## 결과 파일 모양

```
---
reviewer_agent: <에이전트 이름>
session: <영역>-regular-2026-12
reviewed_at: 2026-12-23
---
검토자: <에이전트 이름>
결과: pass | needs_fix

## 요약
## 발견 (needs_fix)
## 본 범위
## 체크리스트 (맡은 번호와 결과·근거)
## 다음 실행 과제
```

문장은 한국어 완결문으로 쓰고 콜론으로 끝내지 않는다. 마지막 답변은 열 줄 안쪽으로, 결과와 점수를 바꾸는 발견, 막힌 것만 적는다.

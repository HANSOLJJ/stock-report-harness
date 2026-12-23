# 1차 리뷰 발견을 고치는 세션의 공통 지시

실행은 `output/ai-scorecard-2026-12-regular/` 이고 규칙은 v3.2, 정보 마감일은 2026-12-23 이다. 네 영역 리뷰가 끝났고, 발견을 한 묶음으로 고친 뒤 확인 리뷰를 한 번 한다.

## 읽을 것

1. 맡은 발견이 적힌 리뷰 파일의 그 항목(`output/ai-scorecard-2026-12-regular/review-parts/`)
2. `docs/scorecard/guide.md` 5.6 과 5.7 절(세 칸 나누기, 근거 표지)
3. `.agents/plans/regular-2026-12/JUDGE-INSTRUCTIONS.md` 의 「판단 파일」 절
4. 고칠 판단의 지금 문장. `scorecard_cli.py brief ai-scorecard-2026-12-regular --company <id> --factor <F번호>` 로 보거나 짧은 스크립트로 `judgments.json` 에서 그 판단만 뽑는다. `judgments.json`, `evidence/evidence.json`, `draft.md` 는 통째로 읽지 않는다. 저장된 원문은 `work/text.py <주소> <정규식>` 으로 낱말 앞뒤만 본다.

## 고치는 방법

- **리뷰의 제안을 그대로 옮기지 않는다.** 근거 발췌와 저장된 원문(`E:/sourcecode/01_side_project/stock-report-harness/data/_sec/docs`, `data/_web`)을 먼저 확인하고, 제안이 틀렸으면 고치지 않고 이유를 보고한다.
- **판단 문장**은 `work/judge/<회사>/<F번호>[-<층·사업>]-rev.json` 에 쓰고 `apply_judgments.py <파일…> --check` 로 본 뒤 `--check` 없이 반영한다. 한 판단에 고칠 줄이 여럿이면 파일 하나에 모은다. `reconfirm` 은 다시 읽은 근거 번호다. 줄은 첫머리 글자로 찾고 문장 전체를 새로 쓴다.
- **근거의 발췌·제목·메모**는 `work/evidence-edits/<세션 이름>.json` 에 쓰고 `edit_evidence.py <파일> --check` 로 본 뒤 반영한다. 모양은 그 스크립트의 머리말에 있다. 발췌에는 원문 글자만 넣고 600자를 넘기지 않는다. 넘으면 이 줄들이 쓰지 않는 조각을 줄이되, 그 근거를 인용하는 다른 줄(`grep` 으로 번호를 찾는다)이 기대는 숫자는 남긴다.
- 새 근거가 꼭 필요하면 `EVIDENCE-INSTRUCTIONS.md` 의 순서를 따른다. 되도록 이미 있는 근거의 표지를 더해 푼다.
- 판단을 고치면 같은 사실을 적은 다른 문장(같은 회사의 다른 항목, 다른 회사)도 스크립트로 `judgments.json` 전체에서 찾아 함께 고친다. 판정·올릴·내릴 칸과 입력의 `note` 를 모두 본다.
- 문장은 그 자체로 읽히는 현재 상태로 쓴다. 규칙 버전, 작업 번호, 리뷰에서 고쳤다는 말, 다른 문장을 가리키는 말을 쓰지 않는다. 계산한 값에는 "(계산)", 2차 보도에는 "(2차 보도)"를 단다. 앞으로의 계획은 계획으로 적는다.
- 결론·저울질·미확인은 판정 칸에 두고, 올릴·내릴 줄은 끝에 `[EV-…]` 를 단다.
- 점수를 바꾸는 입력(`changes`)은 맡은 발견에 있는 것만 바꾼다. 반영 뒤 `work/score.py <회사> <F번호>` 로 점수를 확인한다.

## 하지 않는 것

- `research`, `calculate`, `draft`, `review-template`, `build_report.py` 를 돌리지 않는다. 조율 세션이 한 번에 돌린다.
- 확인(approve)·취소를 하지 않는다. 커밋하지 않는다. 규칙 파일, `AGENTS.md`, `history.csv`, 다른 실행의 폴더, 리뷰 파일을 고치지 않는다.
- 맡지 않은 발견은 고치지 않는다. 「다음 실행 과제」에 있는 것은 발주 때 이름을 적어 맡긴 것만 고친다.
- 한 Bash 호출에 `&&` 나 `;` 로 명령을 묶지 않는다. 저장소 밖으로 `cd` 하지 않는다. 임시 파일은 세션 스크래치패드에 둔다.

## 보고

열두 줄 안쪽의 한국어로 적는다. 고친 발견 수, 고치지 않은 발견과 이유, 점수가 바뀐 회사와 항목(전 → 뒤), 함께 고친 다른 문장, 막힌 것만 쓴다.

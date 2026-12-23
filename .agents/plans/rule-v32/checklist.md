# 규칙 v3.2 체크리스트

- [x] 1. `scorecard/rules/v3.2.json` 과 스키마 검사, `tests/test_rules_v32.py`
- [x] 2-A. ⑥ 신규 상장 트랙 P1 + P2, 바닥 −20
- [x] 2-B. ④ 그 분야의 힘 × AI 무관 몫
- [x] 2-C. ⑨ 게이트 2 FCF ÷ 매출 곡선
- [x] 2-D. ③ 고성장 가속도 하한
- [x] 2-E. ② 채택 배수 곡선
- [x] 2-F. ① C 새 칸
- [x] 3-G. 묶음 순위(결과·초안·HTML)
- [x] 3-H. 미확인 폭(결과·초안·HTML)
- [x] 문구: `calc_layers.py` 설명 문장 둘
- [x] 4. rules.md·structure.md·guide.md·스킬
- [x] 5. 파이썬·Node 전체 테스트, 12-q3 입력으로 점수 변화 확인
- [x] 6. 보고(점수 변화, 사용자가 정할 것)
- [x] 7. v3.2 HTML 을 1280px·320px 에서 확인(일곱 탭 모두 본문 가로 스크롤 없음)
- [x] v3.2 를 어떤 실행으로 적용할지: 사용자가 2026-12-23 에 "지금 정기 실행"으로 정했다(`.agents/plans/regular-2026-12/`)

## 이어받는 세션이 할 것 (2026-12-23, 계산은 커밋 1ce0d1f 에 있음)

표시와 문서만 남았다. 새 문장은 모두 v3.2 의 새 키가 있을 때만 나오게 해서 확인된 실행의 초안·HTML 이 바뀌지 않게 한다.

- [x] `render_common.py`: `GATE_LABELS` 에 `margin_positive`·`margin_negative`, `f9_gate_text` 에 FCF ÷ 매출 비율, `layered_calc_text` ④ 에 "이익률 점수 × 몫", `method_sections_v3` 의 F2·F3·F4·F6·F9 문장, `_f2_parts` 의 배수 미확인 표시(3.8), `_f3_parts` 의 "최저 3(고성장)", 묶음·미확인 폭 표를 만드는 도우미
- [x] `render_md.py` 종합 순위표 아래와 `render_html.py` 순위표 아래에 묶음·미확인 폭 표, `render_kpis` 의 2위와 점수 차에 같은 묶음 표시. 순위(#) 열은 다시 넣지 않는다(2026-10-13 사용자 지시)
- [x] `server/approvals.js` 의 `fcf_trend` 도움말에 v3.2 이상은 점수에 쓰지 않는다고 적기
- [x] `rules.md`(머리말 버전, ①②③④⑥⑨, 5절 합산, 8절), `structure.md`, `guide.md`. `brief --rules` 는 rules.md 머리말 버전이 실행의 규칙과 같을 때만 동작하므로, 문서를 v3.2 로 고치면 v3.1 실행에서는 규칙 절이 나오지 않는다
- [x] 12-q3 입력에 v3.2 를 댄 점수 변화와 하지 않은 것(`context-notes.md`)을 사용자에게 보고

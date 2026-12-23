# scorecard 데이터 계약(companies·rules·observations·judgments·sources·evidence·triggers·run·approval)의 엄격 파서와 정규 해시 유틸
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from pathlib import Path
from typing import Any, Iterable

FACTOR_IDS: tuple[str, ...] = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9")
MOAT_FACTORS: tuple[str, ...] = ("F1", "F2", "F3", "F4", "F5")
TRAP_FACTORS: tuple[str, ...] = ("F6", "F7", "F8", "F9")

COMPANY_TYPES = {"소비자", "업무", "거래", "부품", "소비자·업무", "혼합"}
# 2026-09-21 ADD-01: 레지스트리 항목의 키 목록. `validate_companies` 와 `registry.add_company`·CLI 가
# **같은 상수**를 본다 — 두 곳에 따로 적으면 한쪽만 고쳐져 조용히 갈린다.
COMPANY_REQUIRED_KEYS = ["company_id", "display_name", "aliases", "type", "listed", "ticker",
                         "exchange", "share_basis", "adr_ratio", "reporting_currency", "scope"]
# 2026-09-30 레인 E: `cik`·`news_queries` 는 수집기만 읽는다. calc·aggregate 가 읽지 않으므로 results_hash 는 불변이다.
COMPANY_OPTIONAL_KEYS = ["reference", "note", "status", "cik", "news_queries", "listed_since", "before_listing"]
# 2026-12-15 Anthropic 상장: 상장한 회사는 `listed_since`(상장일)와 `before_listing`(상장 전 값)을 함께 둔다.
# 확인된 옛 실행이 지금 레지스트리로 다시 읽혀 재현이 깨지지 않게, 가격 기준일이 상장일보다 앞선 실행은
# `engine.companies_for_run` 이 상장 전 값을 덮어쓴다.
BEFORE_LISTING_KEYS = ("listed", "ticker", "exchange", "share_basis", "adr_ratio", "scope")
# `registry.set_company_field` 가 바꿀 수 있는 키. 나머지 키는 사람이 레지스트리를 직접 고친다.
COMPANY_SETTABLE_KEYS = ("cik", "news_queries")
SHARE_BASIS_VALUES = {"common", "adr", "ads", "private"}
OBSERVATION_STATUSES = {
    "verified",
    "legacy_unverified",
    "not_applicable",   # 산식 적용 대상이 아님(예: FCF 양수라 런웨이 계산 안 함). 사유를 note 에 남긴다
    "not_disclosed",
    "collection_failed",
    "source_conflict",
    "incompatible_basis",
    "parse_failed",
}
# B: 기간이 있어야 의미가 서는 흐름(flow) 지표. 신규 verified 관측은 period 를 요구한다.
PERIOD_REQUIRED_METRICS = {
    "revenue_ttm", "operating_income_ttm", "operating_margin_ttm",
    "ocf_ttm", "capex_ttm", "fcf_ttm", "net_borrowing_ttm",
    "net_income_ttm", "revenue_ttm_prior", "pretax_income_ttm", "revenue_ttm_full",
    # 분기 EPS 는 어느 분기인지가 값의 일부다. 기간 없이는 4분기 연속 판정을 할 수 없다.
    "ntm_eps_quarter",
    # 2026-10-08: 규칙 v2.0 재실행의 최근 1년 흐름 지표. operating_margin_ttm 과 같은 이유로 기간을 요구한다.
    "gross_margin_ttm", "gross_margin_ttm_prior", "sbc_ttm",
    # 2026-10-12 규칙 v2.1 ⑥: 조정 순이익의 두 입력도 최근 1년 기간이 값의 일부다.
    "equity_investment_gains_ttm", "income_tax_ttm",
    # 2026-10-12 규칙 v2.1 2-C-1: 국면 지표의 분기 시계열. 어느 분기인지가 값의 일부다.
    "capex_quarterly", "finance_lease_additions_quarterly",
    # 2026-10-12 규칙 v2.1 2-C-2: 마진 두 수열의 분기 값.
    "gross_profit_quarterly", "revenue_quarterly", "cloud_segment_revenue_quarterly", "cloud_segment_operating_income_quarterly",
}
OBSERVATION_KINDS = {"actual", "estimate", "run_rate", "derived", "text"}
# 결측 유형. status=not_disclosed 하나가 네 뜻(미확인·미공시·계산 대상 아님·산출 불가)으로 쓰여
# calc_f9._g4 의 C-16 진입 판별이 무너졌다(MISS-LABEL-23). 값이 없는 이유를 라벨이 직접 말하게 한다.
#
#   unverified              우리가 확인하지 않았다. 조사하면 값이 있을 수 있다
#   not_disclosed_confirmed 확인된 미공시. 회사가 내지 않는다 — **C-16 은 여기에만 걸린다**
#   not_applicable          산식 적용 대상이 아니다. 개념상 정의되지 않는다(FCF 양수의 런웨이, 적자의 PER)
#   indeterminate           산출 대상이나 선행 입력이 결측이라 만들 수 없다
MISSING_TYPES = {"unverified", "not_disclosed_confirmed", "not_applicable", "indeterminate"}
# C-16(약정 커버리지 결측 정책)이 걸리는 유일한 유형. 우리가 안 찾은 것을 그 기업의 위험으로 둔갑시키지 않는다.
MISSING_TYPE_FOR_DISCLOSURE_POLICY = "not_disclosed_confirmed"
# 2026-10-08 사용자 결정(규칙 v2.0): ① 을 네 질문 판정 입력(lockin)과 사다리로 계산한다.
# 2026-10-12 규칙 v2.1: ④ 는 층별 보유표와 AI 무관 매출 몫(survival), ⑧ 은 네 축(axes)으로 계산한다.
# 2026-10-14 규칙 v3.0: ① 사업 단위(business), ②③ 층 단위(layer_paths·layer_cp), ④ 층별 보유표(holdings), ⑤ 동맹 세 부분·적대 띠(alliance).
# 이 다섯 판정 재료의 모양은 층 정의를 알아야 해서 `_validate_v3_inputs` 가 규칙과 함께 본다.
JUDGMENT_KINDS = {"score", "grade", "criteria", "matrix", "paths", "gate_inputs", "lockin", "survival", "axes",
                  "business", "layer_paths", "layer_cp", "holdings", "alliance"}
JUDGMENT_STATUSES = {"new", "carried"}
# 2026-10-12(TODO 9): 실행의 변경 사유(history.csv change_type). 규칙 변경·실적과 사실 변화(가격 포함)·정정·기업 추가·기준선 재계산.
# 2026-10-22 규칙 v3.1: 실적 반영 실행(rules.md 2.9)은 earnings-update 로 찍는다.
RUN_CHANGE_TYPES = {"baseline-recompute", "rule-change", "fact-update", "correction", "company-add", "earnings-update"}
TRI = {"pass", "partial", "fail", "unknown"}
YES_NO = {"yes", "no", "unknown"}
PASS_FAIL = {"pass", "fail", "unknown"}
# 2026-10-08 규칙 v2.0 ① 판정 입력의 값 범위. 채널 셋은 있다/없다만 받는다(미확인 채널은 채널로 세지 않는다).
LOCKIN_CHANNEL_KEYS = ("channel_consumer", "channel_work", "channel_trade")
LOCKIN_QUESTION_KEYS = ("loop", "switching", "substitutes", "pricing")
CHANNEL_VALUES = {"yes", "no"}
AI_MONETIZED_VALUES = {"yes", "partial", "no", "unknown"}
# 2026-10-12 규칙 v2.1 ①: AI 수익화 '예' 의 판정 재료. 형식은 모든 실행에서 보고, '예' 일 때 필수인지는 규칙(monetization_evidence)이 정한다.
LOCKIN_MONETIZATION_KEYS = ("ai_monetized_channel", "ai_monetized_measure", "ai_monetized_share", "ai_monetized_period",
                            "ai_separate_billing_evidence", "ai_price_uplift_evidence")
LOCKIN_MONETIZATION_EVIDENCE_KEYS = ("ai_separate_billing_evidence", "ai_price_uplift_evidence")
MONETIZED_CHANNELS = {"consumer": "channel_consumer", "work": "channel_work", "trade": "channel_trade"}
MONETIZED_MEASURES = {"customers", "seats", "revenue"}
EVIDENCE_ID_RE = re.compile(r"^EV-[a-z0-9-]+-\d{3}$")
# 2026-10-12 규칙 v2.1 ④ 층별 보유표와 ⑧ 네 축의 값 범위.
SURVIVAL_LAYERS = ("chip", "server", "platform", "cloud", "model", "app")
SURVIVAL_CELL_VALUES = {"sold", "self", "none", "preparing", "unknown"}
F8_AXES = ("customer", "commitment", "supply", "geopolitics")
F8_AXIS_STATUSES = {"confirmed", "absent_disclosed", "not_applicable", "not_disclosed", "not_found"}
F8_RUNGS = {0, -1, -2, -3, -4, -5}
# 2026-10-08 규칙 v2.0 ③ 가속도 지표 단계. 단계별 허용 판정은 규칙 factors.F3.acceleration_tiers 가 정한다.
ACCELERATION_TIERS = {"a", "b", "c", "d", "e"}

# factor별 허용 판단 종류. score는 정성 factor와 비상장 F6, 그리고 승계(carried) 전용 예외에만 허용한다.
# 2026-10-08: F1 에 lockin 을 더한다. 옛 실행(v1.9 이하)의 F1 score 판단은 계속 읽힌다. 규칙이 factor 의
# judgment_kinds 를 선언하면 새 판단(status: new)은 그 목록만 허용한다(validate_judgments).
FACTOR_JUDGMENT_KINDS: dict[str, set[str]] = {
    "F1": {"lockin", "score", "business"},
    "F2": {"paths", "score", "layer_paths"},
    "F3": {"criteria", "layer_cp"},
    "F4": {"survival", "score", "holdings"},
    "F5": {"grade", "alliance"},
    "F6": {"score"},
    "F7": {"matrix", "score"},
    "F8": {"axes", "score"},
    "F9": {"gate_inputs"},
}

# 2026-10-01 레인 J: 사람이 승인 페이지(`judge`)에서 고치는 정성 판단 입력. 점수가 아니라 판단 입력을 고친다.
# F1·F4·F8 은 score 와 근거를, 나머지는 판정 재료(inputs)를 고친다 — 그 factor 들의 점수는 규칙이 계산한다.
# F2(경로 매핑)·F6(가격·비상장) 은 이번 범위가 아니다.
JUDGMENT_EDIT_KIND: dict[str, str] = {
    "F1": "score", "F4": "score", "F8": "score",
    "F3": "criteria", "F5": "grade", "F7": "matrix", "F9": "gate_inputs",
}
# 판정 종류별로 고칠 수 있는 입력 키와 허용값. 검증은 `_validate_judgment_inputs` 가 하고 이 표는 입력란을 그린다.
# 2026-10-08 규칙 v2.0: criteria 에 지표 단계, lockin(① 네 질문)과 paths(② 세 경로) 입력란을 더한다. 어느 판정 종류로
# 고치는지는 규칙을 아는 `judgment_edit_kind` 가 정한다(v1.9 이하 실행에서 ② 는 여전히 고치지 않는다).
JUDGMENT_INPUT_CHOICES: dict[str, dict[str, list[Any]]] = {
    "criteria": {"imitation": ["pass", "partial", "fail", "unknown"], "revenue_model": ["pass", "partial", "fail", "unknown"],
                 "acceleration": ["pass", "partial", "fail", "unknown"], "door_closed": ["pass", "fail", "unknown"],
                 "acceleration_tier": ["a", "b", "c", "d", "e"]},
    "lockin": {"channel_consumer": ["yes", "no"], "channel_work": ["yes", "no"], "channel_trade": ["yes", "no"],
               "loop": ["pass", "partial", "fail", "unknown"], "switching": ["pass", "partial", "fail", "unknown"],
               "substitutes": ["pass", "partial", "fail", "unknown"], "pricing": ["pass", "partial", "fail", "unknown"],
               "durability_discount": ["yes", "no", "unknown"],
               "ai_monetized_in_channel": ["yes", "partial", "no", "unknown"],
               "pricing_sustained_quarters": list(range(0, 25))},
    "paths": {"performance_leap": ["pass", "partial", "fail", "unknown"],
              "paradigm_adaptation": ["pass", "partial", "fail", "unknown"],
              "standard_capture": ["pass", "partial", "fail", "unknown"],
              "top_rank": ["yes", "no", "unknown"], "generation_gap": ["yes", "no", "unknown"],
              "leap_independent": ["yes", "no", "unknown"], "generation_gap_months": list(range(0, 37))},
    "grade": {"A": [0, 1, 2], "H": [0, -1, -2, -3]},
    "matrix": {"funding_dependent_share": ["large", "small", "unknown"], "own_money_returns": ["yes", "no", "unknown"]},
    # 2026-10-12 규칙 v2.1: ④ 보유표와 ⑧ 네 축은 중첩 입력이라 선택 상자로 그리지 않고 CLI(--json)로만 받는다.
    "survival": {},
    "axes": {},
    # 2026-10-14 규칙 v3.0: 다섯 판정 종류 모두 중첩 입력이라 CLI(--json)로만 받는다.
    "business": {},
    "layer_paths": {},
    "layer_cp": {},
    "holdings": {},
    "alliance": {},
    "gate_inputs": {"fcf_trend": ["stable", "deteriorating", "unknown"], "bep_retreat": ["yes", "no", "unknown"],
                    "buffer_erosion": ["yes", "no", "unknown"], "direction_A": ["pass", "fail", "unknown"],
                    "direction_B": ["pass", "fail", "unknown"], "coverage_comparable": ["yes", "no", "unknown"],
                    "operating_result_reviewed": ["profit", "loss", "unknown"]},
}
# 2026-10-08 규칙 v2.0: 선택 상자로 그릴 수 없는 판정 재료(③ 성장률 두 개). 승인 페이지에는 싣지 않고 CLI(`judge --json`·
# `propose --json`)로만 받는다. 형식(숫자 두 개)은 `_validate_judgment_inputs` 가 본다.
JUDGMENT_CLI_ONLY_INPUTS: dict[str, tuple[str, ...]] = {
    "criteria": ("acceleration_growth_rates",),
    # 2026-10-12 규칙 v2.1 ①: AI 수익화 '예' 의 판정 재료(기준 채널·측정 단위·몫·기간·근거 두 목록). 필수 여부는 규칙이 정한다.
    "lockin": LOCKIN_MONETIZATION_KEYS,
    # 2026-10-12 규칙 v2.1 ④·⑧.
    "survival": ("layers", "layer_triggers", "layer_evidence", "primary_layer", "non_ai_revenue_share", "non_ai_share_basis",
                 "non_ai_share_evidence"),
    "axes": F8_AXES,
    # 2026-10-14 규칙 v3.0: 다섯 판정 재료의 최상위 키. 안의 모양은 _validate_v3_inputs 가 본다.
    "holdings": ("cells", "revenue_lines", "currency", "non_ai_margin", "non_ai_margin_source", "non_ai_margin_basis",
                 "non_ai_margin_evidence"),
    "business": ("components", "bundle_reason", "participant", "switching", "pricing", "pricing_growth_quarters", "pricing_explained",
                 "substitutes"),
    "layer_paths": ("leap", "gap_months", "adaptation", "adoption_multiple", "standards", "note"),
    "layer_cp": ("strategy", "counterparty", "counterparty_present", "revenue_model", "imitation", "imitators", "door_closed_at",
                 "acceleration", "entry_order", "note"),
    "alliance": ("relations", "fronts", "partner_tension", "note"),
}
# CLI 로만 받는 재료의 모양. stages._judgment_change_kind 가 쓰기 전에 거르고, 허용값은 스키마가 본다.
JUDGMENT_CLI_ONLY_TYPES: dict[str, str] = {
    "acceleration_growth_rates": "number_list",
    "ai_monetized_channel": "string", "ai_monetized_measure": "string", "ai_monetized_period": "string",
    "ai_monetized_share": "number",
    "ai_separate_billing_evidence": "string_list", "ai_price_uplift_evidence": "string_list",
    "layers": "object", "layer_triggers": "object", "layer_evidence": "object", "primary_layer": "string_or_null", "non_ai_revenue_share": "number_or_unknown",
    "non_ai_share_basis": "string", "non_ai_share_evidence": "string_list",
    "customer": "object", "commitment": "object", "supply": "object", "geopolitics": "object",
    # 2026-10-14 규칙 v3.0. 같은 이름의 ① lockin·③ criteria 키는 선택 상자 재료라 이 표를 보지 않는다.
    "cells": "object", "revenue_lines": "object_list", "currency": "string", "non_ai_margin": "number_or_string",
    "non_ai_margin_source": "string", "non_ai_margin_basis": "string", "non_ai_margin_evidence": "string_list",
    "components": "object_list", "bundle_reason": "string_or_null", "participant": "string", "switching": "string", "pricing": "string",
    "pricing_growth_quarters": "number", "pricing_explained": "string", "substitutes": "string",
    "leap": "string", "gap_months": "number", "adaptation": "string", "adoption_multiple": "number_or_null", "standards": "object_list",
    "note": "string",
    "strategy": "string", "counterparty": "string_or_null", "counterparty_present": "string", "revenue_model": "string",
    "imitation": "string", "imitators": "number", "door_closed_at": "string_or_null", "acceleration": "object", "entry_order": "string",
    "relations": "object_list", "fronts": "object_list", "partner_tension": "string",
}


def judgment_edit_kind(rules_payload_or_factors: Any, factor: str) -> str | None:
    """factor 의 판단을 어느 판정 종류로 고치는가. 규칙이 `judgment_kinds` 를 선언하면 그 첫째, 없으면 `JUDGMENT_EDIT_KIND`.

    2026-10-08 규칙 v2.0: ① 은 lockin, ② 는 paths, ⑦ 은 matrix 로 고친다. v1.9 이하 실행은 지금처럼 ② 를 고치지 않는다(None).
    규칙 payload, 그 `factors` 표, `RuleSet` 어느 것을 받아도 된다."""
    payload = getattr(rules_payload_or_factors, "payload", rules_payload_or_factors) or {}
    factors = payload.get("factors", payload) if isinstance(payload, dict) else {}
    kinds = (factors.get(factor) or {}).get("judgment_kinds") if isinstance(factors, dict) else None
    if kinds:
        return str(kinds[0])
    return JUDGMENT_EDIT_KIND.get(factor)


# revision_history 한 칸이 보존하는 이전 값의 키.
JUDGMENT_REVISION_FIELDS = ("kind", "score", "inputs", "evidence", "status", "reviewer", "reviewed_at")
# 2026-10-07 사용자 지시: 판단 근거를 판정(evidence)·올릴 근거·내릴 근거 세 칸으로 쓴다. 두 방향 칸은 선택 키라
# 옛 실행(v1.5~v1.8)은 없이 읽히고, 규칙 v1.9 이상 실행은 검증기(validate.three_way_violations)가 요구한다.
JUDGMENT_DIRECTION_FIELDS = ("evidence_up", "evidence_down")

# 지표 카탈로그. unit은 표시·검증용이고 number 지표만 계산에 쓴다.
METRICS: dict[str, dict[str, str]] = {
    "price": {"unit": "USD/share", "type": "number"},
    "market_cap": {"unit": "USD", "type": "number"},
    "ntm_eps": {"unit": "USD/share", "type": "number"},
    # 미발표 회계분기별 EPS 컨센서스. 4개가 모여야 NTM 이 되며 부분 확보는 점수를 만들지 않는다 (F6 정책).
    "ntm_eps_quarter": {"unit": "USD/share", "type": "number"},
    "ntm_per": {"unit": "ratio", "type": "number"},
    "ttm_per": {"unit": "ratio", "type": "number"},
    "nonop_share": {"unit": "ratio", "type": "number"},
    "ps_ratio": {"unit": "ratio", "type": "number"},
    "revenue_ttm": {"unit": "USD", "type": "number"},
    # 2026-09-16 FIX-56 1단계: `revenue_ttm` 이 신규 상장사에서 **분기값**으로 등록된다(P3 의 전년 동기 대조를 세우려고).
    # P2 는 12개월 매출이 필요하므로 같은 이름에 두 뜻을 담지 않고 지표를 나눈다.
    "revenue_ttm_full": {"unit": "USD", "type": "number"},
    "operating_income_ttm": {"unit": "USD", "type": "number"},
    # 세전이익. `nonop_share = (세전 − 영업이익) / 세전` 의 분모이자 분자 구성요소다.
    # 법인세를 순이익에 되더하는 대신 이것을 직접 들이면 지표 하나로 끝난다(NONOP-44).
    "pretax_income_ttm": {"unit": "USD", "type": "number"},
    # F6 v1.7 신규 3종. revenue_ttm·operating_income_ttm 은 이미 있어 다시 만들지 않는다.
    "net_income_ttm": {"unit": "USD", "type": "number"},
    "revenue_ttm_prior": {"unit": "USD", "type": "number"},
    "arr_prior": {"unit": "USD", "type": "number"},
    "operating_margin_ttm": {"unit": "ratio", "type": "number"},
    "ocf_ttm": {"unit": "USD", "type": "number"},
    "capex_ttm": {"unit": "USD", "type": "number"},
    "fcf_ttm": {"unit": "USD", "type": "number"},
    "cash": {"unit": "USD", "type": "number"},
    "undrawn_credit": {"unit": "USD", "type": "number"},
    "net_cash": {"unit": "USD", "type": "number"},
    # net_cash 의 구성요소. 값 자체는 P2 가 읽지 않고 **없을 때 왜 없는지**를 기록하려고 둔다.
    # apple 은 리스를 10-K 에만, palantir 는 유동분을 태깅하지 않아 net_cash 실측이 막힌다(NETCASH-37).
    "lease_liabilities": {"unit": "USD", "type": "number"},
    "net_borrowing_ttm": {"unit": "USD", "type": "number"},
    "debt_ebitda": {"unit": "ratio", "type": "number"},
    "credit_rating": {"unit": "text", "type": "text"},
    "cds_5y_bp": {"unit": "bp", "type": "number"},
    "offbalance_B": {"unit": "USD", "type": "number"},
    "offbalance_note": {"unit": "text", "type": "text"},
    "contracted_revenue": {"unit": "USD", "type": "number"},
    "runway_years": {"unit": "years", "type": "number"},
    "post_money_valuation": {"unit": "USD", "type": "number"},
    "arr": {"unit": "USD", "type": "number"},
    "ttm_revenue_est": {"unit": "USD", "type": "number"},
    "cumulative_raised": {"unit": "USD", "type": "number"},
    "quarter_note": {"unit": "text", "type": "text"},
    # 2026-10-08 사용자 결정: 규칙 v2.0 재실행에서 수집할 관측. 단위 count 는 사람·좌석·구독·주식처럼 세는 수다.
    # 최근 1년 매출총이익률 — ① 가격 실측의 1차 지표(2026-10-08 사용자 결정)
    "gross_margin_ttm": {"unit": "ratio", "type": "number"},
    # 그 전 1년 매출총이익률 — ① 가격 실측의 추세 비교용(2026-10-08 사용자 결정)
    "gross_margin_ttm_prior": {"unit": "ratio", "type": "number"},
    # 10-K 에 공시된 매출 10% 이상 고객 중 최대 비중 — ① 지속성 할인(2026-10-08 사용자 결정)
    "top_customer_share": {"unit": "ratio", "type": "number"},
    # RPO 가운데 12개월 안에 인식할 비중 — ① 전환비용(2026-10-08 사용자 결정)
    "rpo_next12m_share": {"unit": "ratio", "type": "number"},
    # 순매출 유지율 — ① 전환비용(2026-10-08 사용자 결정)
    "nrr": {"unit": "ratio", "type": "number"},
    # 고객 선급금 — ① 전환비용, 파운드리처럼 고객이 미리 돈을 내는 회사(2026-10-08 사용자 결정)
    "customer_prepayments": {"unit": "USD", "type": "number"},
    # 라우팅 서비스 토큰 점유율 — ① 거래 채널 가격 실측. 규칙 2.7 대로 매출 점유율이 아니다(2026-10-08 사용자 결정)
    "token_share": {"unit": "ratio", "type": "number"},
    # 토큰 백만 개당 평균 단가 — ① 거래 채널 가격 실측(2026-10-08 사용자 결정)
    "price_per_m": {"unit": "USD", "type": "number"},
    # 유료 좌석 수 — ① 가격 실측·③ 가속도 b 단계(2026-10-08 사용자 결정)
    "paid_seats": {"unit": "count", "type": "number"},
    # 월간 사용자 수 — ① 회수 루프·③ 가속도 d 단계(2026-10-08 사용자 결정)
    "mau": {"unit": "count", "type": "number"},
    # 개발자 생태계 규모 — ① 회수 루프(2026-10-08 사용자 결정)
    "developer_count": {"unit": "count", "type": "number"},
    # FSD 구독 수 — ③ 가속도 b 단계(2026-10-08 사용자 결정)
    "fsd_subscribers": {"unit": "count", "type": "number"},
    # 희석 주식 수 — 자본 효율 진단 예비(2026-10-08 사용자 결정)
    "shares_diluted": {"unit": "count", "type": "number"},
    # 최근 1년 주식보상비용 — 자본 효율 진단 예비(2026-10-08 사용자 결정)
    "sbc_ttm": {"unit": "USD", "type": "number"},
    # 2026-10-12 규칙 v2.1 ⑥: 지분증권 평가·처분 손익(최근 1년, 세전, 연결 범위). P1′ 의 조정 순이익에서 세후로 뺀다.
    # 회사마다 태그가 다르면 서로 겹치지 않는 구성 태그의 합을 basis 에 적는다(Alphabet EquitySecuritiesFvNiGainLoss 등).
    "equity_investment_gains_ttm": {"unit": "USD", "type": "number"},
    # 2026-10-12 규칙 v2.1 ⑥: 공시 법인세 비용(최근 1년, 세전이익과 같은 연결 범위). 실효세율 = 이것 ÷ 세전이익.
    # 세전 − 모회사 귀속 순이익으로 유도하지 않는다 — 비지배주주 몫이 법인세에 섞인다.
    "income_tax_ttm": {"unit": "USD", "type": "number"},
    # 2026-10-12 규칙 v2.1 2-C-1(점수 없음): 분기 설비투자(현금). 국면 지표의 설비투자 가속도 입력이다.
    "capex_quarterly": {"unit": "USD", "type": "number"},
    # 2026-10-12 규칙 v2.1 2-C-1(점수 없음): 분기 금융리스 취득 자산. 사는 쪽은 현금 설비투자에 더해 본다(사용자 결정).
    "finance_lease_additions_quarterly": {"unit": "USD", "type": "number"},
    # 2026-10-12 규칙 v2.1 2-C-1(점수 없음, 수동): 사는 쪽의 장부 밖 설비 잔존가치 보증 최대 노출(Meta 특수목적법인 데이터센터 같은 것).
    # 설비투자에 더하지 않고 따로 보인다. ⑨ 의 offbalance_B(미개시 확정 약정)와 다른 값이다.
    "residual_value_guarantee": {"unit": "USD", "type": "number"},
    # 2026-10-12 규칙 v2.1 2-C-1(점수 없음, 수동): 파는 쪽(NVIDIA)의 공급자 지원 셋. 분기 말 잔액·한도이고 10-Q 주석에서 읽는다.
    # 합 ÷ revenue_ttm 이 공급자 지원 비중이다. 산 회사 설비투자와 겹치므로 설비투자에 더하지 않는다.
    "supplier_guarantees": {"unit": "USD", "type": "number"},
    "supplier_customer_investments": {"unit": "USD", "type": "number"},
    "supplier_capacity_buyback": {"unit": "USD", "type": "number"},
    # 2026-10-12 규칙 v2.1 2-C-1(점수 없음, 수동): SDLLMTK(Silicon Data LLM 토큰 지출 지수, 사용량 가중 100만 토큰당 달러).
    # 회사 값이 아니라 company_id 는 MARKET_COMPANY_ID 다. basis.segment 에 구간(broad·frontier·open)을 적는다.
    "token_price_index": {"unit": "USD", "type": "number"},
    # 2026-10-12 규칙 v2.1 2-C-2(점수 없음): 마진 두 수열. 공급자 분기 매출총이익·매출은 companyfacts 에서 수집하고,
    # 클라우드 세그먼트 매출·영업이익은 세그먼트 차원 사실이라 companyfacts 에 없어 수동으로 적는다(basis.segment 필수).
    "gross_profit_quarterly": {"unit": "USD", "type": "number"},
    "revenue_quarterly": {"unit": "USD", "type": "number"},
    "cloud_segment_revenue_quarterly": {"unit": "USD", "type": "number"},
    "cloud_segment_operating_income_quarterly": {"unit": "USD", "type": "number"},
    # 2026-10-15 규칙 v3.0 ① D·E: 시장 정의표(scorecard/markets/)의 구성 회사 값. company_id 는 MARKET_COMPANY_ID 이고
    # basis.market_id·basis.constituent 로 어느 시장의 어느 구성 회사인지 적는다. 조사기관이 점유율을 주면 market_share,
    # 공시 합산이면 매출(market_revenue)이나 대수·가입자(market_volume)를 적는다.
    "market_share": {"unit": "ratio", "type": "number"},
    "market_revenue": {"unit": "USD", "type": "number"},
    "market_volume": {"unit": "count", "type": "number"},
    # 2026-11-15 사용자 요청(점수 없음): 국면 탭의 시장 지표 기준일 값. collect --kind market 이 market_now 로 찍는다.
    # 금리·스프레드는 FRED 계열(basis.series), GPU 임대료는 GPU 종류(basis.gpu), 토큰 단가는 고른 모델(basis.picks)을 적는다.
    "ust10y_yield": {"unit": "percent", "type": "number"},
    "ig_oas": {"unit": "percent", "type": "number"},
    "hy_oas": {"unit": "percent", "type": "number"},
    "baa_spread": {"unit": "percent", "type": "number"},
    "gpu_rent_hourly": {"unit": "USD/GPU-hour", "type": "number"},
    "token_blended_price": {"unit": "USD/1M tokens", "type": "number"},
}
SEGMENT_METRICS = {"cloud_segment_revenue_quarterly", "cloud_segment_operating_income_quarterly"}
# 2026-10-12 규칙 v2.1 2-C-1: 회사에 속하지 않는 시장 지표의 company_id. 시장 지표는 이 ID 에만, 이 ID 는 시장 지표에만 쓴다.
MARKET_COMPANY_ID = "_market"
MARKET_METRICS = {"token_price_index", "market_share", "market_revenue", "market_volume"}
# 2026-11-15: 국면 탭 시장 지표(점수 밖). 어느 실행 종류에서든 diff 가 더해진 것을 위반으로 세지 않는다.
MARKET_SNAPSHOT_METRICS = {"ust10y_yield", "ig_oas", "hy_oas", "baa_spread", "gpu_rent_hourly", "token_blended_price"}
MARKET_METRICS |= MARKET_SNAPSHOT_METRICS
# 2026-10-15 규칙 v3.0: 시장 정의표의 구성 회사 값. 같은 시장·기간에 구성 회사마다 한 건이다.
MARKET_POSITION_METRICS = {"market_share", "market_revenue", "market_volume"}
# usage(검색 질의 같은 사용량 점유율)는 조사기관이 점유율로만 내므로 value_kind share 로만 쓴다(2026-10-15).
MARKET_MEASURES = {"revenue": "market_revenue", "shipments": "market_volume", "subscribers": "market_volume", "usage": "market_volume"}
MARKET_PERIOD_BASES = {"quarter_yoy", "ttm_yoy", "quarter_end_yoy", "annual"}
MARKET_SOURCE_PRIORITIES = ("disclosure_sum", "research_firm", "government")
MARKET_SCOPE_BASES = {"research_firm_unit", "company_named_competitors"}
TOKEN_INDEX_SEGMENTS = {"broad", "frontier", "open"}

NON_NEGATIVE_METRICS = {"price", "market_cap", "revenue_ttm", "revenue_ttm_full", "capex_ttm", "cash", "undrawn_credit", "offbalance_B", "contracted_revenue", "runway_years", "post_money_valuation", "arr", "ttm_revenue_est", "cumulative_raised", "cds_5y_bp"}
# 2026-10-08: 정의상 음수가 될 수 없는 새 관측(비중·단가·세는 수·선급금). 매출총이익률과 주식보상비용은 음수가 나올 수 있어 넣지 않는다.
NON_NEGATIVE_METRICS |= {"top_customer_share", "rpo_next12m_share", "nrr", "customer_prepayments", "token_share", "price_per_m",
                         "paid_seats", "mau", "developer_count", "fsd_subscribers", "shares_diluted"}
# 2026-10-12 규칙 v2.1 2-C-1: 보증·출자·되사기는 잔액·한도이고 지수는 가격이라 음수가 될 수 없다.
NON_NEGATIVE_METRICS |= {"residual_value_guarantee", "supplier_guarantees", "supplier_customer_investments",
                         "supplier_capacity_buyback", "token_price_index", "revenue_quarterly", "cloud_segment_revenue_quarterly"}
# 2026-11-15: 스프레드·임대료·단가는 음수가 될 수 없다. 국채 금리는 음수가 될 수 있어 넣지 않는다.
NON_NEGATIVE_METRICS |= {"ig_oas", "hy_oas", "baa_spread", "gpu_rent_hourly", "token_blended_price"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class SchemaError(ValueError):
    """구조화 파일이 계약을 어길 때 발생. 임의 해석으로 통과시키지 않는다."""


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_obj(obj: Any) -> str:
    return sha256_text(canonical_json(obj))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _reject_constant(token: str) -> Any:
    # json 모듈은 기본적으로 NaN/Infinity 를 받아들인다. 계산 입력에 비유한 값을 허용하지 않는다 (R05).
    raise SchemaError(f"JSON 에 비유한 숫자 {token} 은 허용하지 않음")


APPROVAL_FILE = "approval.json"


def approval_file_present(run_dir: Path) -> bool:
    """폴더 목록에 이름이 **정확히** `approval.json` 인 항목이 있는가. 2026-10-01 레인 N(V2-3): Windows 는 대소문자를
    가리지 않아 `(d / "approval.json").is_file()` 이 `Approval.json` 에도 참이다. 승인 여부는 이 함수로 본다."""
    try:
        return APPROVAL_FILE in os.listdir(run_dir)
    except OSError:
        return False


def load_json_strict(path: Path) -> Any:
    if not path.is_file():
        raise SchemaError(f"파일 없음: {path}")
    # 2026-10-01 레인 N(V2-3): 승인 파일은 이름이 정확히 approval.json 일 때만 읽는다. 소유 밖 호출자(build·validate·compare)도
    # 여기를 지나므로 대소문자만 바꾼 파일은 승인으로 읽히지 않고 오류로 멈춘다.
    if path.name.lower() == APPROVAL_FILE and (path.name != APPROVAL_FILE or not approval_file_present(path.parent)):
        found = sorted(n for n in os.listdir(path.parent) if n.lower() == APPROVAL_FILE)
        raise SchemaError(f"승인 파일은 이름이 정확히 {APPROVAL_FILE} 이어야 한다: {path.parent} 에 있는 것은 {found}")
    try:
        return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"JSON 파싱 실패: {path}: {exc}") from exc


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # 2026-09-15 FIX-53 RC-07: 텍스트 모드 기본값은 Windows 에서 줄바꿈을 CRLF 로 바꿔 써서 해시가 플랫폼마다 갈렸다.
    # .gitattributes 가 이 파일들을 LF 로 고정하므로 생성기도 LF 로 쓴다.
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")


def _require(cond: bool, message: str) -> None:
    if not cond:
        raise SchemaError(message)


def _expect_keys(obj: Any, required: Iterable[str], where: str, optional: Iterable[str] = ()) -> dict[str, Any]:
    _require(isinstance(obj, dict), f"{where}: object 여야 함")
    required = list(required)
    optional = list(optional)
    missing = [key for key in required if key not in obj]
    _require(not missing, f"{where}: 필수 키 누락 {missing}")
    unknown = [key for key in obj if key not in required and key not in optional]
    _require(not unknown, f"{where}: 알 수 없는 키 {unknown}")
    return obj


def _is_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def _expect_date(value: Any, where: str, allow_none: bool = False) -> None:
    if value is None and allow_none:
        return
    _require(isinstance(value, str) and bool(DATE_RE.match(value)), f"{where}: YYYY-MM-DD 날짜 필요 ({value!r})")


# ------------------------------------------------------------------ companies

MARKET_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def validate_market_definition(payload: Any, market_id: str) -> dict[str, Any]:
    """2026-10-15 규칙 v3.0 ① D·E 의 시장 정의표(scorecard/markets/<id>.json). 시장·측정 단위·기간 기준·출처·구성 회사를 고정한다.
    기간별 값은 실행의 관측(market_share·market_revenue·market_volume)이고 여기에 두지 않는다(rules.md ① 「D·E 의 시장」)."""
    where = f"scorecard/markets/{market_id}.json"
    _expect_keys(payload, ["schema", "market_id", "label", "measure", "value_kind", "period_basis", "source_priority", "scope_basis",
                           "sources", "constituents"], where, optional=["outside", "precision", "lists_top_n", "measure_fit", "note"])
    _require(payload["schema"] == "scorecard.market/1", f"{where}.schema 는 scorecard.market/1")
    _require(payload["market_id"] == market_id, f"{where}.market_id {payload['market_id']!r} 가 파일 이름과 다름")
    _expect_str(payload["label"], f"{where}.label", nonempty=True)
    _expect_choice(payload["measure"], sorted(MARKET_MEASURES), f"{where}.measure")
    _expect_choice(payload["value_kind"], ["share", "amount"], f"{where}.value_kind")
    _expect_choice(payload["period_basis"], sorted(MARKET_PERIOD_BASES), f"{where}.period_basis")
    _expect_choice(payload["source_priority"], list(MARKET_SOURCE_PRIORITIES), f"{where}.source_priority")
    _expect_choice(payload["scope_basis"], sorted(MARKET_SCOPE_BASES), f"{where}.scope_basis")
    sources = payload["sources"]
    _require(isinstance(sources, list) and sources, f"{where}.sources: 비어 있을 수 없음")
    for i, s in enumerate(sources):
        _expect_keys(s, ["label", "url", "role"], f"{where}.sources[{i}]", optional=["note"])
        _expect_str(s["label"], f"{where}.sources[{i}].label", nonempty=True)
        _expect_str(s["url"], f"{where}.sources[{i}].url", nonempty=True)
        _expect_choice(s["role"], ["primary", "alternate"], f"{where}.sources[{i}].role")
    _require(sum(1 for s in sources if s["role"] == "primary") == 1, f"{where}.sources: 1순위(primary) 출처는 하나")
    members = payload["constituents"]
    _require(isinstance(members, list) and len(members) >= 2, f"{where}.constituents: 구성 회사 둘 이상")
    keys = set()
    for i, m in enumerate(members):
        _expect_keys(m, ["key", "name"], f"{where}.constituents[{i}]", optional=["company_id", "note"])
        _require(isinstance(m["key"], str) and MARKET_ID_RE.fullmatch(m["key"]) and m["key"] not in keys,
                 f"{where}.constituents[{i}].key: 겹치지 않는 소문자 id ({m['key']!r})")
        keys.add(m["key"])
        _expect_str(m["name"], f"{where}.constituents[{i}].name", nonempty=True)
    for i, o in enumerate(payload.get("outside") or []):
        _expect_keys(o, ["name", "note"], f"{where}.outside[{i}]")
    # 2026-10-15: 구성 회사가 출처의 상위 N 목록이면 목록 밖 회사는 N 위 밖이라 D 를 "그 밖"으로 확정할 수 있다(N 은 3 이상).
    if "lists_top_n" in payload:
        _require(payload["lists_top_n"] is True and len(members) >= 3, f"{where}.lists_top_n: true 이고 구성 회사가 셋 이상이어야 함")
    _require(payload["measure"] != "usage" or payload["value_kind"] == "share", f"{where}: 사용량(usage)은 점유율(share)로만 적는다")
    if "measure_fit" in payload:
        # 2026-10-15: 시장의 일부만 재고 그 비율을 모르는 자료(클릭 유입·중계 서비스 토큰)는 간접 자료로 적어 일부만 반영한다.
        _expect_choice(payload["measure_fit"], ["direct", "proxy"], f"{where}.measure_fit")
    if "precision" in payload:
        _require(_is_number(payload["precision"]) and 0 < payload["precision"] < 0.05,
                 f"{where}.precision: 점유율 반올림 폭(0 초과 0.05 미만) ({payload['precision']!r})")
    return payload


def validate_companies(payload: Any) -> dict[str, dict[str, Any]]:
    _expect_keys(payload, ["schema", "as_of", "companies"], "companies.json", optional=["note", "reference_policy"])
    _require(payload["schema"] == "scorecard.companies/1", "companies.json: schema 불일치")
    _expect_date(payload["as_of"], "companies.json.as_of")
    _require(isinstance(payload["companies"], list) and payload["companies"], "companies.json: companies 비어 있음")
    out: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(payload["companies"]):
        where = f"companies[{idx}]"
        _expect_keys(item, COMPANY_REQUIRED_KEYS, where, optional=COMPANY_OPTIONAL_KEYS)
        cid = item["company_id"]
        _require(isinstance(cid, str) and bool(ID_RE.match(cid)), f"{where}: company_id 형식 오류 {cid!r}")
        _require(cid not in out, f"{where}: company_id 중복 {cid!r}")
        _require(isinstance(item["display_name"], str) and item["display_name"].strip(), f"{where}: display_name 필요")
        _require(isinstance(item["aliases"], list) and all(isinstance(a, str) for a in item["aliases"]), f"{where}: aliases 는 문자열 배열")
        _require(item["type"] in COMPANY_TYPES, f"{where}: type {item['type']!r} 는 {sorted(COMPANY_TYPES)} 중 하나")
        _require(isinstance(item["listed"], bool), f"{where}: listed 는 bool")
        _require(item["ticker"] is None or isinstance(item["ticker"], str), f"{where}: ticker 는 문자열 또는 null")
        _require(item["share_basis"] in SHARE_BASIS_VALUES, f"{where}: share_basis 오류")
        _require(item["adr_ratio"] is None or _is_number(item["adr_ratio"]), f"{where}: adr_ratio 숫자 또는 null")
        _require(isinstance(item["reporting_currency"], str), f"{where}: reporting_currency 필요")
        _require(isinstance(item.get("reference", False), bool), f"{where}: reference 는 bool")
        _validate_company_collect_keys(item, where)
        _validate_listing_history(item, where)
        out[cid] = item
    return out


def _validate_listing_history(item: dict[str, Any], where: str) -> None:
    """`listed_since`·`before_listing` 은 함께 있어야 하고, 지금 값은 상장, 상장 전 값은 비상장이어야 한다."""
    has_since, has_before = "listed_since" in item, "before_listing" in item
    if not (has_since or has_before):
        return
    _require(has_since and has_before, f"{where}: listed_since 와 before_listing 은 함께 둔다")
    _expect_date(item["listed_since"], f"{where}.listed_since")
    _require(item["listed"] is True, f"{where}: listed_since 가 있으면 지금 값 listed 는 true")
    before = item["before_listing"]
    _require(isinstance(before, dict) and set(before) == set(BEFORE_LISTING_KEYS),
             f"{where}.before_listing: 키는 {list(BEFORE_LISTING_KEYS)} 전부")
    _require(before["listed"] is False, f"{where}.before_listing.listed 는 false")
    _require(before["ticker"] is None or isinstance(before["ticker"], str), f"{where}.before_listing.ticker 는 문자열 또는 null")
    _require(before["share_basis"] in SHARE_BASIS_VALUES, f"{where}.before_listing.share_basis 오류")
    _require(before["adr_ratio"] is None or _is_number(before["adr_ratio"]), f"{where}.before_listing.adr_ratio 숫자 또는 null")
    _require(isinstance(before["scope"], str) and before["scope"].strip(), f"{where}.before_listing.scope 필요")


def _validate_company_collect_keys(item: dict[str, Any], where: str) -> None:
    """수집기 전용 선택 키. `cik` 는 양의 정수 또는 null, `news_queries` 는 비어 있지 않은 문자열 배열."""
    if "cik" in item:
        cik = item["cik"]
        _require(cik is None or (isinstance(cik, int) and not isinstance(cik, bool) and cik > 0),
                 f"{where}: cik 는 양의 정수 또는 null ({cik!r})")
    if "news_queries" in item:
        queries = item["news_queries"]
        _require(isinstance(queries, list) and queries and all(isinstance(q, str) and q.strip() for q in queries),
                 f"{where}: news_queries 는 비어 있지 않은 문자열 배열 ({queries!r})")


def resolve_company_id(name: str, companies: dict[str, dict[str, Any]]) -> str | None:
    key = re.sub(r"\s+", " ", name).strip()
    for cid, company in companies.items():
        if key == company["display_name"] or key in company["aliases"]:
            return cid
    lowered = key.lower()
    for cid, company in companies.items():
        if lowered == company["display_name"].lower() or lowered in {a.lower() for a in company["aliases"]}:
            return cid
    return None


# ------------------------------------------------------------------ rules

def validate_rules(payload: Any) -> dict[str, Any]:
    _expect_keys(
        payload,
        ["schema", "rule_version", "status", "source", "scoring", "factors", "policies", "checklist", "decisions"],
        "rules.json",
        # 2026-10-14 규칙 v3.0: 층 열 개와 칸 값·AI 사슬 조건·층 매출 몫 배정(rules.md 2.10). 선언한 규칙에서만 층 단위 계산이 탄다.
        optional=["note", "sources", "open_tensions", "source_text_corrections", "layers"],
    )
    _require(payload["schema"] == "scorecard.rules/1", "rules.json: schema 불일치")
    _require(payload["status"] in {"active", "draft", "retired"}, "rules.json: status 오류")
    factors = payload["factors"]
    _require(set(factors.keys()) == set(FACTOR_IDS), f"rules.json: factors 키는 {FACTOR_IDS} 여야 함")
    for fid, spec in factors.items():
        _require(isinstance(spec, dict) and "range" in spec and "mode" in spec and "label" in spec, f"rules.json.factors.{fid}: label/range/mode 필요")
        lo, hi = spec["range"]
        _require(_is_number(lo) and _is_number(hi) and lo <= hi, f"rules.json.factors.{fid}: range 오류")
        # 2026-09-15 FIX-52: 매트릭스가 만드는 점수도 range 안이어야 한다. v1.7 함정 재배분에서 F7 range 가
        # [-2,0] 으로 줄었는데 `large|yes` 가 -3 에 남아 범위 밖 점수가 조용히 나갔다(리뷰 C codex 발견).
        for key, value in (spec.get("matrix") or {}).items():
            _require(_is_number(value) and lo <= value <= hi,
                     f"rules.json.factors.{fid}.matrix[{key}]: {value} 가 range [{lo}, {hi}] 밖")
        # 2026-10-08 규칙 v2.0: 새 판단이 받는 kind 목록. validate_judgments·judgment_edit_kind 가 읽으므로 스키마가 아는 kind 여야 한다.
        if "judgment_kinds" in spec:
            kinds = spec["judgment_kinds"]
            _require(isinstance(kinds, list) and bool(kinds) and all(k in FACTOR_JUDGMENT_KINDS[fid] for k in kinds),
                     f"rules.json.factors.{fid}.judgment_kinds: {sorted(FACTOR_JUDGMENT_KINDS[fid])} 중에서 고른 비어 있지 않은 목록 ({kinds!r})")
    _validate_f6_policy(payload["policies"]["f6"], factors["F6"], f9=payload["policies"].get("f9"))
    _validate_f9_policy(payload["policies"]["f9"], factors["F9"])
    if "missing_types" in payload["policies"]:
        _validate_missing_types_policy(payload["policies"]["missing_types"])
    if "diagnostics" in payload["policies"]:
        _validate_diagnostics_policy(payload["policies"]["diagnostics"])
    if "regime_indicators" in payload["policies"]:
        _validate_regime_policy(payload["policies"]["regime_indicators"])
    # 2026-10-22 규칙 v3.1: 실적 반영 실행(rules.md 2.9). 선언한 규칙에서만 범위 계산·검사가 탄다.
    if "update_runs" in (payload["policies"].get("rejudge") or {}):
        _validate_update_runs_policy(payload["policies"]["rejudge"]["update_runs"])
    for item in payload["checklist"]:
        _expect_keys(item, ["id", "focus"], "rules.checklist", optional=["case"])
    ids = [d["id"] for d in payload["decisions"]]
    _require(len(ids) == len(set(ids)), "rules.json: decisions id 중복")
    for d in payload["decisions"]:
        # implementation_status: 결정은 미결이어도 **권고안이 이미 코드에 서 있는지**는 따로 기록한다.
        # 미결 목록만 보고 "아직 아무것도 안 됐다" 고 읽는 것을 막는다(F9-PEND-40).
        _expect_keys(d, ["id", "status", "summary"], f"rules.decisions[{d.get('id')}]",
                     optional=["recommendation", "affects", "choices", "blocking",
                               "implementation_status",
                               # 확정된 결정이 **무엇을 왜 골랐고 무엇을 밀어냈는지**를 같이 든다.
                               # 고른 것만 남기면 다음 사람이 밀린 안을 다시 들고 온다(C03-IMPL-43).
                               "chosen", "decided_at", "decided_by", "superseded_choice",
                               "confirmed_model", "why_the_source_wins_over_handover",
                               "generation_gap_constraints", "scope", "pending_recheck",
                               # 결정에 딸린 범위 변경. 무엇에서 무엇으로 왜 바꿨는지(IMPL-46).
                               "range_change",
                               # 이 결정이 잣대를 바꿔 승계 예외 요건을 못 채우게 된 자리(FIX-59). 점수는 그대로 두고 기록으로 메운다.
                               "succession_exception_gap",
                               # 결정을 닫으면서 **남는 물음**. 닫혔다고 다 풀린 것처럼 읽히지 않게 따로 적는다(FIX-61).
                               "remaining_question"])
        # 고른 것을 적었으면 **선택지 목록 안에 있어야** 한다. 밀린 안을 지우고 고른 것만 남기면
        # 다음 사람이 그 안을 다시 들고 온다 — 그래서 choices 에 둘 다 남긴다(C03-IMPL-43).
        if d.get("chosen"):
            _require(d["chosen"] in (d.get("choices") or []),
                     f"rules.decisions[{d.get('id')}]: chosen {d.get('chosen')!r} 이 choices 에 없음")
            _require(d["status"] == "resolved",
                     f"rules.decisions[{d.get('id')}]: chosen 이 있으면 status 는 resolved 여야 함")
        _require(d["status"] in {"documented", "pending", "resolved"}, f"rules.decisions[{d['id']}]: status 오류")
    if "sources" in payload:
        _validate_source_policy(payload["sources"])
    if "open_tensions" in payload:
        _validate_open_tensions(payload["open_tensions"], {d["id"] for d in payload["decisions"]})
    if "source_text_corrections" in payload:
        _validate_source_text_corrections(payload["source_text_corrections"])
    _validate_v3_structure(payload)
    return payload


# 2026-10-14 규칙 v3.0: 항목을 매기는 단위(rules.md 1절 표)와 연속값 곡선의 변환.
FACTOR_UNITS = {"company", "layer", "business"}
CURVE_TRANSFORMS = {"log2"}
LAYER_ID_RE = re.compile(r"^[a-z][a-z_]*$")
LAYER_CELL_KEYS = {"sold", "self", "none", "preparing"}


def _validate_curve(curve: Any, where: str, lo: float, hi: float) -> None:
    """기준점 사이를 잇는 연속값. x 는 엄격한 오름차순, 점수는 [lo, hi] 안. log2 변환이면 x 는 양수다."""
    _expect_keys(curve, ["anchors"], where, optional=["x_transform", "input", "note"])
    anchors = curve["anchors"]
    _require(isinstance(anchors, list) and len(anchors) >= 2, f"{where}.anchors: 기준점이 둘 이상이어야 함")
    for idx, point in enumerate(anchors):
        _require(isinstance(point, list) and len(point) == 2 and all(_is_number(v) for v in point),
                 f"{where}.anchors[{idx}]: [x, 점수] 숫자 둘이어야 함 ({point!r})")
        _require(lo <= point[1] <= hi, f"{where}.anchors[{idx}]: 점수 {point[1]} 가 범위 [{lo}, {hi}] 밖")
    xs = [point[0] for point in anchors]
    _require(all(a < b for a, b in zip(xs, xs[1:])), f"{where}.anchors: x 는 엄격한 오름차순이어야 함 ({xs})")
    transform = curve.get("x_transform")
    if transform is not None:
        _require(transform in CURVE_TRANSFORMS, f"{where}.x_transform: {sorted(CURVE_TRANSFORMS)} 중 하나 ({transform!r})")
        _require(xs[0] > 0, f"{where}: {transform} 변환이면 x 는 양수여야 함 ({xs[0]})")


def _validate_layers(spec: Any) -> set[str]:
    """`layers` 블록(rules.md 2.10). 층 id 와 층 밖 id 를 돌려준다."""
    where = "rules.layers"
    _expect_keys(spec, ["order", "labels", "outside", "cell_values", "ai_chain_conditional", "assignment", "time_window_months"],
                 where, optional=["excluded_lines", "cell_value_note", "assignment_note", "time_window_note"])
    order = spec["order"]
    _require(isinstance(order, list) and order and all(isinstance(x, str) and LAYER_ID_RE.fullmatch(x) for x in order),
             f"{where}.order: 소문자 층 id 목록이어야 함")
    _require(len(set(order)) == len(order), f"{where}.order: 층 id 중복")
    _require(isinstance(spec["labels"], dict) and set(spec["labels"]) == set(order), f"{where}.labels: order 와 같은 층 id 마다 이름")
    outside = spec["outside"]
    _expect_keys(outside, ["id", "label"], f"{where}.outside", optional=["note"])
    _require(isinstance(outside["id"], str) and LAYER_ID_RE.fullmatch(outside["id"]) and outside["id"] not in order,
             f"{where}.outside.id: 층 id 와 겹치지 않는 소문자 id ({outside['id']!r})")
    cells = spec["cell_values"]
    _require(isinstance(cells, dict) and set(cells) == LAYER_CELL_KEYS and all(_is_number(v) and 0 <= v <= 1 for v in cells.values()),
             f"{where}.cell_values: {sorted(LAYER_CELL_KEYS)} 마다 0~1 숫자")
    _require(isinstance(spec["ai_chain_conditional"], dict) and set(spec["ai_chain_conditional"]) <= set(order),
             f"{where}.ai_chain_conditional: order 안의 층 id 만")
    _require(spec["assignment"] == "line_to_majority_layer", f"{where}.assignment: 지금 구현은 line_to_majority_layer 하나다")
    _require(isinstance(spec["time_window_months"], int) and spec["time_window_months"] > 0,
             f"{where}.time_window_months: 양의 정수")
    return set(order) | {outside["id"]}


def _part_curves(spec: Any, where: str, lo: float, hi: float) -> Iterable[tuple[Any, str, float, float]]:
    """항목 사양 안의 `curve` 를 찾는다. 곡선을 품은 부분에 `max` 가 있으면 범위는 [0, max], 없으면 항목 범위다."""
    if not isinstance(spec, dict):
        return
    part_lo, part_hi = (0, spec["max"]) if _is_number(spec.get("max")) else (lo, hi)
    for key, value in spec.items():
        if key == "curve":
            yield value, f"{where}.curve", part_lo, part_hi
        elif isinstance(value, dict):
            yield from _part_curves(value, f"{where}.{key}", part_lo, part_hi)


def _validate_v3_structure(payload: dict[str, Any]) -> None:
    """규칙 v3.0 의 새 키(layers·unit·curve)를 본다. 선언하지 않은 옛 규칙에는 아무것도 요구하지 않는다."""
    layer_ids = _validate_layers(payload["layers"]) if "layers" in payload else None
    share = payload["scoring"].get("unknown_share")
    if share is not None:
        # 2026-10-14 사용자 결정: 미확인은 가운데보다 조금 낮게(만점의 40%). 가운데 이상이면 미확인이 확인된 값을 이긴다.
        _require(_is_number(share) and 0 < share < 0.5, f"rules.json.scoring.unknown_share: 0 초과 0.5 미만 숫자 ({share!r})")
    # 2026-12-23 규칙 v3.2: 묶음 순위의 폭과 미확인 폭. 선언한 규칙에서만 결과에 실린다(aggregate, engine).
    gap = (payload["scoring"].get("meaningless_gap") or {}).get("points")
    _require(gap is None or (_is_number(gap) and gap > 0), f"rules.json.scoring.meaningless_gap.points: 양수 ({gap!r})")
    if "unknown_range" in payload["scoring"]:
        shares = payload["scoring"]["unknown_range"].get("shares")
        _require(share is not None and isinstance(shares, list) and len(shares) == 2 and all(_is_number(x) for x in shares)
                 and 0 <= shares[0] < share < shares[1] <= 1,
                 f"rules.json.scoring.unknown_range.shares: unknown_share 를 사이에 둔 0~1 숫자 둘 ({shares!r})")
    factors = payload["factors"]
    for fid, spec in factors.items():
        where = f"rules.json.factors.{fid}"
        unit = spec.get("unit")
        if unit is not None:
            _require(unit in FACTOR_UNITS, f"{where}.unit: {sorted(FACTOR_UNITS)} 중 하나 ({unit!r})")
            _require(unit == "company" or layer_ids is not None, f"{where}.unit={unit!r} 이면 최상위 layers 가 있어야 함")
        lo, hi = spec["range"]
        for curve, cwhere, clo, chi in _part_curves(spec, where, lo, hi):
            _validate_curve(curve, cwhere, clo, chi)
        if fid == "F2" and layer_ids is not None:
            for lid in spec.get("no_benchmark_layers") or []:
                _require(lid in layer_ids, f"{where}.no_benchmark_layers: 알 수 없는 층 id {lid!r}")
            # 2026-10-15: 개발 플랫폼이 두 목록 어디에도 없어 판단 세션이 잴 측정 없이 leap 을 적어야 했다. 층마다 정확히 한 곳에 든다.
            if "benchmarks" in spec:
                bench, no_bench = set(spec["benchmarks"]), set(spec.get("no_benchmark_layers") or [])
                _require(bench <= layer_ids, f"{where}.benchmarks: 알 수 없는 층 id {sorted(bench - layer_ids)}")
                _require(not bench & no_bench, f"{where}: 층 {sorted(bench & no_bench)} 이 benchmarks 와 no_benchmark_layers 에 함께 있음")
                _require(bench | no_bench == layer_ids,
                         f"{where}: 층 {sorted(layer_ids - bench - no_bench)} 이 benchmarks 와 no_benchmark_layers 어디에도 없음")
            for lid in ((spec.get("gap_months") or {}).get("by_layer") or {}):
                _require(lid in layer_ids, f"{where}.gap_months.by_layer: 알 수 없는 층 id {lid!r}")
        if fid == "F2" and "adoption" in spec:
            # 2026-12-23 규칙 v3.2: 채택 배수 곡선. 곡선 모양은 위 _part_curves 가 [0, max] 로 본다.
            _expect_keys(spec["adoption"], ["max", "curve", "applies_to"], f"{where}.adoption", optional=["note"])
            applies = spec["adoption"]["applies_to"]
            _require(isinstance(applies, list) and applies and set(applies) <= set(spec["adaptation"]),
                     f"{where}.adoption.applies_to: adaptation 의 칸 이름 목록 ({applies!r})")
            _require(spec["adoption"]["max"] == max(spec["adaptation"].values()),
                     f"{where}.adoption.max: adaptation 의 만점과 같아야 함 — 벤치마크 없는 층의 배수가 20 을 넘긴다")
        fast = (spec.get("acceleration") or {}).get("fast_growth") if fid == "F3" else None
        if fast is not None:
            _expect_keys(fast, ["basis", "min_multiple", "floor"], f"{where}.acceleration.fast_growth", optional=["note"])
            _require(fast["basis"] in spec["acceleration"]["period_basis"], f"{where}.acceleration.fast_growth.basis: {fast['basis']!r}")
            _require(_is_number(fast["min_multiple"]) and fast["min_multiple"] > 1,
                     f"{where}.acceleration.fast_growth.min_multiple: 1 보다 큰 배수 ({fast['min_multiple']!r})")
            _require(_is_number(fast["floor"]) and 0 < fast["floor"] <= min(spec["acceleration"].get("tier_caps", {}).values(), default=spec["acceleration"]["max"]),
                     f"{where}.acceleration.fast_growth.floor: 0 초과, 지표 단계 상한 이하 ({fast['floor']!r})")
        if fid == "F4" and "share_full_at" in (spec.get("field_strength") or {}):
            full = spec["field_strength"]["share_full_at"]
            _require(_is_number(full) and 0 < full <= 1, f"{where}.field_strength.share_full_at: 0 초과 1 이하 ({full!r})")
        if fid == "F1" and spec.get("markets") is not None:
            # 2026-10-15: 규칙이 시장 정의표 파일의 sha256 을 품어 점수를 본 뒤 시장을 바꿀 수 없게 한다(rules.md ① 「D·E 의 시장」).
            markets = spec["markets"]
            _expect_keys(markets, ["dir", "files", "partial_weight"], f"{where}.markets", optional=["note"])
            _expect_str(markets["dir"], f"{where}.markets.dir", nonempty=True)
            # 2026-10-15 사용자 결정: 시장이나 사업의 일부만 재는 자료는 이 고정 비율만큼만 반영한다(rules.md ① 「부분 반영」).
            pw = markets["partial_weight"]
            _require(_is_number(pw) and 0 < pw < 1, f"{where}.markets.partial_weight: 0 초과 1 미만 숫자 ({pw!r})")
            _require(isinstance(markets["files"], dict), f"{where}.markets.files 는 object")
            for mid, digest in markets["files"].items():
                _require(isinstance(mid, str) and MARKET_ID_RE.fullmatch(mid), f"{where}.markets.files: 시장 id {mid!r}")
                _require(isinstance(digest, str) and bool(SHA256_RE.match(digest)), f"{where}.markets.files.{mid}: sha256 16진 64자")
        floor = (spec.get("supply") or {}).get("layers_none_floor") if fid == "F8" else None
        if floor and layer_ids is not None:
            # 2026-10-14: v3.0 은 ④ 보유표가 열한 층이다. 옛 층 이름(chip)이 남으면 하한 검사가 조용히 아무것도 보지 않는다.
            for lid in floor.get("layers") or []:
                _require(lid in layer_ids, f"{where}.supply.layers_none_floor.layers: 알 수 없는 층 id {lid!r}")
        if fid == "F8" and "score_multiplier" in spec:
            mult = spec["score_multiplier"]
            _require(_is_number(mult) and mult > 0 and min(F8_RUNGS) * mult >= lo,
                     f"{where}.score_multiplier: 가장 낮은 칸 × 배수가 range {spec['range']} 안이어야 함 ({mult!r})")
    f6 = payload["policies"]["f6"]
    f6_lo, f6_hi = factors["F6"]["range"]
    for pid, pspec in (f6.get("parameters") or {}).items():
        if "curve" in pspec:
            plo, phi = pspec["score_range"]
            _validate_curve(pspec["curve"], f"rules.policies.f6.parameters.{pid}.curve", plo, phi)
    for key in ("private_bands", "private_growth_adjusted"):
        curve = (f6.get(key) or {}).get("curve")
        if curve is not None:
            _validate_curve(curve, f"rules.policies.f6.{key}.curve", f6_lo, f6_hi)
    f9 = payload["policies"]["f9"]
    f9_lo, f9_hi = factors["F9"]["range"]
    for key in ("g1_loss_curve", "g2_fcf_margin_curve", "g3_runway_curve", "g4_coverage_curve"):
        if key in f9:
            _validate_curve(f9[key], f"rules.policies.f9.{key}", f9_lo, f9_hi)
    # 2026-12-23 규칙 v3.2: 게이트 2 는 곡선이나 세 점수 가운데 하나로만 매긴다. 둘 다 두면 읽지 않는 값이 남는다.
    g2_scores = [k for k in ("g2_fcf_positive_stable", "g2_fcf_positive_deteriorating", "g2_fcf_negative") if k in f9]
    _require(("g2_fcf_margin_curve" in f9) != bool(g2_scores) and len(g2_scores) in (0, 3),
             f"rules.policies.f9: 게이트 2 는 g2_fcf_margin_curve 하나 또는 세 점수 전부로 매긴다 (지금 {g2_scores})")


def _validate_source_text_corrections(items: Any) -> None:
    """불변 원천(v1.5 기준선 트리거 등) 문구에 렌더러가 덧붙이는 정정 목록(FIX-53 3단계 보완).

    원천 파일은 고치지 않는다. `match` 가 들어 있는 줄 끝에 `correction` 을 붙이고, 이미 `marker` 가 있는 줄은 건너뛴다.
    """
    _require(isinstance(items, list), "rules.source_text_corrections: 배열이어야 함")
    seen: set[str] = set()
    for idx, c in enumerate(items):
        where = f"rules.source_text_corrections[{idx}]"
        _expect_keys(c, ["id", "match", "correction", "marker", "applies_to", "why", "decided_at"], where, optional=["note"])
        _require(c["id"] not in seen, f"{where}.id: 중복 {c['id']}")
        seen.add(c["id"])
        for key in ("match", "correction", "marker", "why"):
            _require(isinstance(c[key], str) and c[key].strip(), f"{where}.{key}: 비워 둘 수 없음")
        _require(c["marker"] in c["correction"], f"{where}: correction 안에 marker 가 있어야 재적용을 막는다")
        _require(isinstance(c["applies_to"], list) and set(c["applies_to"]) <= {"triggers"} and c["applies_to"],
                 f"{where}.applies_to: 지금 소비자는 트리거 렌더러 하나다 — triggers 만 받는다")
        _expect_date(c["decided_at"], f"{where}.decided_at")


TENSION_ID_RE = re.compile(r"^TEN-[A-Z0-9-]+$")
# 제3자(비 Claude) 재검토의 갈래. committed 는 약속, partial 은 일부 판단만, recommended 는 권장일 뿐이다.
THIRD_PARTY_RECHECK = {"committed", "partial", "recommended"}
# 선택 파라미터를 못 만든 사유 중 factor 를 pending 으로 세우지 않는 것(FIX-61). calc_f6_params.OPTIONAL_CAUSES 와 같다.
OPTIONAL_CAUSES = {"missing_input", "requires_positive"}
RECHECK_RE = re.compile(r"^\d{4}-\d{2}$")


def _validate_open_tensions(items: Any, decision_ids: set[str]) -> None:
    """긴장 목록 — AGENTS.md 리뷰 범위의 승계 판단 예외가 기대는 장부다(FIX-53).

    예외는 **재검토 시점과 함께 등록된** 긴장에만 걸리므로 시점·관련 판단·리뷰 발견·방향이 비어 있으면 거부한다.
    리뷰 파일은 여기 id(TEN-…)를 근거 칸에 적는다.
    """
    _require(isinstance(items, list), "rules.open_tensions: 배열이어야 함")
    seen: set[str] = set()
    for idx, t in enumerate(items):
        where = f"rules.open_tensions[{idx}]"
        _expect_keys(t, ["id", "status", "recheck_at", "review_finding", "judgment_ids", "subject", "tension", "direction"],
                     where, optional=["decision_id", "rechecker", "why_carried_exception", "score_impact_now", "source_lines", "note",
                                      # 긴장에 기대는 회사별 모호함(FIX-53 2단계 A+2 재판정에서 드러난 것)
                                      "affected",
                                      # 같은 잣대 계열의 다른 긴장 — 재검토 때 함께 본다(FIX-54 1단계 S6, RC3-03·04)
                                      "related_tensions",
                                      # 재검토를 **무엇이 오면** 시작하는지. 시점(recheck_at)만으로는 조건이 남지 않는다(FIX-55 2단계).
                                      "trigger",
                                      # 제3자(비 Claude) 재검토가 **약속인지 권장인지**. 문장을 훑어 세면 둘이 한 덩어리가 된다(FIX-56 2단계).
                                      "third_party_recheck", "third_party_scope",
                                      # 해소된 긴장의 결론·시점·남는 질문(FIX-62 — TEN-RA5-02 가 첫 사례다).
                                      "resolution", "resolved_at", "what_remains",
                                      # 같은 충돌이 다른 조건(상장·비상장)에도 걸릴 때 그 범위(FIX-63 S2).
                                      "also_covers_listed"])
        for aidx, a in enumerate(t.get("affected") or []):
            _expect_keys(a, ["company_id", "why"], f"{where}.affected[{aidx}]", optional=["source_lines", "judgment_id"])
            _require(str(a["why"]).strip(), f"{where}.affected[{aidx}].why: 비워 둘 수 없음")
        _require(isinstance(t["id"], str) and TENSION_ID_RE.match(t["id"]), f"{where}.id: TEN- 로 시작해야 함 — {t['id']!r}")
        _require(t["id"] not in seen, f"{where}.id: 중복 {t['id']}")
        seen.add(t["id"])
        _require(t["status"] in {"open", "resolved"}, f"{where}.status: open/resolved")
        # 2026-09-17 FIX-62: `resolved` 로 바꾸면서 결론을 적지 않으면 긴장이 조용히 사라진다.
        # 무엇으로 닫혔는지와 언제 닫혔는지를 같이 요구한다.
        if t["status"] == "resolved":
            _require(isinstance(t.get("resolution"), str) and t["resolution"].strip(),
                     f"{where}.resolution: 해소된 긴장은 결론을 적어야 함")
            _require(isinstance(t.get("resolved_at"), str) and DATE_RE.match(t.get("resolved_at") or ""),
                     f"{where}.resolved_at: 해소 시점(YYYY-MM-DD)이 필요함 — {t.get('resolved_at')!r}")
        else:
            _require("resolution" not in t and "resolved_at" not in t,
                     f"{where}: 열린 긴장에는 결론·해소 시점을 적지 않는다")
        _require(isinstance(t["recheck_at"], str) and RECHECK_RE.match(t["recheck_at"]),
                 f"{where}.recheck_at: YYYY-MM 재검토 시점이 필요함 — {t['recheck_at']!r}")
        _require(isinstance(t["judgment_ids"], list) and t["judgment_ids"] and all(isinstance(j, str) and j for j in t["judgment_ids"]),
                 f"{where}.judgment_ids: 관련 판단 id 가 하나 이상 필요함")
        # 2026-09-16 FIX-56 2단계(5차 리뷰 D low): `rechecker` 문장에 `비 Claude` 가 있으면 산출물이 그것을 세는데,
        # **약속(committed)·부분(partial)·권장(recommended)** 이 한 문장으로 합쳐져 8건이 모두 약속처럼 보였다.
        # 문장을 훑지 말고 갈래를 선언하게 한다 — 선언이 없으면 거부한다.
        tp = t.get("third_party_recheck")
        mentions_third_party = "비 Claude" in (t.get("rechecker") or "")
        if mentions_third_party or tp is not None:
            _require(tp in THIRD_PARTY_RECHECK,
                     f"{where}.third_party_recheck: rechecker 가 비 Claude 세션을 말하면 {sorted(THIRD_PARTY_RECHECK)} 중 하나를 선언해야 함 ({tp!r})")
            scope = t.get("third_party_scope")
            if tp == "partial":
                _require(isinstance(scope, list) and scope and set(scope) < set(t["judgment_ids"]),
                         f"{where}.third_party_scope: partial 이면 judgment_ids 의 **진부분집합**이어야 함 — 전부면 committed 다")
            else:
                _require(scope is None, f"{where}.third_party_scope: {tp!r} 에는 범위를 적지 않는다 — 전체가 대상이다")
        for key in ("review_finding", "subject", "tension", "direction"):
            _require(isinstance(t[key], str) and t[key].strip(), f"{where}.{key}: 비워 둘 수 없음")
        if "decision_id" in t:
            _require(t["decision_id"] in decision_ids, f"{where}.decision_id: 규칙에 없는 결정 {t['decision_id']!r}")
    all_ids = {t["id"] for t in items}
    for idx, t in enumerate(items):
        for rid in t.get("related_tensions") or []:
            _require(rid in all_ids and rid != t["id"], f"rules.open_tensions[{idx}].related_tensions: 없는 긴장이거나 자기 자신 {rid!r}")


# 산출물 사용 범위. 원천 약관의 '개인 사용 허용' 조항이 우리에게 적용되는지를 가르는 값이라
# 자유 문자열로 두지 않는다. 2026-09-11 에 단일값에서 **허용 범위(집합)** 로 바뀌었다 — 개인 사용과
# 법인 내부 사용이 둘 다 실제 사용이기 때문이다(SRC-POLICY-32).
USAGE_SCOPES = frozenset({"personal_internal_only", "corporate_internal_only", "external_distribution"})


def normalize_usage_scopes(scope: dict[str, Any]) -> set[str]:
    """`scopes`(신규 배열)와 `scope`(과거 단일값)를 모두 받아 집합으로 정규화한다.

    과거 규칙 파일(v1.6·v1.7 초판)이 단일 문자열이므로 한쪽을 지우지 않는다. v1.5 는 sources
    블록 자체가 없어 이 경로를 타지 않는다.

    **집합은 합집합이다.** 어떤 원천이 적격이려면 라이선스가 원소를 **전부** 허용해야 하고
    하나라도 금지하면 부적격이다. 범위를 넓히는 것은 제약을 푸는 것이 아니라 조이는 것이다.
    """
    if "scopes" in scope:
        values = scope["scopes"]
        _require(isinstance(values, list) and values,
                 "rules.sources.usage_scope.scopes: 비어 있지 않은 배열이어야 함")
        _require(len(set(values)) == len(values),
                 "rules.sources.usage_scope.scopes: 중복은 허용하지 않음")
    else:
        _require("scope" in scope, "rules.sources.usage_scope: scopes 또는 scope 중 하나가 필요함")
        values = [scope["scope"]]
    unknown = [v for v in values if v not in USAGE_SCOPES]
    _require(not unknown,
             f"rules.sources.usage_scope: 알 수 없는 값 {unknown!r} — {sorted(USAGE_SCOPES)} 중에서 쓴다")
    return set(values)


def _validate_source_policy(policy: Any) -> None:
    """자료 원천 allowlist. 같은 host 가 allowed 와 denied 에 동시에 있으면 판정이 갈린다."""
    _require(isinstance(policy, dict), "rules.sources: object 여야 함")
    _expect_keys(policy, ["policy_note", "enforcement", "allowed", "denied"], "rules.sources",
                 optional=["conditional_candidates", "not_adopted", "usage_scope", "unlisted", "note"])
    hosts: dict[str, str] = {}
    for group, required in (("allowed", ["host", "note"]), ("denied", ["host", "reason"])):
        entries = policy[group]
        _require(isinstance(entries, list), f"rules.sources.{group}: 배열이어야 함")
        for idx, entry in enumerate(entries):
            where = f"rules.sources.{group}[{idx}]"
            _require(isinstance(entry, dict), f"{where}: object 여야 함")
            for key in required:
                _require(str(entry.get(key) or "").strip(), f"{where}: {key} 필요")
            host = entry["host"]
            _require(host not in hosts, f"{where}: host {host!r} 가 {hosts.get(host)} 에도 있음 — 한쪽에만 둔다")
            hosts[host] = group
    for idx, entry in enumerate(policy.get("conditional_candidates") or []):
        where = f"rules.sources.conditional_candidates[{idx}]"
        _expect_keys(entry, ["name", "host", "status", "required_written_conditions"], where, optional=["note"])
        # 승인 전 후보를 승인된 상태로 표기할 수 없다.
        _require(entry["status"] == "candidate_not_approved", f"{where}: 미승인 후보는 status 가 candidate_not_approved 여야 함")
        _require(isinstance(entry["required_written_conditions"], list) and entry["required_written_conditions"],
                 f"{where}: 서면 확정이 필요한 조건을 비워 둘 수 없음")
        _require(entry["host"] not in hosts, f"{where}: host {entry['host']!r} 는 allowed/denied 와 겹칠 수 없음")
    if "usage_scope" in policy:
        scope = policy["usage_scope"]
        # scope(과거)와 scopes(신규) 중 **정확히 하나**만 둔다. 둘 다 두면 어느 쪽이 정본인지 모르게 되고,
        # 그것이 '값을 좁혔는데 좁혔다는 사실이 안 남는' 이 프로젝트의 반복 실패 형태다.
        _require(("scope" in scope) != ("scopes" in scope),
                 "rules.sources.usage_scope: scope 와 scopes 중 정확히 하나만 둔다")
        _expect_keys(scope, ["decided_at", "statement", "condition"], "rules.sources.usage_scope",
                     optional=["scope", "scopes", "note", "evaluation_rule", "supersedes"])
        # 범위 선언은 조건과 짝이어야 한다. 조건 없는 선언은 범위가 바뀔 때 무엇을 다시 봐야 하는지를 남기지 않는다.
        for key in ("decided_at", "statement", "condition"):
            _require(str(scope.get(key) or "").strip(), f"rules.sources.usage_scope: {key} 를 비워 둘 수 없음")
        # 이 값은 판정을 가르는 스위치다(법인 사용이면 '개인 사용 허용' 조항이 우리에게 적용되지 않는다).
        # 자유 문자열로 두면 표기가 흔들리고 == 비교가 조용히 빗나간다.
        normalize_usage_scopes(scope)
    # 채택 안 함. denied 와 가르는 이유는 사유의 종류가 다르기 때문이다 —
    # denied 는 **쓸 자격이 없는** 것이고 not_adopted 는 **자격은 있으나 안 쓰기로 한** 것이다.
    for idx, entry in enumerate(policy.get("not_adopted") or []):
        where = f"rules.sources.not_adopted[{idx}]"
        _expect_keys(entry, ["host", "status", "reason_type", "reason", "decided_at",
                             "decided_by", "reopen_condition"], where,
                     optional=["name", "note", "prior_investigation"])
        for key in ("host", "reason", "decided_at", "decided_by", "reopen_condition"):
            _require(str(entry.get(key) or "").strip(), f"{where}: {key} 필요")
        _require(entry["status"] == "not_adopted", f"{where}: status 는 not_adopted 여야 함")
        # 사유를 뭉뚱그리지 않는다. 비용 판단과 약관 배제는 다른 결정이다.
        # legacy_upstream(2026-09-14 SRC-FLAG-49): 채택 검토를 한 적 없이 **legacy 관측의 상류라서 장부에만 올린** 원천.
        # 약관을 보고 안 쓰기로 한 것(terms)과 같은 칸에 두면 검토를 마친 것처럼 읽힌다.
        _require(entry["reason_type"] in ("cost", "technical", "terms", "redundant", "legacy_upstream"),
                 f"{where}: reason_type 은 cost/technical/terms/redundant/legacy_upstream 중 하나여야 함")
        _require(entry["host"] not in hosts, f"{where}: host {entry['host']!r} 는 allowed/denied 와 겹칠 수 없음")
        hosts[entry["host"]] = "not_adopted"

    for idx, entry in enumerate(policy.get("unlisted") or []):
        where = f"rules.sources.unlisted[{idx}]"
        _expect_keys(entry, ["host", "reason_type", "reason", "decided_at"], where, optional=["note", "evidence"])
        for key in ("host", "reason", "decided_at"):
            _require(str(entry.get(key) or "").strip(), f"{where}: {key} 필요")
        # 미등재 사유를 뭉뚱그리지 않는다. 기술적 부적격과 약관 미확인은 다른 판단이다.
        _require(entry["reason_type"] in ("technical", "terms", "both"),
                 f"{where}: reason_type 은 technical/terms/both 중 하나여야 함")
        _require(entry["host"] not in hosts, f"{where}: host {entry['host']!r} 는 allowed/denied 와 겹칠 수 없음")


# 순이익의 소유 범위. P1 분자는 시총·EPS 와 같은 모회사 보통주 범위여야 한다(FIX-54 1단계 FC-04).
OWNERSHIP_SCOPES = frozenset({"parent_attributable", "consolidated_incl_nci"})

# F6 는 두 모드가 공존한다. v1.5·v1.6 은 NTM PER 단일 구간표(bands), v1.7 은 네 파라미터(parameters)다.
# **정본은 parameters 다(사용자 확정 2026-09-14, IMPL-46).** bands 는 구버전이고 run.json.rule_version 으로
# v1.5·v1.6 을 고른 실행에서만 선택된다. 승인된 v1.5 실행이 bands 로 계산됐고 해시가 그 결과에 묶여
# 있으므로 한쪽을 지우지 않고 둘 다 검증한다.
P4_CONDITION_IDS = {"nonop_share", "period_basis_not_ttm", "short_history", "stale_asof"}
F6_COMPARISONS = {"upper_exclusive", "lower_inclusive"}


def _validate_f6_bands(bands: Any, where: str, comparison: str) -> None:
    """반개방 구간표. upper 는 오름차순·마지막 null, lower 는 내림차순·마지막 null 이다."""
    _require(isinstance(bands, list) and bands, f"{where}: bands 배열 필요")
    key = "upper" if comparison == "upper_exclusive" else "lower"
    for idx, b in enumerate(bands):
        _expect_keys(b, [key, "score"], f"{where}[{idx}]")
        _require(_is_number(b["score"]), f"{where}[{idx}]: score 는 숫자")
    _require(bands[-1][key] is None, f"{where}: 마지막 구간의 {key} 는 null (열린 끝)")
    edges = [b[key] for b in bands[:-1]]
    _require(all(_is_number(e) for e in edges), f"{where}: 경계는 숫자")
    ordered = sorted(edges) if key == "upper" else sorted(edges, reverse=True)
    _require(edges == ordered, f"{where}: {key} 경계 정렬 오류 — {'오름차순' if key == 'upper' else '내림차순'} 이어야 함")


def _validate_diagnostics_policy(spec: Any) -> None:
    """2026-10-12 규칙 v2.1 2-E: 점수 없는 진단. 점수에 닿지 않는다는 선언과 소비자(cash_chain)가 읽는 키를 확인한다."""
    _require(isinstance(spec, dict), "rules.policies.diagnostics: object 여야 함")
    if "cash_chain" in spec:
        where = "rules.policies.diagnostics.cash_chain"
        cc = spec["cash_chain"]
        _expect_keys(cc, ["scored", "note", "ai_contribution", "fcf_check_tolerance"], where, optional=["consumers"])
        _require(cc["scored"] is False, f"{where}: scored 는 false — 진단은 점수에 닿지 않는다")
        tol = cc["fcf_check_tolerance"]
        _require(_is_number(tol) and 0 < tol <= 0.1, f"{where}: fcf_check_tolerance 는 0 초과 0.1 이하 ({tol!r})")


def _validate_regime_policy(spec: Any) -> None:
    """2026-10-12 규칙 v2.1 2-C-1: 국면 지표(점수 없음). 수집기·계산이 읽는 키를 확인한다."""
    where = "rules.policies.regime_indicators"
    _require(isinstance(spec, dict), f"{where}: object 여야 함")
    _require(spec.get("scored") is False, f"{where}: scored 는 false — 국면 지표는 점수에 닿지 않는다")
    capex = spec.get("capex")
    _require(isinstance(capex, dict), f"{where}.capex: object 여야 함")
    _expect_keys(capex, ["basket", "quarters_kept", "min_quarters", "flat_band", "calendar_alignment"], f"{where}.capex",
                 optional=["note", "consumers"])
    _require(isinstance(capex["basket"], list) and capex["basket"] and all(isinstance(x, str) for x in capex["basket"]),
             f"{where}.capex.basket: 회사 ID 목록")
    _require(isinstance(capex["quarters_kept"], int) and capex["quarters_kept"] >= 7,
             f"{where}.capex.quarters_kept: 7 이상 정수(2개 분기 연속 감속 판정에 증가율 셋이 필요)")
    _require(capex["min_quarters"] == 6, f"{where}.capex.min_quarters: 6(전년 대비 증가율 둘을 견주는 최소)")
    _require(_is_number(capex["flat_band"]) and 0 <= capex["flat_band"] < 0.1, f"{where}.capex.flat_band: 0 이상 0.1 미만")
    _expect_keys(spec, ["scored", "capex", "supplier_support", "token_index", "trigger_conditions", "margins"], where, optional=["note"])
    margins = spec["margins"]
    _expect_keys(margins, ["cloud_segments", "quarters_shown", "note"], f"{where}.margins")
    _require(isinstance(margins["cloud_segments"], dict) and margins["cloud_segments"]
             and all(isinstance(v, str) and v for v in margins["cloud_segments"].values()),
             f"{where}.margins.cloud_segments: 회사 ID → 세그먼트 이름")
    _require(isinstance(margins["quarters_shown"], int) and 2 <= margins["quarters_shown"] <= 8, f"{where}.margins.quarters_shown: 2~8")
    sup = spec["supplier_support"]
    _expect_keys(sup, ["companies", "components", "denominator"], f"{where}.supplier_support", optional=["note"])
    _require(sup["components"] == ["supplier_guarantees", "supplier_customer_investments", "supplier_capacity_buyback"]
             and sup["denominator"] == "revenue_ttm", f"{where}.supplier_support: 구성 셋과 분모는 계산(regime.supplier_support)이 읽는 것과 같아야 함")
    tok = spec["token_index"]
    _expect_keys(tok, ["metric", "label", "caveat"], f"{where}.token_index")
    _require(tok["metric"] in MARKET_METRICS, f"{where}.token_index.metric: 시장 지표 {sorted(MARKET_METRICS)} 중 하나")
    known = {"capex_decel_2q", "supplier_support_rising"}   # regime.TRIGGER_IDS 와 같다 — 계산이 판정할 수 있는 조건만
    for i, t in enumerate(spec["trigger_conditions"]):
        _expect_keys(t, ["id", "condition", "recheck"], f"{where}.trigger_conditions[{i}]")
        _require(t["id"] in known, f"{where}.trigger_conditions[{i}].id: {sorted(known)} 중 하나 ({t['id']!r})")


def _validate_update_runs_policy(spec: Any) -> None:
    """2026-10-22 규칙 v3.1: 실적 반영 실행. 범위 계산(update_scope)과 diff 가 읽는 키를 확인한다."""
    where = "rules.policies.rejudge.update_runs"
    _expect_keys(spec, ["max_age_days", "earnings_forms", "earnings_8k_items", "manual_check_forms", "price_refresh"],
                 where, optional=["note"])
    age = spec["max_age_days"]
    _require(isinstance(age, int) and not isinstance(age, bool) and age >= 1, f"{where}.max_age_days: 1 이상 정수 ({age!r})")
    for key in ("earnings_forms", "earnings_8k_items", "manual_check_forms"):
        value = spec[key]
        _require(isinstance(value, list) and all(isinstance(x, str) and x for x in value), f"{where}.{key}: 문자열 목록 ({value!r})")
    _require(bool(spec["earnings_forms"]), f"{where}.earnings_forms: 비어 있을 수 없음 — 실적 감지가 아무것도 못 잡는다")
    _require(spec["price_refresh"] == "all_companies", f"{where}.price_refresh: all_companies 만 받는다(2026-10-22 사용자 결정)")


def _validate_missing_types_policy(spec: Any) -> None:
    """`not_disclosed_confirmed` 가 성립하는 경로를 규칙이 선언한다(FIX-57 2단계, 6차 리뷰 A 분담).

    전에는 이 요건이 `validation/miss-label-23/reclassify.py` 안에만 있었다. 그 라벨은 C-16 으로 **한 칸 강등**을
    만드는데 근거가 규칙 밖에 있어 리뷰가 같은 질문을 되풀이했다. 여기 선언하고 `validate_observations` 가 읽는다 —
    선언만 두고 읽는 코드를 두지 않으면 C-11 과 같은 형태가 된다.
    """
    where = "rules.policies.missing_types"
    _expect_keys(spec, ["not_disclosed_confirmed"], where, optional=["note"])
    ndc = spec["not_disclosed_confirmed"]
    _expect_keys(ndc, ["routes", "otherwise"], f"{where}.not_disclosed_confirmed", optional=["why", "source", "consumers"])
    routes = ndc["routes"]
    _require(isinstance(routes, dict) and set(routes) == {"structural", "issuer_declared"},
             f"{where}.not_disclosed_confirmed.routes: structural·issuer_declared 둘을 선언해야 함")
    st = routes["structural"]
    _expect_keys(st, ["applies_to", "metrics", "why"], f"{where}...structural")
    _require(st["applies_to"] == "unlisted", f"{where}...structural.applies_to: 지금 성립하는 것은 비상장뿐이다")
    _require(isinstance(st["metrics"], list) and st["metrics"], f"{where}...structural.metrics: 비어 있을 수 없음")
    for m in st["metrics"]:
        _require(m in METRICS, f"{where}...structural.metrics: 알 수 없는 지표 {m!r}")
    isd = routes["issuer_declared"]
    _expect_keys(isd, ["applies_to", "required_basis_keys", "why"], f"{where}...issuer_declared", optional=["example"])
    _require(isinstance(isd["required_basis_keys"], list) and isd["required_basis_keys"],
             f"{where}...issuer_declared.required_basis_keys: 비어 있을 수 없음")


def _validate_f6_policy(f6: Any, factor: dict[str, Any], f9: Any = None) -> None:
    _require(isinstance(f6, dict), "rules.policies.f6: object 여야 함")
    mode = f6.get("mode", "per_band")
    if mode != "parameters":
        # v1.5·v1.6 경로. 기존 검증을 그대로 유지한다.
        bands = f6["bands"]
        _require(isinstance(bands, list) and bands[-1]["upper"] is None, "rules.json: f6 bands 마지막은 upper null")
        uppers = [b["upper"] for b in bands[:-1]]
        _require(uppers == sorted(uppers), "rules.json: f6 bands upper 는 오름차순")
        return

    params = f6.get("parameters")
    _require(isinstance(params, dict) and params, "rules.policies.f6.parameters: 비어 있을 수 없음")
    total_min = 0
    for pid, spec in params.items():
        where = f"rules.policies.f6.parameters.{pid}"
        _expect_keys(spec, ["label", "question", "score_range", "comparison", "unit", "formula", "inputs", "bands"],
                     where, optional=["requires_positive", "currency_note",
                                      # 입력 관측이 가져야 할 소유 범위(FIX-54 1단계 FC-04). calc_f6_params._parameter_value 가 읽는다.
                                      "input_scope", "input_scope_note",
                                      # 같은 뜻의 다른 지표로 대체해 읽는다(FIX-56 1단계). 신규 상장사의 revenue_ttm 이 분기값일 때 P2 가 12개월 매출을 찾는 길.
                                      "input_alternatives", "input_alternatives_note",
                                      # 2026-10-12 규칙 v2.1: 성장 조정 PER(P1)과 그 이익 조정. calc_f6_params 가 읽는다.
                                      "growth_adjusted", "earnings_adjustment", "bands_note", "v2_1_note",
                                      # 2026-10-14 규칙 v3.0: 기준점 사이를 잇는 연속값. 모양은 _validate_curve 가 본다.
                                      "curve"])
        _require(spec["comparison"] in F6_COMPARISONS, f"{where}: comparison 은 {sorted(F6_COMPARISONS)} 중 하나")
        lo, hi = spec["score_range"]
        _require(_is_number(lo) and _is_number(hi) and lo <= hi <= 0, f"{where}: score_range 는 음수 구간이어야 함")
        _validate_f6_bands(spec["bands"], f"{where}.bands", spec["comparison"])
        scores = [b["score"] for b in spec["bands"]]
        _require(min(scores) == lo and max(scores) == hi, f"{where}: bands 점수가 score_range {spec['score_range']} 를 덮지 않음")
        # 입력 지표가 카탈로그에 있어야 한다. 없는 metric 을 산식에 적어 두면 영원히 pending 이 된다.
        for m in spec["inputs"]:
            _require(m in METRICS, f"{where}.inputs: 알 수 없는 metric {m!r}")
        for m in spec.get("requires_positive", []):
            _require(m in spec["inputs"], f"{where}.requires_positive: inputs 에 없는 {m!r}")
        for m, alts in (spec.get("input_alternatives") or {}).items():
            _require(m in spec["inputs"], f"{where}.input_alternatives: inputs 에 없는 {m!r}")
            _require(isinstance(alts, list) and alts, f"{where}.input_alternatives.{m}: 비어 있지 않은 배열이어야 함")
            for alt in alts:
                _require(alt in METRICS, f"{where}.input_alternatives.{m}: 알 수 없는 metric {alt!r}")
                _require(METRICS[alt]["unit"] == METRICS[m]["unit"],
                         f"{where}.input_alternatives.{m}: {alt!r} 의 단위가 {m!r} 과 다름 — 대체할 수 없다")
        for m, scope in (spec.get("input_scope") or {}).items():
            _require(m in spec["inputs"], f"{where}.input_scope: inputs 에 없는 {m!r}")
            _require(scope in OWNERSHIP_SCOPES, f"{where}.input_scope.{m}: {sorted(OWNERSHIP_SCOPES)} 중 하나")
        if "growth_adjusted" in spec:
            ga = spec["growth_adjusted"]
            gw = f"{where}.growth_adjusted"
            _require(_is_number(ga.get("growth_multiplier")) and ga["growth_multiplier"] > 0, f"{gw}.growth_multiplier: 양수")
            _require(_is_number(ga.get("growth_floor")) and ga["growth_floor"] >= 0, f"{gw}.growth_floor: 0 이상 숫자")
            for key in ("below_floor_score", "nonpositive_earnings_score"):
                _require(_is_number(ga.get(key)) and lo <= ga[key] <= hi, f"{gw}.{key}: score_range {spec['score_range']} 안의 숫자")
            _require({"net_income_ttm", "revenue_ttm", "revenue_ttm_prior", "market_cap"} <= set(spec["inputs"]),
                     f"{where}: 성장 조정 PER 은 market_cap·net_income_ttm·revenue_ttm·revenue_ttm_prior 를 입력으로 둔다")
        if "earnings_adjustment" in spec:
            ea = spec["earnings_adjustment"]
            ew = f"{where}.earnings_adjustment"
            for key in ("gains_metric", "tax_metric", "pretax_metric"):
                _require(ea.get(key) in METRICS, f"{ew}.{key}: 알 수 없는 지표 {ea.get(key)!r}")
            rng = ea.get("effective_tax_rate_range")
            _require(isinstance(rng, list) and len(rng) == 2 and all(_is_number(x) for x in rng) and 0 <= rng[0] < rng[1] <= 1,
                     f"{ew}.effective_tax_rate_range: [하한, 상한] 0~1 ({rng!r})")
        total_min += lo

    p4 = f6.get("p4")
    _expect_keys(p4, ["label", "question", "mode", "cap_steps", "note", "conditions"], "rules.policies.f6.p4")
    _require(p4["mode"] == "subtotal_demotion", "rules.policies.f6.p4: mode 는 subtotal_demotion")
    _require(isinstance(p4["cap_steps"], int) and p4["cap_steps"] >= 1, "rules.policies.f6.p4: cap_steps 는 1 이상 정수")
    seen: set[str] = set()
    for idx, cond in enumerate(p4["conditions"]):
        where = f"rules.policies.f6.p4.conditions[{idx}]"
        _expect_keys(cond, ["id", "note"], where,
                     optional=["threshold", "thresholds_months", "basis_map", "measured_from",
                               "why_not_single_threshold", "why_16", "why_6", "why_it_exists",
                               "decided_at", "decided_by",
                               # 임계 경계 표시와, 입력 정의가 갈렸다는 기록(NETCASH-37 재고 검산).
                               "boundary_display", "stored_vs_recomputed",
                               # 조건이 읽는 산식과 입력. 선언한 입력은 METRICS 에 있어야 한다(NONOP-44).
                               "formula", "inputs",
                               # 이 조건의 값이 어느 factor 에 속하는지. 다른 factor 로 이월하지 않는다는 선언(IMPL-50 C-11).
                               "scope", "scope_why",
                               # 조건을 무엇에서 판정하는지. 관측에서 판정하는 조건은 트랙 자동 목록에 두지 않는다(FIX-55 1단계).
                               "judged_from",
                               # 2026-10-12 규칙 v2.1: P1 이 평가손익을 세후로 빼 조정했으면 영업외 비중 조건을 보지 않는다.
                               "skip_when_p1_adjusted", "skip_note"])
        for metric in cond.get("inputs", []):
            _require(metric in METRICS, f"{where}.inputs: 알 수 없는 지표 {metric!r}")
        # 코드가 구현하지 않은 조건 id 를 규칙에 적어 두면 선언만 있고 걸리지 않는 조건이 생긴다.
        _require(cond["id"] in P4_CONDITION_IDS, f"{where}: 구현되지 않은 조건 id {cond['id']!r}")
        _require(cond["id"] not in seen, f"{where}: 조건 id 중복 {cond['id']!r}")
        seen.add(cond["id"])
        # 임계가 선언되면 읽을 수 있는 형태여야 한다. stale_asof 는 보고 주기마다 임계가 다르다.
        if "thresholds_months" in cond:
            tm = cond["thresholds_months"]
            _require(isinstance(tm, dict) and tm, f"{where}.thresholds_months: 비어 있을 수 없음")
            for key, months in tm.items():
                _require(isinstance(months, int) and months > 0,
                         f"{where}.thresholds_months.{key}: 양의 정수 필요 ({months!r})")
            for src, dst in (cond.get("basis_map") or {}).items():
                _require(dst in tm, f"{where}.basis_map.{src}: thresholds_months 에 없는 기준 {dst!r}")

    judged_from_observation = {c["id"] for c in p4["conditions"] if c.get("judged_from")}
    tracks = f6.get("tracks")
    _require(isinstance(tracks, dict) and tracks, "rules.policies.f6.tracks: 비어 있을 수 없음")
    factor_min = factor["range"][0]
    for tid, spec in tracks.items():
        where = f"rules.policies.f6.tracks.{tid}"
        _expect_keys(spec, ["label", "parameters", "floor", "select"], where,
                     optional=["auto_p4_conditions", "note", "ceiling", "p4_note",
                               # 트랙이 쓰지 않는 파라미터와 그 사유(FIX-56 1단계). 빠진 이유를 결과가 말하게 한다.
                               "parameters_excluded_note",
                               # 입력이 있을 때만 만드는 파라미터(FIX-56 1단계). 없으면 pending 이 아니라 미산출로 적는다.
                               "optional_parameters", "optional_parameters_note",
                               # 그 파라미터를 **어느 사유일 때** 넘길지(FIX-61). 선언이 없으면 scope_mismatch 만 뺀다.
                               "optional_parameters_causes",
                               # 2026-10-12 규칙 v2.1: 다른 파라미터에 흡수돼 이 트랙이 쓰지 않는 파라미터와 그 사유.
                               "parameters_absorbed",
                               # 2026-10-15 규칙 v3.0: 트랙이 이미 반영한 자료 부족이라 이 트랙에서는 걸지 않는 P4 조건.
                               "p4_excluded_conditions"])
        for cid in spec.get("p4_excluded_conditions", []):
            _require(cid in P4_CONDITION_IDS, f"{where}.p4_excluded_conditions: 알 수 없는 P4 조건 {cid!r}")
        # 2026-09-16 FIX-55 1단계: 관측에서 판정한다고 선언한 조건을 트랙 자동 목록에도 두면 두 경로가 갈린다.
        for auto in spec.get("auto_p4_conditions", []):
            _require(auto not in judged_from_observation,
                     f"{where}.auto_p4_conditions: {auto!r} 는 관측에서 판정한다고 선언된 조건이라 트랙 자동 목록에 둘 수 없음")
        _require(_is_number(spec["floor"]) and factor_min <= spec["floor"] <= 0,
                 f"{where}: floor 가 factor range {factor['range']} 밖")
        # 비상장은 0·-1 칸이 없다(v1.5 구간표). 천장을 선언하면 floor 와 factor range 안이어야 한다.
        if "ceiling" in spec:
            _require(_is_number(spec["ceiling"]) and spec["floor"] <= spec["ceiling"] <= 0,
                     f"{where}: ceiling {spec['ceiling']!r} 이 floor {spec['floor']} 와 0 사이가 아님")
        for pid in spec["parameters"]:
            _require(pid in params or pid == "P4", f"{where}.parameters: 알 수 없는 파라미터 {pid!r}")
        for pid in spec.get("optional_parameters", []):
            _require(pid in spec["parameters"],
                     f"{where}.optional_parameters: parameters 에 없는 {pid!r} — 선택 여부는 쓰는 파라미터에만 붙는다")
        for pid, causes in (spec.get("optional_parameters_causes") or {}).items():
            _require(pid in spec.get("optional_parameters", []),
                     f"{where}.optional_parameters_causes: optional_parameters 에 없는 {pid!r}")
            _require(isinstance(causes, list) and causes and set(causes) <= OPTIONAL_CAUSES,
                     f"{where}.optional_parameters_causes.{pid}: {sorted(OPTIONAL_CAUSES)} 의 비어 있지 않은 부분집합이어야 함 "
                     f"— `scope_mismatch` 는 자료 결함이라 넘길 수 없다 ({causes!r})")
        for cid in spec.get("auto_p4_conditions", []):
            _require(cid in seen, f"{where}.auto_p4_conditions: p4 에 없는 조건 {cid!r}")
        for pid in (spec.get("parameters_absorbed") or {}):
            _require(pid in params and pid not in spec["parameters"],
                     f"{where}.parameters_absorbed: {pid!r} 는 규칙에 있고 이 트랙이 쓰지 않는 파라미터여야 함")
    private_bands = f6.get("private_bands")
    if private_bands:
        where = "rules.policies.f6.private_bands"
        _require(isinstance(private_bands.get("bands"), list) and private_bands["bands"],
                 f"{where}.bands: 비어 있을 수 없음")
        scores = [b.get("score") for b in private_bands["bands"]]
        for sc in scores:
            _require(_is_number(sc) and factor_min <= sc <= 0, f"{where}: 점수 {sc!r} 가 factor range 밖")
        lowers = [b.get("lower") for b in private_bands["bands"]]
        _require(lowers[-1] is None, f"{where}: 마지막 밴드의 lower 는 null(전 구간 덮기)이어야 함")
        prev = None
        for low in lowers[:-1]:
            _require(_is_number(low) and (prev is None or low < prev),
                     f"{where}: lower 가 내림차순이어야 함 — {lowers}")
            prev = low
        _require(private_bands.get("input") in METRICS,
                 f"{where}.input: 알 수 없는 지표 {private_bands.get('input')!r}")
    correction = f6.get("private_correction")
    if correction:
        where = "rules.policies.f6.private_correction"
        _require(isinstance(correction.get("cap_steps"), int) and correction["cap_steps"] >= 1,
                 f"{where}.cap_steps: 1 이상 정수")
        conds = correction.get("conditions")
        _require(isinstance(conds, list) and conds, f"{where}.conditions: 비어 있을 수 없음")
        for idx, cond in enumerate(conds):
            cw = f"{where}.conditions[{idx}]"
            _require(str(cond.get("id") or "").strip(), f"{cw}: id 필요")
            _require(_is_number(cond.get("threshold")), f"{cw}: threshold 는 숫자")
            _require(isinstance(cond.get("inputs"), list) and len(cond["inputs"]) == 2,
                     f"{cw}.inputs: 지표 둘이 필요")
            for metric in cond["inputs"]:
                _require(metric in METRICS, f"{cw}.inputs: 알 수 없는 지표 {metric!r}")
            # 2026-09-15 FIX-52: 입력 관측의 kind 를 제한한다. 엔진이 읽으므로 관측이 실제로 가질 수 있는 값만 받는다.
            if "accepted_kinds" in cond:
                kinds = cond["accepted_kinds"]
                _require(isinstance(kinds, list) and kinds and all(k in OBSERVATION_KINDS for k in kinds),
                         f"{cw}.accepted_kinds: {sorted(OBSERVATION_KINDS)} 중에서 하나 이상 — {kinds!r}")
            # 답을 먼저 알고 정한 보정이라는 사실이 규칙 파일에 남아 있어야 한다(C-12).
            _require(str(cond.get("threshold_source") or "").strip(),
                     f"{cw}: threshold_source 를 비워 둘 수 없음 — 임계를 어디서 가져왔는지 적는다")
        _require(str(correction.get("weakness") or "").strip(),
                 f"{where}: weakness 를 비워 둘 수 없음 — 이 보정이 답을 먼저 알고 정해졌다는 사실을 남긴다")

    net_cash = f6.get("net_cash")
    # 2026-09-15 FIX-53 RC-01: `if net_cash:` 아래에서만 검사해서 블록을 통째로 지우면 통과했다(2차 리뷰 C).
    # 파라미터가 net_cash 를 입력으로 쓰는 한 그 정의 블록은 필수다. 소비자가 있는 선언을 지울 수 없게 한다.
    consumers = sorted(pid for pid, spec in (f6.get("parameters") or {}).items() if "net_cash" in (spec.get("inputs") or []))
    if consumers:
        _require(isinstance(net_cash, dict) and net_cash,
                 f"rules.policies.f6.net_cash: {', '.join(consumers)} 가 net_cash 를 입력으로 쓰므로 정의 블록이 반드시 있어야 함")
    if net_cash:
        # 2026-09-16 FIX-55 1단계(4차 리뷰 C low): 전에는 "서로 다른 등록 지표 둘" 만 봐서 cash/net_cash 를 arr/nonop_share 로
        # 바꿔도 통과했다. **선언된 자리의 지표가 실제 소비자가 읽는 지표인지**까지 본다 — 하나는 F9 G3 분자(policies.f9.g3_cash_scope.metric),
        # 하나는 net_cash 를 읽는 F6 파라미터의 입력이어야 한다. 스키마가 볼 수 있는 것은 여기까지다(코드를 직접 읽지는 못한다).
        _validate_net_cash(net_cash, g3_metric=((f9 or {}).get("g3_cash_scope") or {}).get("metric"), parameter_consumers=consumers)

    # 파라미터 합계 하한이 factor range 하한과 맞아야 배점 재배분이 규칙 안에서 검산된다.
    # 2026-10-12 규칙 v2.1: P3 가 신규 상장 트랙에만 남고 일반 상장 산식 최대를 range 로 자르므로, 정책이 선언하면 트랙마다
    # 하한에 닿을 수 있는지로 검산한다. 선언이 없는 규칙(v2.0 이하)은 지금 검산 그대로다.
    sum_rule = (f6.get("parameter_sum_rule") or {}).get("mode")
    if sum_rule == "track_floor_reachable":
        cap = int(p4["cap_steps"])
        for tid, spec in tracks.items():
            if tid == "private":
                continue
            reach = sum(params[pid]["score_range"][0] for pid in spec["parameters"] if pid in params) - cap
            _require(reach <= spec["floor"],
                     f"rules.policies.f6.tracks.{tid}: 파라미터 하한 합 − P4 {reach} 가 floor {spec['floor']} 에 닿지 못한다")
    else:
        _require(sum_rule is None, f"rules.policies.f6.parameter_sum_rule.mode: 알 수 없는 값 {sum_rule!r}")
        _require(total_min == factor_min,
                 f"rules.policies.f6: 파라미터 합계 하한 {total_min} 이 factors.F6.range 하한 {factor_min} 과 다름")

    pga = f6.get("private_growth_adjusted")
    if pga:
        where = "rules.policies.f6.private_growth_adjusted"
        _require(pga.get("input") in METRICS, f"{where}.input: 알 수 없는 지표 {pga.get('input')!r}")
        _require(isinstance(pga.get("growth_inputs"), list) and len(pga["growth_inputs"]) == 2
                 and all(m in METRICS for m in pga["growth_inputs"]), f"{where}.growth_inputs: 등록된 지표 둘")
        _require(pga.get("comparison") == "upper_exclusive", f"{where}.comparison: upper_exclusive")
        _validate_f6_bands(pga.get("bands"), f"{where}.bands", "upper_exclusive")
        for b in pga["bands"]:
            _require(factor_min <= b["score"] <= 0, f"{where}: 점수 {b['score']!r} 가 factor range 밖")
        _require(_is_number(pga.get("below_floor_score")) and factor_min <= pga["below_floor_score"] <= 0,
                 f"{where}.below_floor_score: factor range 안의 숫자")
        _require(_is_number(pga.get("growth_floor")) and _is_number(pga.get("growth_multiplier")),
                 f"{where}: growth_floor·growth_multiplier 는 숫자")


NET_CASH_STATUSES = ("working_definition", "confirmed")
# net_cash 적용 범위를 가르는 두 축. **서로를 함의하지 않는다** — 만기 3년 회사채는 즉시성이
# 없어도 시장성이 있고, 비상장 지분은 만기가 없어도 시장성이 없다.
NET_CASH_AXES = ("immediacy", "marketability")


def _validate_net_cash(spec: Any, *, g3_metric: str | None = None, parameter_consumers: list[str] | None = None) -> None:
    """`policies.f6.net_cash` — 역산으로 세운 정의는 **대체 가능하다고 스스로 말해야** 통과한다.

    이 검사가 지키는 것 셋.

    1. 역산 출처(`legacy_reverse_engineered`)면 `provenance.warning` 과 `supersede` 가 비어 있을 수 없다.
       근거 없는 정의가 확정 정의처럼 굳는 것을 막는다.
    2. `evidence.matched.count` 가 실제 회사 수와 같아야 한다. 일치 개수를 손으로 적고 목록을 나중에
       고치면 숫자만 남아 거짓말이 된다.
    3. `scope_separation.sites` 가 **서로 다른 지표 둘 이상**을 가리켜야 한다. 이 블록의 존재 이유가
       `cash` 와 `net_cash` 를 가르는 것이라 하나로 접히면 의미가 사라진다.
    """
    where = "rules.policies.f6.net_cash"
    _require(spec.get("status") in NET_CASH_STATUSES,
             f"{where}.status: {NET_CASH_STATUSES} 중 하나여야 함 — {spec.get('status')!r}")
    _require(str(spec.get("definition") or "").strip(), f"{where}.definition: 비워 둘 수 없음")

    prov = spec.get("provenance") or {}
    _require(str(prov.get("kind") or "").strip(), f"{where}.provenance.kind: 비워 둘 수 없음")
    if prov.get("kind") == "legacy_reverse_engineered":
        _require(str(prov.get("warning") or "").strip(),
                 f"{where}.provenance.warning: 역산 정의는 원본 사양이 아니라는 경고가 필요함")
        _require(str(spec.get("supersede") or "").strip(),
                 f"{where}.supersede: 역산 정의는 확정 정의가 나오면 대체된다는 것을 적어야 함")

    matched = ((spec.get("evidence") or {}).get("matched")) or {}
    if matched:
        companies = matched.get("companies") or {}
        _require(matched.get("count") == len(companies),
                 f"{where}.evidence.matched: count {matched.get('count')!r} 가 목록 {len(companies)}개와 다름")

    scope = spec.get("securities_scope") or {}
    if scope:
        sw = f"{where}.securities_scope"
        _require(str(scope.get("criterion") or "").strip(), f"{sw}.criterion: 비워 둘 수 없음")
        _require(isinstance(scope.get("include"), list) and scope["include"],
                 f"{sw}.include: 무엇을 넣는지 비어 있을 수 없음")
        excl = scope.get("exclude")
        _require(isinstance(excl, list) and excl, f"{sw}.exclude: 무엇을 빼는지 비어 있을 수 없음")
        for idx, item in enumerate(excl):
            iw = f"{sw}.exclude[{idx}]"
            # **뺀 이유가 없으면 다음 사람이 되돌린다.** 경계는 값이 아니라 논거로 서 있어야 한다.
            for key in ("what", "why"):
                _require(str(item.get(key) or "").strip(), f"{iw}.{key}: 비워 둘 수 없음")

    # 2026-09-15 FIX-52: 아래 검사는 블록이 **있을 때만** 돌아서, 블록을 통째로 지우면 검사도 같이 사라졌다
    # (리뷰 C codex 발견, 설계진행 메모리 변조로 재현). 작업 정의인 동안에는 세 블록이 반드시 있어야 한다.
    if spec.get("status") == "working_definition":
        sep_required = spec.get("scope_separation")
        _require(isinstance(sep_required, dict) and sep_required,
                 f"{where}.scope_separation: 작업 정의(working_definition)는 적용 범위 구분 블록이 반드시 있어야 함")
        axes_required = sep_required.get("two_axes")
        _require(isinstance(axes_required, dict) and axes_required,
                 f"{where}.scope_separation.two_axes: 작업 정의는 두 축(즉시성·시장성) 블록이 반드시 있어야 함")
        _require(isinstance(axes_required.get("banned_word"), dict),
                 f"{where}.scope_separation.two_axes.banned_word: 작업 정의는 금지어 블록이 반드시 있어야 함")
        # 2026-09-15 FIX-54 1단계 S7(3차 리뷰 C RC3-07): 금지어만 남긴 사전도 통과했다. 두 축의 정의 문장 자체를 요구한다.
        for axis in NET_CASH_AXES:
            _require(str(axes_required.get(axis) or "").strip(),
                     f"{where}.scope_separation.two_axes.{axis}: 작업 정의는 이 축의 정의 문장이 반드시 있어야 함")

    sep = spec.get("scope_separation") or {}
    if sep:
        sites = sep.get("sites")
        _require(isinstance(sites, list) and len(sites) >= 2,
                 f"{where}.scope_separation.sites: 자리 둘 이상이 필요함")
        metrics = []
        for idx, site in enumerate(sites):
            sw = f"{where}.scope_separation.sites[{idx}]"
            _require(site.get("metric") in METRICS, f"{sw}.metric: 알 수 없는 지표 {site.get('metric')!r}")
            for key in ("site", "question", "counts", "why"):
                _require(str(site.get(key) or "").strip(), f"{sw}.{key}: 비워 둘 수 없음")
            # **자리마다 두 축을 각각 답해야 한다.** 즉시성과 시장성은 서로를 함의하지 않는데
            # '환금성' 같은 포괄어로 뭉치면 어느 축을 묻는지 흐려지고 문장이 실제 기준과 반대로
            # 읽힌다 — 2026-09-11 에 EV 자리에서 실제로 그랬다(NETCASH-37 3차 검토).
            axes = site.get("axes") or {}
            for axis in NET_CASH_AXES:
                _require(str(axes.get(axis) or "").strip(),
                         f"{sw}.axes.{axis}: 이 자리가 그 축을 묻는지 답해야 함")
            metrics.append(site["metric"])
        # 소비자와 묶는다. 자리 이름만 다르고 지표가 소비 경로와 무관하면 이 블록은 아무것도 지키지 못한다.
        if g3_metric:
            _require(g3_metric in metrics,
                     f"{where}.scope_separation.sites: F9 G3 분자 지표 {g3_metric!r} 를 가리키는 자리가 없음 — policies.f9.g3_cash_scope 와 갈린다")
        if parameter_consumers:
            _require("net_cash" in metrics,
                     f"{where}.scope_separation.sites: {', '.join(parameter_consumers)} 가 읽는 net_cash 를 가리키는 자리가 없음")
        _require(len(set(metrics)) >= 2,
                 f"{where}.scope_separation.sites: 서로 다른 지표 둘 이상을 가리켜야 함 — {metrics}")
        _check_banned_word(sep, where)


def _strings(node: Any, path: str):
    """중첩 구조 안의 모든 문자열을 경로와 함께 내놓는다."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _strings(value, f"{path}.{key}")
    elif isinstance(node, list):
        for idx, value in enumerate(node):
            yield from _strings(value, f"{path}[{idx}]")
    elif isinstance(node, str):
        yield path, node


def _check_banned_word(sep: dict[str, Any], where: str) -> None:
    """`two_axes.banned_word` 가 선언한 낱말을 **실제로 막는다.**

    선언만 하면 아무것도 막지 못한다. `전체·모두·전부` 는 테스트가 막는데 `환금성` 만 선언에
    그쳐 다른 자리에 다시 써도 통과했다(설계진행 2026-09-11 지적). 예외 경로는 규칙이 데이터로
    들고 있다 — 6.4 원문을 인용하는 자리와 금지 규정 자신은 그 낱말을 담아야 하기 때문이다.
    """
    spec = (sep.get("two_axes") or {}).get("banned_word")
    if not isinstance(spec, dict):
        return
    word = str(spec.get("word") or "").strip()
    _require(word, f"{where}.scope_separation.two_axes.banned_word.word: 비워 둘 수 없음")
    _require(str(spec.get("why") or "").strip(),
             f"{where}.scope_separation.two_axes.banned_word.why: 왜 금지하는지 적어야 함")
    # 금지 규정 블록 자신은 **구조적으로** 제외한다. 그 낱말을 담아야 규정이 성립하므로
    # 스스로를 예외 목록에 적게 하면 순환이다. 내용 쪽 예외(6.4 원문 인용)만 데이터로 받는다.
    own = "scope_separation.two_axes.banned_word"
    allowed = set(spec.get("exceptions") or [])
    offenders = [p for p, text in _strings(sep, "scope_separation")
                 if word in text and p not in allowed and not p.startswith(own)]
    _require(not offenders,
             f"{where}.scope_separation: 금지어 {word!r} 가 예외 밖에서 쓰임 — {offenders}. "
             f"두 축(즉시성·시장성)을 한 낱말로 덮으면 어느 쪽을 묻는지 흐려진다")


# F9 도 F6 와 같은 형태로 정책과 factor range 를 로드 시점에 맞춘다.
# F6 는 파라미터 하한 합계를 맞추는데 F9 는 그런 검사가 없어 범위 밖 점수가 조용히 지나갔다(MISS-LABEL-23).
# 검사 대상은 **점수를 만들어 내는 값**이다. 임계치(연 수·배수)는 점수가 아니라 제외한다.
F9_SCORE_KEYS = ("floor", "g1_bep_retreat_score", "g1_buffer_erosion_min_score", "g1_direction_relief_cap",
                 "g2_fcf_positive_stable", "g2_fcf_positive_deteriorating", "g2_fcf_negative",
                 "g2_private_not_disclosed")


def _validate_f9_policy(f9: Any, factor: dict[str, Any]) -> None:
    _require(isinstance(f9, dict), "rules.policies.f9: object 여야 함")
    lo, hi = factor["range"]
    bad: list[str] = []
    for key in F9_SCORE_KEYS:
        if key not in f9:
            continue
        value = f9[key]
        if _is_number(value) and not (lo <= value <= hi):
            bad.append(f"{key}={value}")
    # 제안 밴드도 점수를 만드는 값이다. status 가 proposed 여도 범위를 벗어나면 채택 시 바로 깨진다.
    for idx, band in enumerate(f9.get("g1_bands_proposed") or []):
        score = band.get("score")
        if _is_number(score) and not (lo <= score <= hi):
            bad.append(f"g1_bands_proposed[{idx}].score={score}")
    _require(not bad,
             f"rules.policies.f9: factors.F9.range {factor['range']} 를 벗어나는 점수 — {', '.join(bad)}. "
             f"밴드 재척도는 C-06 결정 사항이므로 임의로 고쳐 통과시키지 않는다")


# ------------------------------------------------------------------ observations

def _require_ndc_route(item: dict[str, Any], company: dict[str, Any], policy: dict[str, Any], where: str) -> None:
    routes = policy["not_disclosed_confirmed"]["routes"]
    basis = item.get("basis") or {}
    listed = company["listed"]
    # 2026-12-15 Anthropic 상장: 상장일 전 날짜의 관측은 그 날짜의 상장 여부(비상장)로 경로를 판정한다.
    if company.get("listed_since") and item["as_of"] < company["listed_since"]:
        listed = company["before_listing"]["listed"]
    if not listed and item["metric"] in routes["structural"]["metrics"]:
        return
    need = routes["issuer_declared"]["required_basis_keys"]
    if all(str(basis.get(k) or "").strip() for k in need):
        return
    _require(False, f"{where}: not_disclosed_confirmed 가 규칙이 선언한 두 경로 어느 쪽도 채우지 못함 — "
                    f"비상장 구조 기준이 아니고(listed={listed}, metric={item['metric']!r}) "
                    f"발행사 선언 경로의 basis 키 {need} 도 비어 있다 (rules.policies.missing_types)")


def validate_observations(payload: Any, companies: dict[str, dict[str, Any]], run_id: str | None = None,
                          missing_policy: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    _expect_keys(payload, ["schema", "run_id", "items"], "observations.json", optional=["note", "as_of"])
    _require(payload["schema"] == "scorecard.observations/1", "observations.json: schema 불일치")
    if run_id is not None:
        _require(payload["run_id"] == run_id, f"observations.json: run_id 불일치 {payload['run_id']!r} != {run_id!r}")
    _require(isinstance(payload["items"], list), "observations.json: items 배열 필요")
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for idx, item in enumerate(payload["items"]):
        where = f"observations[{idx}]"
        _expect_keys(
            item,
            ["observation_id", "company_id", "metric", "value", "unit", "as_of", "kind", "source_id", "status"],
            where,
            optional=["period", "basis", "raw", "note", "missing_type", "observed_at"],
        )
        # as_of 는 **자료 기준일**이고 observed_at 은 **관측 시점**이다. 두 뜻이 한 필드에 얹혀 있었고
        # 그 결과 값 없는 교체 관측이 승계 관측에 밀렸다 (F6-REG-28). 최신성 판정은 inputs.recency_key 가 한다.
        if "observed_at" in item:
            _expect_date(item["observed_at"], f"{where}.observed_at")
            _require(item["observed_at"] >= item["as_of"],
                     f"{where}: observed_at({item['observed_at']}) 이 as_of({item['as_of']}) 보다 앞섬 — "
                     f"자료 기준일보다 먼저 관측할 수는 없다")
        if "missing_type" in item:
            _require(item["missing_type"] in MISSING_TYPES,
                     f"{where}: missing_type 는 {sorted(MISSING_TYPES)} 중 하나 ({item['missing_type']!r})")
            # 값이 있는데 결측 유형을 다는 것은 모순이다.
            _require(item["value"] is None, f"{where}: value 가 있는데 missing_type 이 붙어 있음")
            # 2026-09-16 FIX-57 2단계: `확인된 미공시` 는 C-16 으로 한 칸을 깎는다. 규칙이 선언한 두 경로 중
            # 하나를 실제로 채우는지 여기서 확인한다 — 라벨만 붙이면 근거 없이 점수가 깎인다.
            if item["missing_type"] == MISSING_TYPE_FOR_DISCLOSURE_POLICY and missing_policy is not None:
                # 시장 지표(_market)는 발행사가 없어 '확인된 미공시' 가 성립하지 않는다
                _require(item["company_id"] in companies, f"{where}: 회사가 아닌 관측에는 {MISSING_TYPE_FOR_DISCLOSURE_POLICY} 를 달 수 없다")
                _require_ndc_route(item, companies[item["company_id"]], missing_policy, where)
        oid = item["observation_id"]
        _require(isinstance(oid, str) and oid and oid not in seen, f"{where}: observation_id 누락/중복 {oid!r}")
        seen.add(oid)
        metric = item["metric"]
        if item["company_id"] == MARKET_COMPANY_ID or metric in MARKET_METRICS:
            _require(item["company_id"] == MARKET_COMPANY_ID and metric in MARKET_METRICS,
                     f"{where}: 시장 지표 {sorted(MARKET_METRICS)} 는 company_id {MARKET_COMPANY_ID!r} 로만, 그 ID 는 시장 지표로만 쓴다 "
                     f"({item['company_id']!r}, {metric!r})")
            if metric == "token_price_index" and item["value"] is not None:
                _require(((item.get("basis") or {}).get("segment")) in TOKEN_INDEX_SEGMENTS,
                         f"{where}: token_price_index 는 basis.segment 가 {sorted(TOKEN_INDEX_SEGMENTS)} 중 하나")
            if metric in MARKET_SNAPSHOT_METRICS:
                need = {"gpu_rent_hourly": "gpu", "token_blended_price": "segment"}.get(metric, "series")
                _require(isinstance((item.get("basis") or {}).get(need), str) and item["basis"][need].strip(),
                         f"{where}: {metric} 은 basis.{need} 가 필요함")
            if metric in MARKET_POSITION_METRICS:
                basis = item.get("basis") or {}
                for key in ("market_id", "constituent"):
                    _require(isinstance(basis.get(key), str) and basis[key].strip(), f"{where}: {metric} 은 basis.{key} 가 필요함")
                _require(isinstance(item.get("period"), dict), f"{where}: {metric} 은 period(start·end)가 필요함")
                if metric == "market_share" and item["value"] is not None:
                    _require(0 <= item["value"] <= 1, f"{where}: market_share 는 0~1 ({item['value']!r})")
        else:
            _require(item["company_id"] in companies, f"{where}: 알 수 없는 company_id {item['company_id']!r}")
        if metric in SEGMENT_METRICS and item["value"] is not None:
            _require(isinstance((item.get("basis") or {}).get("segment"), str) and item["basis"]["segment"].strip(),
                     f"{where}: {metric} 은 basis.segment(공시한 세그먼트 이름)가 필요함")
        _require(metric in METRICS, f"{where}: 알 수 없는 metric {metric!r}")
        _require(item["status"] in OBSERVATION_STATUSES, f"{where}: status {item['status']!r} 오류")
        _require(item["kind"] in OBSERVATION_KINDS, f"{where}: kind {item['kind']!r} 오류")
        _expect_date(item["as_of"], f"{where}.as_of")
        value = item["value"]
        if METRICS[metric]["type"] == "number":
            _require(value is None or _is_number(value), f"{where}: {metric} 값은 숫자 또는 null")
            if metric in NON_NEGATIVE_METRICS and value is not None:
                _require(value >= 0, f"{where}: {metric} 은 음수일 수 없음 ({value})")
        else:
            _require(value is None or isinstance(value, str), f"{where}: {metric} 값은 문자열 또는 null")
        if value is None:
            _require(item["status"] != "verified", f"{where}: 값이 null 이면 status 는 verified 일 수 없음")
        if item["status"] == "not_applicable":
            _require(value is None, f"{where}: not_applicable 관측은 값을 가지지 않음")
            _require(str(item.get("note") or "").strip(), f"{where}: not_applicable 은 적용 제외 사유를 note 에 남겨야 함")
        _require(item["unit"] == METRICS[metric]["unit"], f"{where}: unit {item['unit']!r} != {METRICS[metric]['unit']!r}")
        period = item.get("period")
        if item["status"] == "verified" and metric in PERIOD_REQUIRED_METRICS and period is None:
            _require(False, f"{where}: {metric} 은 흐름 지표라 verified 관측에 period(start·end)가 필요함 — 과거 이관분은 legacy_unverified 로 두고 날짜를 지어내지 않는다")
        if period is not None:
            _expect_keys(period, ["start", "end"], f"{where}.period")
            _expect_date(period["start"], f"{where}.period.start")
            _expect_date(period["end"], f"{where}.period.end")
            # 존재만으로는 부족하다. 역전된 기간은 TTM·분기 계산의 분모를 조용히 망가뜨린다.
            _require(period["start"] <= period["end"], f"{where}.period: start 가 end 보다 뒤임 ({period['start']} > {period['end']})")
        basis = item.get("basis")
        _require(basis is None or isinstance(basis, dict), f"{where}: basis 는 object")
        _require(isinstance(item["source_id"], str) and item["source_id"], f"{where}: source_id 필요")
        items.append(item)
    # 같은 기업·지표·시점에 사용 가능한 값이 둘 이상이면 선택이 파일 순서에 의존한다. 충돌은 source_conflict 로 표시해야 한다.
    seen_values: dict[tuple[str, str, str, str | None, str | None], tuple[str, Any]] = {}
    for item in items:
        if item["status"] not in ("verified", "legacy_unverified") or item["value"] is None:
            continue
        # 같은 지표·같은 조회일이라도 회계기간이 다르면 서로 다른 값이다(분기 EPS). 기간을 키에 넣어야 오탐이 없다.
        period = item.get("period") or {}
        key = (item["company_id"], item["metric"], item["as_of"], period.get("start"), period.get("end"))
        if item["metric"] in MARKET_POSITION_METRICS:
            # 2026-10-15: 같은 시장·기간에 구성 회사마다 한 건이라 시장과 구성 회사까지 키에 넣는다.
            key += (item["basis"]["market_id"], item["basis"]["constituent"])
        if item["metric"] in MARKET_SNAPSHOT_METRICS:
            # 2026-12-15: GPU 임대료는 같은 날 GPU 종류마다, 토큰 혼합 단가는 구간마다 한 건이다. 그 구분을 키에 넣는다.
            need = {"gpu_rent_hourly": "gpu", "token_blended_price": "segment"}.get(item["metric"], "series")
            key += ((item.get("basis") or {}).get(need),)
        if key in seen_values and seen_values[key][1] != item["value"]:
            raise SchemaError(f"observations: {key} 에 서로 다른 값의 관측이 둘 이상 ({seen_values[key][0]}, {item['observation_id']}) — 하나를 source_conflict 로 표시하거나 제거")
        seen_values.setdefault(key, (item["observation_id"], item["value"]))
    return items


# ------------------------------------------------------------------ judgments

def _validate_judgment_inputs(kind: str, inputs: Any, where: str) -> None:
    _require(isinstance(inputs, dict), f"{where}: inputs 는 object")
    if kind == "score":
        return
    if kind == "grade":
        _expect_keys(inputs, ["A", "H"], where)
        _require(inputs["A"] in (0, 1, 2) and not isinstance(inputs["A"], bool), f"{where}: A 는 0/1/2")
        _require(inputs["H"] in (0, -1, -2, -3) and not isinstance(inputs["H"], bool), f"{where}: H 는 0/-1/-2/-3")
        return
    if kind == "criteria":
        # 2026-10-08 규칙 v2.0: 가속도 지표 단계(a~e)와 같은 정의의 성장률 두 개. 필수 여부는 규칙을 아는 validate_judgments 가 본다.
        _expect_keys(inputs, ["imitation", "revenue_model", "acceleration", "door_closed"], where,
                     optional=["acceleration_tier", "acceleration_growth_rates"])
        for key in ("imitation", "revenue_model", "acceleration"):
            _require(inputs[key] in TRI, f"{where}: {key} 는 {sorted(TRI)}")
        _require(inputs["door_closed"] in PASS_FAIL, f"{where}: door_closed 는 {sorted(PASS_FAIL)}")
        if "acceleration_tier" in inputs:
            _require(inputs["acceleration_tier"] in ACCELERATION_TIERS,
                     f"{where}: acceleration_tier 는 {sorted(ACCELERATION_TIERS)} ({inputs['acceleration_tier']!r})")
        if "acceleration_growth_rates" in inputs:
            rates = inputs["acceleration_growth_rates"]
            _require(isinstance(rates, list) and len(rates) == 2 and all(_is_number(r) for r in rates),
                     f"{where}: acceleration_growth_rates 는 숫자 정확히 2개 목록 ({rates!r})")
        return
    if kind == "lockin":
        # 2026-10-08 규칙 v2.0 ①: 채널 셋(있다/없다)·네 질문(통과·부분·실패·미확인)·지속성 할인·AI 수익화 표시.
        # 가격 실측 통과의 분기 임계는 규칙을 아는 validate_judgments 가 본다.
        _expect_keys(inputs, [*LOCKIN_CHANNEL_KEYS, *LOCKIN_QUESTION_KEYS, "durability_discount", "ai_monetized_in_channel"],
                     where, optional=["pricing_sustained_quarters", *LOCKIN_MONETIZATION_KEYS])
        for key in LOCKIN_CHANNEL_KEYS:
            _require(inputs[key] in CHANNEL_VALUES, f"{where}: {key} 는 {sorted(CHANNEL_VALUES)} ({inputs[key]!r})")
        for key in LOCKIN_QUESTION_KEYS:
            _require(inputs[key] in TRI, f"{where}: {key} 는 {sorted(TRI)} ({inputs[key]!r})")
        _require(inputs["durability_discount"] in YES_NO, f"{where}: durability_discount 는 {sorted(YES_NO)}")
        _require(inputs["ai_monetized_in_channel"] in AI_MONETIZED_VALUES,
                 f"{where}: ai_monetized_in_channel 는 {sorted(AI_MONETIZED_VALUES)} ({inputs['ai_monetized_in_channel']!r})")
        if "pricing_sustained_quarters" in inputs:
            q = inputs["pricing_sustained_quarters"]
            _require(isinstance(q, int) and not isinstance(q, bool) and q >= 0,
                     f"{where}: pricing_sustained_quarters 는 0 이상 정수 ({q!r})")
        # 2026-10-12 규칙 v2.1 ①: AI 수익화 판정 재료의 형식. '예' 일 때 필수인지는 _validate_judgment_inputs_for_rules 가 본다.
        if "ai_monetized_channel" in inputs:
            ch = inputs["ai_monetized_channel"]
            _require(ch in MONETIZED_CHANNELS, f"{where}: ai_monetized_channel 은 {sorted(MONETIZED_CHANNELS)} ({ch!r})")
            _require(inputs[MONETIZED_CHANNELS[ch]] == "yes",
                     f"{where}: ai_monetized_channel {ch!r} 는 실질 채널이어야 한다({MONETIZED_CHANNELS[ch]} 가 yes)")
        if "ai_monetized_measure" in inputs:
            _require(inputs["ai_monetized_measure"] in MONETIZED_MEASURES,
                     f"{where}: ai_monetized_measure 는 {sorted(MONETIZED_MEASURES)} ({inputs['ai_monetized_measure']!r})")
        if "ai_monetized_share" in inputs:
            share = inputs["ai_monetized_share"]
            _require(_is_number(share) and 0 <= share <= 1, f"{where}: ai_monetized_share 는 0~1 숫자 ({share!r})")
        if "ai_monetized_period" in inputs:
            _require(isinstance(inputs["ai_monetized_period"], str) and inputs["ai_monetized_period"].strip(),
                     f"{where}: ai_monetized_period 는 비어 있지 않은 문자열(분자·분모 기간)")
        for key in LOCKIN_MONETIZATION_EVIDENCE_KEYS:
            if key in inputs:
                ids = inputs[key]
                _require(isinstance(ids, list) and all(isinstance(e, str) and EVIDENCE_ID_RE.match(e) for e in ids),
                         f"{where}: {key} 는 근거 ID(EV-…) 목록 ({ids!r})")
        return
    if kind == "survival":
        # 2026-10-12 규칙 v2.1 ④: 층별 보유표·준비 중 칸의 트리거·주 레이어·AI 무관 매출 몫.
        _expect_keys(inputs, ["layers", "primary_layer", "non_ai_revenue_share"], where,
                     optional=["layer_triggers", "layer_evidence", "non_ai_share_basis", "non_ai_share_evidence"])
        layers = inputs["layers"]
        _require(isinstance(layers, dict) and set(layers) == set(SURVIVAL_LAYERS),
                 f"{where}: layers 는 {list(SURVIVAL_LAYERS)} 여섯 칸을 모두 적는다 ({sorted(layers) if isinstance(layers, dict) else layers!r})")
        for layer, value in layers.items():
            _require(value in SURVIVAL_CELL_VALUES, f"{where}: layers.{layer} 는 {sorted(SURVIVAL_CELL_VALUES)} ({value!r})")
        triggers = inputs.get("layer_triggers") or {}
        _require(isinstance(triggers, dict), f"{where}: layer_triggers 는 {{층: TRG-…}} object")
        for layer, tid in triggers.items():
            _require(layer in SURVIVAL_LAYERS and isinstance(tid, str) and bool(TRIGGER_ID_RE.match(tid)),
                     f"{where}: layer_triggers.{layer} 는 층 이름과 TRG-NNN ({tid!r})")
        cell_ev = inputs.get("layer_evidence") or {}
        _require(isinstance(cell_ev, dict), f"{where}: layer_evidence 는 {{층: [EV-…]}} object")
        for layer, ids in cell_ev.items():
            _require(layer in SURVIVAL_LAYERS and isinstance(ids, list) and all(isinstance(e, str) and EVIDENCE_ID_RE.match(e) for e in ids),
                     f"{where}: layer_evidence.{layer} 는 층 이름과 근거 ID(EV-…) 목록 ({ids!r})")
        preparing = sorted(k for k, v in layers.items() if v == "preparing")
        missing = [k for k in preparing if k not in triggers]
        _require(not missing, f"{where}: 준비 중 칸 {missing} 은 어떤 공시가 나오면 바뀌는지 적은 트리거(layer_triggers)가 있어야 한다")
        primary = inputs["primary_layer"]
        if any(v == "sold" for v in layers.values()):
            _require(primary in SURVIVAL_LAYERS and layers.get(primary) == "sold",
                     f"{where}: primary_layer 는 판매 칸 가운데 하나 ({primary!r})")
        else:
            # 2026-10-13: 비교 그룹은 판매 칸에서 고르므로 판매 칸이 없으면 그룹도 없다(Apple ④, 모델 칸의 유료 확대가 계획).
            _require(primary is None, f"{where}: 판매 칸이 없으면 primary_layer 는 null 이다 — 비교 그룹 없음 ({primary!r})")
        share = inputs["non_ai_revenue_share"]
        _require(share == "unknown" or (_is_number(share) and 0 <= share <= 1),
                 f"{where}: non_ai_revenue_share 는 0~1 숫자나 unknown ({share!r})")
        if "non_ai_share_evidence" in inputs:
            ids = inputs["non_ai_share_evidence"]
            _require(isinstance(ids, list) and all(isinstance(e, str) and EVIDENCE_ID_RE.match(e) for e in ids),
                     f"{where}: non_ai_share_evidence 는 근거 ID(EV-…) 목록 ({ids!r})")
        if "non_ai_share_basis" in inputs:
            _require(isinstance(inputs["non_ai_share_basis"], str) and inputs["non_ai_share_basis"].strip(),
                     f"{where}: non_ai_share_basis 는 비어 있지 않은 문자열(어느 세그먼트를 AI 무관으로 셌나)")
        return
    if kind == "axes":
        # 2026-10-12 규칙 v2.1 ⑧: 네 축(고객·약정·공급·지정학). 축마다 상태와, 확인됨이면 그 축의 재료.
        _expect_keys(inputs, list(F8_AXES), where)
        for axis in F8_AXES:
            a = inputs[axis]
            aw = f"{where}.{axis}"
            _require(isinstance(a, dict) and a.get("status") in F8_AXIS_STATUSES,
                     f"{aw}: status 는 {sorted(F8_AXIS_STATUSES)} ({a!r})")
            allowed = {"customer": ["recognized_share", "contract_share", "dedicated_assets"],
                       "commitment": ["multiple", "payment_years", "near_term_burden"],
                       "supply": ["rung", "supplier_is_competitor"],
                       "geopolitics": ["rung"]}[axis]
            _expect_keys(a, ["status"], aw, optional=allowed + ["note"])
            for key in ("recognized_share", "contract_share"):
                if key in a:
                    _require(_is_number(a[key]) and a[key] >= 0, f"{aw}.{key}: 0 이상 숫자 ({a[key]!r})")
            for key in ("multiple", "payment_years", "near_term_burden"):
                if key in a:
                    _require(_is_number(a[key]) and a[key] >= 0, f"{aw}.{key}: 0 이상 숫자 ({a[key]!r})")
            for key in ("dedicated_assets", "supplier_is_competitor"):
                if key in a:
                    _require(a[key] in YES_NO, f"{aw}.{key}: {sorted(YES_NO)} ({a[key]!r})")
            if "rung" in a:
                _require(a["rung"] in F8_RUNGS and not isinstance(a["rung"], bool), f"{aw}.rung: {sorted(F8_RUNGS)} ({a['rung']!r})")
            if a["status"] == "confirmed":
                need = {"customer": [k for k in ("recognized_share", "contract_share") if k in a] or ["recognized_share"],
                        "commitment": ["multiple"], "supply": ["rung"], "geopolitics": ["rung"]}[axis]
                missing = [k for k in need if k not in a]
                _require(not missing, f"{aw}: 확인됨이면 {missing} 가 있어야 한다")
        return
    if kind == "matrix":
        _expect_keys(inputs, ["funding_dependent_share", "own_money_returns"], where)
        _require(inputs["funding_dependent_share"] in {"large", "small", "unknown"}, f"{where}: funding_dependent_share 오류")
        _require(inputs["own_money_returns"] in YES_NO, f"{where}: own_money_returns 오류")
        return
    if kind == "paths":
        # generation_gap: C-03 확정 모델(v1.7)의 5점 조건. top_rank(AA 종합 1위)는 v1.5·v1.6 후보 매핑의 입력이다.
        # 2026-10-08 규칙 v2.0: 세대 격차의 개월 수와 성능 도약의 독립 측정 여부. 필수 여부는 규칙을 아는 validate_judgments 가 본다.
        _expect_keys(inputs, ["performance_leap", "paradigm_adaptation", "standard_capture", "top_rank"], where,
                     optional=["generation_gap", "generation_gap_months", "leap_independent"])
        for key in ("performance_leap", "paradigm_adaptation", "standard_capture"):
            _require(inputs[key] in TRI, f"{where}: {key} 는 {sorted(TRI)}")
        _require(inputs["top_rank"] in YES_NO, f"{where}: top_rank 오류")
        _require(inputs.get("generation_gap", "unknown") in YES_NO, f"{where}: generation_gap 오류")
        if "generation_gap_months" in inputs:
            m = inputs["generation_gap_months"]
            _require(isinstance(m, int) and not isinstance(m, bool) and m >= 0,
                     f"{where}: generation_gap_months 는 0 이상 정수 ({m!r})")
        if "leap_independent" in inputs:
            _require(inputs["leap_independent"] in YES_NO, f"{where}: leap_independent 는 {sorted(YES_NO)}")
        return
    if kind == "gate_inputs":
        _expect_keys(
            inputs,
            ["fcf_trend", "bep_retreat", "buffer_erosion", "direction_A", "direction_B", "coverage_comparable"],
            where,
            optional=["fcf_not_disclosed_reason", "offbalance_class", "operating_result_reviewed"],
        )
        _require(inputs["fcf_trend"] in {"stable", "deteriorating", "unknown"}, f"{where}: fcf_trend 오류")
        _require(inputs.get("operating_result_reviewed", "unknown") in {"profit", "loss", "unknown"}, f"{where}: operating_result_reviewed 오류")
        for key in ("bep_retreat", "buffer_erosion", "coverage_comparable"):
            _require(inputs[key] in YES_NO, f"{where}: {key} 오류")
        for key in ("direction_A", "direction_B"):
            _require(inputs[key] in PASS_FAIL, f"{where}: {key} 오류")
        return
    raise SchemaError(f"{where}: 알 수 없는 kind {kind!r}")


# ------------------------------------------------------------------ 규칙 v3.0 판정 재료 (2026-10-14, rules.md 2.10·3절)
# 다섯 판정 종류는 층 정의(rules.layers)와 사다리 칸 이름(rules.factors)을 알아야 검사할 수 있어 규칙을 받는다.
# 사다리 칸은 판단이 고르고, 칸을 받치는 수치(분기 수·개월 수·채택 배수)가 칸과 맞는지는 여기서 본다.
# 기간 창(2년)·곡선·관문·배정은 계산(calc_layers)이 한다.
V3_JUDGMENT_KINDS = {"business", "layer_paths", "layer_cp", "holdings", "alliance"}
UNIT_KEYS = ("layer", "business")
BUSINESS_ID_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
CUSTOMER_TYPES = {"consumer", "work", "trade"}
BUSINESS_MONETIZATION_KEYS = ("ai_monetized_measure", "ai_monetized_share", "ai_monetized_period",
                              "ai_separate_billing_evidence", "ai_price_uplift_evidence")
STANDARD_HOLDERS = {"company", "neutral"}
ACCELERATION_BASES = {"yoy_quarter", "consecutive_equal", "none"}
# structural_unknown: 구조형인지(상대가 주요 고객인지 등)가 미확인인 전선(2026-10-19, rules.md ⑤·2.6)
FRONT_NATURES = {"cost", "structural", "structural_unknown"}
FRONT_STATUSES = {"ongoing", "ended"}
# ④ 그 분야의 힘: AI 무관 부문 이익률(segment) 또는 그 부문을 공시하지 않아 대신 쓴 회사 전체 이익률(company).
MARGIN_SOURCES = {"segment", "company"}


def judgment_key(item: dict[str, Any]) -> tuple[str, str, str | None, str | None]:
    """판단 하나를 가리키는 키. 회사 단위 판단은 층·사업이 None 이다(2026-10-14 규칙 v3.0)."""
    return (item["company_id"], item["factor"], item.get("layer"), item.get("business"))


def judgment_body(item: dict[str, Any]) -> dict[str, Any]:
    """수정 이력을 뺀 판단 내용. 2026-12-23 부터 새 실행은 이전 실행의 이력을 옮기지 않으므로, 두 실행의 판단을 견줄 때는 이것을 쓴다."""
    return {k: v for k, v in item.items() if k != "revision_history"}


def factor_unit(rules: dict[str, Any], factor: str) -> str:
    """항목을 매기는 단위(rules.md 1절 표). 규칙이 선언하지 않으면(v2.1 이하) 회사다."""
    return rules["factors"][factor].get("unit") or "company"


def layer_ids(rules: dict[str, Any], *, outside: bool = True) -> set[str]:
    spec = rules.get("layers") or {}
    ids = set(spec.get("order") or [])
    if outside and spec.get("outside"):
        ids.add(spec["outside"]["id"])
    return ids


def _expect_evidence_ids(value: Any, where: str) -> None:
    _require(isinstance(value, list) and all(isinstance(e, str) and EVIDENCE_ID_RE.match(e) for e in value),
             f"{where}: 근거 ID(EV-…) 목록 ({value!r})")


def _expect_choice(value: Any, choices: Iterable[Any], where: str) -> None:
    choices = list(choices)
    _require(value in choices, f"{where}: {choices} 중 하나 ({value!r})")


def _expect_count(value: Any, where: str) -> None:
    _require(isinstance(value, int) and not isinstance(value, bool) and value >= 0, f"{where}: 0 이상 정수 ({value!r})")


def _validate_v3_inputs(kind: str, inputs: Any, rules: dict[str, Any], factor: str, layer: str | None, where: str) -> None:
    _require(isinstance(inputs, dict), f"{where}: inputs 는 object")
    spec = rules["factors"][factor]
    if kind == "holdings":
        _validate_holdings(inputs, rules, where)
    elif kind == "business":
        _validate_business(inputs, spec, rules, where)
    elif kind == "layer_paths":
        _validate_layer_paths(inputs, spec, layer, where)
    elif kind == "layer_cp":
        _validate_layer_cp(inputs, spec, where)
    elif kind == "alliance":
        _validate_alliance(inputs, spec, where)
    else:
        raise SchemaError(f"{where}: 알 수 없는 kind {kind!r}")


def _validate_holdings(inputs: dict[str, Any], rules: dict[str, Any], where: str) -> None:
    """④ 층별 보유표와 매출 줄. 층 매출 몫(①②③ 의 무게)의 원천도 이 매출 줄이다(rules.md 2.10, ④)."""
    _expect_keys(inputs, ["cells", "revenue_lines", "currency", "non_ai_margin"], where,
                 optional=["non_ai_margin_source", "non_ai_margin_basis", "non_ai_margin_evidence"])
    spec = rules["layers"]
    order = list(spec["order"])
    conditional = set(spec.get("ai_chain_conditional") or {})
    cell_values = sorted(spec["cell_values"]) + ["unknown"]
    cells = inputs["cells"]
    _require(isinstance(cells, dict) and set(cells) == set(order),
             f"{where}.cells: 층 {order} 열 칸을 모두 적는다 ({sorted(cells) if isinstance(cells, dict) else cells!r})")
    for layer in order:
        cw = f"{where}.cells.{layer}"
        cell = cells[layer]
        _expect_keys(cell, ["cell", "evidence_ids"], cw, optional=["ai_chain", "trigger", "note"])
        _expect_choice(cell["cell"], cell_values, f"{cw}.cell")
        _expect_evidence_ids(cell["evidence_ids"], f"{cw}.evidence_ids")
        if cell["cell"] == "preparing":
            _require(isinstance(cell.get("trigger"), str) and bool(TRIGGER_ID_RE.match(cell["trigger"])),
                     f"{cw}: 준비 중 칸은 어떤 공시가 나오면 바뀌는지 적은 트리거(TRG-NNN)가 있어야 한다")
        elif "trigger" in cell:
            _require(isinstance(cell["trigger"], str) and bool(TRIGGER_ID_RE.match(cell["trigger"])), f"{cw}.trigger: TRG-NNN ({cell['trigger']!r})")
        if layer in conditional:
            if cell["cell"] in ("sold", "self"):
                _require("ai_chain" in cell, f"{cw}: AI 사슬 조건 층의 판매·자체 사용 칸은 ai_chain(AI 사슬로 작동하는가)을 적는다")
            if "ai_chain" in cell:
                _expect_choice(cell["ai_chain"], sorted(YES_NO), f"{cw}.ai_chain")
        else:
            _require("ai_chain" not in cell, f"{cw}: ai_chain 은 AI 사슬 조건 층 {sorted(conditional)} 에만 적는다")
    _expect_str(inputs["currency"], f"{where}.currency", nonempty=True)
    line_layers = order + [spec["outside"]["id"], *sorted(spec.get("excluded_lines") or {})]
    lines = inputs["revenue_lines"]
    _require(isinstance(lines, list), f"{where}.revenue_lines: 배열 필요")
    seen: set[str] = set()
    for idx, line in enumerate(lines):
        lw = f"{where}.revenue_lines[{idx}]"
        _expect_keys(line, ["line", "label", "amount", "period", "layer", "non_ai", "evidence_ids"], lw, optional=["note"])
        _require(isinstance(line["line"], str) and bool(BUSINESS_ID_RE.match(line["line"])), f"{lw}.line: 소문자 id ({line['line']!r})")
        _require(line["line"] not in seen, f"{lw}: 매출 줄 id 중복 {line['line']!r}")
        seen.add(line["line"])
        _expect_str(line["label"], f"{lw}.label", nonempty=True)
        _require(line["amount"] == "unknown" or (_is_number(line["amount"]) and line["amount"] >= 0),
                 f"{lw}.amount: 0 이상 숫자나 unknown ({line['amount']!r}) — 어림이나 균등 비중으로 채우지 않는다")
        _expect_str(line["period"], f"{lw}.period", nonempty=True)
        _expect_choice(line["layer"], line_layers, f"{lw}.layer")
        if line["layer"] in order:
            _require(cells[line["layer"]]["cell"] == "sold",
                     f"{lw}: 매출 줄이 붙은 층 {line['layer']!r} 의 칸은 판매(sold)여야 한다 ({cells[line['layer']]['cell']!r})")
        _expect_choice(line["non_ai"], sorted(YES_NO), f"{lw}.non_ai")
        _expect_evidence_ids(line["evidence_ids"], f"{lw}.evidence_ids")
    margin = inputs["non_ai_margin"]
    _require(margin in ("unknown", "not_applicable") or _is_number(margin),
             f"{where}.non_ai_margin: AI 무관 부문 영업이익률(소수, 0.1 = 10%)이나 unknown·not_applicable ({margin!r})")
    # 2026-10-14 사용자 결정: 그 부문 이익률을 공시하지 않으면 회사 전체 영업이익률로 대신하고 대신했다고 표시한다(rules.md ④).
    if _is_number(margin):
        _expect_choice(inputs.get("non_ai_margin_source"), sorted(MARGIN_SOURCES), f"{where}.non_ai_margin_source(이익률이 숫자면 출처를 적는다)")
    else:
        _require("non_ai_margin_source" not in inputs, f"{where}: non_ai_margin_source 는 이익률이 숫자일 때만 적는다")
    if "non_ai_margin_basis" in inputs:
        _expect_str(inputs["non_ai_margin_basis"], f"{where}.non_ai_margin_basis", nonempty=True)
    if "non_ai_margin_evidence" in inputs:
        _expect_evidence_ids(inputs["non_ai_margin_evidence"], f"{where}.non_ai_margin_evidence")


def _validate_business(inputs: dict[str, Any], spec: dict[str, Any], rules: dict[str, Any], where: str) -> None:
    """① 사업(묶음이면 묶음 하나). A~C 는 묶음 전체, AI 수익화와 D·E 의 시장은 구성 사업마다 적는다(rules.md ①)."""
    parts = spec["parts"]
    _expect_keys(inputs, ["components", "participant", "switching", "pricing", "substitutes"], where,
                 optional=["bundle_reason", "pricing_growth_quarters", "pricing_explained"])
    comps = inputs["components"]
    _require(isinstance(comps, list) and comps, f"{where}.components: 구성 사업이 하나 이상이어야 한다")
    for idx, comp in enumerate(comps):
        cw = f"{where}.components[{idx}]"
        _expect_keys(comp, ["name", "layer", "customer", "lines", "market", "ai_monetized"], cw,
                     optional=[*BUSINESS_MONETIZATION_KEYS, "coverage", "note"])
        _expect_str(comp["name"], f"{cw}.name", nonempty=True)
        _expect_choice(comp["layer"], [*rules["layers"]["order"], rules["layers"]["outside"]["id"]], f"{cw}.layer")
        _expect_choice(comp["customer"], sorted(CUSTOMER_TYPES), f"{cw}.customer")
        _require(isinstance(comp["lines"], list) and comp["lines"] and all(isinstance(x, str) and BUSINESS_ID_RE.match(x) for x in comp["lines"]),
                 f"{cw}.lines: ④ 보유표의 매출 줄 id 가 하나 이상 ({comp['lines']!r})")
        _expect_str(comp["market"], f"{cw}.market", allow_none=True, nonempty=True)
        if comp["market"] is not None:
            # 2026-10-15: 시장은 규칙이 해시로 묶은 정의표의 id 만 가리킨다. 정의표에 없으면 D·E 는 미확인(null)으로 둔다.
            defined = set(((spec.get("markets") or {}).get("files") or {}))
            _require(comp["market"] in defined, f"{cw}.market: 규칙의 시장 정의표에 없는 시장 {comp['market']!r} (정의된 시장 {sorted(defined)})")
        if "coverage" in comp:
            # 2026-10-15: 시장이 사업 매출의 일부만 잴 때. 비율을 알면 숫자, 공시되지 않았으면 partial(고정 비율). 전체면 적지 않는다.
            cov = comp["coverage"]
            _require(comp["market"] is not None, f"{cw}.coverage: 시장이 없는 구성은 덮는 비율을 적지 않는다")
            _require(cov == "partial" or (_is_number(cov) and 0 < cov < 1),
                     f"{cw}.coverage: 0 초과 1 미만 숫자이거나 'partial' ({cov!r}) — 시장이 사업 전체를 재면 적지 않는다")
        _expect_choice(comp["ai_monetized"], sorted(AI_MONETIZED_VALUES), f"{cw}.ai_monetized")
        if comp["ai_monetized"] == "yes":
            missing = [k for k in BUSINESS_MONETIZATION_KEYS if k not in comp]
            _require(not missing, f"{cw}: AI 수익화 '예' 는 판정 재료 {missing} 가 있어야 한다 — 없으면 '부분' 이하로 적는다")
        if "ai_monetized_measure" in comp:
            _expect_choice(comp["ai_monetized_measure"], sorted(MONETIZED_MEASURES), f"{cw}.ai_monetized_measure")
        if "ai_monetized_share" in comp:
            share = comp["ai_monetized_share"]
            _require(_is_number(share) and 0 <= share <= 1, f"{cw}.ai_monetized_share: 0~1 숫자 ({share!r})")
            if comp["ai_monetized"] == "yes":
                floor = float((spec.get("monetization_evidence") or {}).get("share_min_exclusive", 0.5))
                _require(share > floor, f"{cw}: AI 수익화 '예' 는 과반(> {floor:g})이 AI 에 따로 돈을 내야 한다 ({share!r}) — 일부면 '부분' 이다")
        if "ai_monetized_period" in comp:
            _expect_str(comp["ai_monetized_period"], f"{cw}.ai_monetized_period", nonempty=True)
        for key in ("ai_separate_billing_evidence", "ai_price_uplift_evidence"):
            if key in comp:
                _expect_evidence_ids(comp[key], f"{cw}.{key}")
                _require(comp["ai_monetized"] != "yes" or bool(comp[key]), f"{cw}: AI 수익화 '예' 는 {key} 에 확정 근거가 하나 이상 있어야 한다")
    if len(comps) > 1:
        _require(isinstance(inputs.get("bundle_reason"), str) and inputs["bundle_reason"].strip(),
                 f"{where}: 묶은 사업은 하나를 떠나면 다른 서비스의 편익도 잃는 연결의 근거(bundle_reason)를 적는다")
    elif "bundle_reason" in inputs:
        _expect_str(inputs["bundle_reason"], f"{where}.bundle_reason", allow_none=True)
    a = parts["A"]
    _expect_choice(inputs["participant"], list(a["participant"]), f"{where}.participant")
    _expect_choice(inputs["switching"], list(a["switching"]), f"{where}.switching")
    _expect_choice(inputs["pricing"], [*parts["B"]["levels"], "unknown"], f"{where}.pricing")
    _expect_choice(inputs["substitutes"], [*parts["C"]["levels"], "unknown"], f"{where}.substitutes")
    # B 의 두 '지속' 칸은 늘어난 분기 수와 원가·구성 요인과 가른 설명 여부로 받친다(rules.md ① B).
    long_q, short_q = int(parts["B"]["sustained_quarters"]), int(parts["B"]["short_quarters"])
    if "pricing_growth_quarters" in inputs:
        _expect_count(inputs["pricing_growth_quarters"], f"{where}.pricing_growth_quarters")
    if "pricing_explained" in inputs:
        _expect_choice(inputs["pricing_explained"], ["yes", "no"], f"{where}.pricing_explained")
    if inputs["pricing"] in ("sustained_explained", "sustained_or_short_explained"):
        missing = [k for k in ("pricing_growth_quarters", "pricing_explained") if k not in inputs]
        _require(not missing, f"{where}: 가격 실측 {inputs['pricing']!r} 는 {missing} 가 있어야 한다")
        q, explained = inputs["pricing_growth_quarters"], inputs["pricing_explained"] == "yes"
        if inputs["pricing"] == "sustained_explained":
            _require(q >= long_q and explained, f"{where}: 가격 실측 4 는 {long_q}분기 이상 늘고 설명이 있어야 한다(입력 {q}분기·설명 {inputs['pricing_explained']})")
        else:
            # 2026-10-15: v3.0 은 두 문턱이 같다(2분기). 그때는 짧은 기간의 설명 조건이 없다.
            need = (f"{long_q}분기 이상 늘어야 한다" if short_q >= long_q
                    else f"{long_q}분기 이상이거나 {short_q}~{long_q - 1}분기에 설명이 있어야 한다")
            _require(q >= long_q or (q >= short_q and explained),
                     f"{where}: 가격 실측 3 은 {need}(입력 {q}분기·설명 {inputs['pricing_explained']})")


def _validate_layer_paths(inputs: dict[str, Any], spec: dict[str, Any], layer: str | None, where: str) -> None:
    """② 한 판매 층의 세 경로. 벤치마크가 없는 층은 성능 도약을 적지 않는다(rules.md ②)."""
    no_bench = layer in set(spec.get("no_benchmark_layers") or [])
    _expect_keys(inputs, ["adaptation", "standards"], where,
                 optional=["adoption_multiple", "note"] + ([] if no_bench else ["leap", "gap_months"]))
    if not no_bench:
        _require("leap" in inputs, f"{where}: 층 {layer!r} 는 독립 측정이 있어 성능 도약(leap)을 적는다")
        _expect_choice(inputs["leap"], [*spec["leap"], "unknown"], f"{where}.leap")
        if "gap_months" in inputs:
            _expect_count(inputs["gap_months"], f"{where}.gap_months")
        need = {"generation_gap": int((spec["gap_months"].get("by_layer") or {}).get(layer, spec["gap_months"]["default"])),
                "first_3m": int(spec["first_3m_months"])}.get(inputs["leap"])
        if need is not None:
            _require("gap_months" in inputs, f"{where}: 성능 도약 {inputs['leap']!r} 는 2위가 도달하는 데 걸린 개월 수(gap_months)를 적는다")
            _require(inputs["gap_months"] >= need, f"{where}: 성능 도약 {inputs['leap']!r} 는 {need}개월 이상이어야 한다(입력 {inputs['gap_months']}개월)")
    _expect_choice(inputs["adaptation"], [*spec["adaptation"], "unknown"], f"{where}.adaptation")
    if "adoption_multiple" in inputs:
        _require(_is_number(inputs["adoption_multiple"]) and inputs["adoption_multiple"] >= 0,
                 f"{where}.adoption_multiple: 0 이상 숫자 ({inputs['adoption_multiple']!r})")
    if inputs["adaptation"] == "doubled":
        need_x = float(spec["adaptation_double_multiple"])
        _require(inputs.get("adoption_multiple", 0) >= need_x,
                 f"{where}: 패러다임 적응 'doubled' 는 채택 지표가 1년 사이 {need_x:g}배 이상(adoption_multiple)이어야 한다")
    standards = inputs["standards"]
    _require(isinstance(standards, list), f"{where}.standards: 배열 필요(규격이 없으면 빈 배열)")
    for idx, std in enumerate(standards):
        sw = f"{where}.standards[{idx}]"
        _expect_keys(std, ["name", "holder", "support", "first_adopted", "latest_new_major_adopter", "latest_new_major_adopted_at",
                           "evidence_ids"], sw, optional=["note"])
        _expect_str(std["name"], f"{sw}.name", nonempty=True)
        _expect_choice(std["holder"], sorted(STANDARD_HOLDERS), f"{sw}.holder")
        _expect_choice(std["support"], list(spec["standard"]), f"{sw}.support")
        _expect_date(std["first_adopted"], f"{sw}.first_adopted")
        _expect_str(std["latest_new_major_adopter"], f"{sw}.latest_new_major_adopter", allow_none=True, nonempty=True)
        _expect_date(std["latest_new_major_adopted_at"], f"{sw}.latest_new_major_adopted_at", allow_none=True)
        _require((std["latest_new_major_adopter"] is None) == (std["latest_new_major_adopted_at"] is None),
                 f"{sw}: 가장 최근에 새로 지원한 주요 회사와 그 날짜는 함께 적거나 함께 비운다")
        _expect_evidence_ids(std["evidence_ids"], f"{sw}.evidence_ids")


def _validate_layer_cp(inputs: dict[str, Any], spec: dict[str, Any], where: str) -> None:
    """③ 한 판매 층의 카운터 포지셔닝. 수익모델·모방은 칸, 가속도는 두 성장 배수, 문 닫힘은 증거 날짜로 받는다(rules.md ③)."""
    _expect_keys(inputs, ["strategy", "counterparty", "counterparty_present", "revenue_model", "imitation", "door_closed_at",
                          "acceleration"], where, optional=["entry_order", "note", "imitators"])
    _expect_str(inputs["strategy"], f"{where}.strategy", nonempty=True)
    # 2026-10-15 사용자 결정: 모방 불가능성은 나 말고 같은 방식을 이미 쓰는 회사 수로 가른다(상대·경쟁사를 가르지 않는다).
    # 0 곳이면 copied 를 쓸 수 없고, 1 곳이면 blocked·copied 를 쓸 수 없으며(최고 5), 2 곳 이상이면 copied 다.
    if "imitators" in inputs:
        n = inputs["imitators"]
        _expect_count(n, f"{where}.imitators")
        allowed = (["blocked", "conflict_pending", "costly"] if n == 0 else ["conflict_pending", "costly"] if n == 1 else ["copied"])
        _require(inputs["imitation"] in allowed + ["unknown"] if n < 2 else inputs["imitation"] in allowed,
                 f"{where}: 같은 방식을 쓰는 회사가 {n}곳이면 모방 불가능성은 {allowed} 가운데 하나다(입력 {inputs['imitation']!r})")
    _expect_str(inputs["counterparty"], f"{where}.counterparty", allow_none=True, nonempty=True)
    _expect_choice(inputs["counterparty_present"], sorted(YES_NO), f"{where}.counterparty_present")
    _require(inputs["counterparty"] is not None or inputs["counterparty_present"] == "no",
             f"{where}: 수입원이 위협받는 상대(counterparty)가 없으면 counterparty_present 는 no 다")
    _expect_choice(inputs["revenue_model"], [*spec["revenue_model"], "unknown"], f"{where}.revenue_model")
    _expect_choice(inputs["imitation"], [*spec["imitation"], "unknown"], f"{where}.imitation")
    _expect_date(inputs["door_closed_at"], f"{where}.door_closed_at", allow_none=True)
    if "entry_order" in inputs:
        _expect_str(inputs["entry_order"], f"{where}.entry_order", nonempty=True)
    acc = inputs["acceleration"]
    aw = f"{where}.acceleration"
    _expect_keys(acc, ["metric", "tier", "basis", "prior_multiple", "current_multiple", "delayed", "evidence_ids"], aw,
                 optional=["one_off_excluded", "note"])
    _expect_str(acc["metric"], f"{aw}.metric", allow_none=True, nonempty=True)
    _expect_choice(acc["tier"], sorted(spec["acceleration_tiers"]["tiers"]), f"{aw}.tier")
    _expect_choice(acc["basis"], sorted(ACCELERATION_BASES), f"{aw}.basis")
    for key in ("prior_multiple", "current_multiple"):
        _require(acc[key] is None or (_is_number(acc[key]) and acc[key] > 0), f"{aw}.{key}: 양수 성장 배수나 null ({acc[key]!r})")
    _require((acc["prior_multiple"] is None) == (acc["current_multiple"] is None),
             f"{aw}: 두 성장 배수는 함께 적거나 함께 비운다 — 하나로는 가속인지 가를 수 없다")
    has_values = acc["prior_multiple"] is not None
    _require(has_values == (acc["basis"] != "none"), f"{aw}: 기간 기준이 none 이면 배수를 비우고, 배수가 있으면 기간 기준을 적는다")
    _require(not has_values or acc["metric"] is not None, f"{aw}: 배수를 적으면 지표(metric)를 적는다")
    _require(not has_values or acc["tier"] != "e", f"{aw}: 지표 단계 e(없음)는 배수를 적지 않는다")
    _expect_choice(acc["delayed"], ["yes", "no"], f"{aw}.delayed")
    if "one_off_excluded" in acc:
        _expect_str(acc["one_off_excluded"], f"{aw}.one_off_excluded", allow_none=True, nonempty=True)
    _expect_evidence_ids(acc["evidence_ids"], f"{aw}.evidence_ids")


def _validate_alliance(inputs: dict[str, Any], spec: dict[str, Any], where: str) -> None:
    """⑤ 동맹 관계와 적대 전선. 한 관계를 어느 부분에 넣을지와 적대 유형·띠는 계산이 정한다(rules.md ⑤)."""
    _expect_keys(inputs, ["relations", "fronts", "partner_tension"], where, optional=["note"])
    parts = [k for k in ("equity", "competitor_onboard", "commercial") if k in spec["alliance"]]
    rels = inputs["relations"]
    _require(isinstance(rels, list), f"{where}.relations: 배열 필요")
    names: set[str] = set()
    for idx, rel in enumerate(rels):
        rw = f"{where}.relations[{idx}]"
        _expect_keys(rel, ["counterparty", "qualifies", "evidence_ids"], rw, optional=["government_country", "note"])
        _expect_str(rel["counterparty"], f"{rw}.counterparty", nonempty=True)
        _require(rel["counterparty"] not in names, f"{rw}: 상대 {rel['counterparty']!r} 중복 — 한 상대와의 관계는 한 줄에 적는다")
        names.add(rel["counterparty"])
        q = rel["qualifies"]
        _require(isinstance(q, list) and q and len(set(q)) == len(q) and set(q) <= set(parts),
                 f"{rw}.qualifies: {parts} 가운데 이 관계가 채우는 부분(중복 없이 하나 이상) ({q!r})")
        if "government_country" in rel:
            _expect_str(rel["government_country"], f"{rw}.government_country", nonempty=True)
        _require(bool(rel["evidence_ids"]), f"{rw}: 확정 근거가 하나 이상 있어야 한다")
        _expect_evidence_ids(rel["evidence_ids"], f"{rw}.evidence_ids")
    fronts = inputs["fronts"]
    _require(isinstance(fronts, list), f"{where}.fronts: 배열 필요")
    for idx, front in enumerate(fronts):
        fw = f"{where}.fronts[{idx}]"
        _expect_keys(front, ["name", "nature", "status", "evidence_ids"], fw, optional=["jurisdiction", "remedy_in_progress", "note"])
        _expect_str(front["name"], f"{fw}.name", nonempty=True)
        _expect_choice(front["nature"], sorted(FRONT_NATURES), f"{fw}.nature")
        _expect_choice(front["status"], sorted(FRONT_STATUSES), f"{fw}.status")
        if front["nature"] == "cost":
            _expect_str(front.get("jurisdiction"), f"{fw}.jurisdiction(비용형은 관할을 적는다)", nonempty=True)
            _expect_choice(front.get("remedy_in_progress"), sorted(YES_NO), f"{fw}.remedy_in_progress")
        else:
            _require("remedy_in_progress" not in front, f"{fw}: remedy_in_progress 는 비용형 전선에만 적는다")
            if "jurisdiction" in front:
                _expect_str(front["jurisdiction"], f"{fw}.jurisdiction", nonempty=True)
        _require(bool(front["evidence_ids"]), f"{fw}: 확정 근거가 하나 이상 있어야 한다")
        _expect_evidence_ids(front["evidence_ids"], f"{fw}.evidence_ids")
    _expect_choice(inputs["partner_tension"], sorted(YES_NO), f"{where}.partner_tension")


def v3_input_evidence_ids(kind: str, inputs: dict[str, Any]) -> list[str]:
    """규칙 v3.0 판정 재료 안에 든 근거 ID 전부. 교차 참조(validate_cross_refs)와 인용 목록이 같이 쓴다."""
    out: list[str] = []
    if kind == "holdings":
        out += [e for cell in inputs["cells"].values() for e in cell["evidence_ids"]]
        out += [e for line in inputs["revenue_lines"] for e in line["evidence_ids"]]
        out += list(inputs.get("non_ai_margin_evidence") or [])
    elif kind == "business":
        out += [e for comp in inputs["components"] for key in ("ai_separate_billing_evidence", "ai_price_uplift_evidence")
                for e in (comp.get(key) or [])]
    elif kind == "layer_paths":
        out += [e for std in inputs["standards"] for e in std["evidence_ids"]]
    elif kind == "layer_cp":
        out += list(inputs["acceleration"]["evidence_ids"])
    elif kind == "alliance":
        out += [e for rel in inputs["relations"] for e in rel["evidence_ids"]]
        out += [e for front in inputs["fronts"] for e in front["evidence_ids"]]
    return out


def judgment_evidence_ids(j: dict[str, Any]) -> set[str]:
    """판단이 칸으로 가리키는 근거 ID 전부: evidence_ids·재확인 기록·판정 재료 안(① AI 수익화, ④ 보유표, v3.0 다섯 재료).
    올릴·내릴 근거 문장 끝의 [EV-…] 표지는 validate.cited_ids 가 따로 읽는다. init 이 이어받을 근거를 고를 때 쓴다(2026-10-14)."""
    inputs = j.get("inputs") or {}
    ids = set(j.get("evidence_ids") or [])
    ids |= {e for r in (j.get("reconfirmed") or []) for e in (r.get("evidence_ids") or [])}
    ids |= {e for key in (*LOCKIN_MONETIZATION_EVIDENCE_KEYS, "non_ai_share_evidence") for e in (inputs.get(key) or [])}
    ids |= {e for v in (inputs.get("layer_evidence") or {}).values() for e in v}
    if j.get("kind") in V3_JUDGMENT_KINDS:
        ids |= set(v3_input_evidence_ids(j["kind"], inputs))
    return ids


def _check_business_lines(items: list[dict[str, Any]]) -> None:
    """① 사업의 구성 사업이 가리키는 매출 줄은 같은 회사 ④ 보유표에 있고, 그 줄의 층과 같은 층이며, 한 사업에만 붙는다(rules.md ①).
    두 판단이 다 있을 때만 본다. 매출 줄이 어느 사업에도 붙지 않은 것은 계산이 판정 대기로 둔다."""
    holdings = {j["company_id"]: {line["line"]: line for line in j["inputs"]["revenue_lines"]}
                for j in items if j["kind"] == "holdings"}
    used: dict[tuple[str, str], str] = {}
    for j in items:
        if j["kind"] != "business" or j["company_id"] not in holdings:
            continue
        lines = holdings[j["company_id"]]
        for idx, comp in enumerate(j["inputs"]["components"]):
            where = f"judgments[{j['judgment_id']}].inputs.components[{idx}]"
            for line_id in comp["lines"]:
                _require(line_id in lines, f"{where}: 매출 줄 {line_id!r} 가 같은 회사 ④ 보유표에 없다")
                _require(lines[line_id]["layer"] == comp["layer"],
                         f"{where}: 매출 줄 {line_id!r} 는 층 {lines[line_id]['layer']!r} 에 붙었는데 구성 사업의 층은 {comp['layer']!r} 이다")
                owner = used.get((j["company_id"], line_id))
                _require(owner is None, f"{where}: 매출 줄 {line_id!r} 가 사업 {owner!r} 에도 붙었다 — 매출 줄 하나는 한 사업에만 붙는다")
                used[(j["company_id"], line_id)] = j["business"]


TRI_RANK = {"fail": 0, "partial": 1, "pass": 2}


def judgment_rule_conflict(item: dict[str, Any], rules_payload: dict[str, Any]) -> str | None:
    """이 판단을 새 판단(status: new)으로 두면 이 규칙에서 막히는가. 막히면 이유, 통과하면 None.

    2026-10-12 규칙 v2.1 첫 실행: 규칙이 바뀌는 이어받기에서 새 규칙의 형식 선언(④⑧ survival·axes)이나 판정 재료 요건
    (① AI 수익화 '예' 의 재료 여섯)에 걸리는 새 판단을 init 이 carried 로 넘길 때 쓴다(stages._inputs_from_run)."""
    spec = rules_payload["factors"][item["factor"]]
    declared = spec.get("judgment_kinds")
    if declared and item["kind"] not in declared:
        return f"kind {item['kind']!r} 는 {sorted(declared)} 밖"
    try:
        _validate_judgment_inputs_for_rules(item["kind"], item["inputs"], spec, item["judgment_id"])
    except SchemaError as exc:
        return str(exc)
    return None


def v3_shape_conflict(item: dict[str, Any], rules_payload: dict[str, Any]) -> str | None:
    """층·사업 단위 판정 재료(v3.0 kind)가 이 규칙의 모양 검사에 걸리면 이유, 통과하거나 v3.0 kind 가 아니면 None.

    2026-10-15: 모양 검사는 상태와 관계없이 막는다(예: 개발 플랫폼이 벤치마크 없는 층이 되자 그 층 판단의 leap). carried 로 넘겨도
    실행이 열리지 않으므로 init 이 옮기지 않는다(stages._drop_v3_shape_conflicts)."""
    if item.get("kind") not in V3_JUDGMENT_KINDS or "layers" not in rules_payload:
        return None
    try:
        _validate_v3_inputs(item["kind"], item["inputs"], rules_payload, item["factor"], item.get("layer"), item["judgment_id"])
    except SchemaError as exc:
        return str(exc)
    return None


def _validate_judgment_inputs_for_rules(kind: str, inputs: dict[str, Any], spec: dict[str, Any], where: str) -> None:
    """규칙이 선언한 판정 입력 요건(2026-10-08 규칙 v2.0). 키가 없는 규칙(v1.9 이하)은 아무것도 보지 않는다.

    새 판단(status: new)에만 댄다. 이어받은 판단은 그 판단을 매긴 때의 규칙으로 매겼고, 정기 실행에 승계가 남는 것은
    rejudge 정책 검사가 막는다."""
    if kind == "lockin":
        need = (spec.get("ladder") or {}).get("pricing_pass_requires_quarters")
        if need is not None and inputs.get("pricing") == "pass":
            q = inputs.get("pricing_sustained_quarters")
            _require(q is not None, f"{where}: 가격 실측 통과는 지속 분기 수(pricing_sustained_quarters)가 있어야 한다 — 규칙은 {need}분기 이상")
            _require(q >= int(need), f"{where}: 가격 실측 통과는 {need}분기 이상 지속이어야 한다(입력 {q}분기) — 미만이면 부분이다")
        # 2026-10-12 규칙 v2.1 ①: '예' 는 (가) 기준 채널 고객·매출 과반이 AI 에 따로 돈을 낸다는 숫자와 (나) AI 가 그 채널의
        # 가격·단가를 올렸다는 근거가 함께 있어야 한다. 하나라도 비면 '부분' 이하로 적는다. 키가 없는 규칙(v2.0 이하)은 보지 않는다.
        mon = spec.get("monetization_evidence")
        if mon and inputs.get("ai_monetized_in_channel") == "yes":
            missing = [k for k in LOCKIN_MONETIZATION_KEYS if k not in inputs]
            _require(not missing, f"{where}: AI 수익화 '예' 는 판정 재료 {missing} 가 있어야 한다 — 없으면 '부분' 이하로 적는다")
            floor = float(mon.get("share_min_exclusive", 0.5))
            _require(inputs["ai_monetized_share"] > floor,
                     f"{where}: AI 수익화 '예' 는 기준 채널의 {inputs['ai_monetized_measure']} 과반(> {floor:g})이 AI 에 따로 돈을 내야 한다 "
                     f"(입력 {inputs['ai_monetized_share']!r}) — 일부면 '부분' 이다")
            for key in LOCKIN_MONETIZATION_EVIDENCE_KEYS:
                _require(bool(inputs[key]), f"{where}: AI 수익화 '예' 는 {key} 에 확정 근거가 하나 이상 있어야 한다")
    elif kind == "paths":
        if spec.get("leap_requires_independent_measurement") and inputs.get("performance_leap") == "pass":
            _require("leap_independent" in inputs,
                     f"{where}: 성능 도약 통과는 독립 측정 여부(leap_independent)를 적어야 한다 — 벤더 발표만 있으면 부분 통과다")
        if spec.get("generation_gap_months") and inputs.get("generation_gap") == "yes":
            _require("generation_gap_months" in inputs,
                     f"{where}: 세대 격차 yes 는 2위가 도달하는 데 걸린 개월 수(generation_gap_months)를 적어야 한다")
    elif kind == "criteria":
        tiers_spec = spec.get("acceleration_tiers")
        if not tiers_spec:
            return
        tiers = tiers_spec.get("tiers") or {}
        tier = inputs.get("acceleration_tier")
        _require(tier is not None, f"{where}: 가속도 지표 단계(acceleration_tier, {sorted(tiers)})가 있어야 한다")
        _require(tier in tiers, f"{where}: acceleration_tier {tier!r} 는 규칙 단계 {sorted(tiers)} 가 아니다")
        cap = tiers[tier].get("max")
        acc = inputs["acceleration"]
        label = tiers[tier].get("label") or tier
        if cap == "unknown":
            # 2026-10-08 ③ 재판단에서 Apple 이 걸렸다. 지표가 없는 단계(e)는 통과·부분을 줄 수 없지만, 규칙 ③ 판정 지침의
            # "지연은 감속으로 처리한다"(출시가 미뤄져 움직이지 않은 것)는 지표 없이도 서는 실패 경로다. max 는 상한이므로
            # 통과·부분만 막고 실패(지연 조항)와 미확인(점수 없음)은 받는다.
            _require(acc in ("unknown", "fail"),
                     f"{where}: 지표 단계 {tier}({label})는 가속도를 통과·부분으로 판정할 수 없다 — unknown(점수 없음) 또는 "
                     f"지연 조항에 따른 fail 만 된다 ({acc!r})")
        elif cap in TRI_RANK and acc in TRI_RANK:
            _require(TRI_RANK[acc] <= TRI_RANK[cap], f"{where}: 지표 단계 {tier}({label})의 가속도는 최대 {cap} ({acc!r})")
        need = int(tiers_spec.get("growth_rates_required") or 0)
        if need and cap == "pass" and acc != "unknown":
            rates = inputs.get("acceleration_growth_rates")
            _require(isinstance(rates, list) and len(rates) == need,
                     f"{where}: 가속도 판정은 같은 정의의 성장률 {need}개(acceleration_growth_rates)를 저장해야 한다 — "
                     "하나로는 가속인지 단순 성장인지 가를 수 없다")


def _validate_reconfirmed(value: Any, where: str) -> None:
    """2026-10-08 규칙 v2.0(rules.md 2.9): 다시 읽었으나 바꾸지 않은 판단의 재확인 기록. 날짜·검토자·다시 읽은 근거 ID.
    근거의 실재·확정 여부는 validate_cross_refs 가 본다."""
    _require(isinstance(value, list) and value, f"{where}: 비어 있지 않은 배열 필요")
    for idx, entry in enumerate(value):
        at = f"{where}[{idx}]"
        _expect_keys(entry, ["at", "by", "evidence_ids"], at)
        _expect_date(entry["at"], f"{at}.at")
        _require(isinstance(entry["by"], str) and entry["by"].strip(), f"{at}.by: 비어 있지 않은 문자열")
        ids = entry["evidence_ids"]
        _require(isinstance(ids, list) and ids and all(isinstance(e, str) and e.startswith("EV-") for e in ids),
                 f"{at}.evidence_ids: 다시 읽은 근거 ID(EV-…)의 비어 있지 않은 배열 ({ids!r})")


def _validate_revision_history(history: Any, where: str) -> None:
    """2026-10-01 레인 J. 사람이 고친 판단의 이전 값·사유·누가·언제. 오래된 것이 앞이다."""
    _require(isinstance(history, list) and history, f"{where}: 비어 있지 않은 배열 필요")
    for idx, entry in enumerate(history):
        at = f"{where}[{idx}]"
        # 2026-10-01 V2-11: session 은 수정한 프로세스가 에이전트 세션이었는지(agent|human). 그 전 기록에는 없다.
        _expect_keys(entry, ["revised_at", "revised_by", "reason", "previous"], at, optional=["session"])
        _require(entry.get("session") in (None, "agent", "human"), f"{at}.session 은 agent|human")
        _expect_date(entry["revised_at"], f"{at}.revised_at")
        for key in ("revised_by", "reason"):
            _require(isinstance(entry[key], str) and entry[key].strip(), f"{at}: {key} 는 비어 있지 않은 문자열")
        # 2026-10-07: 세 칸 도입 뒤의 이력은 두 방향 칸도 보존한다. 그 전 이력(7키)도 그대로 받는다.
        # 2026-10-08: 재확인 기록이 있던 판단은 그 목록도 보존한다(번복이 되돌린다).
        _expect_keys(entry["previous"], list(JUDGMENT_REVISION_FIELDS), f"{at}.previous",
                     optional=[*JUDGMENT_DIRECTION_FIELDS, "counter_evidence", "reconfirmed"])
        for key in JUDGMENT_DIRECTION_FIELDS:
            if key in entry["previous"]:
                _expect_direction_list(entry["previous"][key], f"{at}.previous.{key}")
        if "reconfirmed" in entry["previous"]:
            _validate_reconfirmed(entry["previous"]["reconfirmed"], f"{at}.previous.reconfirmed")


def _expect_direction_list(value: Any, where: str) -> None:
    """올릴·내릴 근거 칸. 빈 목록은 '없음'이라 허용하고, 원소는 공백 아닌 문자열이어야 한다."""
    _require(isinstance(value, list) and all(isinstance(s, str) and s.strip() for s in value),
             f"{where}: 공백 아닌 문장의 배열이어야 한다(빈 배열은 '없음')")


SUMMARY_FACTOR = "SUMMARY"   # 판단 변경 제안의 대상 가운데 기업 한 줄 요약을 가리키는 값(factor 가 아니다)


def validate_company_summaries(value: Any, companies: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """2026-10-06 사용자 지시: 카드의 한 줄 요약은 기준선 원문이 아니라 이 실행에서 확정한 현재 요약이다.
    판단 파일 최상위 `company_summaries` 에 두므로 판단 해시(승인)가 함께 묶는다. 바꾸는 길은 제안(SUMMARY) 반영뿐이다."""
    _require(isinstance(value, list), "judgments.json.company_summaries: 배열 필요")
    out: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(value):
        where = f"company_summaries[{idx}]"
        _expect_keys(item, ["company_id", "text", "reviewer", "reviewed_at"], where, optional=["proposal_id", "revision_history"])
        _require(item["company_id"] in companies, f"{where}: 알 수 없는 company_id {item['company_id']!r}")
        _require(item["company_id"] not in out, f"{where}: company_id 중복 {item['company_id']!r}")
        _expect_str(item["text"], f"{where}.text", nonempty=True)
        _expect_str(item["reviewer"], f"{where}.reviewer", nonempty=True)
        _expect_date(item["reviewed_at"], f"{where}.reviewed_at")
        if "revision_history" in item:
            _require(isinstance(item["revision_history"], list), f"{where}.revision_history: 배열 필요")
        out[item["company_id"]] = item
    return out


def validate_judgments(payload: Any, companies: dict[str, dict[str, Any]], rules: dict[str, Any], run_id: str | None = None) -> list[dict[str, Any]]:
    _expect_keys(payload, ["schema", "run_id", "items"], "judgments.json", optional=["note", "company_summaries"])
    if "company_summaries" in payload:
        validate_company_summaries(payload["company_summaries"], companies)
    _require(payload["schema"] == "scorecard.judgments/1", "judgments.json: schema 불일치")
    if run_id is not None:
        _require(payload["run_id"] == run_id, f"judgments.json: run_id 불일치 {payload['run_id']!r} != {run_id!r}")
    _require(isinstance(payload["items"], list), "judgments.json: items 배열 필요")
    seen: set[str] = set()
    keys: set[tuple[str, str, str | None, str | None]] = set()
    items: list[dict[str, Any]] = []
    for idx, item in enumerate(payload["items"]):
        where = f"judgments[{idx}]"
        _expect_keys(
            item,
            ["judgment_id", "company_id", "factor", "kind", "score", "inputs", "evidence", "reviewer", "reviewed_at", "status"],
            where,
            optional=["counter_evidence", "source_ids", "carried_from", "note", "previous_judgment_id", "superseded",
                      "evidence_ids", "revision_history", *JUDGMENT_DIRECTION_FIELDS, "reconfirmed", *UNIT_KEYS],
        )
        for key in JUDGMENT_DIRECTION_FIELDS:
            if key in item:
                _expect_direction_list(item[key], f"{where}.{key}")
        if "reconfirmed" in item:
            _validate_reconfirmed(item["reconfirmed"], f"{where}.reconfirmed")
        if "revision_history" in item:
            _validate_revision_history(item["revision_history"], f"{where}.revision_history")
        if "evidence_ids" in item:
            # 2026-09-30 레인 E: 판단이 인용하는 근거(evidence.json). 실재·확정 여부는 validate_cross_refs 가 본다.
            _require(isinstance(item["evidence_ids"], list) and all(isinstance(e, str) and e for e in item["evidence_ids"]),
                     f"judgments[{idx}]: evidence_ids 는 문자열 배열")
        if "superseded" in item:
            # 2026-09-14 F5-IMPL-48: 기업·factor 당 판단이 하나라 옛 판단을 별도 항목으로 둘 수 없다.
            # 교체된 판단의 문언은 지우지 않고 새 판단 안에 그대로 싣는다.
            sup = _expect_keys(
                item["superseded"],
                ["judgment_id", "inputs", "evidence", "reviewer", "reviewed_at", "superseded_at", "why"],
                f"{where}.superseded",
                optional=["score", "status", "carried_from", "note", "counter_evidence", "source_ids"],
            )
            _require(item.get("previous_judgment_id") == sup["judgment_id"],
                     f"{where}: superseded.judgment_id 가 previous_judgment_id 와 일치해야 함")
            _require(isinstance(sup["evidence"], list) and any(isinstance(e, str) and e.strip() for e in sup["evidence"]),
                     f"{where}.superseded: 옛 근거 문언이 비어 있음")
            _expect_date(sup["superseded_at"], f"{where}.superseded.superseded_at")
        jid = item["judgment_id"]
        _require(isinstance(jid, str) and jid and jid not in seen, f"{where}: judgment_id 누락/중복 {jid!r}")
        seen.add(jid)
        _require(item["company_id"] in companies, f"{where}: 알 수 없는 company_id {item['company_id']!r}")
        factor = item["factor"]
        _require(factor in FACTOR_IDS, f"{where}: factor {factor!r} 오류")
        kind = item["kind"]
        _require(kind in FACTOR_JUDGMENT_KINDS[factor], f"{where}: {factor} 에 kind {kind!r} 불허 (허용 {sorted(FACTOR_JUDGMENT_KINDS[factor])})")
        # 2026-10-14 규칙 v3.0: 층 단위 항목(②③)은 판단이 층(layer)을, 사업 단위 항목(①)은 사업(business)을 키로 갖는다.
        # 회사 단위 항목과 규칙이 단위를 선언하지 않은 실행(v2.1 이하)에는 두 키를 둘 수 없다.
        unit = factor_unit(rules, factor)
        for unit_key in UNIT_KEYS:
            if unit == unit_key:
                _require(unit_key in item, f"{where}: {factor} 는 {unit_key} 단위라 판단에 {unit_key} 키가 있어야 한다")
            else:
                _require(unit_key not in item, f"{where}: {factor} 는 {unit} 단위라 {unit_key} 키를 둘 수 없다")
        if unit != "company" or kind in V3_JUDGMENT_KINDS:
            _require(bool(rules.get("layers")), f"{where}: kind {kind!r} 는 층 정의(layers)가 있는 규칙에서만 쓴다")
        if "layer" in item:
            _require(item["layer"] in layer_ids(rules), f"{where}: 층 {item['layer']!r} 는 규칙의 층 {sorted(layer_ids(rules))} 이 아니다")
        if "business" in item:
            _require(isinstance(item["business"], str) and bool(BUSINESS_ID_RE.match(item["business"])),
                     f"{where}: business 는 소문자 사업 id ({item['business']!r})")
        key = judgment_key(item)
        label = (item["company_id"], factor) + tuple(k for k in key[2:] if k is not None)
        _require(key not in keys, f"{where}: {label} 판단 중복 — 기업·factor" + {"layer": "·층", "business": "·사업"}.get(unit, "") + " 당 하나")
        keys.add(key)
        _require(item["status"] in JUDGMENT_STATUSES, f"{where}: status {item['status']!r} 오류")
        # 2026-10-08 규칙 v2.0: 규칙이 factor 의 judgment_kinds 를 선언하면 새 판단은 그 목록만 허용한다(① lockin, ② paths,
        # ⑦ matrix). 이어받은 판단(carried)은 옛 kind 를 그대로 읽는다 — 재실행이 옛 판단을 이어받은 뒤 하나씩 새 판단으로
        # 바꾸므로, 여기서 막으면 아직 안 바꾼 판단 때문에 첫 저장부터 실패한다. 정기 실행에 승계가 남는 것은
        # validate.validate_scorecard 의 rejudge 정책 검사가 막는다(2026-10-08 설계 보완).
        declared = rules["factors"][factor].get("judgment_kinds")
        if declared and item["status"] == "new":
            _require(kind in declared, f"{where}: 규칙 {rules.get('rule_version')} 의 {factor} 새 판단은 kind {sorted(declared)} 만 받는다 "
                                       f"({kind!r}) — 이어받은 점수가 아니라 판정 입력으로 다시 매긴다")
        if unit != "company":
            # 회사 단위로 매긴 옛 판단은 층·사업 단위 계산이 읽을 수 없어 이어받기도 받지 않는다(init 이 옮기지 않는다).
            _require(kind in (declared or []), f"{where}: {unit} 단위 {factor} 판단은 승계여도 kind {sorted(declared or [])} 만 받는다 ({kind!r})")
        if item["status"] == "carried":
            _require(isinstance(item.get("carried_from"), str) and item["carried_from"], f"{where}: carried 판단은 carried_from 필요")
        _expect_date(item["reviewed_at"], f"{where}.reviewed_at")
        _require(isinstance(item["reviewer"], str) and item["reviewer"], f"{where}: reviewer 필요")
        _require(isinstance(item["evidence"], list) and all(isinstance(e, str) for e in item["evidence"]), f"{where}: evidence 는 문자열 배열")
        # 근거 없는 판단은 점수를 만들 수 없다 (R06). 승계 판단도 원문 근거를 함께 옮겨야 한다.
        _require(any(e.strip() for e in item["evidence"]), f"{where}: evidence 가 비어 있음 — 근거 없는 판단 불허")
        lo, hi = rules["factors"][factor]["range"]
        score = item["score"]
        if kind == "score":
            _require(_is_number(score) and float(score).is_integer(), f"{where}: score 는 정수 필요")
            _require(lo <= score <= hi, f"{where}: score {score} 가 {factor} 범위 [{lo}, {hi}] 밖")
            if factor == "F6":
                # 2026-09-14 IMPL-46: 문구가 bands 시절 'NTM PER 자동 산출' 이었다. 정본은 parameters 다.
                _require(not companies[item["company_id"]]["listed"], f"{where}: 상장사 F6 는 수동 score 불허 (parameters 자동 산출)")
            if factor in {"F2", "F7"}:
                _require(item["status"] == "carried", f"{where}: {factor} 의 수동 score 는 승계(carried) 판단에만 허용 — 신규는 paths/matrix 입력 필요")
        else:
            _require(score is None, f"{where}: kind {kind!r} 판단의 score 는 null (자동 산출)")
        if kind in V3_JUDGMENT_KINDS:
            _validate_v3_inputs(kind, item["inputs"], rules, factor, item.get("layer"), f"{where}.inputs")
        else:
            _validate_judgment_inputs(kind, item["inputs"], f"{where}.inputs")
        if item["status"] == "new":
            _validate_judgment_inputs_for_rules(kind, item["inputs"], rules["factors"][factor], f"{where}.inputs")
        if kind == "matrix":
            # 매트릭스 판단은 score 를 들지 않으므로 **입력이 가리키는 칸**의 점수를 range 와 대조한다(FIX-52).
            key = f"{item['inputs'].get('funding_dependent_share')}|{item['inputs'].get('own_money_returns')}"
            cell = (rules["factors"][factor].get("matrix") or {}).get(key)
            if cell is not None:
                _require(lo <= cell <= hi,
                         f"{where}: {item['company_id']} {factor} 매트릭스 출력 {key}={cell} 가 range [{lo}, {hi}] 밖")
        items.append(item)
    _check_supply_floor(items, rules)
    _check_business_lines(items)
    return items


def _check_supply_floor(items: list[dict[str, Any]], rules: dict[str, Any]) -> None:
    """2026-10-12 규칙 v2.1 ⑧: 같은 회사 ④ 보유표에서 칩이나 클라우드가 '없음'이면 공급 축을 0 으로 적을 수 없다.

    컴퓨트를 빌려 쓰는 회사가 공급 위험 없음으로 빠지지 않게 하는 장치다. 새 판단끼리만 보고, 규칙에 키가 없으면(v2.0 이하) 지나간다."""
    floor = (((rules.get("factors") or {}).get("F8") or {}).get("supply") or {}).get("layers_none_floor")
    if not floor:
        return
    # 2026-10-14 규칙 v3.0: ④ 보유표가 holdings(열한 층 칸)이면 그 칸 값을 읽는다.
    f4 = {j["company_id"]: j for j in items if j["factor"] == "F4" and j["kind"] in ("survival", "holdings") and j["status"] == "new"}
    for j in items:
        if j["factor"] != "F8" or j["kind"] != "axes" or j["status"] != "new" or j["company_id"] not in f4:
            continue
        f4_inputs = f4[j["company_id"]]["inputs"]
        layers = f4_inputs["layers"] if "layers" in f4_inputs else {k: v["cell"] for k, v in f4_inputs["cells"].items()}
        missing = [layer for layer in floor["layers"] if layers.get(layer) == "none"]
        supply = j["inputs"]["supply"]
        zero = supply["status"] in ("absent_disclosed", "not_applicable") or (supply["status"] == "confirmed" and supply.get("rung") == 0)
        _require(not (missing and zero),
                 f"judgments[{j['judgment_id']}]: ④ 보유표에서 {missing} 가 '없음'이라 공급 축을 0 으로 적을 수 없다 — "
                 f"남에게 사 오는 층이 끊기면 무엇이 멈추는지 사다리 칸(최대 {floor['max_rung']})으로 적는다")


# ------------------------------------------------------------------ sources / evidence / triggers
# 2026-09-30 레인 E. 근거 계층의 세 파일. 기존 두 실행의 sources.json 은 최상위 {schema, run_id, items} 와
# 항목 8키만 쓴다 — 그 모양을 그대로 받고, 수집기가 붙이는 선택 키만 더 허용한다.

SOURCE_REQUIRED_KEYS = ["source_id", "title", "publisher", "url", "accessed_at", "sha256", "conflict_of_interest", "note"]
# 2026-10-12: relay_url 은 resolve-urls 가 원문 주소로 바꾸기 전의 Google News 중계 주소다.
SOURCE_OPTIONAL_KEYS = ["kind", "company_id", "published_at_utc", "publisher_url", "raw_ref", "relay_url"]
SOURCE_KINDS = {"news", "filing", "price"}
ISO_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
EVIDENCE_KINDS = {"news", "filing"}
EVIDENCE_CHANNELS = {"disclosure", "press", "company_statement", "secondary"}
EVIDENCE_STATUSES = {"candidate", "confirmed"}
EVIDENCE_CHANGES = {"new", "updated", "unchanged"}
EXCERPT_MAX = 600
TRIGGER_ID_RE = re.compile(r"^TRG-\d{3}$")
TRIGGER_STATUSES = {"watching", "fired", "expired", "withdrawn"}
# 2026-10-01 이전 트리거 처리. `carry.ref` 는 이어받은 실행의 트리거(`<run_id>:TRG-NNN`)나
# 기준선 트리거(`baseline/<baseline_id>:TRIG-NNN`)를 가리킨다. 집합 대조는 stages.trigger_carry_gaps 가 한다.
TRIGGER_CARRY_REF_RE = re.compile(r"^(?:baseline/[A-Za-z0-9._-]+:TRIG-\d{3}|ai-scorecard-[a-z0-9-]+:TRG-\d{3})$")
# C-14: 트리거는 미래 점수를 저장하지 않는다(AGENTS.md 계약, rules.md 2.1). 키 이름으로 점수처럼 보이는 필드를 막는다.
SCORE_LIKE_KEY_RE = re.compile(r"score|점수|rating|points|delta|expected|target", re.I)
# C-14: `conditional_impact` 에 점수 이동(-3→-4, +2점)을 적지 않는다. 사건의 조건부 영향은 말로 쓴다.
SCORE_TEXT_RE = re.compile(r"[-+−]?\d+\s*(?:→|->)\s*[-+−]?\d+|[-+−]?\d+\s*점")


def _expect_str(value: Any, where: str, *, allow_none: bool = False, nonempty: bool = False) -> None:
    if value is None and allow_none:
        return
    _require(isinstance(value, str) and (not nonempty or bool(value.strip())), f"{where}: 문자열 필요 ({value!r})")


def _expect_str_list(value: Any, where: str, *, nonempty: bool = False) -> None:
    _require(isinstance(value, list) and all(isinstance(v, str) and v for v in value), f"{where}: 문자열 배열 필요")
    _require(not nonempty or bool(value), f"{where}: 비어 있지 않아야 함")


def _expect_factors(value: Any, where: str) -> None:
    _expect_str_list(value, where, nonempty=True)
    bad = [f for f in value if f not in FACTOR_IDS]
    _require(not bad, f"{where}: 알 수 없는 factor {bad} (허용 {list(FACTOR_IDS)})")
    _require(len(set(value)) == len(value), f"{where}: factor 중복")


def _expect_iso_utc(value: Any, where: str) -> None:
    if value is None:
        return
    _require(isinstance(value, str) and bool(ISO_UTC_RE.match(value)), f"{where}: YYYY-MM-DDTHH:MM:SSZ 또는 null ({value!r})")


def _expect_top(payload: Any, schema: str, name: str, run_id: str | None) -> list[Any]:
    _expect_keys(payload, ["schema", "run_id", "items"], name, optional=["note"])
    _require(payload["schema"] == schema, f"{name}: schema 는 {schema!r} ({payload['schema']!r})")
    if run_id is not None:
        _require(payload["run_id"] == run_id, f"{name}: run_id 불일치 {payload['run_id']!r} != {run_id!r}")
    _require(isinstance(payload["items"], list), f"{name}: items 배열 필요")
    return payload["items"]


def validate_sources(payload: Any, run_id: str | None = None) -> list[dict[str, Any]]:
    items = _expect_top(payload, "scorecard.sources/1", "sources.json", run_id)
    seen: set[str] = set()
    for idx, item in enumerate(items):
        where = f"sources[{idx}]"
        _expect_keys(item, SOURCE_REQUIRED_KEYS, where, optional=SOURCE_OPTIONAL_KEYS)
        sid = item["source_id"]
        _require(isinstance(sid, str) and sid.strip(), f"{where}: source_id 필요")
        _require(sid not in seen, f"{where}: source_id 중복 {sid!r}")
        seen.add(sid)
        _expect_str(item["title"], f"{where}.title", nonempty=True)
        _expect_str(item["publisher"], f"{where}.publisher", allow_none=True)
        # URL 이 없는 내부 문서가 있다. 없는 URL 을 만들지 않으므로 null 을 허용한다.
        _expect_str(item["url"], f"{where}.url", allow_none=True)
        _expect_str(item["accessed_at"], f"{where}.accessed_at", nonempty=True)
        _require(bool(DATE_RE.match(item["accessed_at"]) or ISO_UTC_RE.match(item["accessed_at"])),
                 f"{where}.accessed_at: 날짜 또는 UTC ISO 시각 필요 ({item['accessed_at']!r})")
        _expect_sha(item["sha256"], f"{where}.sha256", allow_none=True)
        _expect_str(item["conflict_of_interest"], f"{where}.conflict_of_interest", allow_none=True)
        _expect_str(item["note"], f"{where}.note", allow_none=True)
        if "kind" in item:
            _require(item["kind"] in SOURCE_KINDS, f"{where}.kind 는 {sorted(SOURCE_KINDS)} 중 하나 ({item['kind']!r})")
        if "company_id" in item:
            _expect_str(item["company_id"], f"{where}.company_id", nonempty=True)
        if "published_at_utc" in item:
            _expect_iso_utc(item["published_at_utc"], f"{where}.published_at_utc")
        if "publisher_url" in item:
            pu = item["publisher_url"]
            _require(isinstance(pu, str) or (isinstance(pu, list) and all(isinstance(u, str) for u in pu)),
                     f"{where}.publisher_url: 문자열 또는 문자열 배열")
        if "raw_ref" in item:
            _expect_str(item["raw_ref"], f"{where}.raw_ref", nonempty=True)
    return items


def validate_evidence(payload: Any, companies: dict[str, dict[str, Any]], source_ids: set[str],
                      run_id: str | None = None) -> list[dict[str, Any]]:
    items = _expect_top(payload, "scorecard.evidence/1", "evidence.json", run_id)
    seen: set[str] = set()
    for idx, item in enumerate(items):
        where = f"evidence[{idx}]"
        _expect_keys(
            item,
            ["evidence_id", "company_id", "factors", "kind", "source_id", "published_at_utc", "title", "excerpt",
             "relevance", "channel", "conditional_impact", "horizon", "counter_evidence", "unverified", "change_vs_previous"],
            where,
            optional=["previous_evidence_id", "reviewer", "reviewed_at", "status", "locator"],
        )
        cid = item["company_id"]
        _require(cid in companies, f"{where}: 알 수 없는 company_id {cid!r}")
        eid = item["evidence_id"]
        _require(isinstance(eid, str) and bool(re.fullmatch(rf"EV-{re.escape(cid)}-\d{{3}}", eid)),
                 f"{where}: evidence_id 는 EV-{cid}-NNN 형식 ({eid!r})")
        _require(eid not in seen, f"{where}: evidence_id 중복 {eid!r}")
        seen.add(eid)
        _expect_factors(item["factors"], f"{where}.factors")
        _require(item["kind"] in EVIDENCE_KINDS, f"{where}.kind 는 {sorted(EVIDENCE_KINDS)} 중 하나 ({item['kind']!r})")
        _require(item["source_id"] in source_ids, f"{where}: source_id {item['source_id']!r} 가 sources.json 에 없음")
        _expect_iso_utc(item["published_at_utc"], f"{where}.published_at_utc")
        _expect_str(item["title"], f"{where}.title", nonempty=True)
        _expect_str(item["excerpt"], f"{where}.excerpt", nonempty=True)
        _require(len(item["excerpt"]) <= EXCERPT_MAX, f"{where}.excerpt: {EXCERPT_MAX}자 이하 ({len(item['excerpt'])}자)")
        _expect_str(item["relevance"], f"{where}.relevance", nonempty=True)
        _require(item["channel"] in EVIDENCE_CHANNELS, f"{where}.channel 는 {sorted(EVIDENCE_CHANNELS)} 중 하나 ({item['channel']!r})")
        impact = item["conditional_impact"]
        _expect_str(impact, f"{where}.conditional_impact", allow_none=True)
        _require(impact is None or not SCORE_TEXT_RE.search(impact),
                 f"{where}.conditional_impact: 점수 이동을 적지 않는다(C-14) ({impact!r})")
        _expect_str(item["horizon"], f"{where}.horizon", nonempty=True)
        _expect_str_list(item["counter_evidence"], f"{where}.counter_evidence")
        _expect_str_list(item["unverified"], f"{where}.unverified")
        _require(item["change_vs_previous"] is None or item["change_vs_previous"] in EVIDENCE_CHANGES,
                 f"{where}.change_vs_previous 는 {sorted(EVIDENCE_CHANGES)} 또는 null")
        if "previous_evidence_id" in item:
            _expect_str(item["previous_evidence_id"], f"{where}.previous_evidence_id", nonempty=True)
        if "locator" in item:
            # 2026-10-07: excerpt 를 원문 어디서 땄는지(공시는 항목·주석·표, 기사는 문단). 판단 문장이 인용하는 근거는 필수(validate.CITATION_MIN_RULE)
            _expect_str(item["locator"], f"{where}.locator", nonempty=True)
        status = item.get("status", "candidate")
        _require(status in EVIDENCE_STATUSES, f"{where}.status 는 {sorted(EVIDENCE_STATUSES)} 중 하나 ({status!r})")
        if "reviewer" in item:
            _expect_str(item["reviewer"], f"{where}.reviewer", nonempty=True)
        if "reviewed_at" in item:
            _expect_date(item["reviewed_at"], f"{where}.reviewed_at")
        if status == "confirmed":
            # 판단과 같은 규칙이다. 사람이 확인하지 않은 근거를 확정으로 올리지 않는다.
            _require("reviewer" in item and "reviewed_at" in item, f"{where}: confirmed 근거는 reviewer·reviewed_at 필요")
    return items


def _score_like_keys(node: Any, path: str) -> list[str]:
    hits: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if SCORE_LIKE_KEY_RE.search(str(key)):
                hits.append(f"{path}.{key}")
            hits += _score_like_keys(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            hits += _score_like_keys(value, f"{path}[{i}]")
    return hits


def validate_triggers(payload: Any, companies: dict[str, dict[str, Any]], evidence_ids: set[str], source_ids: set[str],
                      run_id: str | None = None) -> list[dict[str, Any]]:
    items = _expect_top(payload, "scorecard.triggers/2", "triggers.json", run_id)
    seen: set[str] = set()
    for idx, item in enumerate(items):
        where = f"triggers[{idx}]"
        scored = _score_like_keys(item, where)
        _require(not scored, f"{where}: 트리거는 미래 점수를 저장하지 않는다(C-14) — 점수처럼 보이는 키 {scored}")
        _expect_keys(
            item,
            ["trigger_id", "company_id", "factors", "observation", "condition", "deadline", "evidence_ids", "source_ids",
             "status", "recheck"],
            where,
            optional=["legacy_ref", "note", "carry"],
        )
        tid = item["trigger_id"]
        _require(isinstance(tid, str) and bool(TRIGGER_ID_RE.match(tid)), f"{where}: trigger_id 는 TRG-NNN 형식 ({tid!r})")
        _require(tid not in seen, f"{where}: trigger_id 중복 {tid!r}")
        seen.add(tid)
        _require(item["company_id"] in companies, f"{where}: 알 수 없는 company_id {item['company_id']!r}")
        _expect_factors(item["factors"], f"{where}.factors")
        _expect_str(item["observation"], f"{where}.observation", nonempty=True)
        _expect_str(item["condition"], f"{where}.condition", nonempty=True)
        _expect_date(item["deadline"], f"{where}.deadline")
        _expect_str_list(item["evidence_ids"], f"{where}.evidence_ids")
        unknown_ev = [e for e in item["evidence_ids"] if e not in evidence_ids]
        _require(not unknown_ev, f"{where}: evidence.json 에 없는 evidence_ids {unknown_ev}")
        _expect_str_list(item["source_ids"], f"{where}.source_ids")
        unknown_src = [s for s in item["source_ids"] if s not in source_ids]
        _require(not unknown_src, f"{where}: sources.json 에 없는 source_ids {unknown_src}")
        _require(item["status"] in TRIGGER_STATUSES, f"{where}.status 는 {sorted(TRIGGER_STATUSES)} 중 하나 ({item['status']!r})")
        recheck = _expect_keys(item["recheck"], ["factors", "what"], f"{where}.recheck")
        _expect_factors(recheck["factors"], f"{where}.recheck.factors")
        _expect_str(recheck["what"], f"{where}.recheck.what", nonempty=True)
        if "legacy_ref" in item:
            _expect_str(item["legacy_ref"], f"{where}.legacy_ref", nonempty=True)
        if "note" in item:
            _expect_str(item["note"], f"{where}.note")
        if "carry" in item:
            carry = _expect_keys(item["carry"], ["ref", "checked_at", "finding"], f"{where}.carry")
            _require(isinstance(carry["ref"], str) and bool(TRIGGER_CARRY_REF_RE.match(carry["ref"])),
                     f"{where}.carry.ref 는 '<run_id>:TRG-NNN' 또는 'baseline/<id>:TRIG-NNN' 형식 ({carry['ref']!r})")
            _expect_date(carry["checked_at"], f"{where}.carry.checked_at")
            _expect_str(carry["finding"], f"{where}.carry.finding", nonempty=True)
        if item["status"] == "fired":
            _require(bool(item["evidence_ids"] or item["source_ids"]),
                     f"{where}: 발동(fired) 트리거는 발동을 보여 주는 evidence_ids 나 source_ids 가 있어야 한다")
    return items


# 2026-10-01 판단 변경 제안. 에이전트가 research 뒤 바꾸고 싶은 판단을 제안으로 쓰고, 사람이 승인 페이지에서 반영·거부한다.
# 입력 해시에 들지 않는다. 반영하면 judge(revise_judgment)를 거쳐 judgments 가 바뀐다. 거부는 사유가 필수다.
PROPOSAL_ID_RE = re.compile(r"^PRP-\d{3}$")
PROPOSAL_STATUSES = {"pending", "accepted", "rejected"}
PROPOSAL_SNAPSHOT_KEYS = ("kind", "score", "inputs", "evidence")
PROPOSAL_DIRECTION_AFTER = ("evidence_up_after", "evidence_down_after")
# 2026-10-08 규칙 v2.0(rules.md 2.9): 다시 읽었으나 바꾸지 않은 판단의 재확인. judge·propose 의 changes 에
# `{"reconfirmed": {"evidence_ids": [...]}}` 로 받고, 판단에는 `reconfirmed: [{at, by, evidence_ids}]` 로 쌓는다.
RECONFIRM_KEY = "reconfirmed"


def reconfirm_evidence_ids(value: Any, where: str = "reconfirmed") -> list[str]:
    """재확인 요청의 근거 ID(순서 유지, 중복 제거). 모양이 틀리거나 비어 있으면 거부한다. 판단 수정과 제안이 같이 쓴다."""
    _require(isinstance(value, dict) and set(value) == {"evidence_ids"},
             f"{where}: {{\"evidence_ids\": [\"EV-…\", …]}} 모양이어야 한다 ({value!r})")
    ids = value["evidence_ids"]
    _require(isinstance(ids, list) and ids and all(isinstance(e, str) and e.strip().startswith("EV-") for e in ids),
             f"{where}.evidence_ids: 다시 읽은 근거 ID(EV-…)가 하나 이상 있어야 한다 ({ids!r})")
    return list(dict.fromkeys(e.strip() for e in ids))


def validate_proposals(payload: Any, companies: dict[str, dict[str, Any]], evidence_ids: set[str],
                       run_id: str | None = None, rules: Any = None) -> list[dict[str, Any]]:
    """`rules`(규칙 payload 또는 RuleSet)를 주면 제안 대상 factor 를 규칙 기준 edit kind 로 가린다(2026-10-08 규칙 v2.0 의 ②)."""
    items = _expect_top(payload, "scorecard.proposals/1", "proposals.json", run_id)
    seen: set[str] = set()
    for idx, item in enumerate(items):
        where = f"proposals[{idx}]"
        _expect_keys(item, ["proposal_id", "company_id", "factor", "changes", "evidence_after", "reason", "evidence_ids",
                            "before", "proposed_by", "proposed_at", "status"],
                     where, optional=["decided_by", "decided_at", "decision_note", "applied", *PROPOSAL_DIRECTION_AFTER, *UNIT_KEYS])
        # 2026-10-14 규칙 v3.0: 층·사업 단위 판단을 가리키는 제안은 판단과 같은 키를 든다. 단위와 맞는지는 반영할 때 판단 검증이 본다.
        if "layer" in item:
            _require(isinstance(item["layer"], str) and bool(LAYER_ID_RE.match(item["layer"])), f"{where}.layer: 소문자 층 id ({item['layer']!r})")
        if "business" in item:
            _require(isinstance(item["business"], str) and bool(BUSINESS_ID_RE.match(item["business"])),
                     f"{where}.business: 소문자 사업 id ({item['business']!r})")
        _require(not ("layer" in item and "business" in item), f"{where}: layer 와 business 는 함께 둘 수 없다")
        # 2026-10-07: 올릴·내릴 근거 칸의 반영 뒤 문장. null(키 없음)이면 그 칸을 바꾸지 않고, 빈 배열이면 '없음'으로 바꾼다.
        for key in PROPOSAL_DIRECTION_AFTER:
            if item.get(key) is not None:
                _expect_direction_list(item[key], f"{where}.{key}")
        direction_after = any(item.get(k) is not None for k in PROPOSAL_DIRECTION_AFTER)
        pid = item["proposal_id"]
        _require(isinstance(pid, str) and bool(PROPOSAL_ID_RE.match(pid)), f"{where}: proposal_id 는 PRP-NNN 형식 ({pid!r})")
        _require(pid not in seen, f"{where}: proposal_id 중복 {pid!r}")
        seen.add(pid)
        _require(item["company_id"] in companies, f"{where}: 알 수 없는 company_id {item['company_id']!r}")
        # 2026-10-06: 근거 문장만 바꾸는 제안(changes 없음)은 ②·⑥ 을 포함한 모든 항목이 대상이다.
        # 2026-10-08: 재확인만 하는 제안(changes 가 reconfirmed 하나)도 모든 항목이 대상이다.
        editable = (judgment_edit_kind(rules, item["factor"]) is not None if rules is not None
                    else item["factor"] in JUDGMENT_EDIT_KIND)
        _require(editable or item["factor"] == SUMMARY_FACTOR
                 or (item["factor"] in FACTOR_IDS and not (set(item["changes"] or {}) - {RECONFIRM_KEY})),
                 f"{where}: {item['factor']!r} 는 제안 대상 factor 가 아니다")
        _require(isinstance(item["changes"], dict), f"{where}.changes 는 object")
        if RECONFIRM_KEY in item["changes"]:
            # 근거 ID 는 장부에 있어야 한다. 확정 여부는 반영할 때 교차 참조(validate_cross_refs)가 본다.
            ids = reconfirm_evidence_ids(item["changes"][RECONFIRM_KEY], f"{where}.changes.{RECONFIRM_KEY}")
            unknown = [e for e in ids if e not in evidence_ids]
            _require(not unknown, f"{where}: 재확인 근거 {unknown} 가 evidence.json 에 없음")
            _require(item["factor"] != SUMMARY_FACTOR, f"{where}: 기업 요약은 재확인하지 않는다")
        after = item["evidence_after"]
        if item["factor"] == SUMMARY_FACTOR:
            _require(not item["changes"] and isinstance(after, list) and len(after) == 1,
                     f"{where}: 기업 요약 제안은 changes 없이 evidence_after 에 요약 문장 하나만 둔다")
        _require(after is None or (isinstance(after, list) and bool(after) and all(isinstance(s, str) and s.strip() for s in after)),
                 f"{where}.evidence_after 는 null 이거나 비어 있지 않은 문장 목록")
        _require(bool(item["changes"]) or after is not None or direction_after,
                 f"{where}: 바꿀 값(changes)이나 근거 문장(evidence_after·evidence_up_after·evidence_down_after)이 있어야 한다")
        _require(not (item["factor"] == SUMMARY_FACTOR and direction_after), f"{where}: 기업 요약 제안에는 올릴·내릴 근거 칸이 없다")
        _expect_str(item["reason"], f"{where}.reason", nonempty=True)
        _expect_str_list(item["evidence_ids"], f"{where}.evidence_ids")
        unknown = [e for e in item["evidence_ids"] if e not in evidence_ids]
        _require(not unknown, f"{where}: evidence.json 에 없는 evidence_ids {unknown}")
        # 2026-10-14 규칙 v3.0: 아직 없는 층·사업 판단을 새로 만드는 제안은 before 가 null 이다.
        if item["before"] is None:
            _require("layer" in item or "business" in item, f"{where}.before: 판단을 새로 만드는 제안(before null)은 층·사업 판단에만 있다")
            _require(not (set(item["changes"] or {}) & {RECONFIRM_KEY}), f"{where}: 아직 없는 판단은 재확인하지 않는다")
        else:
            _expect_keys(item["before"], list(PROPOSAL_SNAPSHOT_KEYS), f"{where}.before",
                         optional=[*JUDGMENT_DIRECTION_FIELDS, RECONFIRM_KEY])
        _expect_str(item["proposed_by"], f"{where}.proposed_by", nonempty=True)
        _expect_date(item["proposed_at"], f"{where}.proposed_at")
        status = item["status"]
        _require(status in PROPOSAL_STATUSES, f"{where}.status 는 {sorted(PROPOSAL_STATUSES)} 중 하나 ({status!r})")
        if status != "pending":
            _expect_str(item.get("decided_by"), f"{where}.decided_by", nonempty=True)
            _expect_date(item.get("decided_at"), f"{where}.decided_at")
        if status == "rejected":
            _expect_str(item.get("decision_note"), f"{where}.decision_note(거부 사유)", nonempty=True)
        if "decision_note" in item:
            _expect_str(item["decision_note"], f"{where}.decision_note", allow_none=True)
        if "applied" in item:
            # 반영 때 저장한 반영 전·후 값(번복용). 반영된 제안에만 있다.
            _require(status == "accepted", f"{where}.applied 는 반영된 제안에만 있다")
            _expect_keys(item["applied"], ["previous", "after"], f"{where}.applied")
            _expect_keys(item["applied"]["after"], list(PROPOSAL_SNAPSHOT_KEYS), f"{where}.applied.after",
                         optional=[*JUDGMENT_DIRECTION_FIELDS, RECONFIRM_KEY])
    return items


def validate_cross_refs(observations: list[dict[str, Any]], judgments: list[dict[str, Any]],
                        evidence: list[dict[str, Any]] | None, sources: list[dict[str, Any]]) -> None:
    """관측·판단·근거가 가리키는 출처와 근거가 장부에 실재하는지. 새 판단은 확정 근거만 인용한다."""
    source_ids = {s["source_id"] for s in sources}
    missing_obs = sorted({o["source_id"] for o in observations if o["source_id"] not in source_ids})
    _require(not missing_obs, f"교차 참조: observations 의 source_id {missing_obs} 가 sources.json 에 없음")
    missing_jud = sorted({s for j in judgments for s in (j.get("source_ids") or []) if s not in source_ids})
    _require(not missing_jud, f"교차 참조: judgments 의 source_ids {missing_jud} 가 sources.json 에 없음")
    ev_status = {e["evidence_id"]: e.get("status", "candidate") for e in (evidence or [])}
    missing_ev_src = sorted({e["source_id"] for e in (evidence or []) if e["source_id"] not in source_ids})
    _require(not missing_ev_src, f"교차 참조: evidence 의 source_id {missing_ev_src} 가 sources.json 에 없음")
    for j in judgments:
        cited = j.get("evidence_ids") or []
        unknown = [e for e in cited if e not in ev_status]
        _require(not unknown, f"교차 참조: {j['judgment_id']} 의 evidence_ids {unknown} 가 evidence.json 에 없음")
        if j["status"] == "new":
            unconfirmed = [e for e in cited if ev_status[e] != "confirmed"]
            _require(not unconfirmed,
                     f"교차 참조: 새 판단 {j['judgment_id']} 가 확정되지 않은 근거 {unconfirmed} 를 인용 — confirmed 근거만 인용한다")
        # 2026-10-08 규칙 v2.0: 재확인 기록이 가리키는 근거도 장부에 있고 확정된 것이어야 한다(다시 읽었다는 근거).
        reread = [e for r in (j.get("reconfirmed") or []) for e in r["evidence_ids"]]
        missing = [e for e in reread if e not in ev_status]
        _require(not missing, f"교차 참조: {j['judgment_id']} 의 reconfirmed 근거 {missing} 가 evidence.json 에 없음")
        unconfirmed = [e for e in reread if ev_status[e] != "confirmed"]
        _require(not unconfirmed, f"교차 참조: {j['judgment_id']} 의 reconfirmed 가 확정되지 않은 근거 {unconfirmed} 를 가리킴")
        # 2026-10-12 규칙 v2.1 ①: AI 수익화 판정 재료의 근거 두 목록도 장부에 있고, 새 판단이면 확정된 것이어야 한다.
        inputs = j.get("inputs") or {}
        mon = [e for key in LOCKIN_MONETIZATION_EVIDENCE_KEYS for e in (inputs.get(key) or [])]
        missing = [e for e in mon if e not in ev_status]
        _require(not missing, f"교차 참조: {j['judgment_id']} 의 AI 수익화 근거 {missing} 가 evidence.json 에 없음")
        if j["status"] == "new":
            unconfirmed = [e for e in mon if ev_status[e] != "confirmed"]
            _require(not unconfirmed, f"교차 참조: 새 판단 {j['judgment_id']} 의 AI 수익화 근거 {unconfirmed} 가 확정되지 않았다")
        # 2026-10-12 규칙 v2.1 ④: AI 무관 매출 몫과 보유표 칸의 근거도 같은 조건이다.
        share_ev = list(inputs.get("non_ai_share_evidence") or []) + [
            e for ids in (inputs.get("layer_evidence") or {}).values() for e in ids]
        missing = [e for e in share_ev if e not in ev_status]
        _require(not missing, f"교차 참조: {j['judgment_id']} 의 AI 무관 매출 몫·보유표 근거 {missing} 가 evidence.json 에 없음")
        if j["status"] == "new":
            unconfirmed = [e for e in share_ev if ev_status[e] != "confirmed"]
            _require(not unconfirmed, f"교차 참조: 새 판단 {j['judgment_id']} 의 AI 무관 매출 몫·보유표 근거 {unconfirmed} 가 확정되지 않았다")
        # 2026-10-14 규칙 v3.0: 보유표 칸·매출 줄·규격·가속도·동맹 관계·적대 전선마다 단 근거도 같은 조건이다.
        if j.get("kind") in V3_JUDGMENT_KINDS:
            nested = v3_input_evidence_ids(j["kind"], inputs)
            missing = sorted({e for e in nested if e not in ev_status})
            _require(not missing, f"교차 참조: {j['judgment_id']} 의 판정 재료 근거 {missing} 가 evidence.json 에 없음")
            if j["status"] == "new":
                unconfirmed = sorted({e for e in nested if ev_status[e] != "confirmed"})
                _require(not unconfirmed, f"교차 참조: 새 판단 {j['judgment_id']} 의 판정 재료 근거 {unconfirmed} 가 확정되지 않았다")


# ------------------------------------------------------------------ run / approval

def validate_run(payload: Any, slug: str | None = None) -> dict[str, Any]:
    _expect_keys(
        payload,
        ["schema", "run_id", "report_type", "title", "as_of", "rule_version", "baseline_id", "companies", "decisions", "created_at", "purpose", "assumptions"],
        "run.json",
        optional=["price_as_of", "info_cutoff", "reference_companies", "rule_hash", "note", "sources_file", "continued_from",
                  "display_names", "change_type", "refreshed_at", "update_scope"],
    )
    _require(payload["schema"] == "scorecard.run/1", "run.json: schema 불일치")
    # 2026-10-12: 그 실행에서만 쓰는 표시 이름 {company_id: 이름}. 실행 대상 기업만 받는다(engine.companies_for_run).
    # 2026-10-12(TODO 9): history.csv 의 변경 사유. 넣을 길이 없어 늘 baseline-recompute 로 찍혔다. 규칙 5절의 원인 구분과 맞춘다.
    if "change_type" in payload:
        _require(payload["change_type"] in RUN_CHANGE_TYPES,
                 f"run.json: change_type 은 {sorted(RUN_CHANGE_TYPES)} 중 하나 ({payload['change_type']!r})")
    if "display_names" in payload:
        names = payload["display_names"]
        _require(isinstance(names, dict) and all(isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in names.items()),
                 "run.json: display_names 는 {company_id: 비어 있지 않은 이름}")
        _require(set(names) <= set(payload["companies"]), f"run.json: display_names 에 실행 대상이 아닌 기업 {sorted(set(names) - set(payload['companies']))}")
    _require(payload["report_type"] == "ai_scorecard", "run.json: report_type 은 ai_scorecard")
    if slug is not None:
        _require(payload["run_id"] == slug, f"run.json: run_id {payload['run_id']!r} != slug {slug!r}")
    _expect_date(payload["as_of"], "run.json.as_of")
    _expect_date(payload.get("price_as_of"), "run.json.price_as_of", allow_none=True)
    _expect_date(payload.get("info_cutoff"), "run.json.info_cutoff", allow_none=True)
    _expect_date(payload["created_at"], "run.json.created_at")
    _require(isinstance(payload["companies"], list) and payload["companies"], "run.json: companies 비어 있음")
    _require(isinstance(payload["assumptions"], list), "run.json: assumptions 는 배열")
    for idx, d in enumerate(payload["decisions"]):
        _expect_keys(d, ["id", "choice", "rationale", "decided_by", "decided_at"], f"run.decisions[{idx}]")
        _require(isinstance(d["rationale"], str) and d["rationale"].strip(), f"run.decisions[{idx}]: rationale 필요")
        _expect_date(d["decided_at"], f"run.decisions[{idx}].decided_at")
    if "continued_from" in payload:
        _validate_continued_from(payload["continued_from"], payload["companies"])
    # 2026-10-22 규칙 v3.1(rules.md 2.9): 회사별 마지막 전체 갱신일. 판단 나이 상한과 리포트의 반영 기준일이 읽는다.
    if "refreshed_at" in payload:
        ref = payload["refreshed_at"]
        _require(isinstance(ref, dict) and set(ref) == set(payload["companies"]),
                 f"run.json: refreshed_at 은 실행 대상 기업마다 날짜 하나 ({sorted(ref) if isinstance(ref, dict) else ref!r})")
        for cid, day in ref.items():
            _expect_date(day, f"run.json.refreshed_at.{cid}")
            _require(day <= payload["as_of"], f"run.json.refreshed_at.{cid}: 기준일 {payload['as_of']} 뒤일 수 없다 ({day})")
    updated = (payload.get("continued_from") or {}).get("updated_companies")
    _require(bool(updated) == ("update_scope" in payload),
             "run.json: 실적 반영 실행은 continued_from.updated_companies 와 update_scope 를 함께 둔다")
    if "update_scope" in payload:
        _validate_update_scope(payload["update_scope"], payload["companies"])
    return payload


def _validate_update_scope(value: Any, companies: list[str]) -> None:
    """2026-10-22 규칙 v3.1: 실적 반영 실행의 범위 선언. 사유와, 리뷰가 범위에 더한 (회사, 항목) 목록이다."""
    where = "run.update_scope"
    _expect_keys(value, ["reason", "extra"], where)
    _require(isinstance(value["reason"], str) and value["reason"].strip(), f"{where}.reason: 어떤 실적을 반영하는지 적는다")
    _require(isinstance(value["extra"], list), f"{where}.extra: 배열 필요")
    seen: set[tuple[str, str]] = set()
    for idx, item in enumerate(value["extra"]):
        at = f"{where}.extra[{idx}]"
        _expect_keys(item, ["company_id", "factor", "reason", "declared_at"], at)
        _require(item["company_id"] in companies, f"{at}.company_id: 실행 대상이 아닌 기업 {item['company_id']!r}")
        _require(item["factor"] in FACTOR_IDS, f"{at}.factor: {FACTOR_IDS} 중 하나 ({item['factor']!r})")
        _require(isinstance(item["reason"], str) and item["reason"].strip(), f"{at}.reason: 범위에 넣는 이유가 필요하다")
        _expect_date(item["declared_at"], f"{at}.declared_at")
        key = (item["company_id"], item["factor"])
        _require(key not in seen, f"{at}: ({key[0]}, {key[1]}) 를 두 번 선언했다")
        seen.add(key)


def _validate_continued_from(value: Any, companies: list[str]) -> None:
    """2026-09-21 ADD-03. 이어받기는 어느 실행에서 무엇을 가져왔는지 run 수준에만 적는다.

    항목(판단·관측)에는 아무 표시도 찍지 않는다. `status: carried` 는 **기준선 승계**라는 뜻으로
    이미 점유돼 있고, 그것을 재작성하면 기존 기업의 factor 상태와 경고가 바뀐다.
    """
    where = "run.continued_from"
    _expect_keys(value, ["run_id", "as_of", "rule_hash", "hashes", "results_hash", "approval_id", "added_companies"], where,
                 optional=["updated_companies"])
    _require(isinstance(value["run_id"], str) and bool(ID_RE.match(value["run_id"])), f"{where}.run_id: 실행 slug 필요")
    _expect_date(value["as_of"], f"{where}.as_of")
    _expect_sha(value["rule_hash"], f"{where}.rule_hash")
    _expect_keys(value["hashes"], ["run", "observations", "judgments", "sources"], f"{where}.hashes")
    for key, digest in value["hashes"].items():
        _expect_sha(digest, f"{where}.hashes.{key}")
    _expect_sha(value["results_hash"], f"{where}.results_hash", allow_none=True)
    _require(value["approval_id"] is None or (isinstance(value["approval_id"], str) and value["approval_id"].strip()),
             f"{where}.approval_id: 문자열이거나 null")
    _require(isinstance(value["added_companies"], list), f"{where}.added_companies: 배열 필요")
    outside = [c for c in value["added_companies"] if c not in companies]
    _require(not outside, f"{where}.added_companies: run.companies 에 없는 기업 {outside}")
    # 2026-10-22 규칙 v3.1: 실적 반영 실행의 갱신 회사. 기업 추가와 한 실행에 섞지 않는다.
    if "updated_companies" in value:
        updated = value["updated_companies"]
        _require(isinstance(updated, list) and updated and all(isinstance(c, str) for c in updated),
                 f"{where}.updated_companies: 비어 있지 않은 기업 ID 배열")
        outside = [c for c in updated if c not in companies]
        _require(not outside, f"{where}.updated_companies: run.companies 에 없는 기업 {outside}")
        _require(len(set(updated)) == len(updated), f"{where}.updated_companies: 중복 기업")
        _require(not value["added_companies"], f"{where}: 기업 추가(added_companies)와 실적 반영(updated_companies)을 한 실행에 섞지 않는다")


def _expect_sha(value: Any, where: str, allow_none: bool = False) -> None:
    if value is None and allow_none:
        return
    _require(isinstance(value, str) and bool(SHA256_RE.match(value)), f"{where}: sha256 16진 64자 필요 ({value!r})")


def validate_approval(payload: Any, run_id: str | None = None) -> dict[str, Any]:
    _expect_keys(payload, ["schema", "run_id", "approval_id", "approved_by", "approved_at", "hashes"], "approval.json", optional=["note", "approved_via"])
    _require(payload["schema"] == "scorecard.approval/1", "approval.json: schema 불일치")
    if run_id is not None:
        _require(payload["run_id"] == run_id, "approval.json: run_id 불일치")
    _require(isinstance(payload["approved_by"], str) and payload["approved_by"].strip(),
             f"approval.json: approved_by 는 비어 있지 않은 문자열이어야 함 ({payload['approved_by']!r})")
    _expect_date(payload["approved_at"], "approval.json.approved_at")
    # 2026-09-30 레인 F: 승인 경로는 선택 키다. 기존 두 실행의 승인에는 없다.
    if "approved_via" in payload:
        _require(payload["approved_via"] in APPROVAL_VIA, f"approval.json.approved_via 는 {list(APPROVAL_VIA)} 중 하나 ({payload['approved_via']!r})")
    # 2026-09-30 레인 E: sources·evidence·triggers 는 선택이다. 기존 두 실행의 승인은 6키만 담는다.
    # 대조 규칙은 `stages.approval_mismatches` 한 곳에 있다.
    _expect_keys(payload["hashes"], APPROVAL_REQUIRED_HASHES, "approval.hashes", optional=APPROVAL_OPTIONAL_HASHES)
    for key, digest in payload["hashes"].items():
        _require(isinstance(digest, str), f"approval.hashes.{key}: 문자열 필요 ({digest!r})")
    # 2026-10-01 레인 N(V2-3): approval_id 는 실행·결과·초안 해시에서 정해진다. 손으로 쓴 임의 값은 승인이 아니다.
    expected = approval_id_for(payload["run_id"], payload["hashes"])
    _require(payload["approval_id"] == expected,
             f"approval.json: approval_id {payload['approval_id']!r} 가 실행·결과·초안 해시로 다시 계산한 값 {expected!r} 와 다름")
    return payload


def approval_id_for(run_id: str, hashes: dict[str, str]) -> str:
    """승인 id. `stages.approve` 가 만들고 `validate_approval` 이 다시 계산해 대조한다. **계산은 여기 한 곳이다.**"""
    return sha256_text(f"{run_id}:{hashes['results']}:{hashes['draft']}")[:16]


APPROVAL_REQUIRED_HASHES = ["rules", "observations", "judgments", "run", "results", "draft"]
APPROVAL_OPTIONAL_HASHES = ["sources", "evidence", "triggers"]
APPROVAL_VIA = ("browser", "terminal")

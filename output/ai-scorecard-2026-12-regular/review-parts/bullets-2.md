---
reviewer_agent: evidence-editor
session: bullets-2-regular-2026-12
reviewed_at: 2026-12-23
---
검토자: evidence-editor
결과: needs_fix

## 요약
microsoft, amazon, oracle, alibaba, tsmc 의 올릴·내릴 근거 906줄과 근거 발췌를 모두 읽었다. 원문이나 발췌와 다르게 적은 문장이 8건이고 점수·순위를 바꾸는 발견은 없다. 방향 배치, 발췌 보강, 표기 문제는 「다음 실행 과제」에 모았다.
아래 줄 번호는 `.agents/plans/regular-2026-12/work/notes/lines/<회사>.md` 의 줄 번호다.

## 발견 (needs_fix)

점수를 바꾸는 발견은 없다.

점수를 바꾸지 않는 발견은 다음 8건이다. 모두 근거 줄의 문장을 고치는 것이고 판단 입력은 그대로다.

1. microsoft F2 outside U2 (128줄)
   - 지금 문장 "이 사업은 대화형 AI 솔루션의 개발·배치·운영도 돕는다. [EV-microsoft-083]"
   - 이유. EV-microsoft-083 은 "Enterprise and partner services" 설명이다. 앞줄의 Microsoft Frontier Co. 를 "이 사업"으로 받으면 다른 사업의 사실이 된다.
   - 고칠 문장 "Microsoft 의 Enterprise and partner services 는 고객의 서버·데스크톱 솔루션과 대화형 AI 솔루션의 개발·배치·관리를 돕는다. [EV-microsoft-083]"

2. microsoft F9 D2 (109줄)
   - 지금 문장 "최근 1년 잉여현금흐름은 회계연도 2025 $71.6B 에서 회계연도 2026 $67.0B 로 줄었고, 설비투자는 $64.6B 에서 $115.9B 로 늘었다. [EV-microsoft-020]"
   - 이유. 비교하는 것은 2026-06 에 끝난 회계연도와 그 전 해다. 최근 1년(2026-09 까지)이 아니다. 71.6 과 67.0 은 계산값이다.
   - 고칠 문장 "잉여현금흐름은 회계연도 2025 $71.6B 에서 회계연도 2026 $67.0B 로 줄었고(계산), 설비투자는 $64.6B 에서 $115.9B 로 늘었다. [EV-microsoft-020]"

3. amazon F7 D10 (76줄), 같은 문장이 amazon.F7 판정 칸에도 있다
   - 지금 문장 "Anthropic 은 2026-11-20 상장의 공모와 동시 사모로 총 약 $119.5B 를 모았다. [EV-anthropic-240]"
   - 이유. 원문의 총 수입은 매도 주주가 판 주식의 대금을 포함한다. Anthropic 이 모은 돈이 아니다.
   - 고칠 문장 "Anthropic 의 2026-11 상장 공모와 동시 사모의 총 수입은 매도 주주 몫을 포함해 약 $119.5B 다. [EV-anthropic-240]" Anthropic 이 받은 금액을 쓰려면 EV-anthropic-242 의 순 수입으로 바꾼다. alphabet.F7 판단에도 119.5 가 있으므로 같은 표현을 함께 고친다. amazon ⑦ 은 조달 의존 작음·돌아옴 −4 그대로다(`score.py amazon F7 --path`).

4. amazon F9 U2 (97줄)
   - 지금 문장 "2026-09-30 무담보 리볼빙 $20.0B 는 인출 잔액이 없고, 2026-10 새 $15.0B 무담보 리볼빙으로 바뀌었다. [EV-amazon-117]"
   - 이유. 10-Q 원문은 $15.0B 시설과 $5.0B 364일 시설을 각각 새 것으로 바꿨다고 적는다. $20.0B 가 $15.0B 로 줄어든 것처럼 읽힌다.
   - 고칠 문장 "2026-09-30 무담보 리볼빙 $20.0B 는 인출 잔액이 없고, 2026-10 에 $15.0B 시설과 $5.0B 364일 시설을 각각 새 시설로 바꿨다. [EV-amazon-117]"
   - 발췌에 더할 문장 "In October 2026, we replaced the 2025 Short-Term Credit Agreement with a new $5.0 billion unsecured 364-day revolving credit facility"
   - 게이트 3 의 완충(확정 미인출 여신 $20.0B)은 바뀌지 않아 ⑨ −8 그대로다.

5. oracle F5 D5 (39줄)
   - 지금 문장 "... Google·Meta 등과 신규 클라우드 인프라 계약 $42B 를 맺었고, Google 은 OCI 에서 GPU 클러스터를 빌린다. [EV-oracle-077, EV-oracle-096, EV-oracle-105]"
   - 이유. 원문은 "Google will also rent GPU clusters from OCI" 로 앞으로의 일이다.
   - 고칠 문장 "Oracle 은 2027 회계연도 2분기에 Google·Meta 등과 신규 클라우드 인프라 계약 $42B 를 맺었고, Google 이 OCI 의 GPU 클러스터도 빌릴 것이라고 밝혔다. [EV-oracle-077, EV-oracle-096, EV-oracle-105]" oracle.F5 판정 칸의 "빌린다고 밝혔다"도 같이 고친다. 계약이 맺어진 것은 그대로라 전선 읽기와 ⑤ 9점은 바뀌지 않는다.

6. oracle F5 U7 (32줄)
   - 지금 문장 "Stargate 부지 대부분의 하드웨어는 Oracle 이 소유한다. [EV-openai-078]"
   - 이유. 발췌는 Epoch AI 가 2025년 발표를 바탕으로 정리한 "will own" 이고 근거 메모도 계약서로 확인된 것이 아니라고 적는다. 추정을 확인된 현재 사실로 적었다.
   - 고칠 문장 "Epoch AI 는 2025년 발표를 바탕으로, SoftBank 가 맡는 Milam County·Ohio 부지를 뺀 Stargate 부지의 하드웨어를 Oracle 이 소유할 것으로 정리했다(2차 자료). [EV-openai-078]" oracle.F5 판정의 "Stargate 부지 대부분의 하드웨어를 Oracle 이 소유해"에도 "(Epoch AI 정리, 2차)"를 붙인다. OpenAI 상업 동맹은 공동 구축·운영 발표가 따로 받쳐 점수에 닿지 않는다.

7. alibaba F1 quick_commerce D1 (alibaba.md 178줄)
   - 지금 문장 "회계 2026년(2025-04-01~2026-03-31) 매출원가율 상승은 즉시배송 확장이 이끌었다고 회사가 적는다. [EV-alibaba-067]"
   - 이유. 원문은 주식보상 제외 원가율 59.8%→60.0% 의 원인으로 즉시배송 확장과 클라우드·기술 사업 성장을 함께 들고, 일부는 상쇄됐다고 적는다. 원인 하나를 빠뜨렸다.
   - 고칠 문장 "회계 2026년 주식보상비용을 뺀 매출원가율은 59.8% 에서 60.0% 로 올랐고, 회사는 즉시배송 확장과 클라우드·기술 사업 성장을 주된 원인으로 든다. [EV-alibaba-067]"

8. tsmc F5 U6 (tsmc.md, "VIS 는 ... 전문 파운드리" 줄)
   - 지금 문장 "VIS 는 TSMC 가 대만 경제부 등과 세운 전문 파운드리이고 ... [EV-tsmc-131]"
   - 이유. 발췌는 1994년 설립 때 VIS 가 DRAM 제조사였고 2004년에 전문 파운드리가 됐다고 적는다.
   - 고칠 문장 "VIS 는 TSMC 가 대만 경제부 등과 1994년 DRAM 제조사로 세워 2004년 전문 파운드리가 된 회사이고, SSMC 는 TSMC 가 Philips·EDB 와 세운 싱가포르 파운드리 합작법인이다. [EV-tsmc-131]"
   - 같은 줄의 "GUC 는 SoC 설계 서비스 회사, Xintec 은 웨이퍼 레벨 패키징 회사다"는 발췌에 없다. 두 회사 설명 문장을 20-F Item 4 에서 확인해 발췌에 더한 뒤 고친 문장 뒤에 남기고, 확인하지 못하면 뺀다.

## 본 범위
- 읽은 근거 줄은 microsoft 223, amazon 173, oracle 167, alibaba 155, tsmc 188 로 모두 906줄이고 각 파일의 발췌를 함께 읽었다.
- 코드 점검에서 일치로 나온 발췌의 글자 대조는 다시 하지 않았다. 발견 후보만 저장된 원문과 대조했다.
- 다른 기업의 점수를 근거로 인용한 줄, 매수·매도 지시, 수익 보장 표현, 규칙 버전·작업 번호는 보지 못했다.
- 점수 영향은 `work/score.py <회사> <항목> --path` 로 amazon F7·F9, tsmc F7, oracle F1·F5, microsoft F2 를 확인했다.

## 체크리스트 (맡은 번호와 결과·근거)
맡은 Q 번호는 없다. 이 영역은 근거 줄과 발췌의 대응만 본다.

## 다음 실행 과제

### 발췌가 문장을 다 받치지 않는 줄 (원문에는 있다)
- microsoft F1 m365 U10, F4 U1. 2026년 7~9월 값은 EV-microsoft-065 발췌에 없다. EV-microsoft-109 표지를 더하고 발췌에 "Azure $33,165 … Microsoft 365 cloud 27,778 … Total $92,279"(2025년 열 22,384·23,694·77,673)를 넣는다. F8 D1 의 10.8% 분모 92,279 도 같은 표다.
- microsoft F1 windows U3, productivity_server_licensing U2. EV-microsoft-141 발췌에 "personal computer operating systems, productivity software suites, security software, server operating systems and relational database management systems" 를 더한다.
- microsoft F8 U5, oracle F8 D5, oracle F1 oci D1. EV-microsoft-133 발췌에 Oracle 이 없다. "Oracle confirmed on Monday during its quarterly earnings conference call that Microsoft had wound down a large contract to use Oracle's cloud." 를 더하고, 줄에는 "Oracle 과의"와 "(보도)"를 넣는다.
- amazon F4 U1·D1, F8 U5, F1 online_store·third_party·physical. EV-amazon-127 발췌에 Online stores $68,470·Physical stores 5,710·Third-party seller services 46,492(2026년 3분기 열) 줄을 더한다.
- amazon F7 U1, F1 aws U1. EV-amazon-110 발췌에 "For contracts with original terms that exceed one year," 를 더한다.
- amazon F7 U3, F8 U1·U2·D1. 분모 $797,455M 을 받치는 근거 표지를 더한다.
- amazon F1 third_party D4. EV-amazon-137 발췌에 GMV "119,145 92,013" 을 더한다.
- oracle F1 cloud_applications D2, F3 data_platform D1, F1 hardware D3, F3 outside D2. EV-oracle-024 발췌에 "Microsoft Corporation, Salesforce, Inc. and SAP SE, as well as other companies like Hewlett-Packard Enterprise and Workday, Inc." 를 더한다.
- oracle F7·F9 의 선수금 $6.5B·$6.8B 줄. EV-oracle-099 발췌에 "Related refundable prepayments of $6.5 billion and $6.8 billion are included in other current liabilities and other non-current liabilities" 를 더한다.
- oracle F8 D2. EV-oracle-101 발췌에 "Total $62,196" 을 더한다.
- tsmc F5 U5·D4. EV-tsmc-130 발췌에 "In May 2026, the Company disposed of 152,000 thousand common shares of VIS, resulting in a decrease in the Company's shareholding to 19% and the loss of significant influence over VIS." 를 더한다.
- tsmc F4 U1·D1, F3 foundry D2, F8 U11, F9 U5. 분모·기간 재료의 근거 표지(EV-tsmc-133·076·137)를 더하고 계산값에 "(계산)"을 붙인다. F8 U5 의 공정·패키징 목록은 EV-tsmc-146 발췌에 문장을 더한다.
- alibaba F8 U4. 분모인 최근 1년 매출을 받치는 표지가 없다. F8 D4 의 "중국 밖의 중국 기업에도 적용" 문장과 D11 의 "상원 통과"는 제목에만 있어 발췌에 더한다. F2 user_platform D1 의 "다른 회사가 채택한 규격이 아니다"는 EV-alibaba-033 에 없는 추론이라 "(추론)"을 붙이거나 지운다.
- oracle F5 D7 의 VA 계약·하원(EV-oracle-095), F2 application U4 의 회계·은행·구독 관리(EV-oracle-071). 저장된 원문에서 글자를 확인하지 못했다(미확인). 원문을 다시 받아 발췌에 더한다.

### 방향 칸이 아닌 판정 칸에 둘 줄
- microsoft F3 cloud D6, application D11(자체 MAI 모델), application D3, F1 dynamics U1, search D3·D4(정의 문장), F3 data_platform D2(선수 매출. 같은 사실이 F1 에서는 올릴 근거다).
- oracle F1 software D1. 지원 요금 인상률 10%→15% 는 그 사실만 보면 올리는 쪽이다. "인상 뒤 라이선스·지원 매출이 줄었다"를 내릴 근거로 두고 인상 사실은 판정 칸에 둔다. F5 D8(지분 출자 미확인), F7 D7·D10·D11, F3 cloud D1, "AI 추가 비용 없이"가 U 와 D 로 갈린 F2·F3·F1 줄.
- amazon F2 cloud D1(1년 배수 임계 판정), F9 U5(협의 중인 매각 후 임차).
- alibaba F5 D10("전선으로 세지 않는다"), F9 D6·D7(공시 간편법·여신 값의 유무), F3 user U5("가속도 지표로 쓰지 않는다"), F7 U1·U2(방향 없는 매출 구성).
- tsmc F5 D2·D3(동맹으로 세지 않는다는 결론), F9 D3(정부 보조금), F2 foundry D7, F1 hpc D4(오른 값과 내린 값이 한 줄).
- 다섯 회사의 F4 D1. "AI 수요로 세어 AI 무관 몫에서 빠진다"는 분류 결론이다.

### 시점·표기
- tsmc F7 U3 에 "2026년 7월 실적 통화에서"를 넣는다. 2026-11 Anthropic 지분 매입 앞의 발언이다(⑦ 0 그대로).
- tsmc F5 D10. ITC 조사가 2026-08-06 끝난 뒤이므로 "텍사스 소송은 ITC 조사 동안 멈췄다"로 쓰고 이후 상태는 판정 칸에 미확인으로 둔다.
- oracle F8 D3("두 몫을 더한"), D12(주어 없음), F7 D16("자기 영업이익으로 낼 수 있는"은 발췌에 없는 추론), F4 U3(주문을 받는 계획을 현재형으로 적음), F4 D1("(계산)" 없음), F3 cloud D5(2026년 2분기 점유율. 3분기 값 EV-amazon-148 이 있다).
- amazon F5 U12("확정 근거에 없다"는 내부 장부 표현), F1 subscriptions U2("기준일 현재"는 확인한 날 2026-10-08 로), F9 U5 의 "되빌리는"은 발췌에 없어 문장을 더한다.
- alibaba F4 U1·D2, F5 U7(2차 보도 표기). tsmc F4·F9 의 계산값 "(계산)".
- microsoft F8 U3 의 분기 매출 분모, F9 U2 "(계산)", F3 application U4 의 "GitHub 유료 좌석 포함"(EV-microsoft-113 발췌에 "The number of Microsoft 365 commercial seats and GitHub cloud seats" 문장을 더한다).
- EV-microsoft-003, EV-tsmc-004 의 메모가 제목만 보고 판정했다고 적는다. 본문을 다시 확인해 메모를 고친다.

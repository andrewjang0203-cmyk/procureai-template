# ProcureAI v5 - 구매 업무 일지 템플릿

ProcureAI v5 프레임워크 + CPSM Category Management 기반 
구매/조달(Procurement) 업무 관리 템플릿입니다.

## 아키텍처

```
Gmail (히타치 포워딩)
  → mail_processor_v2.py (자동 분석)
    → Notion 업무 노트 페이지 (블록 저장)
      → 구매 업무 일지 #1, #2, #3 ...
```

## 사용 방법

1. 히타치 이메일을 Gmail로 포워딩
2. `python3 mail_processor_v2.py` 실행
3. Notion에 자동 분류/저장

## 템플릿 구조

```
📋 구매 업무 일지
Step | Category | Priority | From | Date | Status
────┼──────────┼──────────┼──────┼──────┼──────
1.요청접수 | 5DG-Recruit | Critical | Se Do Jang | 2026-06-08 | Open

📋 Executive Summary
▸ Objective, Background, Strategy

🔍 CPSM Risk Assessment
[SCM] Budget, Market
[OPS] Timeline, Risk

✅ Action Plan
[P1] Priority actions
[P2] Secondary actions
[P3] Follow-ups
```

## Category Codes (MDF/Dess)

| Code | Name | Description |
|------|------|-------------|
| 5DG | Recruitment | 채용/헤드헌팅 |
| 5DC | Consulting | 경영/전략/기술 컨설팅 |
| 5DI | Security | 보안/안전 서비스 |
| 5DD | Legal | 법무/컴플라이언스 |
| 5DE | Finance | 재무/회계/감사 |

## Pipeline

1️⃣ 요청접수 → 2️⃣ 시장조사 → 3️⃣ 평가기준설계 → 4️⃣ RFP발송 → 5️⃣ 업체평가 → 6️⃣ 협상 → 7️⃣ 계약Annex → 8️⃣ 완료

## CPSM Framework 적용

- SCM Perspective: Cost, Supply Market, Contract, Risk
- OPS Perspective: Timeline, Resource, SLA, Compliance

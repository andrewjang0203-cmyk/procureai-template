# ProcureAI v5 - 구매 업무 일지 템플릿

ProcureAI v5 프레임워크 + CPSM Category Management 기반 
구매/조달(Procurement) 업무 관리 템플릿입니다.

## 아키텍처

```
Gmail (@hitachienergy.com 이메일, 09:00부터 1시간마다 체크)
  → CPSM 분석 (mail_processor_v2.py 또는 hitachi-cpsm-sync 스킬)
    → Notion "구매 업무 일지" DB (행 단위 저장)
      → Step / Category / Priority / From / Date / Status
      → Executive Summary / CPSM Risk Assessment / Action Plan
```

새로 들어온 메일만 처리하도록 Gmail 라벨 `ProcureAI/Processed`로 처리 완료
여부를 추적합니다 (재실행해도 중복 생성되지 않음).

## 사용 방법 (택1)

### 방법 A — Claude Code Trigger (권장, 별도 자격증명 불필요)

이미 Gmail / Notion 커넥터가 연결된 Claude Code 계정이라면, 매시간 정각에
[`.claude/skills/hitachi-cpsm-sync/SKILL.md`](.claude/skills/hitachi-cpsm-sync/SKILL.md)
스킬을 실행하는 **Trigger(예약 세션)** 를 만들면 됩니다.

1. Claude Code 웹 UI → 이 저장소 → **Triggers** → **New trigger**
2. Schedule: 매일 09:00부터 1시간마다 (예: cron `0 9-18 * * *`, 시간대 Asia/Seoul → 9시~18시 매시 정각, 필요시 종료 시각 조정)
3. Prompt: `/hitachi-cpsm-sync` 실행 (또는 SKILL.md 내용을 그대로 프롬프트로 사용)
4. 새 메일이 없으면 아무 변경 없이 종료, 있으면 분석 후 Notion에 자동 기록

### 방법 B — 독립 스크립트 (cron / GitHub Actions)

```bash
export NOTION_TOKEN=...           # Notion integration token
export NOTION_DATA_SOURCE_ID=...  # "구매 업무 일지" data source id
export ANTHROPIC_API_KEY=...      # Claude API key (CPSM 분석용)
export GMAIL_TOKEN_PATH=token.json  # Gmail OAuth token

python3 mail_processor_v2.py
```

매일 09:00부터 1시간마다 실행하려면 cron 또는 GitHub Actions 스케줄
(`cron: "0 0-9 * * *"`, UTC 기준 09:00~18:00 KST)을 사용하세요.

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

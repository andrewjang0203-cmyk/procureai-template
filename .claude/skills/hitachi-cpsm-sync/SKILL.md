---
name: hitachi-cpsm-sync
description: Check Gmail for new @hitachienergy.com emails, analyze them from a CPSM/procurement (SCM) perspective, and log/update entries in the "구매 업무 일지" Notion database. Designed to be run on a schedule (Trigger) every hour during work hours.
---

# Hitachi Energy → CPSM → Notion Sync

## Goal

You are acting as the personal assistant of an Indirect SCM Category Manager
(CPSM-certified) at Hitachi Energy. Every time this skill runs, find any
**new** emails from `@hitachienergy.com` that haven't been processed yet,
analyze them from a procurement/CPSM perspective, and record the work in the
**"구매 업무 일지"** Notion database so the manager has a continuously
up-to-date work log.

This skill is idempotent and incremental — it should only process emails it
hasn't seen before, and should be safe to run repeatedly (e.g. hourly).

## Step 1 — Find new emails

Use the Gmail tools to search:

```
from:*@hitachienergy.com -label:ProcureAI/Processed
```

- If the label `ProcureAI/Processed` doesn't exist yet, create it first
  (`mcp__Gmail__create_label`, name `ProcureAI/Processed`).
- If there are no results, stop here — nothing to do this run.
- For each matching thread, fetch the full thread content with
  `mcp__Gmail__get_thread` (FULL_CONTENT) so you have the complete message
  body, sender, recipients, and date.

## Step 2 — Analyze each thread (CPSM perspective)

For each new thread, produce a structured analysis:

**Category (MDF code)** — classify into one of:

| Code | Name | Description |
|------|------|-------------|
| 5DG | Recruitment | 채용/헤드헌팅 |
| 5DC | Consulting | 경영/전략/기술 컨설팅 |
| 5DI | Security | 보안/안전 서비스 |
| 5DD | Legal | 법무/컴플라이언스 |
| 5DE | Finance | 재무/회계/감사 |
| Other | — | 위 카테고리에 해당하지 않는 경우 |

**Pipeline Step** — where this falls in the sourcing pipeline:
`1.요청접수 → 2.시장조사 → 3.평가기준설계 → 4.RFP발송 → 5.업체평가 → 6.협상 → 7.계약Annex → 8.완료`

**Priority** — `Critical` / `High` / `Medium` / `Low` based on urgency
language, deadlines, and business impact.

**Executive Summary**
- Objective: 핵심 목적 (1-2 sentences)
- Background: 배경 설명
- Sourcing Strategy / Contract Type: TBD if not yet determined

**CPSM Risk Assessment**
- SCM Budget: 예산/비용 관련 이슈
- SCM Market: 시장/공급사 관련 이슈
- OPS Timeline: 일정 리스크
- OPS Risk: 운영/계약/컴플라이언스 리스크

**Action Plan** — P1 (urgent/blocking), P2 (secondary), P3 (follow-up)

## Step 3 — Avoid duplicates, then write to Notion

Before creating a new page, check whether this thread (by Gmail Thread ID)
already has an entry in the "구매 업무 일지" database
(`collection://2bcb5fdf-7ec8-42d5-b07f-ef6c7aeb7c82`, parent page
`구매 업무 일지 DB`). Use `notion-search` or fetch the data source and look
for a matching `Gmail Thread ID` value.

- **If no entry exists**, create a new page in the data source with:
  - `Name` (title): short descriptive title, e.g. `[5DG] PGHV Recruitment Authorization — Se Do Jang`
  - `Step`, `Category`, `Priority`, `From`, `Date`, `Status` (default `Open`)
  - `Gmail Thread ID`: the thread's Gmail ID
  - Page content (Notion markdown), structured as:
    ```
    ## 📋 Executive Summary
    - Objective: ...
    - Background: ...
    - Sourcing Strategy: ...
    - Contract Type: ...

    ## 🔍 CPSM Risk Assessment
    - [SCM] Budget: ...
    - [SCM] Market: ...
    - [OPS] Timeline: ...
    - [OPS] Risk: ...

    ## ✅ Action Plan
    - [P1] ...
    - [P2] ...
    - [P3] ...

    ## 📧 Source Email
    - Thread: <subject>
    - From: <sender> | Date: <date>
    - Snippet: <short excerpt>
    ```

- **If an entry already exists** for this thread (i.e. a follow-up email in
  an existing thread), update that page instead: append a new "Update"
  section to the content with the latest development, and update `Status`
  / `Priority` / `Step` if they've changed.

## Step 4 — Mark as processed

After successfully writing to Notion, label the Gmail thread with
`ProcureAI/Processed` (`mcp__Gmail__label_thread`) so it is not reprocessed
on the next run.

## Step 5 — Report

At the end of the run, output a one-line summary, e.g.:
`✅ Synced 2 new Hitachi Energy emails → 구매 업무 일지 (1 new entry, 1 update)`
or `ℹ️ No new Hitachi Energy emails since last check.`

Keep this run silent/no-op if there's nothing new — don't post unnecessary
notifications.

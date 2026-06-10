#!/usr/bin/env python3
"""
ProcureAI v5 - Mail Processor v2

Pipeline:
  Gmail (@hitachienergy.com emails)
    -> CPSM analysis (Claude)
      -> Notion "구매 업무 일지" database (one row per thread)

Designed to run on a schedule (e.g. hourly, 09:00-18:00) via cron / GitHub
Actions / Claude Code Trigger. Each run only processes threads that don't yet
have the `ProcureAI/Processed` Gmail label, so it's safe to re-run.

Required environment variables:
  NOTION_TOKEN            - Notion integration token
  NOTION_DATA_SOURCE_ID   - "구매 업무 일지" data source id (collection id)
  ANTHROPIC_API_KEY       - Claude API key for CPSM analysis
  GMAIL_TOKEN_PATH        - path to a Gmail API OAuth token.json (default: token.json)

See SKILL.md (.claude/skills/hitachi-cpsm-sync/SKILL.md) for the equivalent
workflow when running interactively inside Claude Code with the Gmail/Notion
MCP connectors instead of raw API credentials.
"""

import json
import os
import base64
from datetime import datetime

import requests
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
import anthropic

PROCESSED_LABEL = "ProcureAI/Processed"
GMAIL_QUERY = "from:*@hitachienergy.com -label:ProcureAI/Processed"
NOTION_API = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"

MDF_CATEGORIES = ["5DG-Recruitment", "5DC-Consulting", "5DI-Security", "5DD-Legal", "5DE-Finance", "Other"]
PIPELINE_STEPS = ["1.요청접수", "2.시장조사", "3.평가기준설계", "4.RFP발송", "5.업체평가", "6.협상", "7.계약Annex", "8.완료"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]


# ---------------------------------------------------------------------------
# Gmail
# ---------------------------------------------------------------------------

def get_gmail_service():
    token_path = os.environ.get("GMAIL_TOKEN_PATH", "token.json")
    creds = Credentials.from_authorized_user_file(token_path)
    return build("gmail", "v1", credentials=creds)


def get_or_create_label(service, name=PROCESSED_LABEL):
    labels = service.users().labels().list(userId="me").execute().get("labels", [])
    for label in labels:
        if label["name"] == name:
            return label["id"]
    created = service.users().labels().create(
        userId="me", body={"name": name, "labelListVisibility": "labelShow", "messageListVisibility": "show"}
    ).execute()
    return created["id"]


def search_new_threads(service):
    resp = service.users().threads().list(userId="me", q=GMAIL_QUERY).execute()
    return resp.get("threads", [])


def get_thread_text(service, thread_id):
    """Fetch a thread and flatten it into a plain-text transcript for analysis."""
    thread = service.users().threads().get(userId="me", id=thread_id, format="full").execute()
    messages = []
    for msg in thread.get("messages", []):
        headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
        body = _extract_body(msg["payload"])
        messages.append(
            f"From: {headers.get('From', '')}\n"
            f"To: {headers.get('To', '')}\n"
            f"Date: {headers.get('Date', '')}\n"
            f"Subject: {headers.get('Subject', '')}\n\n"
            f"{body}"
        )
    return "\n\n---\n\n".join(messages), thread.get("messages", [{}])[0]


def _extract_body(payload):
    if payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    for part in payload.get("parts", []) or []:
        if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
    for part in payload.get("parts", []) or []:
        text = _extract_body(part)
        if text:
            return text
    return ""


def label_thread_processed(service, thread_id, label_id):
    service.users().threads().modify(
        userId="me", id=thread_id, body={"addLabelIds": [label_id]}
    ).execute()


# ---------------------------------------------------------------------------
# CPSM analysis (Claude)
# ---------------------------------------------------------------------------

ANALYSIS_PROMPT = """\
You are an Indirect SCM Category Manager (CPSM-certified) at Hitachi Energy.
Analyze the following email thread from a procurement/CPSM perspective and
return ONLY a JSON object (no markdown fences) with this exact shape:

{{
  "title": "short descriptive title for this work item",
  "category": one of {categories},
  "step": one of {steps},
  "priority": one of {priorities},
  "summary": {{
    "objective": "...",
    "background": "...",
    "sourcing_strategy": "...",
    "contract_type": "..."
  }},
  "cpsm": {{
    "scm_budget": "...",
    "scm_market": "...",
    "ops_timeline": "...",
    "ops_risk": "..."
  }},
  "action_plan": [
    {{"p": "P1", "item": "..."}},
    {{"p": "P2", "item": "..."}},
    {{"p": "P3", "item": "..."}}
  ]
}}

Email thread:
---
{thread_text}
---
"""


def analyze_with_claude(client, thread_text):
    prompt = ANALYSIS_PROMPT.format(
        categories=MDF_CATEGORIES, steps=PIPELINE_STEPS, priorities=PRIORITIES, thread_text=thread_text[:12000]
    )
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )
    text = response.content[0].text.strip()
    if text.startswith("```"):
        text = text.split("```")[1].lstrip("json\n")
    return json.loads(text)


# ---------------------------------------------------------------------------
# Notion
# ---------------------------------------------------------------------------

def notion_headers():
    return {
        "Authorization": f"Bearer {os.environ['NOTION_TOKEN']}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }


def find_existing_page(thread_id):
    data_source_id = os.environ["NOTION_DATA_SOURCE_ID"]
    resp = requests.post(
        f"{NOTION_API}/data_sources/{data_source_id}/query",
        headers=notion_headers(),
        json={"filter": {"property": "Gmail Thread ID", "rich_text": {"equals": thread_id}}},
    )
    resp.raise_for_status()
    results = resp.json().get("results", [])
    return results[0]["id"] if results else None


def build_page_content(analysis, sender, date, thread_id):
    summary = analysis["summary"]
    cpsm = analysis["cpsm"]
    actions = "\n".join(f"- [{a['p']}] {a['item']}" for a in analysis["action_plan"])
    return (
        f"## 📋 Executive Summary\n"
        f"- Objective: {summary.get('objective', '')}\n"
        f"- Background: {summary.get('background', '')}\n"
        f"- Sourcing Strategy: {summary.get('sourcing_strategy', 'TBD')}\n"
        f"- Contract Type: {summary.get('contract_type', 'TBD')}\n\n"
        f"## 🔍 CPSM Risk Assessment\n"
        f"- [SCM] Budget: {cpsm.get('scm_budget', '')}\n"
        f"- [SCM] Market: {cpsm.get('scm_market', '')}\n"
        f"- [OPS] Timeline: {cpsm.get('ops_timeline', '')}\n"
        f"- [OPS] Risk: {cpsm.get('ops_risk', '')}\n\n"
        f"## ✅ Action Plan\n"
        f"{actions}\n\n"
        f"## 📧 Source Email\n"
        f"- From: {sender}\n"
        f"- Date: {date}\n"
        f"- Gmail Thread ID: {thread_id}\n"
    )


def create_notion_page(analysis, sender, date, thread_id):
    payload = {
        "parent": {"data_source_id": os.environ["NOTION_DATA_SOURCE_ID"]},
        "properties": {
            "Name": {"title": [{"text": {"content": analysis["title"]}}]},
            "Step": {"select": {"name": analysis["step"]}},
            "Category": {"select": {"name": analysis["category"]}},
            "Priority": {"select": {"name": analysis["priority"]}},
            "From": {"rich_text": [{"text": {"content": sender}}]},
            "Date": {"date": {"start": date}},
            "Status": {"select": {"name": "Open"}},
            "Gmail Thread ID": {"rich_text": [{"text": {"content": thread_id}}]},
        },
    }
    resp = requests.post(f"{NOTION_API}/pages", headers=notion_headers(), json=payload)
    resp.raise_for_status()
    page_id = resp.json()["id"]
    _append_markdown_blocks(page_id, build_page_content(analysis, sender, date, thread_id))
    return page_id


def _append_markdown_blocks(page_id, markdown_text):
    blocks = []
    for line in markdown_text.split("\n"):
        if line.startswith("## "):
            blocks.append({"object": "block", "type": "heading_2", "heading_2": {"rich_text": [{"text": {"content": line[3:]}}]}})
        elif line.startswith("- "):
            blocks.append({"object": "block", "type": "bulleted_list_item", "bulleted_list_item": {"rich_text": [{"text": {"content": line[2:]}}]}})
        elif line.strip():
            blocks.append({"object": "block", "type": "paragraph", "paragraph": {"rich_text": [{"text": {"content": line}}]}})
    resp = requests.patch(f"{NOTION_API}/blocks/{page_id}/children", headers=notion_headers(), json={"children": blocks})
    resp.raise_for_status()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    gmail = get_gmail_service()
    label_id = get_or_create_label(gmail)
    threads = search_new_threads(gmail)

    if not threads:
        print("ℹ️  No new Hitachi Energy emails since last check.")
        return

    claude = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    created, updated = 0, 0

    for t in threads:
        thread_id = t["id"]
        thread_text, first_msg = get_thread_text(gmail, thread_id)
        headers = {h["name"]: h["value"] for h in first_msg.get("payload", {}).get("headers", [])}
        sender = headers.get("From", "")
        date = datetime.utcnow().strftime("%Y-%m-%d")

        analysis = analyze_with_claude(claude, thread_text)

        existing_page_id = find_existing_page(thread_id)
        if existing_page_id:
            _append_markdown_blocks(existing_page_id, f"## 🔄 Update ({date})\n" + build_page_content(analysis, sender, date, thread_id))
            updated += 1
        else:
            create_notion_page(analysis, sender, date, thread_id)
            created += 1

        label_thread_processed(gmail, thread_id, label_id)

    print(f"✅ Synced {len(threads)} new Hitachi Energy email(s) -> 구매 업무 일지 ({created} new entries, {updated} updates)")


if __name__ == "__main__":
    main()

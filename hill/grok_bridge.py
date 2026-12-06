"""Ask your Grok bot for the discretionary 20% on a candidate.

Uses xAI's OpenAI-compatible chat endpoint. Needs XAI_API_KEY in the
environment (never commit it). GROK_MODEL picks the model; GROK_SYSTEM_PROMPT
(or grok_system_prompt.txt next to this file) carries your bot's instructions,
because a bot set up inside the Grok app is not reachable by API by itself:
paste its instructions into that file.

  python -m hill.grok_bridge candidate.json
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

from .rules import check

URL = os.environ.get("XAI_BASE_URL", "https://api.x.ai/v1") + "/chat/completions"
DEFAULT_SYSTEM = (
    "You review one proposed $1-wide put credit spread for a $500 account. "
    "The mechanical rule check is given. Reply in JSON: "
    '{"verdict": "take"|"skip"|"wait", "confidence": 0-1, "reasons": [..], "risks": [..]}. '
    "You may veto a passing trade; you may not approve a failing one. "
    "Context from a 2016-2026 backtest: this plan has roughly zero edge before costs, "
    "so be skeptical and favor skipping when fills are poor or news risk is high."
)


def system_prompt() -> str:
    f = Path(__file__).with_name("grok_system_prompt.txt")
    return os.environ.get("GROK_SYSTEM_PROMPT") or (f.read_text() if f.exists() else DEFAULT_SYSTEM)


def ask_grok(candidate: dict) -> dict:
    rule = check(candidate)
    if not rule["pass"]:
        return {"verdict": "skip", "source": "rules", "rule_check": rule}  # never ask Grok to override rules
    body = {
        "model": os.environ.get("GROK_MODEL", "grok-4"),
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt()},
            {"role": "user", "content": json.dumps({"candidate": candidate, "rule_check": rule})},
        ],
    }
    req = urllib.request.Request(
        URL, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {os.environ['XAI_API_KEY']}"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        text = json.load(r)["choices"][0]["message"]["content"]
    try:
        grok = json.loads(text.strip().removeprefix("```json").removesuffix("```"))
    except json.JSONDecodeError:
        grok = {"verdict": "wait", "raw": text}
    return {"verdict": grok.get("verdict", "wait"), "source": "grok", "grok": grok, "rule_check": rule}


if __name__ == "__main__":
    print(json.dumps(ask_grok(json.load(open(sys.argv[1]))), indent=2))

"""The model underneath. It can be swapped; the brain stays.

The model only writes: ticket replies, the reading of contracts, and the final
answer. It decides nothing about who does what, and it checks nothing. Those
live in master.py and checks.py, in code.

Two scripted models need no API key. They write from templates, in two slightly
different voices, so a swap is visible. The Claude models call the Claude API.
"""
from __future__ import annotations

import json
import os
import re

SECTION = {"refund": "1: Refunds", "damaged": "2: Damaged goods", "late_delivery": "3: Deliveries",
           "product_info": "4: Product information", "orders": "5: Orders"}
SIGN_OFF = "Sample Pantry Co customer care"


class ScriptedModel:
    def __init__(self, name: str):
        self.name = name
        self.greeting = "Hello" if name.endswith("a") else "Dear"

    def draft_replies(self, tickets, context, feedback=None, careless=False):
        """`careless` is set for a worker's first attempt: it forgets to name the policy
        section on two replies, so the master agent's check has something real to catch."""
        late = context.get("late_delivery_decision") or ""
        body = {
            "refund": "we can refund this order, up to the policy amount.",
            "damaged": "we are sorry it arrived damaged. Once your claim is approved we settle it by credit note.",
            "late_delivery": "we are sorry your delivery was late. "
                             + ("We will send a replacement." if "replacement" in late else "We will send you a voucher."),
            "product_info": "the answer is printed on every pack, under ingredients and storage advice.",
            "orders": "your order can be changed until it is packed, and we have noted your request.",
        }
        drafts = []
        for t in tickets:
            section = "" if careless and not feedback and t["id"] in (3, 9) else f" (Policy section {SECTION[t['topic']]})"
            drafts.append({"ticket_id": t["id"],
                           "text": f"{self.greeting} {t['customer']}, {body[t['topic']]}{section} {SIGN_OFF}"})
        return drafts

    def find_exclusivity(self, contracts):
        out = []
        for c in contracts:
            clause = re.search(r"Exclusivity: (.+)", c["text"]).group(1).strip()
            out.append({"name": c["name"], "clause": "none" if clause == "None." else clause})
        return out

    def write_answer(self, facts):
        return " ".join(facts)


class ClaudeModel:
    def __init__(self, name: str):
        import anthropic

        self.name, self.anthropic, self.client = name, anthropic, anthropic.Anthropic()

    def _json(self, system: str, user: str, schema: dict) -> dict:
        response = self.client.beta.messages.create(
            model=self.name,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"format": {"type": "json_schema", "schema": schema}},
            # If a safety classifier declines, the API retries on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("the model declined this request")
        return json.loads(next(b.text for b in response.content if b.type == "text"))

    def draft_replies(self, tickets, context, feedback=None, careless=False):
        system = ("You draft customer support replies for Sample Pantry Co. Drafts only; nothing is sent.\n\n"
                  f"{context['policy']}\n\n{context['tone']}\n\nReplies the owner was happy with:\n{context['examples']}\n\n"
                  f"Decisions already made:\n{context['decisions']}\n\n"
                  "Every reply must name the policy section it relies on, written as "
                  "'(Policy section N: Title)', and end with 'Sample Pantry Co customer care'.")
        user = json.dumps({"tickets": tickets, "sent_back_because": feedback})
        schema = {"type": "object", "additionalProperties": False, "required": ["drafts"], "properties": {"drafts": {
            "type": "array", "items": {"type": "object", "additionalProperties": False,
                                       "required": ["ticket_id", "text"],
                                       "properties": {"ticket_id": {"type": "integer"}, "text": {"type": "string"}}}}}}
        return self._json(system, user, schema)["drafts"]

    def find_exclusivity(self, contracts):
        system = ("Read each distribution contract. For each one, quote its exclusivity clause word for word, "
                  "or return 'none' if it grants no exclusivity. Quote the clause; do not interpret it.")
        schema = {"type": "object", "additionalProperties": False, "required": ["contracts"], "properties": {"contracts": {
            "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["name", "clause"],
                                       "properties": {"name": {"type": "string"}, "clause": {"type": "string"}}}}}}
        return self._json(system, json.dumps(contracts), schema)["contracts"]

    def write_answer(self, facts):
        system = ("You are the master agent for Sample Pantry Co, reporting to the owner. Turn these checked facts "
                  "into one short paragraph. Add nothing that is not in the facts.")
        schema = {"type": "object", "additionalProperties": False, "required": ["answer"],
                  "properties": {"answer": {"type": "string"}}}
        return self._json(system, json.dumps(facts), schema)["answer"]


LABELS = {"scripted-a": "Scripted model A", "scripted-b": "Scripted model B",
          "claude-opus-5-5": "Claude Opus 5.5", "claude-sonnet-5-5": "Claude Sonnet 5.5"}


def available() -> list[str]:
    names = ["scripted-a", "scripted-b"]
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        try:
            import anthropic  # noqa: F401

            names += ["claude-opus-5-5", "claude-sonnet-5-5"]
        except ImportError:
            pass
    return names


def build(name: str):
    return ClaudeModel(name) if name.startswith("claude") else ScriptedModel(name)

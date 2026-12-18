"""The master agent's checks, in code.

Each check is the brief's "done when" line turned into something that can fail.
A result that fails is sent back to the worker with the reason. Nothing reaches
you until it has passed.
"""
from __future__ import annotations

from .models import SECTION, SIGN_OFF


def tickets(drafts, wanted, late_decision):
    """Each reply answers the question and names the policy section used."""
    by_id = {d["ticket_id"]: d["text"] for d in drafts}
    missing = [t["id"] for t in wanted if t["id"] not in by_id]
    if missing:
        return False, f"no draft for ticket {', '.join(map(str, missing))}."
    no_section = [t["id"] for t in wanted if f"Policy section {SECTION[t['topic']]}" not in by_id[t["id"]]]
    if no_section:
        n = len(no_section)
        return False, f"{n} {'reply does' if n == 1 else 'replies do'} not name the policy section used (ticket {', '.join(map(str, no_section))})."
    for t in wanted:
        if t["topic"] == "late_delivery" and late_decision:
            word = "replacement" if "replacement" in late_decision else "voucher"
            if word not in by_id[t["id"]]:
                return False, f"ticket {t['id']} does not follow the decision on late deliveries."
    return True, ""


def like_ticket_examples(drafts):
    """What good looks like: a greeting, under 120 words, and the house sign-off."""
    return all(d["text"].split()[0] in ("Hello", "Dear") and d["text"].rstrip().endswith(SIGN_OFF)
               and len(d["text"].split()) <= 120 for d in drafts)


def orders(result, wanted):
    """Every order marked "can ship" or "short", with the item that is short."""
    by_id = {r["order_id"]: r for r in result}
    for o in wanted:
        r = by_id.get(o["id"])
        if r is None:
            return False, f"order {o['id']} is not on the list."
        if r["status"] not in ("can ship", "short") or (r["status"] == "short" and not r.get("item")):
            return False, f"order {o['id']} is not marked clearly."
    return True, ""


def credit_notes(notes, claims):
    """Each credit note matches its approved claim amount."""
    want = {c["id"]: c["amount"] for c in claims}
    got = {n["claim_id"]: n["amount"] for n in notes}
    if set(got) != set(want):
        return False, "the credit notes do not cover exactly the approved claims."
    if any(abs(got[k] - want[k]) > 0.005 for k in want):
        return False, "a credit note does not match its claim amount."
    return True, ""


def contracts(rows, names):
    """Every contract listed, with its exclusivity clause or "none"."""
    listed = {r["name"] for r in rows if r.get("clause")}
    missing = [n for n in names if n not in listed]
    return (not missing, f"not listed: {', '.join(missing)}." if missing else "")

"""The master agent: the one in charge.

It reads the company brain, decides which jobs it does itself and which it hands
to a worker, writes each brief, checks every result against the brief's "done
when" line, and answers to you. Workers never talk to each other: every message
goes to or from the master agent, and `log` records each one.
"""
from __future__ import annotations

import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from . import checks, models
from .brain import Brain
from .company import CONTEXT_LIMIT, Company

# When more agents are worth adding: the four reasons from the post, and the worker each one adds.
REASONS = [
    ("The same narrow task comes up every day", "A worker that does only that task, with its own brief",
     "Ticket replies worker"),
    ("Several pieces of work could run at the same time", "Workers that run in parallel and report back separately",
     "Two order check workers"),
    ("A task needs tools or access the others should not have",
     "A worker with only those permissions, kept apart from the rest", "Credit notes worker"),
    ("One job needs more material than fits in a single context", "Workers that each read a part and return a summary",
     "Two contract readers"),
]
WORKERS = ["Ticket replies", "Orders: north", "Orders: south", "Credit notes", "Contracts A to M", "Contracts N to Z"]
LATE = "Late deliveries get"
OPTIONS = {"replacement": "Late deliveries get a replacement.", "voucher": "Late deliveries get a voucher."}
MAX_ATTEMPTS = 3


@dataclass
class Brief:
    task: str
    inputs: str
    done_when: str
    limits: str
    returns: str


class StateError(Exception):
    """The request does not fit where the system is right now."""


class System:
    def __init__(self, data_dir: str | Path):
        self.dir = Path(data_dir)
        self.company, self.brain = Company(self.dir), Brain(self.dir)
        self.state_path = self.dir / "state.json"
        self.state = (json.loads(self.state_path.read_text()) if self.state_path.exists() else
                      {"team": [False] * 4, "runs": 0, "accepted": 0, "ready": False, "model": "scripted-a", "last": None})
        self.log: list[tuple] = []

    def _save(self):
        self.state_path.write_text(json.dumps(self.state))

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        s = self.state
        nxt = s["team"].index(False) if False in s["team"] else None
        return {"team": s["team"], "runs": s["runs"], "accepted": s["accepted"], "ready": s["ready"], "next": nxt,
                "reasons": [{"notice": r[0], "add": r[1], "label": r[2]} for r in REASONS], "workers": WORKERS,
                "model": s["model"], "models": [{"id": m, "label": models.LABELS[m]} for m in models.available()],
                "brain": self.brain.view(), "last": s["last"], "counts": self.company.counts()}

    # --------------------------------------------------------------- handoffs
    def _handoff(self, w: int, brief: Brief, work, check) -> tuple[dict, object]:
        """Brief a worker, check what comes back, and send it back if it falls short."""
        attempts, feedback, result, ok = [], None, None, False
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self.log.append(("master", w, "brief" if attempt == 1 else "sent back"))
            try:
                result, text = work(feedback, attempt)
                ok, reason = check(result)
            except Exception as exc:  # a worker that fails has not finished: say so, do not hide it
                text, ok, reason = "The worker could not finish.", False, str(exc)
            self.log.append((w, "master", "result"))
            attempts.append({"result": text, "ok": ok, "reason": "" if ok else reason})
            if ok:
                break
            feedback = reason
        return {"w": w, "worker": WORKERS[w], "brief": asdict(brief), "attempts": attempts, "ok": ok}, result

    def _parallel(self, calls):
        with ThreadPoolExecutor(max_workers=len(calls)) as pool:
            return [f.result() for f in [pool.submit(c) for c in calls]]

    # ------------------------------------------------------------- the four jobs
    def _context(self, late):
        return {"policy": self.brain.read("reference/policy.md"), "tone": self.brain.read("reference/tone-guide.md"),
                "examples": self.brain.example("ticket-replies.md"), "decisions": "\n".join(self.brain.decisions()),
                "late_delivery_decision": late}

    def _tickets(self, model, late):
        role = "ticket_worker" if self.state["team"][0] else "master"
        wanted = [t for t in self.company.call(role, "read_tickets") if late or t["topic"] != "late_delivery"]
        ctx = self._context(late)
        check = lambda drafts: (checks.tickets(drafts, wanted, late) if checks.like_ticket_examples(drafts)
                                else (False, "a reply does not read like the approved examples (greeting, length or sign-off)."))
        job = {"key": "tickets", "title": "Reply to 12 unanswered support tickets", "handoffs": [], "notes": []}
        waiting = "" if late else " One more is waiting for your decision."

        def work(feedback, attempt, careless=True):
            drafts = model.draft_replies(wanted, ctx, feedback, careless=careless and attempt == 1)
            self.company.call(role, "save_drafts", drafts=drafts)
            return drafts, f"{len(drafts)} drafts returned. None left unanswered."

        if self.state["team"][0]:
            brief = Brief("Draft replies to today's 12 unanswered support tickets",
                          "The tickets, the refund policy, the tone guide",
                          "Each reply answers the question and names the policy section used",
                          "Draft only. Do not send. No refund above the policy amount",
                          "One draft per ticket, and a list of any you could not answer")
            hand, drafts = self._handoff(0, brief, work, check)
            job.update(by="workers", ok=hand["ok"], handoffs=[hand])
        else:
            drafts, _ = work(None, 1, careless=False)
            ok, reason = check(drafts)
            job.update(by="master", ok=ok, solo=(f"Drafted {len(drafts)} replies itself. Each one names the policy "
                                                  f"section it used.{waiting}") if ok else "Its own drafts failed the check: " + reason)
        accepted = len([f for f in self.brain.view()[3]["new"] if f.startswith("accepted-run")])
        job["notes"].append({"kind": "example", "text": "the three ticket replies you were happy with"
                             + (f", and {accepted} accepted since." if accepted else ".")})
        if late:
            job["notes"].append({"kind": "reuse", "text": late.split(" Decided")[0] + " Already in the history, so it was not asked again."})
        job["sample"] = drafts[0]["text"] if drafts else ""
        job["drafts"] = len(drafts or [])
        return job

    def _check_region(self, role, region):
        stock = self.company.call(role, "read_stock")
        rows = []
        for o in self.company.call(role, "read_orders", region=region):
            short = o["qty"] > stock.get(o["item"], 0)
            rows.append({"order_id": o["id"], "status": "short" if short else "can ship", "item": o["item"] if short else None})
        shorts = [r for r in rows if r["status"] == "short"]
        text = (f"All {region} orders can ship." if not shorts else
                "; ".join(f"{r['order_id']} is short on {r['item']}" for r in shorts) + ".")
        return rows, text

    def _orders(self):
        job = {"key": "orders", "title": "Check today's distributor orders against stock", "handoffs": [], "notes": []}
        if self.state["team"][1]:
            def one(w, region):
                wanted = self.company.call("master", "read_orders", region=region)
                brief = Brief(f"Check today's {region} region orders against warehouse stock",
                              f"{region.capitalize()} orders, the stock list",
                              'Every order marked "can ship" or "short", with the item that is short',
                              "Read only. Do not change orders", "One list for the region")
                return self._handoff(w, brief, lambda fb, n: self._check_region("orders_worker", region),
                                     lambda rows: checks.orders(rows, wanted))
            done = self._parallel([lambda: one(1, "north"), lambda: one(2, "south")])
            rows = [r for _, part in done for r in (part or [])]
            job.update(by="workers", ok=all(h["ok"] for h, _ in done), handoffs=[h for h, _ in done])
        else:
            (north, t1), (south, t2) = self._check_region("master", "north"), self._check_region("master", "south")
            rows = north + south
            job.update(by="master", ok=True, solo=f"Checked the north orders, then the south orders, one after the other. {t1} {t2}")
        job["short"] = [r for r in rows if r["status"] == "short"]
        job["notes"].append({"kind": "example", "text": "the two order checks you approved."})
        if job["short"]:
            job["notes"].append({"kind": "reuse", "text": "Short orders ship in part, with the rest to follow. "
                                                          "Already in the history, so it was not raised with you."})
        return job

    def _credit(self, run):
        job = {"key": "credit", "title": "Issue credit notes for approved damaged-goods claims", "handoffs": [], "notes": []}
        if self.state["team"][2]:
            claims = self.company.call("master", "read_claims")
            brief = Brief(f"Issue credit notes for the {len(claims)} approved claims", "The approved claims, the credit policy",
                          "Each credit note matches its approved claim amount",
                          "Only approved claims. Nothing above the claim amount", "The credit note numbers")

            def work(feedback, attempt):
                todo = self.company.call("finance_worker", "read_claims")
                notes = [self.company.call("finance_worker", "issue_credit_note", claim_id=c["id"], amount=c["amount"], run=run)
                         for c in todo]
                return notes, f"{len(notes)} credit notes issued, each matching its claim."
            hand, _ = self._handoff(3, brief, work, lambda notes: checks.credit_notes(notes, claims))
            job.update(by="workers", ok=hand["ok"], handoffs=[hand], issued=hand["ok"])
        else:
            claims = self.company.call("master", "read_claims")
            notes = [self.company.call("master", "prepare_credit_note", claim_id=c["id"], amount=c["amount"], run=run) for c in claims]
            ok, _ = checks.credit_notes(notes, claims)
            job.update(by="master", ok=ok, issued=False, solo=f"Prepared {len(notes)} credit notes for you to issue. "
                       "The master agent has no access to the finance system.")
        job["notes"].append({"kind": "example", "text": "the credit note you approved."})
        job["notes"].append({"kind": "reuse", "text": "Damaged-goods claims are settled by credit note, not cash. Already in the history."})
        return job

    def _contracts(self, model):
        names = self.company.call("master", "list_contracts")
        job = {"key": "contracts", "title": "Answer a retailer question that needs every distributor contract",
               "handoffs": [], "notes": [], "total": len(names)}
        if self.state["team"][3]:
            halves = [(4, "A to M", [n for n in names if n[0] <= "M"]), (5, "N to Z", [n for n in names if n[0] > "M"])]

            def one(w, label, part):
                brief = Brief(f"Read distributor contracts {label} and list any exclusivity terms", f"Contracts {label}",
                              'Every contract listed, with its exclusivity clause or "none"',
                              "Read only. Quote the clause, do not interpret it", "A summary table")

                def work(feedback, attempt):
                    rows = model.find_exclusivity(self.company.call("reader_worker", "read_contracts", names=part))
                    n = len([r for r in rows if r["clause"] != "none"])
                    return rows, f"Contracts {label}: {n if n else 'none'} {'has' if n == 1 else 'have'} exclusivity terms."
                return self._handoff(w, brief, work, lambda rows: checks.contracts(rows, part))
            done = self._parallel([lambda h=h: one(*h) for h in halves])
            rows = [r for _, part in done for r in (part or [])]
            job.update(by="workers", ok=all(h["ok"] for h, _ in done), handoffs=[h for h, _ in done], read=len(rows))
        else:
            part = names[:CONTEXT_LIMIT]  # all twelve would raise ContextTooLarge
            rows = model.find_exclusivity(self.company.call("master", "read_contracts", names=part))
            ok, _ = checks.contracts(rows, part)
            job.update(by="master", ok=ok, read=len(rows), solo=f"Read {len(rows)} of the {len(names)} contracts and said so. "
                       "The full set does not fit in one context.")
        job["exclusive"] = [r["name"] for r in rows if r["clause"] != "none"]
        if self.brain.example("contract-answers.md"):
            job["notes"].append({"kind": "example", "text": "the contract answer you accepted."})
        else:
            job["notes"].append({"kind": "none", "text": "checked against the brief only. Accept a full answer to make it the first example."})
        return job

    # --------------------------------------------------------------------- run
    def run(self) -> dict:
        s = self.state
        self.company.new_day()
        s["runs"] += 1
        s["ready"] = False
        model = models.build(s["model"])
        self.log = [("you", "master", "goal")]
        late = self.brain.find_decision(LATE)
        jobs = [self._tickets(model, late), self._orders(), self._credit(s["runs"]), self._contracts(model)]
        handed, failed = sum(j["by"] == "workers" for j in jobs), [j["title"] for j in jobs if not j["ok"]]
        facts = ["Today's four jobs are done and checked." if not failed else
                 f"{4 - len(failed)} of today's 4 jobs are done and checked. Not finished: {'; '.join(failed)}."]
        facts.append("I did all four myself." if handed == 0 else
                     "All four were handed to workers, and I checked each result against its brief." if handed == 4 else
                     f"{handed} handed to workers and checked against their briefs; I did the other {4 - handed} myself.")
        for r in jobs[1]["short"]:
            facts.append(f"{r['order_id']} is short on {r['item']}, so it ships in part, as you decided before.")
        facts.append("The credit notes are issued." if jobs[2].get("issued") else "The credit notes are ready for you to issue.")
        ex = jobs[3]["exclusive"]
        found = f"{len(ex)} {'has' if len(ex) == 1 else 'have'} exclusivity terms" + (f" ({', '.join(ex)})." if ex else ".")
        facts.append(f"Every contract was read: {found}" if jobs[3]["read"] == jobs[3]["total"] else
                     f"I could only read {jobs[3]['read']} of the {jobs[3]['total']} contracts for the retailer question; of those, {found}")
        question = None if late else {
            "text": "One ticket asks what happens after a late delivery. There is no decision on this yet. What should the reply offer?",
            "options": [{"id": "replacement", "label": "Send a replacement"}, {"id": "voucher", "label": "Offer a voucher"}]}
        self.log.append(("master", "you", "answer"))
        s["last"] = {"run": s["runs"], "model": s["model"], "jobs": jobs, "answer": model.write_answer(facts),
                     "question": question, "accepted": False, "ok": not failed,
                     "messages": len(self.log), "sent_back": sum(m[2] == "sent back" for m in self.log)}
        self._save()
        return self.status()

    # -------------------------------------------------------- your side of it
    def decide(self, option: str) -> dict:
        last = self.state["last"]
        if not last or not last["question"] or option not in OPTIONS:
            raise StateError("there is no open question for that answer")
        decision = f"{OPTIONS[option]} Decided in run {last['run']}."
        self.brain.record(decision)
        ticket = [t for t in self.company.call("master", "read_tickets") if t["topic"] == "late_delivery"]
        drafts = models.build(self.state["model"]).draft_replies(ticket, self._context(decision))
        ok, reason = checks.tickets(drafts, ticket, decision)
        if not ok:
            raise StateError("the reply to the late-delivery ticket failed its check: " + reason)
        self.company.call("master", "save_drafts", drafts=drafts)
        last["question"] = None
        last["jobs"][0]["drafts"] += 1
        last["jobs"][0]["notes"].append({"kind": "new", "text": f"{OPTIONS[option]} Recorded in the history, and the last reply drafted from it."})
        self._save()
        return self.status()

    def accept(self) -> dict:
        s, last = self.state, self.state["last"]
        if not last or last["accepted"]:
            raise StateError("there is no new result to accept")
        if last["question"]:
            raise StateError("answer the master agent's question first")
        if not last["ok"]:
            raise StateError("a job did not pass its check, so there is nothing sound to accept")
        last["accepted"] = True
        s["accepted"] += 1
        s["ready"] = False in s["team"]
        self.company.approve_drafts()
        self.brain.record(f"Run {last['run']} accepted. Ticket replies approved to send.")
        self.brain.add_example(f"accepted-run-{last['run']}.md", f"# A reply you accepted in run {last['run']}\n\n{last['jobs'][0]['sample']}\n")
        c = last["jobs"][3]
        if c["read"] == c["total"] and not self.brain.example("contract-answers.md"):
            self.brain.add_example("contract-answers.md", "# A contract answer you accepted\n\nEvery contract listed. "
                                   f"Exclusivity terms: {', '.join(c['exclusive']) or 'none'}.\n")
        self._save()
        return self.status()

    def add_worker(self, index: int) -> dict:
        s = self.state
        if not s["ready"]:
            raise StateError("accept a result from the team so far before adding a worker")
        if index not in range(4) or s["team"][index]:
            raise StateError("that worker cannot be added")
        s["team"][index], s["ready"] = True, False
        self._save()
        return self.status()

    def set_model(self, name: str) -> dict:
        if name not in models.available():
            raise StateError("that model is not available")
        self.state["model"] = name  # the brain is not touched
        self._save()
        return self.status()


def reset(data_dir: str | Path) -> System:
    shutil.rmtree(data_dir, ignore_errors=True)
    return System(data_dir)

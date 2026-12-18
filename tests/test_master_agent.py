"""The claims the post makes, as tests."""
import pytest

from master_agent import checks, models
from master_agent.company import Company, ContextTooLarge, PermissionDenied
from master_agent.master import StateError, System


def grown(tmp_path, upto):
    """A system that has been run, accepted and widened `upto` times, the way the post describes."""
    s = System(tmp_path)
    for i in range(upto):
        st = s.run()
        if st["last"]["question"]:
            s.decide("replacement")
        s.accept()
        s.add_worker(i)
    return s


def test_master_alone_finishes_the_day_and_says_what_it_could_not_do(tmp_path):
    s = System(tmp_path)
    last = s.run()["last"]
    assert [j["by"] for j in last["jobs"]] == ["master"] * 4 and last["ok"]
    assert s.company.counts()["credit_notes"] == 0  # prepared for you, not issued
    assert last["jobs"][3]["read"] < last["jobs"][3]["total"]  # it could not read every contract, and says so
    assert "could only read" in last["answer"]


def test_workers_are_locked_until_you_accept_a_result(tmp_path):
    s = System(tmp_path)
    with pytest.raises(StateError):
        s.add_worker(0)
    s.run()
    with pytest.raises(StateError):
        s.add_worker(0)  # ran, but you have not accepted anything yet
    with pytest.raises(StateError):
        s.accept()  # the master agent's question is still open
    s.decide("voucher")
    s.accept()
    assert s.add_worker(0)["team"] == [True, False, False, False]
    with pytest.raises(StateError):
        s.add_worker(1)  # one at a time: accept a result from the new team first


def test_a_result_that_fails_its_brief_is_sent_back(tmp_path):
    s = grown(tmp_path, 1)
    hand = s.run()["last"]["jobs"][0]["handoffs"][0]
    assert [a["ok"] for a in hand["attempts"]] == [False, True]
    assert "policy section" in hand["attempts"][0]["reason"]


def test_a_worker_that_never_gets_it_right_is_not_reported_as_done(tmp_path, monkeypatch):
    class Stubborn(models.ScriptedModel):
        def draft_replies(self, tickets, context, feedback=None, careless=False):
            return [{"ticket_id": t["id"], "text": "Hello, noted. Sample Pantry Co customer care"} for t in tickets]
    s = grown(tmp_path, 1)
    monkeypatch.setattr(models, "build", lambda name: Stubborn(name))
    last = s.run()["last"]
    assert not last["ok"] and len(last["jobs"][0]["handoffs"][0]["attempts"]) == 3
    assert "Not finished" in last["answer"]
    with pytest.raises(StateError):
        s.accept()


def test_workers_only_ever_talk_to_the_master_agent(tmp_path):
    s = grown(tmp_path, 4)
    s.run()
    assert len(s.log) > 10
    assert all("master" in (sender, receiver) for sender, receiver, _ in s.log)


def test_parallel_workers_report_back_separately(tmp_path):
    s = grown(tmp_path, 2)
    hands = s.run()["last"]["jobs"][1]["handoffs"]
    assert [h["worker"] for h in hands] == ["Orders: north", "Orders: south"] and all(h["ok"] for h in hands)
    assert "ORD-S-202" in hands[1]["attempts"][0]["result"]


def test_only_the_finance_worker_can_issue_a_credit_note(tmp_path):
    c = Company(tmp_path)
    for role in ("master", "ticket_worker", "orders_worker", "reader_worker"):
        with pytest.raises(PermissionDenied):
            c.call(role, "issue_credit_note", claim_id="CLM-01", amount=240.0, run=1)
    with pytest.raises(PermissionDenied):
        c.call("finance_worker", "issue_credit_note", claim_id="CLM-03", amount=95.0, run=1)  # not approved
    with pytest.raises(PermissionDenied):
        c.call("finance_worker", "read_tickets")  # kept apart from the rest
    assert c.call("finance_worker", "issue_credit_note", claim_id="CLM-01", amount=240.0, run=1)["credit_note"]
    assert grown(tmp_path / "team", 3).run()["last"]["jobs"][2]["issued"]


def test_one_context_cannot_hold_every_contract_but_two_readers_can(tmp_path):
    c = Company(tmp_path)
    with pytest.raises(ContextTooLarge):
        c.call("master", "read_contracts", names=c.call("master", "list_contracts"))
    job = grown(tmp_path / "team", 4).run()["last"]["jobs"][3]
    assert job["read"] == job["total"] == 12
    assert job["exclusive"] == ["Birch and Co", "Elm Street Foods"]


def test_a_decision_is_asked_once_then_reused(tmp_path):
    s = System(tmp_path)
    assert s.run()["last"]["question"]
    s.decide("replacement")
    s.accept()
    last = s.run()["last"]
    assert last["question"] is None
    assert any(n["kind"] == "reuse" and "replacement" in n["text"] for n in last["jobs"][0]["notes"])
    assert s.company.counts()["drafts"] == 12


def test_swapping_the_model_leaves_the_brain_untouched(tmp_path):
    s = grown(tmp_path, 1)
    before = s.brain.fingerprint()
    s.set_model("scripted-b")
    assert s.brain.fingerprint() == before
    last = s.run()["last"]
    assert last["ok"] and last["question"] is None  # the decision survived the swap
    assert last["jobs"][0]["sample"].startswith("Dear")  # and a different model really wrote this


def test_accepted_work_becomes_an_example(tmp_path):
    s = grown(tmp_path, 4)
    assert s.brain.example("contract-answers.md") is None
    s.run()
    s.accept()
    assert s.brain.example("contract-answers.md") and s.brain.example("accepted-run-1.md")
    assert s.run()["last"]["jobs"][3]["notes"][0]["kind"] == "example"


def test_checks_fail_when_they_should():
    t = [{"id": 1, "topic": "refund"}]
    assert not checks.tickets([], t, None)[0]
    assert not checks.tickets([{"ticket_id": 1, "text": "Hello, yes."}], t, None)[0]
    assert not checks.orders([{"order_id": "A", "status": "short", "item": None}], [{"id": "A"}])[0]
    assert not checks.credit_notes([{"claim_id": "C", "amount": 10.0}], [{"id": "C", "amount": 12.0}])[0]
    assert not checks.contracts([{"name": "A", "clause": "none"}], ["A", "B"])[0]

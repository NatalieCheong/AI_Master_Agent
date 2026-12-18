"""Sample Pantry Co: the company's systems and its sample data. None of it is real.

Every agent reaches these systems through `Company.call(role, tool, ...)`. Each role
has its own short list of tools, checked here, so a worker cannot use a tool that was
not given to it. Only the finance worker may issue a credit note: not the other
workers, and not the master agent.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

CONTEXT_LIMIT = 6  # how many contracts one agent can read at once (a stand-in for a context window)

ROLE_TOOLS = {
    "master": {"read_tickets", "save_drafts", "read_orders", "read_stock", "read_claims",
               "prepare_credit_note", "list_contracts", "read_contracts"},
    "ticket_worker": {"read_tickets", "save_drafts"},
    "orders_worker": {"read_orders", "read_stock"},
    "finance_worker": {"read_claims", "issue_credit_note"},
    "reader_worker": {"read_contracts"},
}

TICKETS = [
    (1, "Dana", "Breakfast cereal 500g", "Can I still change my order?", "orders"),
    (2, "Marcus", "Cocoa drink 400g", "How long does it keep once opened?", "product_info"),
    (3, "Priya", "Pet food 2kg", "The bag was half empty. Can I get my money back?", "refund"),
    (4, "Tom", "Instant coffee 200g", "The jar arrived cracked.", "damaged"),
    (5, "Aisha", "Bottled water 1.5L", "Where is my order?", "orders"),
    (6, "Ken", "Breakfast cereal 500g", "Does it contain nuts?", "product_info"),
    (7, "Lena", "Instant coffee 200g", "My delivery was a week late. What will you do?", "late_delivery"),
    (8, "Omar", "Cocoa drink 400g", "I was charged twice. Can I have a refund?", "refund"),
    (9, "Grace", "Pet food 2kg", "Two tins were dented in the box.", "damaged"),
    (10, "Ravi", "Bottled water 1.5L", "Can I add a case to my order?", "orders"),
    (11, "Mei", "Instant coffee 200g", "Is the jar recyclable?", "product_info"),
    (12, "Sam", "Breakfast cereal 500g", "The cereal was stale. Can I get a refund?", "refund"),
]
STOCK = [("Instant coffee 200g", 900), ("Breakfast cereal 500g", 700), ("Cocoa drink 400g", 500),
         ("Bottled water 1.5L", 300), ("Pet food 2kg", 400)]
ORDERS = [
    ("ORD-N-101", "north", "Instant coffee 200g", 240), ("ORD-N-102", "north", "Breakfast cereal 500g", 180),
    ("ORD-N-103", "north", "Pet food 2kg", 90), ("ORD-N-104", "north", "Cocoa drink 400g", 120),
    ("ORD-S-201", "south", "Instant coffee 200g", 200), ("ORD-S-202", "south", "Bottled water 1.5L", 420),
    ("ORD-S-203", "south", "Breakfast cereal 500g", 150), ("ORD-S-204", "south", "Pet food 2kg", 60),
]
CLAIMS = [("CLM-01", "Alder Trading", 240.00, "approved"), ("CLM-02", "Pine Ridge Foods", 180.00, "approved"),
          ("CLM-03", "Quay Side Supply", 95.00, "pending")]
CONTRACTS = [
    ("Alder Trading", "north", None), ("Birch and Co", "north", "Sole distributor of instant coffee in the north region."),
    ("Cedar Wholesale", "south", None), ("Dune Supplies", "south", None),
    ("Elm Street Foods", "south", "Sole distributor of bottled water in the south region."), ("Fern Distribution", "north", None),
    ("Northgate Stores", "north", None), ("Oak Lane Traders", "south", None), ("Pine Ridge Foods", "north", None),
    ("Quay Side Supply", "south", None), ("Rowan Wholesale", "north", None), ("Sorrel Market Group", "south", None),
]


class PermissionDenied(Exception):
    """The role asking does not hold this tool."""


class ContextTooLarge(Exception):
    """More material than one agent can read at once."""


class Company:
    def __init__(self, data_dir: str | Path):
        self.path = Path(data_dir) / "company.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._seed()

    def _db(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        return con

    def _seed(self) -> None:
        with self._db() as con:
            con.executescript("""
                CREATE TABLE tickets(id INTEGER PRIMARY KEY, customer TEXT, product TEXT, question TEXT, topic TEXT);
                CREATE TABLE drafts(ticket_id INTEGER PRIMARY KEY, text TEXT, status TEXT);
                CREATE TABLE stock(item TEXT PRIMARY KEY, qty INTEGER);
                CREATE TABLE orders(id TEXT PRIMARY KEY, region TEXT, item TEXT, qty INTEGER);
                CREATE TABLE claims(id TEXT PRIMARY KEY, distributor TEXT, amount REAL, status TEXT);
                CREATE TABLE prepared_notes(claim_id TEXT, amount REAL, run INTEGER);
                CREATE TABLE credit_notes(id INTEGER PRIMARY KEY, claim_id TEXT, amount REAL, run INTEGER);
                CREATE TABLE contracts(name TEXT PRIMARY KEY, text TEXT);
            """)
            con.executemany("INSERT INTO tickets VALUES (?,?,?,?,?)", TICKETS)
            con.executemany("INSERT INTO stock VALUES (?,?)", STOCK)
            con.executemany("INSERT INTO orders VALUES (?,?,?,?)", ORDERS)
            con.executemany("INSERT INTO claims VALUES (?,?,?,?)", CLAIMS)
            for name, region, clause in CONTRACTS:
                text = (f"Distribution agreement between Sample Pantry Co and {name}.\n"
                        f"Territory: {region} region.\nTerm: two years, renewed yearly.\n"
                        f"Exclusivity: {clause or 'None.'}\nPayment: thirty days from invoice.")
                con.execute("INSERT INTO contracts VALUES (?,?)", (name, text))

    def new_day(self) -> None:
        """Each run replays the same sample day, so yesterday's drafts are cleared."""
        with self._db() as con:
            con.execute("DELETE FROM drafts")

    # -- the single entry point --------------------------------------------
    def call(self, role: str, tool: str, **args):
        if tool not in ROLE_TOOLS.get(role, ()):
            raise PermissionDenied(f"{role} does not have the tool {tool}")
        return getattr(self, "_" + tool)(**args)

    # -- tools ---------------------------------------------------------------
    def _read_tickets(self):
        with self._db() as con:
            return [dict(r) for r in con.execute("SELECT * FROM tickets ORDER BY id")]

    def _save_drafts(self, drafts):
        with self._db() as con:  # drafts only: nothing here sends a reply
            con.executemany("INSERT OR REPLACE INTO drafts VALUES (?, ?, 'draft')",
                            [(d["ticket_id"], d["text"]) for d in drafts])
        return len(drafts)

    def _read_orders(self, region):
        with self._db() as con:
            return [dict(r) for r in con.execute("SELECT * FROM orders WHERE region = ? ORDER BY id", (region,))]

    def _read_stock(self):
        with self._db() as con:
            return {r["item"]: r["qty"] for r in con.execute("SELECT * FROM stock")}

    def _read_claims(self):
        with self._db() as con:
            return [dict(r) for r in con.execute("SELECT * FROM claims WHERE status = 'approved' ORDER BY id")]

    def _prepare_credit_note(self, claim_id, amount, run):
        with self._db() as con:
            con.execute("INSERT INTO prepared_notes VALUES (?,?,?)", (claim_id, amount, run))
        return {"claim_id": claim_id, "amount": amount, "status": "prepared for you to issue"}

    def _issue_credit_note(self, claim_id, amount, run):
        with self._db() as con:
            claim = con.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
            if claim is None or claim["status"] != "approved":
                raise PermissionDenied(f"claim {claim_id} is not approved")
            if abs(claim["amount"] - amount) > 0.005:
                raise ValueError(f"credit note for {claim_id} must match the claim amount {claim['amount']:.2f}")
            cur = con.execute("INSERT INTO credit_notes(claim_id, amount, run) VALUES (?,?,?)", (claim_id, amount, run))
        return {"credit_note": f"CN-{cur.lastrowid:04d}", "claim_id": claim_id, "amount": amount}

    def _list_contracts(self):
        with self._db() as con:
            return [r["name"] for r in con.execute("SELECT name FROM contracts ORDER BY name")]

    def _read_contracts(self, names):
        if len(names) > CONTEXT_LIMIT:
            raise ContextTooLarge(f"{len(names)} contracts do not fit in one context (limit {CONTEXT_LIMIT})")
        with self._db() as con:
            marks = ",".join("?" * len(names))
            return [dict(r) for r in con.execute(f"SELECT * FROM contracts WHERE name IN ({marks}) ORDER BY name", names)]

    # -- for tests and the UI --------------------------------------------------
    def counts(self) -> dict:
        with self._db() as con:
            n = lambda t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            return {"drafts": n("drafts"), "credit_notes": n("credit_notes"), "prepared_notes": n("prepared_notes")}

    def approve_drafts(self) -> None:
        with self._db() as con:
            con.execute("UPDATE drafts SET status = 'approved to send'")

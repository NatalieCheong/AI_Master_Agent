# Company Brain: build the one in charge first

A working showcase of one master agent that runs a company's daily requests, with worker agents added one at a
time, each for a reason. It is the companion project to the blog post
[Before you build an army of agents, build one that is in charge.](https://www.nataliecheong.com/blog/one-master-agent-first)

**[Try the live demo](https://nataliecheong.github.io/AI_Master_Agent/)** in your browser. It runs as a scripted demo; the real master agent, checks and brain files run when you start the Python server.

![The team growing in a 3D view. The master agent runs the day alone, then a ticket replies worker is added and has a result sent back, then two order check workers are added and run in parallel.](docs/demo.gif)

The recording shows the first steps of the story, sped up:

1. **The master agent alone.** It handles the day's four jobs itself, and asks you one question it has no decision for.
2. **A ticket replies worker is added.** Its first result fails the brief and is sent back before anything reaches you.
3. **Two order check workers are added.** They run in parallel and report back separately.

Sample Pantry Co is a fictional maker of instant coffee, breakfast cereal, cocoa drink, bottled water and pet
food. All figures are sample data.

## The idea

A picture of an AI-run business often has many agents all messaging one another. The post argues for a different
start: build one agent that is in charge, and add others only when that one needs help.

![How the system is arranged. You give the master agent a goal and get back a checked answer. The master agent holds the company brain, sends a brief to each worker and receives each result. The workers are the ticket replies worker, the order check workers, the credit notes worker with its own permissions, and the contract readers. Workers never talk to each other.](docs/diagram.png)

Workers never talk to each other. Every message goes to or from the master agent.

## What the system does

**One workflow.** The master agent handles the day's distributor and customer requests: 12 support tickets,
the day's orders, approved damaged-goods claims, and a retailer question that needs every distributor contract.

**The company brain.** Four things the master agent holds, kept as plain files in [`brain/`](brain):

| File | What it holds |
|---|---|
| `business.md` | How the business works |
| `rules.md` | What must never happen, and what needs your approval first |
| `decisions.md` | The history: what was decided and why |
| `examples/` | What good looks like: work you were happy with |

**Handoffs.** When a worker exists for a job, the master agent writes a brief with five lines (Task, Inputs,
Done when, Limits, Return), then checks the result against the "done when" line. A result that fails is sent
back with the reason. Nothing reaches you unchecked.

**When to add a worker.** The four reasons from the post, each adding one kind of worker:

| What the master agent notices | What gets added | How it is enforced |
|---|---|---|
| The same narrow task comes up every day | A ticket replies worker with its own brief | It holds only the ticket tools |
| Several pieces of work could run at the same time | Two order check workers, north and south | They run on separate threads and report separately |
| A task needs access the others should not have | A credit notes worker | Only its role may issue a credit note; the master agent cannot |
| One job needs more material than fits in one context | Two contract readers | One agent can read six contracts; there are twelve |

A worker can only be added after you accept a result from the team so far, one at a time.

**The history is used.** In the first run the master agent asks you what to offer after a late delivery. Your
answer goes into `decisions.md`, and it is not asked again.

**The model can be swapped.** Change the model underneath and the brain files stay exactly as they were.

## The screen

![The system screen with the full team: the growth timeline, the master agent chat, the 3D view, today's run, when to add a worker, and the company brain.](docs/screenshot.png)

- **How the team grows.** A timeline from the master agent alone to the full team. "Play the whole story" runs it unattended.
- **Master agent.** Run the day, answer its question, accept the result.
- **3D view.** You, the master agent with the brain around it, and each worker as it joins. Drag to rotate.
- **Today's run.** Each job: done by the master itself, or handed off with a brief and checked.
- **When to add a worker.** The four reasons, unlocked one at a time.
- **Company brain.** The four files, with everything added since the start.
- **Group chat.** A switch to the other structure, where six agents message one another and nobody owns the result. This part is a scripted illustration of the idea, not measured data.

## Run it

Python 3.10 or later. The server uses only the standard library.

```bash
git clone https://github.com/NatalieCheong/AI_Master_Agent.git
cd AI_Master_Agent
python -m master_agent.server
```

Open http://127.0.0.1:8000.

With no API key there are two **scripted models**. They write the ticket replies from templates, in two slightly
different voices, so you can swap between them and see the brain stay the same. The scripted worker also forgets
the policy section on two replies in its first attempt, on purpose, so the check has something real to catch.

To let Claude do the writing, install the SDK and set a key:

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your-key
python -m master_agent.server
```

Two Claude models then appear in the model switch. The model writes the ticket replies, reads the contracts and
words the final answer. Who does which job, and whether a result passes, is decided in code.

The `docs/` folder also works as a static site with no backend, which is how the
[live demo](https://nataliecheong.github.io/AI_Master_Agent/) is served. In that case the page says so and follows
a script in the browser.

## Tests

```bash
pip install pytest
python -m pytest
```

The tests are the post's claims, written so they can fail:

- The master agent alone finishes the day, and says what it could not do.
- Workers stay locked until you accept a result, and are added one at a time.
- A result that fails its brief is sent back. A worker that never gets it right is not reported as done.
- Workers only ever exchange messages with the master agent.
- Only the credit notes worker can issue a credit note.
- One context cannot hold every contract, but two readers can.
- A decision is asked once, then reused.
- Swapping the model leaves every brain file unchanged.
- Accepted work becomes an example.

## Where things are

| Path | What it holds |
|---|---|
| `brain/` | The company brain, as files |
| `master_agent/master.py` | The master agent: briefs, handoffs, the run, and your side of it |
| `master_agent/checks.py` | Each "done when" line as a check in code |
| `master_agent/company.py` | Sample Pantry Co's systems, with a tool list per role |
| `master_agent/brain.py` | Reading and adding to the brain files |
| `master_agent/models.py` | The scripted models and the Claude models |
| `master_agent/server.py` | The web server and JSON API |
| `docs/` | The front end, including the 3D view in `scene.js` |
| `tests/` | The tests |

## What is real and what is simulated

- The briefs, checks, send-backs, permissions, brain files and message log are real code that runs on every request.
- The company, its tickets, orders, claims and contracts are sample data in a local SQLite file. Each run replays the same sample day.
- The "context" limit of six contracts is a fixed number that stands in for a model's context window.
- The comparison with examples is a simple check of greeting, length and sign-off for the scripted models. With Claude, the examples are also given to the model.
- The 3D view is drawn on a plain canvas with a hand-written projection. It uses no 3D library.
- This is a personal showcase of one idea. It is not a product.

## Licence

Released under the [MIT License](LICENSE).

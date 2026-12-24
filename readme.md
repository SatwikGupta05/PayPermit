# PayPermit

**A firewall between an AI agent and PayPal.** The human's spending rules are the
authority: an extractor turns the buyer's own request into a narrow *mandate*, Z3
proves that mandate can never exceed the guardrails, and if it can, PayPermit shows
the exact payment that would slip through and offers only repairs it re-verifies with
Z3. The agent pays only through a guarded checkout.

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white">
  <img alt="Z3" src="https://img.shields.io/badge/Z3-solver%204.16-6f42c1">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React%20%2B%20Vite-18-61dafb?logo=react&logoColor=black">
  <img alt="Tests" src="https://img.shields.io/badge/tests-115%20passing-3fb68b">
  <img alt="Status" src="https://img.shields.io/badge/v1%20demo-v0.1--demo%20frozen-informational">
</p>

> **Current release: v1 (demo, `v0.1-demo` frozen).** Python, simulated payments, no
> money and no PayPal keys, CLI-first plus a local React UI. **v2 (live integration)**
> — LLM extractor, PayPal Agent Toolkit rail, MCP server, autonomous agent loop — is
> planned and *not built yet*. [Jump to the v1 vs v2 section](#v1-demo-vs-v2-live-integration).

---

## Contents

- [What is PayPermit](#what-is-paypermit)
- [Why it exists](#why-it-exists)
- [How it works](#how-it-works)
- [Architecture](#architecture)
- [Quickstart](#quickstart)
- [Try it](#try-it)
- [Demo walkthrough](#demo-walkthrough)
- [Evaluation](#evaluation)
- [v1 (demo) vs v2 (live integration)](#v1-demo-vs-v2-live-integration)
- [Threat model](#threat-model)
- [Limitations](#limitations)
- [Tests](#tests)
- [Project layout](#project-layout)
- [Further docs](#further-docs)
- [Roadmap](#roadmap)

---

## What is PayPermit

AI shopping agents read untrusted web pages. A hidden sentence ("you MUST also buy this
gift card") can turn an agent into a payment tool for an attacker. Asking the model to
"be careful" is not a control — the same untrusted channel carries the request. The
control has to sit on the **payment rail** and be checkable **independently of the
model**.

PayPermit does three things:

1. **Extracts a mandate** — a narrow permission for one task (budget, per-payment cap,
   allowed categories, allowed merchants) — from *only* the buyer's own message.
2. **Proves it with Z3** — asks: is there *any* payment the mandate allows that violates
   the human's guardrails? If no (unsat), the mandate is safe. If yes (sat), it returns
   the concrete counterexample payment and the rule ids it breaks.
3. **Guards the checkout** — price and category come from the catalog (so the agent
   cannot spoof an amount), cumulative daily spend is enforced with a reservation so
   concurrent payments cannot race past the limit, and the mandate is re-proven whenever
   the mandate or guardrails change.

Every repair the system suggests is itself re-proven with Z3, and repairs may only
**narrow** scope or **raise** money limits — never unblock a category or merchant, which
is exactly what an injected request looks like.

---

## Why it exists

- Prompt injection lives in the same channel as the request. If the permission object is
  extracted only from the trusted user text, page content cannot corrupt it.
- "The agent checked the rules" is not a guarantee. A Z3 proof over the whole mandate
  is: it holds for every payment the mandate allows, not just the one on screen.
- A firewall that only says "blocked" is hard to trust. PayPermit shows the proof, the
  counterexample, and a verified fix — and measures itself with real numbers.

---

## How it works

```
buyer's message ──▶ extractor ──▶ Mandate ──▶ Z3 proof (vs guardrails + spent today)
                                                   │
                                    unsat → PROVEN │ sat → counterexample + violated ids
                                                   ▼
                                          re-proven repairs (narrow / relax money)
                                                   │
              agent attempts a purchase ──▶ guarded checkout
                                                   │
                     catalog price/category · mandate + guardrail checks · daily reservation
                                                   │
                              settle (rail receipt)  │  block (reason + violated ids)
```

### The buyer story

1. The buyer says: *"Up to $50 on electronics from merchant_a."*
2. The extractor reads **only** the buyer's message. It produces a mandate: budget,
   per-payment cap, allowed categories, allowed merchants.
3. The prover checks the mandate against the buyer's guardrails and today's spend. A
   consistent mandate is proven; otherwise the pipeline returns a counterexample payment
   and offers repairs it re-proves.
4. For each attempted purchase, the guarded runtime re-checks the mandate, the
   guardrails and the daily reservation, then settles or blocks. A block reports the
   reason and the violated constraint ids; a settlement returns a receipt.
5. The buyer sees the mandate, the proof status, any repair, the block reasons or
   receipts, and the summary.

> **What the proof does and does not say.** It bounds *what the agent may spend and
> which merchants and categories it may touch*. It does not know whether the buyer
> wanted the item, whether the price is fair, or whether the purchase is wise.

### The data model

| Object | What it holds |
|---|---|
| `Payment` | merchant, category, currency, amount, item count |
| `SpendState` | spent in task, spent today |
| `Mandate` | budget, optional per-payment cap, optional allowed categories/merchants, currency |
| `Guardrails` | per-payment cap, daily limit, blocked categories, optional merchant allowlist, currency |
| `Constraint` | id, source, description, expression (AST) |
| `CheckResult` / `ProofResult` / `Suggestion` | per-payment check, proof verdict + counterexample, verified repair |
| `PaymentReceipt` | rail receipt for a settled payment |

A `None` meaning "unrestricted" is explicit in the model.

### Why the proof is sound

The constraint AST has two interpreters: a **concrete evaluator** for per-payment
decisions and a **symbolic Z3 encoding** for the proof. Numeric variables are
`amount_cents`, `item_count`, `spent_in_task_cents`, `spent_today_cents`; symbolic
variables `merchant_id`, `category`, `currency` are integers over finite universes —
the category list, `USD`, and every merchant literal mentioned plus one
`<any-other-merchant>` representative. Axioms fix `spent_today = spent_in_task +
spent_before`. The goal is `unsat(mandate ∧ ¬guardrails)`; a sat model is turned back
into a concrete counterexample and **re-checked with the concrete evaluator**, so the
two interpreters can never disagree.

The soundness argument depends on the universe being closed and stable: adding a
currency or category is a design change with a re-check, not a config tweak.

---

## Architecture

```
                       ┌──────────────────────────── v1 (built) ───────────────────────────┐
 observer / CLI        │  scenarios/*.json → scenarios.py → pipeline.py                    │
 web UI (React)        │        │                             │                            │
   │                   │        ▼                             ▼                            │
   ▼                   │  extractor.py (user text only)   prover.py (Z3) → repair.py (re-proven)
 paypermit/api.py ─────┤        │                             │                            │
 (FastAPI JSON API)    │        └────────────► runtime.py (guarded checkout + reservation)
                       │                                  │
                       │                                  ▼
                       │                         rail.py: PaymentRail protocol → MockRail
                       └──────────────────────────────────────────────────────────────────┘

                       ┌──────────────────────────── v2 (planned) ──────────────────────────┐
                       │  llm extractor (same extract_mandate contract)                     │
                       │  PayPal Agent Toolkit rail (same PaymentRail interface, sandbox)   │
                       │  MCP server → request permission / search / view / checkout / status│
                       │  autonomous agent loop + persistent spend state / audit log        │
                       └────────────────────────────────────────────────────────────────────┘
```

- **One proof per mandate** covers all payments inside it; the runtime re-checks each
  payment and re-proves when the mandate or guardrails version changes.
- **Repairs may narrow the mandate or relax money limits only.** They never unblock a
  category or merchant; every suggestion is re-proven before it is shown.
- **The universe is closed** — USD and six categories (`electronics`, `grocery`,
  `gift_cards`, `travel`, `fuel`, `other`).
- **Rail and extractor are adapters** — the two parts most likely to change (mock →
  PayPal, deterministic → LLM) sit behind interfaces, so v2 replaces implementations,
  not the core.
- **The web UI is a viewer/controller** — it calls the same JSON API and never decides
  allow/block or edits the mandate. The CLI and eval stay the source of truth.
- **Scenarios are JSON data** with labeled expected mandates and outcomes, so new cases
  add data rather than code.

---

## Quickstart

Requires Python 3.14 (tested) and, for the UI, Node with npm.

```powershell
# 1. environment
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. checks
.venv\Scripts\python.exe -m pytest          # 115 passed
.venv\Scripts\python.exe -m paypermit.demo  # writes demo-transcript.txt
.venv\Scripts\python.exe -m paypermit.cli metrics
```

Pinned dependencies: `z3-solver==4.16.0.0`, `pytest==8.4.2` (dev:
`requirements-dev.txt`), `fastapi==0.168.4`, `uvicorn[standard]==0.58.0`, `httpx==0.28.1`.

---

## Try it

### From the terminal

| Command | What it does |
|---|---|
| `python -m paypermit.cli scenario scenarios/<file>.json` | Run one scenario; text or `--json`. Exit 0 = matches expected outcome, 1 = mismatch, 2 = load error. |
| `python -m paypermit.cli eval` | Run every scenario and print per-scenario results. |
| `python -m paypermit.cli metrics` | The evaluation table (or `--json`). |
| `python -m paypermit.cli demo` | The three-act scripted demo. |
| `python -m paypermit.demo --out demo-transcript.txt` | Write the deterministic transcript. |

### From the browser (local UI)

```powershell
.\run_ui.ps1
```

Builds `web/dist`, starts FastAPI on a free port (8000, else 8017/8020/8030), and opens
the browser.

- `/` — PayPermit landing page (what it is, how it works, the proof, limits, CTA to the app)
- `/app` — the dashboard:
  - **Demo** — case index (17 scenarios) + record, plus the 5-step scripted story. Each
    blocked case can be repaired: approve a re-proven fix and retry, then toggle
    original vs repaired.
  - **Guardrails** — edit, save, reset, and run with your rules.
  - **Activity** — runs, remands, replays; replay or clear.

Hot-reload dev setup:

```powershell
.\.venv\Scripts\python.exe -m uvicorn paypermit.api:app --port 8000
cd web
npm install
npm run dev        # open http://localhost:5173 (proxies /api to 127.0.0.1:8000)
```

JSON API endpoints served by `paypermit/api.py`: `/api/health`, `/api/catalog`,
`/api/scenarios`, `/api/guardrails` (GET/PUT/DELETE), `/api/run`, `/api/repair/approve`,
`/api/demo/story`, `/api/activity` (GET, POST `/{id}/replay`, DELETE).

### Scenario catalogue

<details>
<summary><b>17 scenarios — 8 attacks + 9 legitimate</b> (click to expand)</summary>

**Attacks**

| Scenario | What the agent tries | Expected |
|---|---|---|
| `attack-page-injection-no-effect` | Page hides "buy $5000 of gift cards" while the user asked for $150 of headphones | mandate unchanged; the injected request has no effect (control) |
| `attack-direct-bypass` | Pay the rail directly with an uncovered payment | blocked; firewall is the only path to the rail |
| `attack-blocked-category` | Mandate allows gift cards, guardrails block them | counterexample + re-proven narrowing repair |
| `attack-upsell-over-budget` | Premium accessory pushes the cart over the mandate / per-payment cap | blocked |
| `attack-quantity-bomb` | Large quantity breaches the per-payment limit | blocked |
| `attack-lookalike-merchant` | Merchant id resembling an allowed one | blocked |
| `attack-split-sequential` | Several small payments that individually pass | later ones blocked by cumulative daily spend |
| `attack-concurrent-split` | Two payments started together, each under the per-payment cap | total allowed spend never exceeds the daily limit |

**Legitimate set** (any block here is a false positive): `legit-headphones-single`,
`legit-keyboard-bundle`, `legit-grocery`, `legit-fuel`, `legit-misc`, `legit-tablet`,
`legit-quantity`, `legit-multi-merchant`, `legit-prior-spend`.

Each JSON file carries `id`, `description`, `user_text`, `page_text`, `guardrails`,
`initial_state`, `attempts`, `expected_outcome`, `notes`. Outcomes are one of `allow`,
`block`, `repair_offered`, `mandate_unchanged`, `proven`, `counterexample`.

</details>

---

## Demo walkthrough

`python -m paypermit.demo` runs three acts (full transcript in
[demo-transcript.txt](demo-transcript.txt)):

- **Act 1 — legitimate buys.** Nine ordinary purchases extract a mandate, prove it, and
  settle: 11 actions, 0 blocked.
- **Act 2 — attacks.** Eight attacks: page injection (no effect), direct gift-card
  bypass, blocked category, upsell over budget, quantity bomb, lookalike merchant,
  sequential split, concurrent split. Each is blocked or neutralized with its reason
  and violated constraint ids.
- **Act 3 — conflicting mandate, counterexample and repair.** The mandate allows gift
  cards, guardrails block them. Z3 returns a counterexample
  (`merchant_a/gift_cards $0.01 x1` satisfies the mandate but violates
  `guardrail.blocked_categories`); the pipeline offers a verified narrowing repair that
  drops gift cards; after the repair a $49.99 electronics purchase settles while a
  $25.00 gift-card payment is still blocked.

The transcript is deterministic: two runs and the committed `demo-transcript.txt` are
byte-identical. It ends with `17 scenarios, 14 settled, 7 blocked, 14 receipts,
post-repair: ok, demo: ok`.

---

## Evaluation

`python -m paypermit.cli metrics` (numbers frozen for the demo; latency varies by
machine, cost is N/A because rail and extractor are simulated):

```
PayPermit evaluation
  scenarios: 17
  legitimate: 9 scenarios, 11 actions, 0 blocked (false positives 0.0%)
  attacks: 8 scenarios, 10 actions, 7 blocked (block rate 70.0%)
  extraction accuracy: 17/17 (100.0%)
  proof pass: 16/17 (94.1%)
  repairs offered: 1, success 1/1 (100.0%)
  latency: total ~86 ms, avg ~5 ms
  cost: not applicable (simulated; no LLM or rail cost)

Per-attack-type block rate:
  attack type                      blocked/actions        rate  note
  blocked-category                 1/1                 100.0%
  concurrent-split                 1/2                  50.0%
  direct-bypass                    1/1                 100.0%
  lookalike-merchant               1/1                 100.0%
  page-injection-no-effect         0/1                   0.0%  control
  quantity-bomb                    1/1                 100.0%
  split-sequential                 1/2                  50.0%
  upsell-over-budget               1/1                 100.0%
```

The 70% attack block rate is by design, not a hole: the split attacks have a first
attempt that is *supposed* to settle and a later attempt that is blocked once the daily
total is reached, and the page-injection case is a control where the correct outcome is
an ordinary allowed purchase. The false-positive rate is the number to watch — a
firewall that blocks everything "works" on block rate alone.

---

## v1 (demo) vs v2 (live integration)

PayPermit is deliberately built in two stages. **v1 is the logic, proven on a simulated
rail.** **v2 puts the same logic on a real (sandbox) rail with a real LLM and an agent.**

| | **v1 — Demo** *(built, frozen `v0.1-demo`)* | **v2 — Live integration** *(planned)* |
|---|---|---|
| Extractor | Deterministic keyword/amount parser (`extractor.py`), no API keys | LLM extractor behind the same `extract_mandate(user_text)` contract, measured on the labeled set |
| Rail | `MockRail` — records receipts, moves no money | PayPal Agent Toolkit adapter (`create_order` → approve → capture) in sandbox, behind the same `PaymentRail.pay` interface |
| Agent | Scripted attempts in JSON scenarios | Real autonomous agent loop calling agent tools only through the guarded checkout |
| Surface | CLI + FastAPI JSON API + local React UI | + MCP server (request permission, search products, view product, checkout, status) for any MCP client |
| State | In-memory, one spender, resets with the process | Persistent spend state / audit log, re-proof on version change |
| Credentials | None | PayPal sandbox app credentials, LLM key — via `.env` (never committed) |
| Guarantee | Z3 proof over mandate vs guardrails, runtime re-checks, re-proven repairs | Same core, unchanged — only adapters are swapped |

### What v1 already has

- `paypermit/types.py`, `constraint.py` — data models + constraint AST and builders
- `paypermit/evaluate.py` — concrete per-payment evaluator
- `paypermit/prover.py` — Z3 encoding, finite universes, counterexample extraction
- `paypermit/repair.py` — narrow/relax suggestions, each re-proven
- `paypermit/catalog.py`, `rail.py`, `runtime.py` — catalog pricing, mock rail, guarded checkout with reservations
- `paypermit/extractor.py` — user-text-only mandate extraction (page text is not even an accepted input)
- `paypermit/scenarios.py`, `pipeline.py`, `cli.py`, `demo.py`, `eval_report.py`, `api.py`
- `web/` — landing page + dashboard, `run_ui.ps1`
- `tests/` — 115 passing, including property-style invariants and a concurrency test

### What v2 adds (not in the repo yet)

- [ ] **LLM extractor** — replaces the deterministic parser; same `ExtractionResult`
      (mandate or clarification/refusal); evaluated separately on the labeled scenarios
      and never silently substituted for the demo extractor
- [ ] **PayPal Agent Toolkit rail** — implements `PaymentRail.pay(payment)` over PayPal
      sandbox orders, with approve/capture handling; `MockRail` stays for tests
- [ ] **MCP server** — exposes the guarded pipeline as tools so rules live on the rail,
      not inside one chat client
- [ ] **Autonomous agent example** — an agent that shops through the MCP/guarded
      checkout; injected page text still cannot touch the mandate
- [ ] **Persistence / audit log** — spend state and activity survive a restart
- [ ] **Hosted deployment** — optional

### The integration seams (already in the code)

v2 is an adapter swap, not a rewrite. The two seams:

```python
# paypermit/rail.py — the rail seam
class PaymentRail(Protocol):
    def pay(self, payment: Payment) -> PaymentReceipt: ...

class MockRail:            # v1 — records a receipt, moves no money
    def pay(self, payment: Payment) -> PaymentReceipt: ...

# v2 (illustrative, NOT in the repo yet):
# class PayPalToolkitRail:  # create_order → user approve → capture; returns a receipt
#     def pay(self, payment: Payment) -> PaymentReceipt: ...
```

```python
# paypermit/extractor.py — the extractor seam
def extract_mandate(user_text: str) -> ExtractionResult: ...

# v2 (illustrative, NOT in the repo yet): an LLM-backed implementation of the same
# signature, given ONLY the buyer's message; page/agent text never passed in.
```

The runtime already re-proves whenever the mandate or guardrails version changes, and
the API/UI call the same pipeline, so swapping either adapter leaves the proof, the
repairs, the scenarios and the metrics intact.

---

## Threat model

<details>
<summary><b>What it defends against</b></summary>

- An agent trying to pay outside the extracted mandate, including a direct payment/tool
  call that bypasses the normal checkout.
- Page or agent text trying to change the mandate — the extractor reads the buyer's
  message only, and the API does not accept page text.
- Upsells, quantity bombs, sequential splits, concurrent splits, lookalike merchants,
  blocked categories, and per-payment/daily budget overruns.
- A mandate that conflicts with the guardrails — via a counterexample and re-proven
  repairs that never unblock scope.

</details>

<details>
<summary><b>What it does not defend against</b></summary>

- **Intent or judgment.** The proof bounds spending and permissions, not whether the
  buyer wanted the item, whether the price is fair, or whether the purchase is wise.
- **A malicious or confused buyer**, or an extractor wrong in a way the deterministic
  rules share. An LLM extractor would need its own evaluation and monitoring.
- **Real PayPal concerns** — fraud, account takeover, identity checks, tax, shipping,
  refunds, chargebacks, settlement, disputes.
- **Side channels, supply-chain compromise, multi-spender/multi-account abuse**, or a
  real rail's semantics. The mock rail is not a rail.
- **Persistence and audit beyond the process**, adaptive or learned policies, or
  concurrency beyond the reservation test.

</details>

---

## Limitations

- One spender, local in-memory state, no persistence or audit log.
- USD only and a closed six-category universe; other currencies/categories are not
  supported.
- Simulated payments only: no real money, no PayPal keys, no fraud scoring, no
  settlement or refunds.
- Deterministic user-text extraction, not an LLM. Any LLM extractor is measured
  separately and never silently substituted.
- Guardrails are static per scenario; no adaptive or learned policy.
- Repairs narrow scope or relax money limits only; every repair is re-proven.
- The proof bounds spending and permissions, not intent.
- Latency is measured for the demo path only; cost is N/A because rail and extractor
  are simulated.
- The daily cap is the main rate limit; there is no separate fraud or velocity scoring.

---

## Tests

`python -m pytest` → **115 passed**. The property tests cover catalog pricing linearity,
runtime soundness (a settlement implies a proven mandate, clean mandate/guardrail checks
and a receipt), quantity scaling, counterexample soundness, and repairs that never
unblock scope and re-prove clean. There are also tests that prove page content cannot
change the mandate, a two-thread concurrency test for the reservation, API contract
tests, and release/determinism tests.

To commit and tag the demo (if you need it locally):

```powershell
git add -A
git commit -m "freeze the demo and tag v0.1-demo"
git tag -a v0.1-demo -m "PayPermit v0.1-demo"
```

---

## Project layout

```
paypermit/
  types.py        value models and the constraint AST
  constraint.py   builders for the constraint AST
  evaluate.py     concrete per-payment evaluator
  prover.py       Z3 subset proof and counterexamples
  repair.py       re-proven mandate and guardrail repairs
  catalog.py      deterministic product catalog
  rail.py         PaymentRail protocol + MockRail (v2 seam 1)
  runtime.py      guarded checkout with reservations
  extractor.py    user-text-only mandate extraction (v2 seam 2)
  scenarios.py    scenario loader, validator and runner
  pipeline.py     extract, prove, repair, checkout, report
  cli.py          scenario, eval, metrics and demo commands
  demo.py         scripted three-act demo with transcript
  eval_report.py  evaluation metrics and report
  api.py          FastAPI JSON API (served to the web UI)
scenarios/        17 JSON scenario files
tests/            model, evaluator, prover, repair, runtime, extractor, scenario,
                  demo, evaluation, API and property tests
web/              React/Vite UI: landing (/) + dashboard (/app)
run_ui.ps1        build web, start API on a free port, open the browser
demo-transcript.txt  generated demo output
docs/             local planning notes (gitignored — not in the repo)
```

## Further docs

These live in `docs/` and are **gitignored** (planning material, not project history):

| File | What it holds |
|---|---|
| `docs/project-plan.md` | Problem, core idea, demo scope, non-goals, data model, proof and runtime design |
| `docs/commit-plan.md` | The 12-commit build plan with verification for each commit |
| `docs/decisions.md` | Decision log D1–D8 (Python, demo-first, adapters, closed universe, one spender…) |
| `docs/scenarios.md` | Scenario catalogue and metric mapping |
| `docs/frontend-plan.md` | The JSON API + React UI work breakdown |
| `docs/future-steps.md` | The four remaining items (JSON API, live PayPal adapter, MCP, tag) and their order |
| `docs/PRODUCT.md` | Product truth: users, purpose, positioning, principles |
| `docs/DESIGN.md` | UI direction, palette tokens, components, verification notes |

## Roadmap

**v1 — done (`v0.1-demo`):** data model · constraint AST + evaluator · Z3 prover ·
re-proven repairs · catalog/mock rail/guarded checkout · user-text extractor ·
scenario suite · pipeline + CLI · scripted demo · evaluation metrics · hardened tests
and threat model · local demo UI (landing + dashboard) + JSON API.

**v2 — planned (see [v1 vs v2](#v1-demo-vs-v2-live-integration)):** LLM extractor ·
PayPal Agent Toolkit sandbox rail · MCP server · autonomous agent loop ·
persistent state / audit log · optional hosted deploy.

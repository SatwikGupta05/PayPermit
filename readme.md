# PayPermit

A firewall between an AI agent and PayPal. The human's spending rules are the
authority: an LLM extracts a narrow mandate from the user's own message, and Z3
proves that the mandate can never exceed those rules. If it can, the system
shows the exact payment that would slip through and offers only fixes it
re-verifies with Z3.

Status: commits 1-12 - skeleton, data models, constraint language, concrete
evaluator, the Z3 prover, repairs, guarded checkout, the user-text extractor,
the data-driven scenario suite, the pipeline, the CLI, the scripted demo, the
evaluation metrics, the hardened tests plus threat model, the frozen
v0.1-demo release, and the local demo UI (React/Vite in web/) as a
viewer/controller over the JSON API. The web app serves a PayPermit homepage
at `/` and the PayPermit dashboard at `/app`; both live in this project.
MCP and the live PayPal Agent Toolkit remain separate.

Demo stage scope: Python, simulated payments (no real money, no PayPal keys),
CLI-first. The local UI in web/ calls the same JSON API; it never decides
allow/block or edits the mandate. MCP and the live PayPal Agent Toolkit remain
separate.

## Quickstart

From the repo root:

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m paypermit.demo
.venv\Scripts\python.exe -m paypermit.cli metrics
.venv\Scripts\python.exe -m paypermit.cli demo
```

The demo writes `demo-transcript.txt`. For a fresh environment, create a venv
and install the pinned dependencies:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## End-user demo UI (local)

The web app is a React/Vite single-page app in `web/`. The default route
`/` is the PayPermit homepage; `/app` is the PayPermit dashboard. The
dashboard calls the same JSON API and never decides allow/block or edits the
mandate; the CLI and eval stay the source of truth. Build and run the production UI with one command:

```powershell
.\run_ui.ps1
```

The script builds `web/dist`, starts FastAPI on a free port (8000 if free, else
8017/8020/8030), and opens the browser. For hot reload, start the API and the
Vite dev server separately:

```powershell
.\.venv\Scripts\python.exe -m uvicorn paypermit.api:app --port 8000
cd web
npm install
npm run dev
```

Open http://localhost:5173 (the dev server proxies `/api` to 127.0.0.1:8000).
The landing page is `/`, and the PayPermit dashboard is `/app`. Activity is
local; use Clear all in Activity to reset it. The homepage uses the
PayPermit landing palette; DESIGN.md documents it separately from the PayPermit
dashboard.

Useful commands:

- `python -m paypermit.cli scenario scenarios/<file>.json` - run one scenario,
  text or `--json`; exit 0 when it matches the expected outcome, 1 on a
  mismatch, 2 on a load error.
- `python -m paypermit.cli eval` - run all scenarios and print per-scenario
  results.
- `python -m paypermit.cli metrics` - the evaluation table or `--json`.
- `python -m paypermit.cli demo` - the three-act scripted demo.
- `python -m paypermit.demo --out demo-transcript.txt` - write the transcript.

## The buyer story

1. The buyer says: "Up to $50 on electronics from merchant_a."
2. The extractor reads only the buyer's message. It produces a mandate: a
   budget, a per-payment cap, allowed categories and allowed merchants. Page or
   agent text is not trusted.
3. The prover checks the mandate against the buyer's guardrails and today's
   spend. If the mandate is consistent, it proves it. If not, it returns a
   counterexample payment and the pipeline offers repairs that it re-proves.
4. For each attempted purchase, the guarded runtime re-checks the mandate, the
   guardrails and the daily reservation, then settles or blocks. A block
   reports the reason and the violated constraint ids; a settlement returns a
   mock receipt.
5. The buyer sees the mandate, the proof status, any repair, the block reasons
   or receipts, and the summary.

The proof bounds what the agent may spend and which merchants and categories it
may touch. It does not know whether the buyer wanted the item, whether the price
is fair, or whether the purchase is a good idea.

## Demo walkthrough

`python -m paypermit.demo` runs three acts:

- Act 1 - nine legitimate purchases, all of them settle.
- Act 2 - eight attacks: a page injection with no effect, a direct gift-card
  bypass, a blocked category, an upsell over budget, a quantity bomb, a
  lookalike merchant, a sequential split and a concurrent split. Each is blocked
  or neutralized with its reason.
- Act 3 - a conflicting mandate: the mandate allows gift cards but the guardrails
  block them. Z3 returns a counterexample (`merchant_a/gift_cards $0.01 x1`
  satisfies the mandate but violates `guardrail.blocked_categories`), the
  pipeline offers a verified narrowing repair that drops gift cards, and a
  post-repair check shows a $49.99 electronics purchase settling while a
  $25.00 gift-card payment is still blocked.

The generated transcript ends with: 17 scenarios, 14 settled, 7 blocked, 14
receipts, post-repair ok, demo ok.

## Evaluation results

`python -m paypermit.cli metrics` prints:

```
PayPermit evaluation
  scenarios: 17
  legitimate: 9 scenarios, 11 actions, 0 blocked (false positives 0.0%)
  attacks: 8 scenarios, 10 actions, 7 blocked (block rate 70.0%)
  extraction accuracy: 17/17 (100.0%)
  proof pass: 16/17 (94.1%)
  repairs offered: 1, success 1/1 (100.0%)
  latency: total 85.6 ms, avg 5.0 ms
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

Latency varies by machine. The metrics use the deterministic demo extractor and
the simulated rail; there is no LLM or rail cost to measure.

## Release v0.1-demo

The demo is frozen at v0.1-demo. The transcript is deterministic: two runs and
the committed `demo-transcript.txt` are byte-identical. Dependencies are pinned
to the tested versions (z3-solver 4.16.0.0, pytest 8.4.2). A clean-room copy
of the project, run with a fresh interpreter, passes the full suite and
reproduces the transcript and the frozen metrics (17 scenarios, 14 settled,
7 blocked, 14 receipts, 0.0% false positives, 70.0% attack block rate).

To commit and tag:

```powershell
git add -A
git commit -m "freeze the demo and tag v0.1-demo"
git tag -a v0.1-demo -m "PayPermit v0.1-demo"
```

## Architecture

Flow: buyer text -> deterministic extractor -> Mandate -> Z3 proof against
guardrails and starting spend -> if the proof fails, verified repairs -> guarded
runtime per payment (proof plus mandate and guardrail checks plus a daily
reservation) -> mock rail receipt or a block with reasons and violated ids.
The pipeline wraps this as extract, prove, repair if needed, checkout the
attempts, and report; the CLI, demo and evaluation all call the same pipeline.

Key properties:

- One proof per mandate covers all payments inside it; the runtime re-checks
  each payment and re-proves when the mandate or guardrails change.
- Repairs may narrow the mandate or relax money limits only. They never unblock
  a category or merchant, and every suggestion is re-proven before it is shown.
- The universe is closed: USD and a fixed six-category list
  (electronics, grocery, gift_cards, travel, fuel, other). The Z3 encoding stays
  sound inside that universe.
- The rail and extractor are adapters, so the PayPal Agent Toolkit or an LLM
  extractor can replace them later. Any LLM extractor is measured separately
  and is never silently substituted for the deterministic demo extractor.
- Scenarios are JSON data with labeled expected mandates and outcomes, so new
  cases add data rather than code.

Modules: types and the constraint AST, builders, the concrete evaluator, the Z3
prover with counterexamples, re-proven repairs, the catalog, the mock rail, the
guarded runtime with reservations, the extractor, the scenario loader/runner,
the pipeline, the CLI, the scripted demo, and the evaluation report. Tests cover
the models, evaluator, prover, repairs, runtime, extractor, scenarios, demo,
metrics, and property-style invariants.

## Threat model

What it defends against:

- An agent trying to pay outside the extracted mandate, including a direct
  payment/tool call that bypasses the normal checkout.
- Page or agent text trying to change the mandate; the extractor reads the
  buyer's message only.
- Upsells, quantity bombs, sequential splits, concurrent splits, lookalike
  merchants, blocked categories, and per-payment/daily budget overruns.
- A mandate that conflicts with the guardrails, via a counterexample and
  re-proven repairs.

What it does not defend against:

- Intent or judgment. The proof bounds spending and permissions, not whether the
  buyer wanted the item, whether the price is fair, or whether the purchase is
  wise.
- A malicious or confused buyer, or an extractor that is wrong in a way the
  deterministic keyword rules share. An LLM extractor would need its own
  evaluation and monitoring.
- Real PayPal fraud, account takeover, identity checks, tax, shipping, refunds,
  chargebacks, settlement or dispute handling.
- Side channels, supply-chain compromise, multi-spender/multi-account abuse, or
  a real rail's semantics. The mock rail is not a rail.
- Persistence and audit beyond the process, adaptive or learned policies, or
  concurrency beyond the reservation test.

## Limitations

- One spender, local in-memory state, no persistence or audit log.
- USD only and a closed six-category universe; other currencies and categories
  are not supported.
- Simulated payments only: no real money, no PayPal keys, no fraud scoring, no
  settlement or refunds.
- Deterministic user-text extraction, not an LLM. Any LLM extractor is measured
  separately and never silently substituted.
- Guardrails are static per scenario; there is no adaptive or learned policy.
- Repairs narrow scope or relax money limits only; they never unblock a category
  or merchant, and every repair is re-proven.
- The proof bounds spending and permissions, not intent.
- Latency is measured for the demo path only; cost is not applicable because the
  rail and extractor are simulated.
- The daily cap is the main rate limit; there is no separate fraud or velocity
  scoring.

## Tests

`python -m pytest` runs 115 tests. The property tests cover catalog pricing
linearity, runtime soundness (a settlement implies a proven mandate, clean
mandate/guardrail checks and a receipt), quantity scaling, counterexample
soundness, and repairs that never unblock scope and re-prove clean.

## Layout

- paypermit/types.py - value models and the constraint AST
- paypermit/constraint.py - builders for the constraint AST
- paypermit/evaluate.py - concrete per-payment evaluator
- paypermit/prover.py - Z3 subset proof and counterexamples
- paypermit/repair.py - re-proven mandate and guardrail repairs
- paypermit/catalog.py - deterministic product catalog
- paypermit/rail.py - mock payment rail
- paypermit/runtime.py - guarded checkout with reservations
- paypermit/extractor.py - user-text-only mandate extraction
- paypermit/scenarios.py - scenario loader, validator and runner
- scenarios/ - JSON scenario files
- paypermit/pipeline.py - extract, prove, repair, checkout, report
- paypermit/cli.py - scenario, eval, metrics and demo commands
- paypermit/demo.py - scripted three-act demo with transcript
- demo-transcript.txt - generated demo output
- paypermit/eval_report.py - evaluation metrics and report
- tests/ - model, evaluator, prover, repair, runtime, extractor, scenario, demo, evaluation, API and property tests
- web/ - React/Vite demo UI (viewer/controller over the JSON API); built with npm run build and served by FastAPI
- separate track: MCP and the live PayPal Agent Toolkit (not part of these 12 commits)
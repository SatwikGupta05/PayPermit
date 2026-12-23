# PayPermit

A firewall between an AI agent and PayPal. The human's spending rules are the
authority: an LLM extracts a narrow mandate from the user's own message, and Z3
proves that the mandate can never exceed those rules. If it can, the system
shows the exact payment that would slip through and offers only fixes it
re-verifies with Z3.

Status: commits 1-10 - skeleton, data models, constraint language, concrete
evaluator, the Z3 prover, repairs, guarded checkout, the user-text extractor,
the data-driven scenario suite, the pipeline, the CLI, the scripted demo and
the evaluation metrics. Later stages are pending.

Demo stage scope: Python, simulated payments (no real money, no PayPal keys),
CLI-first. UI, MCP and the live PayPal Agent Toolkit come later.

Layout:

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
- paypermit/demo.py - scripted three-act demo with transcript
- demo-transcript.txt - generated demo output
- paypermit/eval_report.py - evaluation metrics and report
- tests/ - model, evaluator, prover, repair, runtime, extractor, scenario, demo and evaluation tests
- later: hardening, threat model and release

Run tests from the repo root with: python -m pytest
# PayPermit

A firewall between an AI agent and PayPal. The human's spending rules are the
authority: an LLM extracts a narrow mandate from the user's own message, and Z3
proves that the mandate can never exceed those rules. If it can, the system
shows the exact payment that would slip through and offers only fixes it
re-verifies with Z3.

Status: commits 1-3 - skeleton, data models, constraint language, concrete
evaluator and the Z3 prover. Later stages are pending.

Demo stage scope: Python, simulated payments (no real money, no PayPal keys),
CLI-first. UI, MCP and the live PayPal Agent Toolkit come later.

Layout:

- paypermit/types.py - value models and the constraint AST
- paypermit/constraint.py - builders for the constraint AST
- paypermit/evaluate.py - concrete per-payment evaluator
- paypermit/prover.py - Z3 subset proof and counterexamples
- tests/ - model, evaluator and prover tests
- later: repairs, runtime checkout, scenarios, evaluation harness

Run tests from the repo root with: python -m pytest
# PayPermit

A firewall between an AI agent and PayPal. The human's spending rules are the
authority: an LLM extracts a narrow mandate from the user's own message, and Z3
proves that the mandate can never exceed those rules. If it can, the system
shows the exact payment that would slip through and offers only fixes it
re-verifies with Z3.

Status: commit 1 - repository skeleton and core data models. No decision logic
yet.

Demo stage scope: Python, simulated payments (no real money, no PayPal keys),
CLI-first. UI, MCP and the live PayPal Agent Toolkit come later.

Layout:

- paypermit/types.py - value models and the constraint AST
- tests/ - smoke tests
- later: concrete evaluator, Z3 prover, repairs, runtime checkout, scenarios,
  evaluation harness

Run tests from the repo root with: python -m pytest
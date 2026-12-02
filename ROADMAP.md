# Proposed roadmap

Priority order from the 2026-12-02 audit. Checked items exist now; pending items are recommendations. Passing tests on an existing database do not complete bootstrap or production-readiness work.

## M0 — Context baseline (complete)

- [x] Inspect all tracked files, inventory configuration/dependencies, run existing tests and compare live schema.
- [x] Create six concise context documents and persistent maintenance instructions.
- Acceptance: source-linked architecture/status, actual results and explicit unknowns. Evidence: 35 tests passed with localhost access; initial sandbox failures retained in status.
- Dependencies: none.

## M1 — Reproducible database and isolated tests (next)

- [x] Base schema, seed, posting service and 19 DB tests exist.
- [ ] Fix migration syntax and define versioned application order: base schema, idempotency migration, integrity migration, system-account seed. Explicitly validate existing data before adopting integrity enforcement.
- [ ] Configure DB target externally; document local setup; declare test dependencies and reproducible dependency versions.
- [ ] Provision disposable test databases; replace retained-state assumptions with self-contained fixtures and reliable cleanup, including failure triggers.
- [ ] Add CI that bootstraps PostgreSQL from repository SQL and runs the suite.
- Acceptance: fresh empty DB installs successfully; migration rerun/version behavior is defined; all existing scenarios pass independently and in the suite; no test writes to the development DB; setup is reproducible from a checkout.
- Dependencies: M0. This milestone requires later source/test/migration changes; the initial audit only documents them.

## M2 — Close integrity and contract gaps

- [x] Balanced posting, overdraft prevention, rollback, account locks and duplicate-key handling have tests passing against the existing DB.
- [ ] Protect posted transaction headers/lifecycle; close entry-edit bypass paths and restrict DB privileges.
- [ ] Strengthen regression cases for balanced-but-unposted vs posted-but-unbalanced transactions, entry insert/update/delete/move, failed idempotent retries, payload/key/account variations, currency mismatch, malformed input and integer limits.
- [ ] Correct reconciliation response spelling; define snapshot consistency and read-only discrepancy handling.
- [ ] Decide account identity/name uniqueness policy and strict amount/UUID validation; align HTTP errors with their declared schema.
- Acceptance: direct SQL cannot reopen posted history under the intended application role; invariant failures roll back all projections/journal/key state; isolated tests reproduce and prevent each confirmed bug; API errors/validation have explicit contracts.
- Dependencies: M1.

## M3 — Expose a tested ledger API

- [x] Health, create-account and get-account routes; additional request/response models.
- [ ] Add deposit, withdrawal and transfer routes with required idempotency keys.
- [ ] Add balance, transaction detail/history with pagination, and reconciliation routes as needed.
- [ ] Add API tests for success, not-found, invalid input, overdraft, duplicate/conflicting retries and rollback/error mapping.
- Acceptance: an HTTP client can create accounts, fund, transfer, withdraw and inspect outcomes; retries are safe; response bodies/status codes match OpenAPI; rejected requests leave state unchanged.
- Dependencies: M2.

## M4 — Operational and performance baseline

- [ ] Add connection pooling, bounded timeouts, deliberate retry policy, structured logs and database-aware readiness.
- [ ] Define authentication/authorization and least-privilege deployment configuration before external access.
- [ ] Implement and run the methodology in `BENCHMARKS.md`; measure system-account contention and reconciliation cost before optimizing.
- Acceptance: reproducible load scripts and environment/results recorded; every workload checks integrity afterward; operational failure behavior is tested. Set numerical targets only after a baseline exists.
- Dependencies: M3 for HTTP benchmarks; DB baseline can begin after M2.

## M5 — Deliberate ledger expansion (optional)

- [ ] Design linked compensating/reversal postings and audit metadata without editing posted history.
- [ ] Decide whether to retain the prototype, generalize account types, or support currencies beyond INR; scope FX separately if needed.
- Acceptance: each selected extension has documented semantics, invariants, migration/compatibility plan and end-to-end tests. Multi-currency does not imply FX support.
- Dependencies: M2; API/operational extensions additionally depend on M3/M4 as appropriate. These options are not current commitments.

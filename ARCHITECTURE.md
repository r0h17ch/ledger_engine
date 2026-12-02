# Current architecture

Audit baseline: `f2c91f3b2f47c25d9606a04f4f2e4ba8d562e326` (`main`), 2026-12-02. This describes existing code; roadmap items are not implemented architecture.

## Components

| Component | Responsibility and boundary |
| --- | --- |
| `api.py` | Synchronous FastAPI handlers: `GET /health`, `POST /accounts`, `GET /accounts/{account_id}`. Account handlers execute SQL directly. Health returns a static response without checking the DB. |
| `schemas.py` | Pydantic account, transaction, balance, reconciliation and error models. Most transaction/report models are not wired to routes. |
| `database.py` | Creates a new Psycopg connection per call to a hardcoded localhost PostgreSQL database; no pool or environment configuration. |
| `posting.py` | Persistent INR deposits, withdrawals, transfers and general balanced postings, with request hashing, idempotency and account row locks. Not exposed through HTTP yet. |
| `reconciliation.py` | Reads balance projection discrepancies and malformed posted transactions; reports only, without repair. |
| `engine.py`, `validation.py` | Independent in-memory prototype: account set, entry list, derived balances, `RLock`, amount and double-entry checks. Not used by the API or database posting service. |
| `sql/` | Base schema, system-account seed and two manually applied migrations; no migration runner/version table. |
| `tests/` | 35 tests covering prototype validation/concurrency and database posting, rollback, integrity, idempotency and reconciliation. No API tests. |

## Database design

- `accounts`: UUID primary key, name, `CHAR(3)` currency, `BIGINT` balance projection, negative-balance exemption and creation timestamp. Default balance is zero. A check prevents negative ordinary balances. Names are not unique.
- `transactions`: UUID primary key, optional unique reference, description, currency and creation timestamp. Migrations add nullable unique idempotency key, SHA-256 request hash and `posted_at`.
- `ledger_entries`: identity `BIGINT` primary key, transaction/account UUIDs, currency, debit, credit and timestamp. Checks enforce nonnegative amounts with exactly one positive side. Composite foreign keys to `(id, currency)` on accounts and transactions enforce currency agreement.
- Entry indexes cover account, transaction and creation time (`idx_ledger_created_ar`, existing spelling). Balance queries through account records are fast projections; independent reconciliation sums `credit - debit` from entries.
- Seeded `SYSTEM_CASH` UUID `00000000-0000-0000-0000-000000000001` may go negative. Deposits debit it and credit the wallet; withdrawals reverse that. This is a wallet-oriented sign convention, not a general chart of account types.
- A deferred transaction trigger checks the final state at commit: posted timestamp present, at least two entries, equal debit/credit totals. An entry trigger checks both old/new transaction ownership and rejects modifications associated with a posted transaction.

## Persistent transaction execution

1. Validate at least two entries, integer non-boolean amounts, exactly one positive side, no repeated account IDs, equal totals and a nonblank key of at most 255 characters.
2. Sort entries by account ID and hash canonical JSON containing description, fixed INR currency and entries. Generate a transaction UUID.
3. In one connection transaction, insert the transaction and reserve the unique key using `ON CONFLICT DO NOTHING`. A duplicate returns the existing ID if hashes match; conflicting payloads fail. Under the observed Read Committed isolation, the following query sees the committed reservation after a competing insert waits.
4. Lock all participating account rows using `ORDER BY id FOR UPDATE`; reject missing accounts. Update projections with `credit - debit`, requiring INR. Balance checks reject overdrafts.
5. Insert entries and set `posted_at`. Connection context exit commits, running the deferred integrity checks. Exceptions roll back all changes, including the key reservation. Check violations become a generic `ValueError`; other DB errors can propagate.

## Decisions and trade-offs

These rationales are inferred from implementation; no earlier architecture decision records exist.

- Integer minor units avoid floating-point money errors, but Python integers still need PostgreSQL `BIGINT` range handling.
- Stored balance projections plus journal entries trade additional consistency work for direct balance reads. Projection updates are application-managed; arbitrary SQL can create drift.
- Row locks coordinate processes through PostgreSQL; deterministic account order reduces deadlocks. The system cash account participates in every deposit/withdrawal and can become a contention point. The prototype's `RLock` protects only one instance in one process.
- Transactional idempotency couples successful postings to retry identity without a separate store. Keys are globally scoped, and payload equivalence is based on the current string/JSON representation, not fully normalized UUIDs.
- Database constraints provide additional protection beneath Python validation, but existing privileges and transaction-header mutability limit the immutability guarantee.

## Limitations and schema reproducibility

- The checked-in integrity migration omits `;` after `target_transaction_id := NEW.transaction_id`. The live function contains it. Existing DB tests therefore do not validate fresh bootstrap from the repository. Trigger creation is also not rerunnable, and backfilled historical rows are not explicitly audited.
- Transaction headers are not immutable: static review shows `posted_at` can be cleared, opening an entry-edit path before reposting. The DB user observed during audit is a superuser; constraints/triggers are not a complete access-control boundary. This bypass was not exercised during the audit.
- Posting is INR-only despite generic account currency fields. No transaction HTTP routes, authentication, authorization, pooling, scheduled reconciliation, automated repair, reversals workflow or deployment/CI setup exists.
- Full reconciliation performs account and transaction checks on separate connections, so concurrent changes can produce different observation points. Its result key `is_healty` disagrees with the schema's `is_healthy`.
- See `PROJECT_STATUS.md` for API defects and actual evidence; `ROADMAP.md` for proposed remediation order.

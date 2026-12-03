# INVEXIA — Non-Negotiable Engineering Rules

These rules apply permanently across every conversation, subagent, and implementation phase in the INVEXIA repository. Violation of any rule below is a blocking defect.

---

## 1. Zero Mock or Preloaded Data

- **Strictly FORBIDDEN:** Hardcoded price arrays, static JSON fixtures, sample CSVs for live/UI screens, `Math.random()`, `random.uniform()`, or fabricated synthetic ticks/candles/orders/P&L anywhere in production code or live endpoints.
- **Live Market Data Only:** Every stock quote, OHLCV candle, technical indicator, ML prediction, paper order fill, and portfolio P&L MUST originate from live external NSE/BSE market feeds, cached in Redis, and persisted in MySQL.
- **IST Market-Hours State Machine:**
  - Always evaluate NSE/BSE market session in `Asia/Kolkata` (IST):
    - `PRE_OPEN`: 09:00–09:15 IST (Mon–Fri, non-holiday)
    - `LIVE`: 09:15–15:30 IST (Mon–Fri, non-holiday)
    - `MARKET_CLOSED`: Before 09:00 IST, after 15:30 IST, weekends, and NSE trading holidays
  - When `MARKET_CLOSED`, serve the real last-fetched exchange close / LTP from MySQL or Redis with an explicit `MARKET_CLOSED` status badge in API responses and UI. Never synthesize or extrapolate fake live ticks.

---

## 2. Strict MySQL 8 Enforcement

- **Sole Relational Database:** MySQL 8 is the only supported relational database, accessed via async SQLAlchemy (`asyncmy` or `aiomysql`) and versioned exclusively via Alembic migrations.
- **Zero SQLite / In-Memory Fallback:**
  - Strictly FORBIDDEN: `sqlite://`, `sqlite+aiosqlite://`, or any in-memory database fallback in application runtime, worker runtime, or configuration defaults.
  - **Fail-Fast Startup:** Both FastAPI (`backend/`) and background workers (`workers/`) MUST fail immediately on startup if `DATABASE_URL` is missing, points to SQLite or any non-MySQL dialect, or fails an initial `SELECT 1` MySQL connectivity check.
- **Exact Financial Precision:**
  - All monetary fields (stock prices, virtual balances, order amounts, limit/trigger prices, fill prices, fees, realized P&L, unrealized P&L, ledger debits/credits) MUST use `DECIMAL(14, 4)` in MySQL and `Decimal` in Python—NEVER `FLOAT`, `DOUBLE`, or binary floating-point arithmetic for ledger math.

---

## 3. Atomic Financial & Security Integrity

- **Atomic Transactions & Row-Level Locking:**
  - Every paper-trading order placement, margin/balance hold, order cancellation/release, fill settlement, simulated deposit, simulated withdrawal, and position update MUST execute inside a single atomic MySQL transaction using `SELECT ... FOR UPDATE` on the affected `virtual_accounts` and `positions` rows.
  - Every balance mutation MUST append an immutable audit entry to `virtual_ledger` recording `entry_type`, `amount`, `balance_before`, `balance_after`, `reference_type`, `reference_id`, and an `idempotency_key`.
- **Authentication, Authorization & Rate Limiting:**
  - Hash all user passwords with Argon2id (or Bcrypt with high cost factor via `pwdlib`/`passlib`); never store plaintext or weak hashes.
  - Issue short-lived JWT access tokens + HTTP-only, `SameSite` refresh tokens backed by revocable hashed tokens in the `refresh_tokens` MySQL table.
  - Enforce Redis-backed rate limiting on auth, order placement, backtest execution, and AI Copilot endpoints.
  - Enforce strict ownership checks (`resource.user_id == current_user.id`) on every user-scoped REST endpoint and WebSocket connection.
  - Enforce subscription entitlements via centralized FastAPI dependencies and protect AI Copilot endpoints against prompt injection while displaying clear non-advisory SEBI educational disclaimers.

---

## 4. Clean Architecture & Provider Boundaries

- **Pluggable `MarketDataProvider` Adapter:**
  - All external market ingestion MUST sit behind an abstract `MarketDataProvider` interface (`connect()`, `subscribe(symbols)`, `get_live_quote(symbol)`, `get_historical_ohlcv(symbol, interval, period)`, `sync_instruments()`).
  - Keep domain services, workers, and routers completely decoupled from specific feed libraries (`yfinance` default adapter vs. Broker WebSocket adapters like Angel One SmartAPI, Upstox, Dhan, or Kite Connect).
  - Protect external feeds with request throttling, exponential backoff, and Redis TTL caching.
- **Live Algo Safety Guardrails:**
  - All algorithmic deployments MUST enforce configurable max daily loss limits, max position caps, order idempotency keys, mandatory intraday auto square-off at **15:15 IST**, and an immediate emergency Kill-Switch.
- **No Unapproved Scope Drift:**
  - Build and verify one Pillar at a time in sequence (`Pillar 1` -> `Pillar 2` -> `Pillar 3`). Do not bypass failing checks or relax assertions.

---

## 5. Mandatory Verification Gate Per Pillar

- Never mark a Pillar or task complete until:
  1. Automated `pytest` integration/unit checks and `curl` / WebSocket API probes pass against live MySQL 8, Redis 7, and live NSE/BSE feeds.
  2. Antigravity's built-in browser verifies live UI rendering, live WebSocket updates, accurate market-hours state display, zero console errors, zero failed network requests, and zero mock data.


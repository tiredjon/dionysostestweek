# Warehouse API — stock tracking API

Test assignment for the Dionysos internship, **Backend** track.

An HTTP API for tracking warehouse stock: you can create a product, receive it into the warehouse (stock goes up)
and ship it out (stock goes down, but never below zero). Every receipt and shipment
is recorded in the movement history.

**Stack:** Python 3.13, FastAPI, SQLAlchemy 2, SQLite, Pydantic, pytest, package manager [uv](https://docs.astral.sh/uv/).

**Presentation:** [presentation/Dionysos_Warehouse_API.pdf](presentation/Dionysos_Warehouse_API.pdf) (7 slides). How AI was used: [AI.md](AI.md).

## How to run

**What the machine needs:** `git`, internet access and **uv**. You do not need to install Python: uv downloads Python 3.13
and all dependencies at the exact versions pinned in `uv.lock`. A Python already installed on the system
(any version) does not interfere and is not used.

The repository is private: `git clone` requires access to it on GitHub (you have been added as a collaborator).

1. Install uv (if you don't have it yet).

   macOS / Linux:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Windows (PowerShell):

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   **After installing, close the terminal and open a new one**, otherwise the `uv` command may not be found.
   Check: `uv --version` should print a version.

2. Clone the repository and install dependencies:

   ```bash
   git clone https://github.com/tiredjon/dionysostestweek.git
   cd dionysostestweek
   uv sync
   ```

3. Start the server:

   ```bash
   uv run uvicorn app.main:app
   ```

   The server runs while this terminal stays open. Stop it with `Ctrl+C`.

The API is available at http://127.0.0.1:8000, interactive documentation (Swagger) at http://127.0.0.1:8000/docs.
In Swagger you can call any endpoint right from the browser (the **Try it out** button) — the easiest way
to check the API on any OS.

If port 8000 is already taken, start on another one (`uv run uvicorn app.main:app --port 8001`) and change the port in the examples below.

The database is the file `warehouse.db`. It is created automatically on first start in the folder the server is started from.
Data persists across restarts. To start with a clean database, stop the server and delete this file.
No manual edits to files or settings are needed before starting.

## Tests

```bash
uv run pytest -v
```

Tests run against a separate temporary database and do not touch `warehouse.db`.

## API endpoints

| Method | Path | What it does |
|---|---|---|
| POST | `/products` | Creates a product `{"sku": "A-100", "name": "White mug"}`, stock = 0 |
| GET | `/products` | Lists products with their stock |
| POST | `/products/{sku}/receive` | Receipt `{"qty": 5}` — stock goes up |
| POST | `/products/{sku}/ship` | Shipment `{"qty": 3}` — stock goes down, but not below zero |
| GET | `/products/{sku}/history` | Movement history of a product (bonus) |

### Response codes and errors

| Situation | Code | Example response |
|---|---|---|
| Product created | 201 | `{"sku": "A-100", "name": "White mug", "qty": 0}` |
| Duplicate `sku` | 409 | `{"detail": "Product with SKU 'A-100' already exists"}` |
| Product not found | 404 | `{"detail": "Product with SKU 'NOPE' not found"}` |
| Shipping more than in stock | 409 | `{"detail": "Not enough stock for 'A-100': 2 in stock, tried to ship 10"}` |
| `qty` is not an integer > 0, empty `sku`/`name`, no body | 422 | standard FastAPI response describing the field |

`qty` is validated strictly: `0`, `-1`, `2.5`, `5.0`, `"5"`, `true`, `null` — all are rejected with 422.

### Examples (curl)

The commands below are for a macOS / Linux terminal. In Windows PowerShell the `curl` command works differently
and these examples won't work as is — there it's easier to send the same requests via Swagger: http://127.0.0.1:8000/docs.

```bash
curl -X POST http://127.0.0.1:8000/products -H "Content-Type: application/json" -d '{"sku": "A-100", "name": "White mug"}'
```

```bash
curl -X POST http://127.0.0.1:8000/products/A-100/receive -H "Content-Type: application/json" -d '{"qty": 5}'
```

```bash
curl -X POST http://127.0.0.1:8000/products/A-100/ship -H "Content-Type: application/json" -d '{"qty": 3}'
```

```bash
curl -X POST http://127.0.0.1:8000/products/A-100/ship -H "Content-Type: application/json" -d '{"qty": 100}'
```

```bash
curl http://127.0.0.1:8000/products
```

```bash
curl http://127.0.0.1:8000/products/A-100/history
```

Example history response (times in UTC):

```json
[
  {"kind": "receive", "qty": 5, "created_at": "2026-12-04T08:56:42.500695Z"},
  {"kind": "ship", "qty": 3, "created_at": "2026-12-04T08:56:42.522327Z"}
]
```

## Project structure

```
app/
  database.py   SQLite connection, session factory, get_db dependency
  models.py     tables: Product and Movement
  schemas.py    Pydantic schemas: what the API accepts and returns
  main.py       endpoints and warehouse rules
tests/
  conftest.py       test client with a separate temporary database
  test_products.py  automated tests
```

## How the logic works

- **Stock changes in a single atomic database query.** A shipment is
  `UPDATE products SET qty = qty - :n WHERE id = :id AND qty >= :n`: the "is there enough stock" check
  and the decrease happen in the database in one step. If no row was updated, there isn't enough stock,
  and we respond 409 with the current stock. Receipts work the same way: `qty = qty + :n`.
  So concurrent requests don't overwrite each other: 50 parallel shipments of 1 unit with stock 10
  give exactly 10 successes and 40 rejections with 409 (an automated test checks this).
- **A safety net in the database itself:** `CHECK (qty >= 0)` on the `products` table — even if the code has a bug, the database won't store a negative value.
- **409 vs 422.** 422 — the request itself is invalid (wrong number, wrong format).
  409 — the request is valid but conflicts with the current data (this `sku` already exists, not enough stock).
- **Input validation via Pydantic.** FastAPI responds 422 by itself if the JSON doesn't match the schema.
  `qty` uses `strict=True`: by default Pydantic would turn `"5"` and `5.0` into `5`, but the task requires an actual integer.
- **History is written together with stock.** The stock change and the `movements` record are saved in one `commit`,
  so they can't diverge. A rejected shipment is not recorded in the history.
- **Externally we work by `sku`.** The internal `id` is only needed by the database and is never returned to the client.

## Status: what works, what works partially, what is not implemented

### ✅ Works

| Requirement | How it was verified |
|---|---|
| 4 API endpoints: create product, list, receive, ship | automated tests + manually with curl |
| Data is stored in SQLite and survives a server restart | manually: stopped, started, data is still there |
| Stock never goes below zero, 409 error with a clear message | automated tests |
| `qty` must be an integer > 0, otherwise 422 | automated tests (`0`, `-1`, `2.5`, `5.0`, `"5"`, `true`, `null`) |
| Unknown product — 404, duplicate `sku` — 409 | automated tests |
| Concurrent receipts and shipments are not lost and don't push stock below zero | automated tests (100 parallel receipts, 50 parallel shipments) |
| Automated tests: receive, ship, attempt to go below zero, and everything above | 18 tests, `uv run pytest -v` |
| Bonus: movement history `GET /products/{sku}/history` | automated test + manually |
| Running from scratch with the commands in this README | on macOS: clean `git clone`, no Python installed, empty uv cache |

### ⚠️ Works partially

| What | Limitation |
|---|---|
| Running on Windows | the `uv sync` / `uv run ...` commands are the same, and all dependencies in `uv.lock` have Windows builds, but the project has not been run on a real Windows machine. The curl examples in this README don't work in PowerShell — use Swagger (`/docs`) |
| Heavy concurrent load | SQLite allows one write at a time. With dozens of simultaneous requests everything is correct (verified by tests), but under very heavy load a request may wait for the lock longer than 5 seconds and get a 500 instead of a response |

### ❌ Not implemented

| What | Why |
|---|---|
| Bonus: running with `docker compose up` | the task asks for one bonus of your choice — movement history was implemented |
| Editing and deleting products | not required by the task |
| Pagination for the product list and history | not required by the task |
| Authentication | not required by the task; anyone who can reach the API can change stock |
| Database migrations (Alembic) | tables are created with `create_all` on startup |

## Possible improvements

- **No migrations.** Tables are created with `create_all` on startup — it adds new tables
  but doesn't change existing ones. Alembic is needed for the project to evolve.
- **No pagination** for the product list and history.
- **SQLite** is fine for a single server; with several application instances PostgreSQL would be better.
- **No authentication** — anyone who can reach the API can change stock.

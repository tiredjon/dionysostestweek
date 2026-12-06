# How I worked with AI

## Tools

- **Claude Code** (Claude Opus 5.5 model) in the Claude desktop app — the main tool.
  I used it to:
  - break down the task and split the work into stages (each stage is a separate commit);
  - explain FastAPI, SQLAlchemy and Pydantic using examples from my own code — I had not worked with FastAPI before this project;
  - write code and tests, and then check them against a live server with curl;
  - write the README.

After each module was generated, I went through it separately: what every line does and why it is done this way.

## Example prompts

The prompts were written in Russian; below are English translations.

1. **Planning:**
   > Let's build this project. Write the code as clearly as possible, we'll go through each module separately later.
   > We're on the backend track. Split everything into sessions.

   The AI split the work into stages: receive/ship → tests → movement history → README → presentation.

2. **Check before pushing:**
   > Check whether session 1 works and has no errors. If it doesn't, remove all comments and push to GitHub.

   The AI started a real server and ran every scenario from the task through curl (duplicate, going below zero,
   invalid `qty`, 404, restart with data persisted), and only then committed.

3. **Learning:**
   > Explain database.py: why get_db with yield instead of just a global session?

## Where the AI made mistakes and how they were caught

### 1. Outdated test library

In the first step the AI added `httpx` to the test dependencies. When we got to the automated tests,
pytest showed a warning:

```
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

In the current version of Starlette the test client moved to `httpx2`, while the AI suggested the option from older versions.
We looked at the source of `starlette/testclient.py`, confirmed it looks for `httpx2` first,
and replaced the dependency: `uv remove --dev httpx && uv add --dev httpx2`. The warning went away.

### 2. A false 422 error during manual testing

While checking the movement history, the AI stored the header in a variable and called curl like this:

```bash
J='-H Content-Type:application/json'
curl -X POST .../ship $J -d '{"qty":2}'
```

All requests returned 422 — as if validation were broken. But the tests were passing, and the response showed
that the server had received the JSON as a plain string. The cause was not the code but the command: in zsh an unquoted
variable is not split into words, so the `Content-Type` header was sent garbled. We repeated it with
`-H "Content-Type: application/json"` and everything worked.

Takeaway: before fixing the code, check that it really is the code that's broken and not the way you test it.
That's why all curl examples in the README have the header in quotes.

### 3. Stock was lost under concurrent requests

The AI wrote receive and ship as "read stock → check → write" and, in the README,
described the risk itself: "with two simultaneous shipments the second client will get a 500 instead of a 409".
Before submitting, we checked this on a live server by sending many requests at once, and it turned out worse:

- 200 simultaneous receipts of 1 unit gave a stock of **3 instead of 200**;
- 40 simultaneous shipments of 1 unit with stock 10 — **all 40 went through**.

Parallel requests read the same old value and overwrote each other's results.
We fixed it with an atomic query: `UPDATE products SET qty = qty - :n WHERE id = :id AND qty >= :n`.
The check and the change now happen in the database in one step. We added two automated tests for concurrent
requests and confirmed they fail on the old code and pass on the new one.

Takeaway: describing a risk in the README is not verification. Claims about how code behaves have to be confirmed by running it.

# Start here

This repository is the work I did for the FortyGuard Machine Learning Engineer
Internship application. They asked for a free API key, an honest look at their
three temperature products, and feedback in my own words. So the repository
holds three things: the code I wrote to use their Temperature API and their MCP
server, the evaluation I wrote about their products, and a small desktop window
that reads that evaluation. The code exists so the claims can be checked. The
document is the deliverable.

*Engineer:* Python 3.11 or newer, one runtime dependency (`requests`), the
standard library everywhere else, `unittest` for the tests and Tkinter for the
window. No web framework, no database, no build step beyond `pip install -e .`.

Every entry below is one plain sentence first, and a second line for an engineer
only where the detail is worth having. Reading just the plain lines, top to
bottom, is enough to understand the whole repository.

## Every folder and file

### The root

- `README.md` - the front page: what the evaluation found, how to install, the
  exact command for each piece, and the limits a free key runs into.
  - *Engineer:* Markdown. The prices it quotes come from
    `src/fortyguard_temperature_client/credits.py`, the defect counts from
    `gui/defects.json`.
- `LICENSE` - the legal terms the code is published under.
  - *Engineer:* MIT.
- `pyproject.toml` - the packaging settings that make the code installable and
  tell tools where things are.
  - *Engineer:* setuptools backend, `src/` layout, `requests>=2.31,<3`, console
    script `fortyguard-temp`, `pytest` `testpaths = ["tests"]`.
- `requirements.txt` - the one third-party library the code needs, for anyone
  who would rather not install the package.
  - *Engineer:* mirrors the `dependencies` line in `pyproject.toml`.
- `.gitignore` - keeps clutter out of version control.
  - *Engineer:* ignores `__pycache__/`, `*.py[cod]`, `.venv/`, `build/`,
    `dist/`, `*.egg-info/`, `.pytest_cache/`, `.env` and the result cache
    directory `.fortyguard-cache/`.
- `.github/workflows/tests.yml` - the automatic check that runs whenever the
  code is pushed, so a broken change cannot go unnoticed.
  - *Engineer:* GitHub Actions on `ubuntu-latest`, Python 3.11,
    `pip install -e .`, then `python -m unittest discover -s tests -v`, then
    both self-tests in `--dry-run` so a broken request builder fails the build.

### `docs/`

- `docs/START-HERE.md` - this file.
  - *Engineer:* written to be read twice, plain lines first, detail second.
- `docs/FEEDBACK.md` - the evaluation itself: what I tested, what I found, what
  I would fix first, and how to reproduce the main findings in about fifteen
  minutes.
  - *Engineer:* 46 defects in two tables, each row carrying severity, area, what
    happened, how to reproduce it and what it should have done; the MCP numbers
    in it came from `scripts/mcp_selftest.py`, the REST numbers from
    `scripts/api_selftest.py`.

### `examples/`

- `examples/nyc_aoi.json` - the small patch of Lower Manhattan that the example
  commands send to the API.
  - *Engineer:* a GeoJSON `FeatureCollection` holding one `Polygon`; the CLI's
    reader also accepts a bare `Polygon` and wraps it.
- `examples/make_chart.py` - redraws the credit-cost chart from the price
  table.
  - *Engineer:* matplotlib, reads `credits.COSTS`, writes
    `docs/credits-per-endpoint.png`; needs `pip install -e ".[chart]"`.
- `examples/fixture/heatmap_submit.json` - a saved copy of the reply the API
  sends when it accepts a heatmap job.
  - *Engineer:* replayed through the real submit path by `replay.py`.
- `examples/fixture/status_processing.json` - a saved copy of the reply while a
  job is still running.
  - *Engineer:* drives the polling loop offline.
- `examples/fixture/status_completed.json` - a saved copy of a finished job,
  with the map and the statistics.
  - *Engineer:* feeds the mean and range helpers in `--demo`.
- `examples/fixture/status_404.json` - a saved copy of the "not found yet"
  reply that can arrive right after a job is accepted.
  - *Engineer:* exercises the one retry the client allows.
- `examples/fixture/open_meteo.json` - a real saved reply from Open-Meteo, the
  public weather service used as a second opinion.
  - *Engineer:* a recorded archive response, so `--demo` prints a real baseline
    number with no network.

### `src/fortyguard_temperature_client/`

The installable package. This is the part that talks to FortyGuard's REST API.

- `__init__.py` - the short list of names the package offers to anything that
  imports it.
  - *Engineer:* re-exports `FortyGuardClient`, `CreditLedger`, `ResultCache`,
    the error types, `compare`, `cost_of` and the two result helpers; defines
    `__version__`.
- `client.py` - asks FortyGuard's servers for a heatmap, waits until the job is
  finished, and keeps track of what it cost.
  - *Engineer:* `POST /v1/heatmap` with the `api-key` header, then
    `GET /v1/status/{id}` polling; retries only the documented
    404-after-submit race with exponential backoff (0.5 s to 8 s, 6 attempts);
    raises `ApiError`, `ActivityFailed`, `ActivityUnavailable`, `PollTimeout`.
- `credits.py` - the published price of each kind of request on each plan, and
  a running total for the session.
  - *Engineer:* `COSTS[endpoint][plan]`; `cost_of()` raises `ValueError` for a
    plan that does not include the endpoint; `CreditLedger.record()` returns a
    frozen `Charge` with `list_price` and `charged`, and charges only on
    `Completed`.
- `cache.py` - remembers finished results on disk, so asking the same question
  twice costs nothing.
  - *Engineer:* SHA-256 of the canonical JSON body plus the endpoint name,
    truncated to 32 hex characters, one file per key; a corrupt file is treated
    as a miss; writes are atomic.
- `baseline.py` - looks up the ordinary air temperature for the same place and
  hour, so the surface reading has something to sit next to.
  - *Engineer:* `GET` on `archive-api.open-meteo.com/v1/archive` with
    `hourly=temperature_2m`, no key; picks the requested hour out of the arrays
    and raises on a null rather than counting it as zero.
- `cli.py` - the command you run to do one real job from a terminal.
  - *Engineer:* argparse; one job per `--time`; `--granularity`, `--plan`,
    `--dry-run`, `--demo`; prints the session ledger at the end.
- `replay.py` - plays back the saved replies so a full run can happen with no
  key and no internet.
  - *Engineer:* substitutes a scripted session for `requests`, so the same code
    path runs offline.

### `scripts/`

The two self-tests. These are the instruments the findings came from.

- `__init__.py` - makes the folder runnable as a module.
  - *Engineer:* so `python -m scripts.api_selftest` resolves.
- `api_selftest.py` - sends one request to each of the six REST features, waits
  for each to finish, and prints what came back, how long it took and what it
  cost.
  - *Engineer:* `POST /v1/{endpoint}`, then `GET /v1/status/{id}`; the published
    price table at the top of the file is checked against `credits.COSTS` at
    startup; `--dry-run`, `--max-credits`, `--daily-allowance`, `--spent-today`.
- `mcp_selftest.py` - the same job for the MCP server: it connects the way the
  specification says, lists the tools the server really has, calls the cheap
  ones, and deliberately makes four mistakes to see how errors come back.
  - *Engineer:* JSON-RPC 2.0 over HTTPS `POST` with
    `Accept: application/json, text/event-stream`, `initialize` then
    `notifications/initialized`, `MCP-Protocol-Version` after the handshake,
    SSE parsed by hand because no session id is ever issued; `--dry-run`,
    `--tool`, `--max-credits`, `--plan`, `--poll-interval`.

### `gui/`

A small window that reads the evaluation. It holds no key and sends no request.

- `__init__.py` - marks the folder as a package.
  - *Engineer:* declares `__all__` and `__version__` and imports nothing, so
    importing the package cannot open a window or start a process.
- `__main__.py` - what runs when you type `python -m gui`.
  - *Engineer:* `--selftest` builds the widget tree, reports what it found and
    exits without entering the event loop, which is what a headless CI run can
    do.
- `app.py` - the window itself: a header and four tabs.
  - *Engineer:* `ttk.Notebook` over four `ttk.Frame` subclasses; no HTTP client
    imported anywhere in the package.
- `data.py` - loads the evaluation into plain records the tabs can display.
  - *Engineer:* dataclasses `Defect`, `Endpoint`, `Evaluation`; reads
    `defects.json` and `credits.COSTS`; no widget code and no network.
- `defects.json` - the defect list as data.
  - *Engineer:* a JSON array of 46 objects with `id`, `severity`, `area`,
    `title`, `what`, `repro`; 38 from the dashboard and 8 from the MCP.
- `runner.py` - runs a command for the window and streams its output into the
  pane.
  - *Engineer:* `subprocess.Popen` with a queue-fed pump; `child_env()` deletes
    `FORTYGUARD_API_KEY` from the child's environment before it starts.
- `tabs/__init__.py` - the four tabs in one import.
  - *Engineer:* re-exports `OverviewTab`, `DefectsTab`, `ApiTab`, `TestsTab`.
- `tabs/overview.py` - tab one: what this is, what was tested, and the headline
  findings.
  - *Engineer:* a `ttk.Frame` built from static text plus the `Evaluation`
    record; no I/O.
- `tabs/defects.py` - tab two: the defect table, sortable by severity and
  filterable, with the full detail on click.
  - *Engineer:* `ttk.Treeview` with a tag colour per severity and a text pane
    bound to the selection.
- `tabs/api.py` - tab three: the six REST features, what each costs, and a
  button that runs the dry run.
  - *Engineer:* invokes `scripts.api_selftest --dry-run` as a child process
    with the key removed.
- `tabs/tests.py` - tab four: buttons that run the test suite and the API dry
  run, with the output appearing as it runs.
  - *Engineer:* two child processes through `runner.OutputPump`; the same
    key-stripping rule applies.

### `tests/`

130 tests. They run with no key and no internet.

- `support.py` - the stand-ins the tests share, so no test ever waits or touches
  the network.
  - *Engineer:* `FakeResponse`, `ScriptedSession` (replays a fixed list of
    replies and records every call), and `Clock` (a monotonic clock plus a sleep
    the test advances by hand).
- `test_client.py` - checks that the client asks correctly, waits correctly and
  gives up correctly.
  - *Engineer:* 17 tests; the submit path and headers, the 404 retry and its
    backoff, the retry budget, a 429 and a 5xx that must not be retried, a
    `Failed` job costing nothing, the poll deadline, and the mean and range
    helpers.
- `test_cli.py` - checks the command from a user's side.
  - *Engineer:* 9 tests; AOI loading and wrapping, the centroid, hour parsing,
    the dry run, the missing-key message, and the demo replay end to end
    including a cache hit.
- `test_cache.py` - checks that the same question is recognised as the same
  question, and that a broken cache file is not fatal.
  - *Engineer:* 7 tests; key stability under key ordering, a hit, a miss, a
    corrupt file, and no temporary file left behind.
- `test_credits.py` - checks the prices and the rule that only finished work is
  charged.
  - *Engineer:* 9 tests; the table against the published plan table, plan
    errors, and the ledger's per-status charging.
- `test_baseline.py` - checks the second-opinion lookup and the subtraction.
  - *Engineer:* 11 tests; URL construction, hour selection including hour 0, a
    null value that must not count as zero, and the difference arithmetic.
- `test_gui_data.py` - checks that the window can only read, never send.
  - *Engineer:* 23 tests over the data layer, including an import check that
    nothing in `gui/` pulls in an HTTP client.
- `test_mcp_selftest.py` - checks the MCP client against a fake server that
  behaves the way the real one did.
  - *Engineer:* 54 tests; both SSE frame shapes, a missing session header not
    being an error, the double-encoded error, the dry run building every request
    with no network call, the credit guard, the tool inventory, and the four
    failure probes.

## Three reading orders

### If you want the evaluation, not the code

1. `README.md`. Five minutes, and the headline findings are in the bullet list.
2. `docs/FEEDBACK.md`, "The short version". One page.
3. `docs/FEEDBACK.md`, "The MCP, tested end to end". This is the part the code
   in `scripts/` produced.
   - *Engineer:* every number in that section has a request behind it in
     `scripts/mcp_selftest.py`.
4. `python -m gui`, then the Defects tab, if you would rather click through the
   46 defects than read them.
5. `docs/FEEDBACK.md`, the last section, "Reproduce the headline findings
   yourself". Six checks, about fifteen minutes on a free account.

### If you are reading the code

1. `pyproject.toml`. What the package is called and what it depends on.
2. `src/fortyguard_temperature_client/credits.py`. The price table every other
   file quotes.
   - *Engineer:* `Charge` is the vocabulary the rest of the code uses for "what
     one job cost".
3. `src/fortyguard_temperature_client/client.py`. Submit, poll, retry, charge.
4. `cache.py`, then `baseline.py`, then `replay.py`. Each is short and does one
   thing.
5. `src/fortyguard_temperature_client/cli.py`. How those pieces become a
   command.
6. `scripts/api_selftest.py`. The same client, used across all six features.
7. `scripts/mcp_selftest.py`. A second protocol, built by hand.
   - *Engineer:* read `parse_sse`, then `unwrap_tool_error`, then `main`; the
     rest is printing.
8. `tests/support.py`, then any test file. The doubles come first so the tests
   read easily.
9. `gui/data.py`, then `gui/app.py`, then `gui/tabs/`. The window last, because
   it only reads what the other files produce.

### If you just want to run it

1. `python -m venv .venv && source .venv/bin/activate && pip install -e .`
2. `python -m fortyguard_temperature_client.cli --aoi examples/nyc_aoi.json --date 2024-07-15 --time 14:00 --demo`
   No key, no network. A recorded run, printed.
3. `python -m scripts.api_selftest --dry-run --all`. No key. Every REST request
   and its price, nothing sent.
4. `python -m scripts.mcp_selftest --dry-run --all`. No key. Every MCP request
   and its price, nothing sent.
5. `python -m gui`. No key. The evaluation as a window.
6. `python -m unittest discover -s tests`. No key, no network. 130 tests.
7. Then, with a key: `export FORTYGUARD_API_KEY="…"` and drop `--dry-run` from
   either self-test.
   - *Engineer:* read the price line first. A full REST run is 42,220 credits on
     Premium, a full MCP run is 10,620, and both refuse to start above
     `--max-credits`.

## The three entry points

**The client.** You give it an area, a date and an hour, and it asks
FortyGuard for a heatmap of that area, waits for the answer, then looks up the
ordinary air temperature for the same hour so the two numbers can sit side by
side. It prints what came back and what it cost.

```bash
python -m fortyguard_temperature_client.cli --aoi examples/nyc_aoi.json --date 2024-07-15 --time 14:00
```

It needs `FORTYGUARD_API_KEY`. `--dry-run` needs no key and prints the request
instead of sending it. `--demo` needs no key and replays a recorded run.

- *Engineer:* `POST /v1/heatmap` with the `api-key` header, then
  `GET /v1/status/{id}` every 5 s until `Completed` or `Failed`; `--time` is UTC
  and repeatable. Exit codes: 2 when the key is missing, 1 when a job ends
  `Failed`, 3 when the request or the polling itself fails, 0 otherwise.

**The two self-tests.** These are the instruments. One covers the REST API: six
features, one request each, every reply printed with its time and its price. The
other covers the MCP server: the connection, the real list of tools, the cheap
tools, and four deliberate mistakes so you can see how errors come back. Both
need a key for a live run and nothing for a dry run.

```bash
python -m scripts.api_selftest --all
python -m scripts.mcp_selftest --all
```

Each prints one block per call and ends with a table and a total.

- *Engineer:* `api_selftest` posts `{polygon_aoi, date_time, granularity}` to
  each of `/v1/heatmap`, `/v1/env_params`, `/v1/satellite`, `/v1/streetview`,
  `/v1/heat_intelligence`, `/v1/routing` and polls the status endpoint.
  `mcp_selftest` speaks JSON-RPC 2.0 to `https://tos-mcp.app.fortyguard.com/mcp`
  and probes a missing `Authorization`, a malformed token, a missing required
  argument and a request outside coverage. Both exit 2 when the key is missing
  or the budget is too small, 1 when a call fails, 0 otherwise.

**The GUI.** A window with four tabs: the headline findings, the defect table,
the six REST features with a dry-run button, and buttons that run the tests.
It reads the evaluation. It cannot send a request, and it removes the key from
anything it starts, so a mistake in the window cannot become a live call.

```bash
python -m gui
```

It needs nothing.

- *Engineer:* Tkinter; `--selftest` builds the widget tree and exits, which is
  what a headless run needs; the only child processes are the unit suite and
  `scripts.api_selftest --dry-run`.

## How the pieces fit together

The two self-tests are how the observations were made: they sent real requests
and printed exactly what came back, errors included. Those observations, with
the dashboard work, became `docs/FEEDBACK.md`, which is the deliverable. The
same 46 defects are stored as data in `gui/defects.json`, and `gui/` is a window
that reads that file and the price table, so a reader can filter and click
instead of scrolling. Underneath all of it, the package in `src/` is the
reusable part: the client, the CLI and both self-tests call the same client
code, the same price table and the same ledger.

- *Engineer:* one price table (`credits.COSTS`) and one charging rule (paid only
  on `Completed`) are shared by everything that reports a cost, which is why the
  numbers in the README, the GUI, the two self-tests and the evaluation agree.

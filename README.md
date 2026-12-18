# FortyGuard Intern — Abdelrahman Hassan

`fortyguard-temperature-client` · Free plan · 18 December 2026 · Temperature Dashboard, API and MCP

## Feedback on FortyGuard's Free plan

On 18 December 2026 I evaluated FortyGuard's three products, the Temperature Dashboard, the Temperature API and the Temperature MCP, on the Free plan their internship programme issued me. The full write-up is in **[docs/FEEDBACK.md](docs/FEEDBACK.md)**. The short version:

- **The one heatmap I generated came back flat.** Minimum 97.4 F, maximum 97.4 F, a single legend class of `97.45 - 97.45 F`, one flat colour inside the polygon. A map whose minimum equals its maximum is a filled polygon, not a heatmap, and nothing in the interface says so.
- **Two enabled buttons do nothing.** "Generate Statistics" and "Generate analysis from selected tile" both produce no spinner, no panel and no error. Statistics is the first panel a technical buyer opens.
- **The Size Estimate freezes after the first shape.** The size-limit warning and the Generate Map button both read that stale number, so a first drag outside the allowed range locks the core action for the rest of the session, with no message.
- **The Free plan does not match their own material.** Their signup page offers "full Premium access"; the welcome email says Free plan. Their pricing page says every plan includes a 12 hour forecast and the full analytics set; on Free there is no forecast surface and all five analytics are padlocked or inert.
- **The brief said to pick any US city.** The dashboard allows one subscribed state and rejects everything outside it with a hard error.
- **The MCP answers the plan question with a third answer.** Its `credit_balance` tool reports `plan_type: premium` and bills heatmaps at the Premium price, while the welcome email says Free plan and the 1,000,000-credit allowance is Basic's. Every tool error also comes back as HTTP 200 with a double-encoded message, and a missing key as a 401 with an empty body.

**What held up:** Selesious's question-to-configuration step, the Map Controls panel, the metadata panel, the usage meter, and the API documentation's plan badges and per-endpoint credit lines. Forty-six defects in total, three of them critical, across the dashboard, the plan surface and the MCP; every one of them with a reproduction step is in the [full document](docs/FEEDBACK.md).

There is also a small Tkinter reader for that evaluation. From the repository root:

```bash
python -m gui
```

It has four tabs: the headline findings, a filterable defect table with the full detail on click, the six endpoints with their published credit cost and a dry-run button, and buttons that run the unit suite and the self-test harness. **It is a reader and a harness, not a client:** it never sends an API request, holds no key, and only ever invokes the harness with `--dry-run`.

## The client

A small Python client for FortyGuard's Temperature API that submits a heatmap activity, polls it to completion, retries the documented 404 that can appear right after submission, caches results by request so a repeat run is free, keeps a running credit total for the session, and prints the returned street-level temperature next to one public 2 m air temperature baseline for the same place and hour. It is about 1,000 lines of source and 740 lines of tests, uses only `requests`, and every behaviour is covered by tests that run with no API key.

## What it does

1. `POST /v1/heatmap` to `https://api.fortyguard.com` with the `api-key` header, and reads `data.activity_id` from the response.
2. Polls `GET /v1/status/{activity_id}` until `Completed` or `Failed`.
3. Retries **only** the documented race: a `404` ("Activity not found or temporarily unavailable") immediately after submission. Backoff is 0.5 s, 1 s, 2 s, 4 s, capped at 8 s, six attempts by default. A `429`, a `5xx` or a validation error is raised to the caller on the first response.
4. Charges the job against a session ledger at FortyGuard's published cost, and charges nothing for a `Failed` activity or a cache hit.
5. Caches the result on disk under a hash of the endpoint plus the exact request body, so the same AOI, date, hour and granularity costs nothing the second time.
6. Fetches the Open-Meteo 2 m air temperature for the same hour and the AOI centroid and prints both values with the difference in kelvin.

## Install

Python 3.11 or newer.

```bash
git clone https://github.com/abdelrhmanHasaan/fortyguard-temperature-client.git
cd fortyguard-temperature-client
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

`requirements.txt` carries the single runtime dependency (`requests`) if you prefer not to install the package.

## Set the key

```bash
export FORTYGUARD_API_KEY="your-key-here"
```

The key is read from the environment only. It is never written to disk, and the cache file holds results, not credentials.

## Example run

Check the request and the price without sending anything:

```bash
python -m fortyguard_temperature_client.cli \
    --aoi examples/nyc_aoi.json --date 2024-07-15 --time 14:00 --dry-run
```

Then send it:

```bash
python -m fortyguard_temperature_client.cli \
    --aoi examples/nyc_aoi.json --date 2024-07-15 --time 14:00
```

`examples/nyc_aoi.json` is the Lower Manhattan polygon from FortyGuard's own quickstart. `--time` is UTC and can be repeated to run several hours in one session, which is where the running total comes from. Add `--granularity 20|60|80|100` (default 100 m) and `--plan premium|basic|startup` (default `premium`). The default is an assumption, not a fact: the signup page promised Premium and the welcome email says Free plan, so check `GET /v1/system/fetch-api-key-usage` before a live run. On Basic a heatmap costs 3,500 instead of 4,220 and four of the six endpoints are not included.

**Credit cost of that run:** one heatmap request, 4,220 credits on API Premium or 3,500 on API Basic and Startup. Failed jobs cost 0. A repeat of the same command in the same cache directory costs 0 and sends no request.

### Recorded output

`--demo` replays a bundled fixture through the same code path, so the run below is reproducible without a key and without a network call. The heatmap numbers are synthetic fixture values; the Open-Meteo numbers are a real recorded response from the public archive endpoint.

```bash
python -m fortyguard_temperature_client.cli \
    --aoi examples/nyc_aoi.json --date 2024-07-15 --time 14:00 --demo
```

```
Demo mode: replaying examples/fixture. Heatmap values are synthetic.
AOI centroid 40.7115, -74.0100   date 2024-07-15   plan premium

Job 1/1  heatmap  14:00 UTC  granularity 100 m
  activity_id   hm-demo-2024-07-15-14
  status        Completed after 5.5 s (1 x 404 on status)
  result        mean 33.4 C, range 31.6 to 35.8 C, 6 tiles
  credits       4,220 charged

  Comparison at the AOI centroid, same UTC hour
    FortyGuard mean tile temperature   33.4 C
    Open-Meteo 2 m air temperature     29.8 C (2024-07-15T14:00 UTC)
    Difference (surface - air)         +3.6 K
    baseline source                    https://archive-api.open-meteo.com/v1/archive?latitude=40.7115&longitude=-74.01&start_date=2024-07-15&end_date=2024-07-15&hourly=temperature_2m&timezone=UTC
    baseline grid cell                 40.738136, -74.04254

  FortyGuard: modelled street-level surface temperature for the AOI (tcm, degrees Celsius). Open-Meteo: gridded 2 m air temperature at the nearest grid cell (degrees Celsius). Different quantities, so a difference is expected.

Session
  plan              premium
  jobs              1
  credits charged   4,220
    heatmap            completed    4,220 charged
```

### What the comparison is and is not

The two numbers measure different things. FortyGuard returns a modelled street-level surface temperature per tile, and the client reports the mean over the AOI. Open-Meteo returns a gridded 2 m air temperature for the nearest grid cell, which can sit several kilometres from the AOI. Surface temperature runs above air temperature on a sunny afternoon, so a positive difference is the expected result rather than an error. The client prints the difference in kelvin and never calls it an accuracy figure. The baseline uses the archive endpoint, so it works for dates in the past; for a recent hour use `https://api.open-meteo.com/v1/forecast` instead.

## Check every endpoint

`scripts/api_selftest.py` covers the whole Temperature API rather than the heatmap path alone. It sends one request to each of the six documented endpoints, polls every activity to `Completed` or `Failed`, and prints the outcome, the elapsed time and the credits charged. The 404 that can follow submission is retried; a 429 or a 5xx is never retried.

```bash
python -m scripts.api_selftest --dry-run --all      # every request and its price, nothing sent
python -m scripts.api_selftest --all                # 6 requests, 42,220 credits on Premium
python -m scripts.api_selftest --endpoint heatmap   # one endpoint, 4,220 credits
```

It stops with a clear message when `FORTYGUARD_API_KEY` is unset. Before a run it warns when the run would spend more than the daily allowance (`--daily-allowance`, with `--spent-today` for credits already used), and `--max-credits 5000` aborts before sending anything that would cost more than 5,000. The published cost of every endpoint is in the table at the top of the file, and it is checked against `credits.py` at startup so the two cannot drift.

## Credits

![Published credit cost per request](docs/credits-per-endpoint.png)

Costs are read from `src/fortyguard_temperature_client/credits.py`, which mirrors the plan table on FortyGuard's Known Limitations page. Heatmap and environmental parameters cost less on API Basic and Startup; satellite, street view, heat intelligence and routing are Premium only. Credits are charged only when an activity reaches `Completed`, so `CreditLedger` records a `Failed` job as 0 charged and counts the list price under `credits not spent`. Regenerate the chart with `python examples/make_chart.py` (needs `pip install -e ".[chart]"`).

## Tests

```bash
python -m unittest discover -s tests      # 76 tests, no key, no network
```

or `pytest`, which collects the same files. Fifty-three of them cover the client and the CLI; the other twenty-three cover the feedback GUI's data layer and enforce its no-network promise. The client tests replace the HTTP session with a scripted fake, so they exercise the real client code without a key: the submit path and headers, the 404 retry and its backoff, the retry budget, a 429 that must not be retried, a 5xx that must not be retried, `Failed` costing nothing, the poll deadline, cache keys, cache hits, the Open-Meteo hour selection and the difference arithmetic, and the CLI end to end in dry-run and demo mode.

## Documented limits this client works within

These are from FortyGuard's public documentation, read on 2026-12-18, and the client is shaped around them rather than against them.

- **Coverage is the United States only.** The Known Limitations page lists regional coverage as "United States only" for API Basic, API Premium and API Startup, and says coordinates must fall within the United States. An AOI outside it is rejected at validation.
- **20 m is a separate catalog with partial coverage.** `granularity` accepts 20, 60, 80 and 100 m, and 20 m is served from a separate catalog with its own spatial and time coverage. Partial results can come back as `Completed`, and an AOI and hour with no available tiles comes back as `Failed`. The client does not treat a partial result as a complete one; it reports the tile count it received.
- **The 20 m plan gate is stated only on the pricing page.** The Create Heatmap page accepts `granularity` 20 with no plan note, while the pricing page lists 20 m as Pro and Team only and the dashboard never offers it on Free. A `403` on a 20 m request is that gate, not a malformed request, so do not retry it.
- **The API is asynchronous only.** There is no webhook or callback in the documentation, so the only way to learn that a job finished is to poll `GET /v1/status/{activity_id}`. Polling every 5 s is this client's choice, not a published requirement.
- **A 404 can appear immediately after submission.** The quickstart lists `404` as "Activity not found or temporarily unavailable immediately after submission", which is why the retry exists and why it is limited to that one status code.
- **No rate limits are published.** The quickstart documents `429 Rate limit exceeded`, but no page states a requests-per-minute or per-day figure. The client therefore never retries a 429 and never adds concurrency of its own.
- **Two temperature units on one page.** The Heat Intelligence page marks `temperature` as degrees Fahrenheit while its `date` field describes "the supplied Celsius temperature", and `/v1/env_params` takes Celsius. This client only sends heatmap requests, so it does not hit that field; if you extend it, read the unit per endpoint rather than assuming one.

## Layout

```
src/fortyguard_temperature_client/
  client.py     submit, poll, 404 retry, credits, cache wiring
  credits.py    published cost table and the session ledger
  cache.py      hash keyed on-disk result cache
  baseline.py   Open-Meteo 2 m air temperature and the comparison
  cli.py        argparse entry point
  replay.py     offline fixture replay for --demo
tests/          53 tests, no key required
examples/       AOI, fixtures, chart script
scripts/        one runnable check of all six endpoints against the live API
gui/            Tkinter reader: overview, defects, API dry run, test runner
docs/           chart committed as an image, the full feedback document
```

## Feedback document

[`docs/FEEDBACK.md`](docs/FEEDBACK.md) is the full first-person evaluation, tested on the Free plan on 18 December 2026. It carries a summary, what their own material claims against what the Free plan actually gives you, all thirty-eight defects with severity and reproduction steps, the flat-heatmap finding in detail, the plan contradiction, the good parts, and the coverage gaps. The defect list it renders is also machine-readable in [`gui/defects.json`](gui/defects.json).

## License

MIT.


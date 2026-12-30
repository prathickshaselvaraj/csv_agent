# Work Log: CSV Analyst Agent

## Goal

Study mini-swe-agent, build a smaller agent from scratch for CSV analysis, and test it on sample data and real data.

## Environment

- OS: Windows 11, PowerShell, Python 3.12, virtual environment (`.venv`)
- Project path: `D:\agent learning\csv-agent`
- Model: `gemini-2.5-flash` through Google's OpenAI-compatible endpoint
- Version control: Git, local repository created, first commit pending

## 1. Offline tests

Command: `python -m unittest discover -s tests -v`
Result: 11 tests, all passed (`OK`). The printed conversation in the output comes from the full-CLI test and is expected.

## 2. Sales data (real model)

Question: Which region had the highest revenue?

| Run | Steps | Tokens | Answer | Issues |
|---|---|---|---|---|
| 1 | 4 | 3,877 | North, 530.0 | Vague wording about the missing-value row. Cross-check repeated the same logic. |
| 2 | 4 | 4,697 | North, 530.0 | Used the `csv` module for the cross-check. Missing row excluded and stated. Said "Row 3" (index wording). |
| 3 | 4 | 5,355 | North, 530.0 | Refers to rows by position. Wrong row count: said "1 header row and 5 data rows" (there are 6). |

Checked by hand: North 250 + 280 = 530. South 160 + 300 = 460. East 360 (one row excluded).

## 3. Prompt changes (`src/csvagent/config.toml`)

1. Missing values must not be treated as zero. Say which rows were excluded.
2. Cross-check with a different method, such as the `csv` module.
3. Refer to rows by position, such as "the 4th data row."
4. The Method section must list every check performed.
5. If the data does not contain the period, column, or value asked about, say so and give no number.
6. Count data rows without the header.

Effect: runs 2 and 3 handled the missing value correctly. Rules 5 and 6 were added after the June test (see section 6).

## 4. Weather data: time-zone bug (real data)

Source: Open-Meteo, 4 cities, hourly, saved by `fetch_dataset.py`.

Problem: `fetched_at` used the computer's clock (IST). The `time` column used each city's local time. The agent compared them, so the "past 24 hours" window was wrong for most cities. The agent's cross-check used the same window, so it did not catch the error.

Fix: `fetch_dataset.py` now uses UTC for both columns (`datetime.now(timezone.utc)` and `timezone=GMT`).

Result after the fix (14:01 UTC):
- Sydney 34.3°C at 2026-12-30T00:00 UTC, the highest in the window
- London 11.6°C, Tokyo 9.5°C, New York 6.9°C
- Pandas and the `csv` module agreed

Caveats: values come from a weather model, not thermometers. `fetched_at` is when the data was pulled, not when the model last updated.

Cost: 7 steps, about 13,900 tokens.

## 5. Flight data (real receiver data)

Source: OpenSky Network, saved by `fetch_flights.py`. Anonymous use, so requests were limited.

Collection: 4 snapshots over about 2 minutes, 40,799 rows. Stopped early once enough data was collected.

| Snapshot (UTC) | Aircraft |
|---|---|
| 14:08:46 | 10,173 |
| 14:08:52 | 10,171 |
| 14:09:55 | 10,197 |
| 14:10:58 | 10,258 |

Latest snapshot, top origin country: United States, 4,637 (checked by pandas and the `csv` module).

Caveats:
- These are aircraft detected by receivers, not all aircraft worldwide.
- Several columns have missing values (for example `callsign` 763, `baro_altitude` 4,454). They did not affect the counts or the country result.
- The agent's written answer had a wording error ("Total rows across all 40,799 data rows"). The numbers were correct.

Cost: 4 steps, about 6,000 tokens.

## 6. Tests after the first draft

| Test | Result |
|---|---|
| June question (no June data) | Passed. The agent found no June rows and gave no number. |
| Chart (PNG) | Passed. `runs\latest\revenue_by_region.png` was created. The answer wrongly used "$" for revenue; the data has no currency. |
| `--confirm` with "n" | Partly passed. The first script was rejected with the message "The user rejected this code: n". The model sent a second script and asked again. The run ended as `Interrupted` after Ctrl+C. It did not stop on "n". |

## 7. Not tested

- `--docker`: Docker was not running during development.
- GitHub Actions workflow: passed on GitHub Actions (commit `6c8b80f`).

## 8. Known weaknesses

- Written answers are sometimes wordy or loosely worded.
- Some answers contain leaked prompt wording or wrong units (for example "$").
- Cross-checks repeat the same logic, so they can share the same mistake.
- Token cost is high for small files.
- The evidence check only confirms that code ran, not that the answer is right.
- `--confirm` does not stop the run when you type "n". The model is asked again. Ctrl + C stops it.

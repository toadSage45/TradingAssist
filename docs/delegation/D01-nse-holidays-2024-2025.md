# Delegation D01 — NSE trading holidays 2024 and 2025 (for backtests)

Paste the prompt below into any web-enabled agent. Save its answer as
`docs/delegation/D01-result.md` (or paste it to Claude).

```text
Find the OFFICIAL NSE (National Stock Exchange of India) trading holiday lists for
calendar years 2024 and 2025 for the Equity (Capital Market) and Equity Derivatives (F&O)
segments, from NSE's own circulars (e.g. "Trading holidays for the calendar year 2024/2025",
segment circulars NSE/CMTR/... and NSE/FAOP/...), including any AD-HOC holidays declared
later in each year (elections, special closures) and any SPECIAL trading sessions on
weekends/holidays (Muhurat trading, Budget-day Saturday sessions, DR-site live sessions),
with their session timings.

Rules: primary sources only (NSE circulars / nsearchives PDFs); give the circular number,
date and URL for each list and each ad-hoc change. Write UNVERIFIED if you cannot confirm.
Do not invent dates.

Output exactly this YAML (one block per year), nothing else besides a short source list:
years:
  2024:
    confirmed: true
    sources: ["<circular ids>"]
    holidays:
      - { date: 2024-MM-DD, name: "<name>" }        # weekday closures only
    special_sessions:
      - date: 2024-MM-DD
        name: "<name>"
        source: "<circular id>"
        pre_open_start: "HH:MM"
        market_open: "HH:MM"
        close: "HH:MM"
  2025:
    ...
```

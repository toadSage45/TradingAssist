# D02: Tier 0 / veto classification gold set (run after ~2 weeks of collector data)

**Why:** Phase 1's gate needs **TOXIC_NO_TRADE (veto) recall ≥ 95%** on 250–300 audited
NSE/BSE filings. Labelling filings is reading work that a stateless agent (Gemini, a fresh
Claude chat) can do, so it doesn't need to happen in the coding session.

**When:** after the collector has run for about 2 weeks on weekdays, so the sample covers
results season, resignations, orders, ratings and regulatory items.

## Step 1: export a sample (you run this)

```bash
psql "$TRADEASSIST_POSTGRES_DSN" -c "\copy (
  SELECT seq, source, symbol, company, subject, description, link, published_at
  FROM public.rss_ledger
  WHERE source IN ('NSE_ANN','BSE_ANN') AND symbol IS NOT NULL
  ORDER BY random() LIMIT 300
) TO 'd02_sample.csv' CSV HEADER"
```

## Step 2: prompt for the labelling agent (paste with the CSV)

> You are labelling Indian stock-exchange corporate filings for an intraday trading risk
> filter. For each row (use only `subject` and `description`; open `link` only if the text
> is ambiguous and the link is an nsearchives.nseindia.com or bseindia.com PDF), output CSV
> columns: `seq, category, veto, direction, confidence, note`.
>
> * `category`: one of KMP_RESIGNATION, REGULATORY_ACTION, INSOLVENCY_DISASTER, PLEDGE,
>   CREDIT_RATING, RESTRUCTURING, TRADING_SUSPENSION, RESULTS, ORDER_WIN, BULK_BLOCK,
>   FUND_RAISE_OR_ACQUISITION, LITIGATION, BOARD_MEETING_INTIMATION, ROUTINE, UNCLASSIFIED.
> * `veto` = YES if an intraday trader should **not** trade this stock today because of the
>   filing: resignation of statutory auditor/CEO/CFO/MD/whole-time director; adverse action
>   by SEBI/RBI/USFDA/CCI/IT/ED/CBI (penalty, search, raid, warning letter, 483, import
>   alert, ban); insolvency/NCLT admission/winding up; major fire/plant shutdown/strike;
>   pledge invocation; rating downgrade to default/sub-investment grade; merger, demerger,
>   open offer or QIP; trading suspension; financial results released today. Otherwise NO.
> * `direction`: POSITIVE / NEGATIVE / NEUTRAL for the share price today.
> * `confidence`: HIGH / MEDIUM / LOW. `note`: at most 15 words, only when not obvious.
>
> Do not guess facts that are not in the text. Mark LOW confidence instead.

## Step 3: hand back

Return the labelled CSV. I'll add it as `tests/golden/tier0_gold.csv` with a test that
measures Tier 0 veto recall and precision, and tune the rules until recall is ≥ 95%.

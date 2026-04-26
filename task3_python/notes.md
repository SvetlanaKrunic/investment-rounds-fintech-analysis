# Task 3: Python Notes

## Memory: O(1) Streaming

The task requires minimal RAM usage for a dataset that may exceed 100k rows.

```python
# pandas – loads the entire file into RAM
df = pd.read_csv("data.csv")           # ~50-200 MB for 100k rows

# csv.DictReader – one row in memory at any given time
for row in csv.DictReader(f): ...      # ~1 KB always
```

Memory usage during execution:
- One CSV row: ~1 KB
- Accumulators (total, count, skipped): 3 × 8 bytes
- FX rate cache: max 128 entries × ~100 bytes

**Total: < 50 KB regardless of file size.**

---

## Currencies: Historical FX Rate (frankfurter.app)

The dataset contains 581 Series A rows in USD and 1 in CAD
(RedLasso, $6.5M, November 2007). Summing USD and CAD as if they were
the same currency is mathematically incorrect.

**Why historical rate, not today's rate:**
CAD/USD in November 2007 ≈ 1.068 (CAD was above parity with USD).
Today ≈ 0.73. Using today's rate would undervalue that investment by ~30%
relative to its actual worth at the time it was made.
In fintech, currency conversions for historical transactions always use
the rate on the transaction date — this is the accounting standard.

**API: frankfurter.app**
```
GET https://api.frankfurter.app/2007-11-01?from=CAD&to=USD
→ {"rates": {"USD": 1.0682}}
```
Free, open-source, no API key required, historical data from 1999.

**@lru_cache on the FX call:**
```python
@lru_cache(maxsize=128)
def _get_historical_rate(date_str, from_currency, to_currency):
    ...
```
Same (date, currency) pair → 1 API call, not 1 per row.
For 100k rows with the same currency: 1 call instead of 100k.

**Graceful degradation:**
If the API call fails, the row is skipped with an explicit warning.
No silent failures.

---

## Caching

**Double caching:**
1. `@lru_cache` in `app.py` – caches the entire calculation result (file is read once)
2. `@lru_cache` in `calculate.py` – caches each FX API call

```
HTTP request
    │
    ▼
@lru_cache in app.py        ← cache miss only on first request
    │
    ▼
calculate_series_a()
    │
    ▼
@lru_cache in calculate.py  ← cache miss only for new date/currency pair
    │
    ▼
frankfurter.app API
```
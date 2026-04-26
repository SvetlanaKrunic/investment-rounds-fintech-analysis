"""
Task 3: Calculate total and average amount of all Series A funding rounds.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MEMORY DESIGN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Reads CSV row-by-row via csv.DictReader (streaming).
Accumulates only scalars – memory usage is O(1),
constant regardless of file size (100k+ rows safe).

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CURRENCY HANDLING
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Dataset contains 581 USD + 1 CAD (RedLasso, $6.5M) in Series A.

All non-USD rows are converted to USD using the historical exchange
rate for the exact funded date via frankfurter.app (free, open-source,
no API key required).

@lru_cache ensures each unique (date, currency) pair is fetched only
once per run, regardless of how many rows share that combination.

If the API call fails for a row, that row is excluded and reported.

CLI:
    python calculate.py
    python calculate.py --data ../data/python_task_data.csv
"""

import csv
import json
import argparse
import urllib.request
from datetime import datetime
from functools import lru_cache
from pathlib import Path

TARGET_CURRENCY = "USD"
FRANKFURTER_API = "https://api.frankfurter.app"


# ───────────────────────────────────── Historical exchange rate ─────────────────────────────────────

@lru_cache(maxsize=128)
def _get_historical_rate(date_str: str, from_currency: str, to_currency: str = "USD") -> float | None:
    """
    Fetch historical exchange rate from frankfurter.app for a specific date.

    Cached with @lru_cache – same (date, currency) pair is fetched only once
    per process, not once per CSV row. Scales to 100k+ rows efficiently.

    Parameters
    ----------
    date_str      : ISO format 'YYYY-MM-DD'
    from_currency : source currency code e.g. 'CAD'
    to_currency   : target currency code e.g. 'USD'

    Returns
    -------
    float rate, or None if the API call fails.
    """
    if from_currency == to_currency:
        return 1.0

    url = f"{FRANKFURTER_API}/{date_str}?from={from_currency}&to={to_currency}"

    try:
        # Add headers (fix for Cloudflare / blocking issues)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0"
            }
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read().decode("utf-8")
            data = json.loads(raw)

            rate = data.get("rates", {}).get(to_currency)

            if rate is None:
                print(f"[WARN] No rate found in response for {from_currency}->{to_currency} on {date_str}")
                return None

            return float(rate)

    except Exception as e:
        print(f"[ERROR] FX fetch failed for {from_currency}->{to_currency} on {date_str}: {e}")
        return None

def _parse_funded_date(raw_date: str) -> str | None:
    """
    Parse fundedDate from CSV format '1-Nov-07' to ISO '2007-11-01'.
    frankfurter.app requires ISO format.

    Returns None if parsing fails.
    """
    try:
        dt = datetime.strptime(raw_date.strip(), "%d-%b-%y")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return None


# ──────────────────────────────────────────── Calculation ────────────────────────────────────────────

def calculate_series_a(filepath: str) -> dict:
    """
    Stream-read a CSV and compute total + average raisedAmt for round='a'.

    Non-USD rows are converted to USD using historical exchange rates
    from frankfurter.app for the exact funded date of each transaction.

    Parameters
    ----------
    filepath : str  Path to CSV file.

    Returns
    -------
    dict with keys:
        total            – aggregated total in USD
        average          – mean in USD
        count            – number of rows included
        converted_rows   – rows converted from non-USD currency
        skipped          – rows excluded (missing amount or FX rate unavailable)
    """
    total          = 0.0
    count          = 0
    converted_rows = 0
    skipped        = 0

    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            # Filter: Series A only
            if row["round"].strip() != "a":
                continue

            # Parse amount
            raw_amt = row["raisedAmt"].strip()
            if not raw_amt:
                skipped += 1
                continue
            try:
                amount = float(raw_amt)
            except ValueError:
                skipped += 1
                continue

            row_currency = row["raisedCurrency"].strip().upper()

            if row_currency == TARGET_CURRENCY:
                # Already USD – include directly
                total += amount
                count += 1

            else:
                # Convert to USD using historical rate for the funded date
                iso_date = _parse_funded_date(row.get("fundedDate", ""))

                if iso_date is None:
                    print(
                        f"[WARN] Could not parse date for "
                        f"{row.get('company', '?')} – row excluded."
                    )
                    skipped += 1
                    continue

                rate = _get_historical_rate(iso_date, row_currency, TARGET_CURRENCY)

                if rate is None:
                    print(
                        f"[WARN] Could not fetch {row_currency}/USD rate for "
                        f"{iso_date} ({row.get('company', '?')}) – row excluded."
                    )
                    skipped += 1
                    continue

                total          += amount * rate
                count          += 1
                converted_rows += 1

    return {
        "total":          total,
        "average":        total / count if count > 0 else 0.0,
        "count":          count,
        "converted_rows": converted_rows,
        "skipped":        skipped,
    }


# ──────────────────────── CLI ────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Calculate Series A funding round statistics (all currencies → USD)."
    )
    parser.add_argument(
        "--data",
        type=str,
        default=str(Path(__file__).parent.parent / "data" / "python_task_data.csv"),
        help="Path to the CSV file.",
    )
    args = parser.parse_args()

    path = Path(args.data)
    if not path.exists():
        print(f"[ERROR] File not found: {path}")
        return

    result = calculate_series_a(str(path))

    print("=" * 52)
    print("  Series A Funding Round Statistics (USD)")
    print("=" * 52)
    print(f"  Count     : {result['count']:,} transactions")
    print(f"  Total     : ${result['total']:,.2f} USD")
    print(f"  Average   : ${result['average']:,.2f} USD")
    if result["converted_rows"]:
        print(f"  Converted : {result['converted_rows']} rows (historical FX via frankfurter.app)")
    if result["skipped"]:
        print(f"  Skipped   : {result['skipped']} rows (missing amount or FX rate unavailable)")
    print("=" * 52)


if __name__ == "__main__":
    main()
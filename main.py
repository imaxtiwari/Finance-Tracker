"""
Personal Finance Tracker (CLI)

Reads a CSV file and prints:
1) Total spend
2) Spend grouped by category (sorted high-to-low)
3) Top 5 biggest individual transactions

Notes:
- CSV `amount` values are expected to be negative numbers (expenses).
- Any rows with missing/invalid `amount` are skipped.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def get_default_csv_path() -> Path:
    """Return the absolute path to `sample_data.csv` next to this script."""
    return Path(__file__).resolve().parent / "sample_data.csv"


def parse_positive_spend(raw_amount: Optional[str]) -> Optional[float]:
    """
    Parse a CSV `amount` field into a positive spend value.

    Args:
        raw_amount: The raw string from the CSV.

    Returns:
        A positive float representing the expense (absolute value), or None if
        the field is missing or not a number.
    """
    if raw_amount is None:
        return None
    raw_amount = raw_amount.strip()
    if not raw_amount:
        return None
    try:
        value = float(raw_amount)
    except ValueError:
        return None
    # Per spec, expenses are negative numbers; convert to positive spend.
    return abs(value)


def parse_iso_date(raw_date: Optional[str]) -> Optional[date]:
    """
    Parse a CSV `date` field in ISO format (YYYY-MM-DD).

    Returns None if missing/invalid.
    """
    if raw_date is None:
        return None
    raw_date = raw_date.strip()
    if not raw_date:
        return None
    try:
        return datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError:
        return None


def read_transactions(csv_path: Path) -> Tuple[List[Dict[str, str]], int]:
    """
    Read transactions from `csv_path` using the standard library `csv` module.

    Args:
        csv_path: Path to the input CSV file.

    Returns:
        A tuple of (valid_transactions, skipped_rows_count).
        Each valid transaction is a dict containing string fields plus:
        - "spend": positive spend as a string (keeps output formatting simple)
    """
    valid_transactions: List[Dict[str, str]] = []
    skipped_rows = 0

    try:
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)

            # Gracefully handle empty files / missing headers: DictReader may
            # produce rows with None keys or zero rows.
            if reader.fieldnames is None:
                return [], 0

            for row in reader:
                raw_amount = row.get("amount")
                spend = parse_positive_spend(raw_amount)
                if spend is None:
                    skipped_rows += 1
                    continue

                # Keep original string fields (with safe defaults).
                valid_transactions.append(
                    {
                        "date": (row.get("date") or "").strip(),
                        "description": (row.get("description") or "").strip(),
                        "category": (row.get("category") or "").strip(),
                        "spend": str(spend),
                    }
                )

    except FileNotFoundError:
        # Caller handles this; return empty for completeness.
        return [], 0

    return valid_transactions, skipped_rows


def format_amount(amount: float) -> str:
    """
    Format an amount for display as INR (₹) with comma separators.

    If the value is effectively an integer (e.g., 2000.0), show no decimals.
    Otherwise, show 2 decimals.
    """
    rounded = round(amount, 2)
    if abs(rounded - int(rounded)) < 1e-9:
        return f"₹{int(rounded):,}"
    return f"₹{rounded:,.2f}"


def group_spend_by_category(transactions: List[Dict[str, str]]) -> Dict[str, float]:
    """
    Group spend totals by category.

    Args:
        transactions: Valid transactions with positive spend in `transaction["spend"]`.

    Returns:
        A dict mapping category name -> total spend as a float.
    """
    totals: Dict[str, float] = {}
    for t in transactions:
        category = t.get("category", "").strip() or "Uncategorized"
        spend = float(t["spend"])
        totals[category] = totals.get(category, 0.0) + spend
    return totals


def sort_categories_desc(totals: Dict[str, float]) -> List[Tuple[str, float]]:
    """
    Sort categories from highest spend to lowest (ties broken by name).

    Args:
        totals: Category totals.

    Returns:
        A list of (category, total_spend) sorted as requested.
    """
    return sorted(totals.items(), key=lambda kv: (-kv[1], kv[0].lower()))


def average_spend_per_day(transactions: List[Dict[str, str]]) -> Optional[float]:
    """
    Compute average spend per day based on the `date` column.

    The spend is first grouped by calendar date, then averaged across the
    set of dates present in the data (i.e., days with at least one transaction).
    """
    totals_by_day: Dict[date, float] = {}
    for t in transactions:
        d = parse_iso_date(t.get("date"))
        if d is None:
            continue
        totals_by_day[d] = totals_by_day.get(d, 0.0) + float(t["spend"])

    if not totals_by_day:
        return None
    return sum(totals_by_day.values()) / len(totals_by_day)


def top_n_transactions(
    transactions: List[Dict[str, str]], n: int = 5
) -> List[Dict[str, str]]:
    """
    Return the top N biggest individual transactions.

    Args:
        transactions: Valid transactions with positive spend in `transaction["spend"]`.
        n: How many transactions to return.

    Returns:
        Transactions sorted by spend descending, limited to N.
    """
    return sorted(transactions, key=lambda t: (-float(t["spend"]), t.get("date", "")))[:n]


def large_expenses(
    transactions: List[Dict[str, str]], threshold: float = 1000.0
) -> List[Dict[str, str]]:
    """
    Flag and return transactions whose spend is over `threshold`.

    Args:
        transactions: Valid transactions with positive spend in `transaction["spend"]`.
        threshold: Spend threshold above which a transaction is considered "large".

    Returns:
        Matching transactions sorted by spend descending.
    """
    matches = [t for t in transactions if float(t["spend"]) > threshold]
    return sorted(matches, key=lambda t: (-float(t["spend"]), t.get("date", "")))


def print_summary(
    transactions: List[Dict[str, str]],
    skipped_rows: int,
    category_rows: List[Tuple[str, float]],
    top_transactions_rows: List[Dict[str, str]],
) -> None:
    """
    Print a clean, readable summary to the terminal.

    Args:
        transactions: All valid transactions.
        skipped_rows: Count of rows skipped due to missing/invalid amount.
        category_rows: Sorted category rows for display.
        top_transactions_rows: Top-N transactions sorted for display.
    """
    total_spend = sum(float(t["spend"]) for t in transactions)
    avg_per_day = average_spend_per_day(transactions)
    large_rows = large_expenses(transactions, threshold=1000.0)

    title = "PERSONAL FINANCE TRACKER"
    width = max(29, len(title) + 8)
    print("=" * width)
    print(title.center(width))
    print("=" * width)

    print()
    print(f"💰 Total Spend: {format_amount(total_spend)}")
    if avg_per_day is not None:
        print(f"📅 Avg Spend/Day: {format_amount(avg_per_day)}")
    else:
        print("📅 Avg Spend/Day: N/A (no valid dates found)")
    if skipped_rows:
        print(f"(Skipped rows with missing/invalid amount: {skipped_rows})")

    print("\n📊 Spend by Category:")
    if not category_rows:
        print("No category totals available (no valid transactions).")
    else:
        # Column-like output for readability.
        for category, total in category_rows:
            print(f"  {category:<12} {format_amount(total)}")

    print("\n🔝 Top 5 Transactions:")
    if not top_transactions_rows:
        print("No transactions available.")
    else:
        for i, t in enumerate(top_transactions_rows, start=1):
            date = t.get("date", "").strip() or "N/A"
            desc = t.get("description", "").strip() or "N/A"
            category = t.get("category", "").strip() or "Uncategorized"
            spend = float(t["spend"])
            # Keep it compact like the example, but retain date/category for context.
            print(f"  {i}. {desc:<22} {format_amount(spend)}  ({date}, {category})")

    print("\n🚨 Large Expenses (over ₹1,000):")
    if not large_rows:
        print("No large expenses found.")
    else:
        for i, t in enumerate(large_rows, start=1):
            date = t.get("date", "").strip() or "N/A"
            desc = t.get("description", "").strip() or "N/A"
            category = t.get("category", "").strip() or "Uncategorized"
            spend = float(t["spend"])
            print(f"  {i}. {desc:<22} {format_amount(spend)}  ({date}, {category})")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Personal Finance Tracker (CLI)")
    parser.add_argument(
        "csv",
        nargs="?",
        default=None,
        help="CSV filename/path. Defaults to sample_data.csv next to this script.",
    )
    return parser.parse_args()


def main() -> None:
    """Entry point: load CSV, compute totals, and print the summary."""
    args = parse_args()
    csv_path = (
        Path(args.csv).expanduser()
        if args.csv
        else get_default_csv_path()
    )

    if not csv_path.exists():
        print(
            "Error: CSV file not found.\n"
            f"Provided/expected path: {csv_path}"
        )
        return

    csv_is_empty = csv_path.stat().st_size == 0
    transactions, skipped_rows = read_transactions(csv_path)
    totals_by_category = group_spend_by_category(transactions)
    category_rows = sort_categories_desc(totals_by_category)
    top_rows = top_n_transactions(transactions, n=5)

    print_summary(
        transactions=transactions,
        skipped_rows=skipped_rows,
        category_rows=category_rows,
        top_transactions_rows=top_rows,
    )

    if csv_is_empty:
        print("\nNote: `sample_data.csv` is empty, so there was nothing to summarize.")


if __name__ == "__main__":
    main()


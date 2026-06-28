"""
generate_revops.py - Synthetic RevOps dataset generator
========================================================

Builds a realistic-but-fake B2B SaaS sales dataset for the Zero-Touch RevOps
capstone. Produces five tables (accounts, reps, products, opportunities,
activities) and writes each as both CSV (human-readable) and Parquet (compact;
the format Microsoft Fabric prefers) into this folder.

WHY A SCRIPT (instead of a downloaded file): it makes ingestion automated and
*repeatable* - you can regenerate the whole dataset any time.

REPRODUCIBLE BY DEFAULT: the fixed SEED below means every run produces the SAME
dataset, so your report numbers do not shift under you. Want a different dataset
on purpose? Change SEED to any other number and re-run.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

# ---------------------------------------------------------------------------
# CONFIG - the knobs you can turn
# ---------------------------------------------------------------------------
SEED = 42                 # <-- change this number to generate a DIFFERENT dataset
N_ACCOUNTS = 200
N_REPS = 25
N_PRODUCTS = 8
N_OPPORTUNITIES = 2000

# Business calendar: opportunities are created within this window.
START_DATE = date(2024, 1, 1)
END_DATE = date(2026, 6, 30)

SEGMENTS = ["SMB", "Mid-Market", "Enterprise"]
REGIONS = ["West", "East", "North", "South"]
INDUSTRIES = ["Retail", "Healthcare", "Fintech", "Manufacturing",
              "SaaS", "Logistics", "Education", "Hospitality"]
TEAMS = ["Velocity", "Summit", "Catalyst", "North Star"]

# Each OPEN sales stage maps to the probability the deal eventually closes-won.
OPEN_STAGES = {
    "Prospecting": 0.10,
    "Qualification": 0.25,
    "Proposal": 0.50,
    "Negotiation": 0.75,
}
CLOSED_WON = "Closed Won"
CLOSED_LOST = "Closed Lost"

# ---------------------------------------------------------------------------
# SETUP - seed every source of randomness so runs are reproducible
# ---------------------------------------------------------------------------
random.seed(SEED)
fake = Faker()
Faker.seed(SEED)

OUT_DIR = Path(__file__).resolve().parent


def random_date(start: date, end: date) -> date:
    """Return a random date between start and end (inclusive)."""
    span = (end - start).days
    return start + timedelta(days=random.randint(0, max(span, 0)))


# ---------------------------------------------------------------------------
# 1) ACCOUNTS - the companies you sell to
# ---------------------------------------------------------------------------
def build_accounts() -> pd.DataFrame:
    rows = []
    for i in range(1, N_ACCOUNTS + 1):
        rows.append({
            "account_id": f"ACC-{i:04d}",
            "name": fake.company(),
            "industry": random.choice(INDUSTRIES),
            "segment": random.choices(SEGMENTS, weights=[0.50, 0.35, 0.15])[0],
            "region": random.choice(REGIONS),
            "created_date": random_date(date(2021, 1, 1), END_DATE),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 2) REPS - your salespeople (each carries an annual quota)
# ---------------------------------------------------------------------------
def build_reps() -> pd.DataFrame:
    rows = []
    for i in range(1, N_REPS + 1):
        rows.append({
            "rep_id": f"REP-{i:03d}",
            "name": fake.name(),
            "team": random.choice(TEAMS),
            "region": random.choice(REGIONS),
            "hire_date": random_date(date(2019, 1, 1), date(2025, 12, 31)),
            "annual_quota": random.choice([800_000, 1_000_000, 1_200_000, 1_500_000]),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 3) PRODUCTS - what you sell (subscriptions = recurring revenue)
# ---------------------------------------------------------------------------
def build_products() -> pd.DataFrame:
    catalog = [
        ("Payments Pro", 24000, True),
        ("Payments Lite", 9000, True),
        ("Payroll Core", 18000, True),
        ("Payroll Plus", 30000, True),
        ("Global Tax Module", 12000, True),
        ("Analytics Add-on", 6000, True),
        ("Onboarding Service", 5000, False),
        ("Premium Support", 8000, True),
    ]
    rows = []
    for i, (name, price, recurring) in enumerate(catalog[:N_PRODUCTS], start=1):
        rows.append({
            "product_id": f"PRD-{i:02d}",
            "name": name,
            "list_price": price,
            "recurring": recurring,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 4) OPPORTUNITIES - the deals (the heart of the pipeline)
# ---------------------------------------------------------------------------
def build_opportunities(accounts, reps, products) -> pd.DataFrame:
    # Bigger segments -> bigger deals.
    segment_multiplier = {"SMB": 1.0, "Mid-Market": 2.5, "Enterprise": 6.0}
    seg_by_account = dict(zip(accounts["account_id"], accounts["segment"]))

    account_ids = accounts["account_id"].tolist()
    rep_ids = reps["rep_id"].tolist()
    products_list = products.to_dict("records")

    rows = []
    for i in range(1, N_OPPORTUNITIES + 1):
        account_id = random.choice(account_ids)
        rep_id = random.choice(rep_ids)
        product = random.choice(products_list)
        created = random_date(START_DATE, END_DATE)

        roll = random.random()
        if roll < 0.45:                       # deal is already closed
            won = random.random() < 0.45      # ~45% of closed deals are won
            stage = CLOSED_WON if won else CLOSED_LOST
            probability = 1.0 if won else 0.0
            is_closed = True
            close = created + timedelta(days=random.randint(20, 150))
            if close > END_DATE:
                close = END_DATE
        else:                                 # deal is still open
            stage = random.choice(list(OPEN_STAGES.keys()))
            probability = OPEN_STAGES[stage]
            is_closed = False
            won = False
            close = None

        base = product["list_price"] * segment_multiplier[seg_by_account[account_id]]
        amount = round(base * random.uniform(0.7, 1.4), 2)

        rows.append({
            "opp_id": f"OPP-{i:05d}",
            "account_id": account_id,
            "rep_id": rep_id,
            "product_id": product["product_id"],
            "created_date": created,
            "close_date": close,
            "stage": stage,
            "amount": amount,
            "is_won": won,
            "is_closed": is_closed,
            "stage_probability": probability,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 5) ACTIVITIES - the calls / emails / meetings / demos behind each deal
# ---------------------------------------------------------------------------
def build_activities(opportunities) -> pd.DataFrame:
    types = ["call", "email", "meeting", "demo"]
    rows = []
    counter = 1
    for opp in opportunities.itertuples(index=False):
        start = opp.created_date
        end = opp.close_date if opp.close_date is not None else END_DATE
        if end < start:
            end = start
        for _ in range(random.randint(2, 8)):
            rows.append({
                "activity_id": f"ACT-{counter:06d}",
                "opp_id": opp.opp_id,
                "rep_id": opp.rep_id,
                "type": random.choices(types, weights=[0.40, 0.35, 0.15, 0.10])[0],
                "activity_date": random_date(start, end),
            })
            counter += 1
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# WRITE + SANITY SUMMARY
# ---------------------------------------------------------------------------
def save(df: pd.DataFrame, name: str) -> None:
    df.to_csv(OUT_DIR / f"{name}.csv", index=False, date_format="%Y-%m-%d")
    df.to_parquet(OUT_DIR / f"{name}.parquet", index=False)
    print(f"  {name:15s} {len(df):7,d} rows  ->  {name}.csv + {name}.parquet")


def main() -> None:
    print(f"Generating RevOps dataset (SEED={SEED}) ...")
    accounts = build_accounts()
    reps = build_reps()
    products = build_products()
    opportunities = build_opportunities(accounts, reps, products)
    activities = build_activities(opportunities)

    # Normalize date columns to proper datetimes for clean CSV + Parquet output.
    accounts["created_date"] = pd.to_datetime(accounts["created_date"])
    reps["hire_date"] = pd.to_datetime(reps["hire_date"])
    opportunities["created_date"] = pd.to_datetime(opportunities["created_date"])
    opportunities["close_date"] = pd.to_datetime(opportunities["close_date"])
    activities["activity_date"] = pd.to_datetime(activities["activity_date"])

    print("Tables created:")
    save(accounts, "accounts")
    save(reps, "reps")
    save(products, "products")
    save(opportunities, "opportunities")
    save(activities, "activities")

    # A few numbers so you can eyeball that the data looks realistic.
    closed = opportunities[opportunities["is_closed"]]
    won = opportunities[opportunities["is_won"]]
    win_rate = (len(won) / len(closed) * 100) if len(closed) else 0
    print("\nSanity check:")
    print(f"  Opportunities : {len(opportunities):,}")
    print(f"  Closed        : {len(closed):,}")
    print(f"  Won           : {len(won):,}")
    print(f"  Win rate      : {win_rate:.1f}%")
    print(f"  Won ARR       : ${won['amount'].sum():,.0f}")
    print(f"\nDone. Files written to: {OUT_DIR}")


if __name__ == "__main__":
    main()

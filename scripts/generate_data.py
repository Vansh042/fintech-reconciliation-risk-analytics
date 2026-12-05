import csv
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

random.seed(42)

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
DB_PATH = BASE_DIR / "data" / "fintech_analytics.db"
RAW_DIR.mkdir(parents=True, exist_ok=True)

AS_OF_DATE = date(2026, 11, 30)
START_DATE = date(2025, 6, 1)

# Reference distributions
CITY_TIERS = ["Tier 1", "Tier 2", "Tier 3"]
CHANNELS = ["Organic", "Paid Search", "Referral", "Affiliate"]
CREDIT_BANDS = ["Prime (750+)", "Near-Prime (680-749)", "Subprime (<680)"]
PAYMENT_MODES = ["UPI", "NACH Auto-Debit", "NetBanking", "Debit Card"]


def random_date(start: date, end: date) -> date:
    return start + timedelta(days=random.randint(0, (end - start).days))


def generate_customers(n: int = 800):
    customers = []
    for i in range(1, n + 1):
        cid = f"CUST{i:05d}"
        signup = random_date(START_DATE, date(2026, 8, 31))
        tier = random.choices(CITY_TIERS, weights=[0.45, 0.35, 0.20])[0]
        channel = random.choices(CHANNELS, weights=[0.30, 0.30, 0.20, 0.20])[0]

        # Affiliates bring slightly riskier credit profiles
        if channel == "Affiliate":
            band = random.choices(CREDIT_BANDS, weights=[0.20, 0.35, 0.45])[0]
        else:
            band = random.choices(CREDIT_BANDS, weights=[0.45, 0.35, 0.20])[0]

        income_ranges = {
            "Prime (750+)": (55000, 150000),
            "Near-Prime (680-749)": (35000, 85000),
            "Subprime (<680)": (20000, 50000),
        }
        low, high = income_ranges[band]
        monthly_income = round(random.uniform(low, high), -2)

        customers.append({
            "customer_id": cid,
            "signup_date": signup.isoformat(),
            "city_tier": tier,
            "credit_score_band": band,
            "acquisition_channel": channel,
            "monthly_income": monthly_income,
        })
    return customers


def generate_loans_and_schedules(customers):
    loans = []
    schedules = []
    ledger_txns = []
    settlements = []

    loan_counter = 1
    inst_counter = 1
    txn_counter = 1
    settle_counter = 1

    # Risk probability of late/missed payment by credit band
    late_prob_map = {
        "Prime (750+)": 0.05,
        "Near-Prime (680-749)": 0.14,
        "Subprime (<680)": 0.32,
    }

    for cust in customers:
        # 85% of customers take 1 loan, 15% take 2 loans
        num_loans = 2 if random.random() < 0.15 else 1
        signup = date.fromisoformat(cust["signup_date"])

        for _ in range(num_loans):
            disb_date = signup + timedelta(days=random.randint(1, 30))
            if disb_date > date(2026, 9, 15):
                continue

            lid = f"LN{loan_counter:06d}"
            loan_counter += 1

            principal = random.choice([25000, 50000, 75000, 100000, 150000, 200000])
            rate = {"Prime (750+)": 12.5, "Near-Prime (680-749)": 16.0, "Subprime (<680)": 22.0}[cust["credit_score_band"]]
            tenure = random.choice([6, 9, 12])

            # Simple flat EMI approximation for clean reconciliation math
            total_payable = round(principal * (1 + (rate / 100) * (tenure / 12)), 2)
            emi = round(total_payable / tenure, 2)

            late_prob = late_prob_map[cust["credit_score_band"]]
            # Simulate borrower-level distress (some borrowers stop paying mid-loan)
            distressed = random.random() < (late_prob * 0.45)
            default_from_inst = random.randint(2, max(2, tenure - 2)) if distressed else 999

            all_paid = True
            has_overdue = False

            for m in range(1, tenure + 1):
                inst_id = f"INST{inst_counter:07d}"
                inst_counter += 1
                due_date = disb_date + timedelta(days=30 * m)

                paid_date = None
                paid_amount = 0.0

                if due_date <= AS_OF_DATE:
                    if m >= default_from_inst:
                        # Missed installment (unpaid)
                        all_paid = False
                        has_overdue = True
                    else:
                        # Paid on time or with delay
                        if random.random() < late_prob:
                            delay = random.randint(3, 45)
                        else:
                            delay = random.randint(-2, 2)

                        candidate_paid = due_date + timedelta(days=delay)
                        if candidate_paid <= AS_OF_DATE:
                            paid_date = candidate_paid
                            # Occasional partial payment (2% chance)
                            if random.random() < 0.02:
                                paid_amount = round(emi * random.uniform(0.5, 0.85), 2)
                                all_paid = False
                                has_overdue = True
                            else:
                                paid_amount = emi
                        else:
                            all_paid = False
                            has_overdue = True
                else:
                    all_paid = False

                schedules.append({
                    "installment_id": inst_id,
                    "loan_id": lid,
                    "installment_no": m,
                    "due_date": due_date.isoformat(),
                    "due_amount": emi,
                    "paid_date": paid_date.isoformat() if paid_date else "",
                    "paid_amount": paid_amount,
                })

                # Generate ledger transaction & gateway settlement for paid installments
                if paid_date and paid_amount > 0:
                    txn_id = f"TXN{txn_counter:07d}"
                    txn_counter += 1
                    mode = random.choices(PAYMENT_MODES, weights=[0.45, 0.30, 0.15, 0.10])[0]

                    ledger_txns.append({
                        "txn_id": txn_id,
                        "loan_id": lid,
                        "installment_id": inst_id,
                        "txn_date": paid_date.isoformat(),
                        "txn_amount": paid_amount,
                        "payment_mode": mode,
                        "txn_status": "SUCCESS",
                    })

                    # --- Inject Realistic Reconciliation Anomalies ---
                    roll = random.random()

                    # 3% Missing settlement (money collected on ledger, missing from gateway)
                    if roll < 0.03:
                        continue

                    # Standard fee: 0.5% for UPI, 1.2% for others
                    expected_fee_rate = 0.005 if mode == "UPI" else 0.012
                    fee = round(paid_amount * expected_fee_rate, 2)

                    # 2% Amount/Fee mismatch (gateway deducted extra or short-settled)
                    if 0.03 <= roll < 0.05:
                        gross = round(paid_amount - random.uniform(50, 300), 2)
                    else:
                        gross = paid_amount

                    # 4% Delayed settlement (T+4 to T+8 instead of T+1/T+2)
                    if 0.05 <= roll < 0.09:
                        settle_lag = random.randint(4, 8)
                    else:
                        settle_lag = random.randint(1, 2)

                    settle_date = paid_date + timedelta(days=settle_lag)
                    net_settled = round(gross - fee, 2)

                    settle_record = {
                        "settlement_id": f"STL{settle_counter:07d}",
                        "txn_id": txn_id,
                        "settlement_date": settle_date.isoformat(),
                        "gross_amount": gross,
                        "gateway_fee": fee,
                        "net_settled_amount": net_settled,
                        "settlement_status": "SETTLED",
                    }
                    settle_counter += 1
                    settlements.append(settle_record)

                    # 1.5% Duplicate gateway settlement callback
                    if 0.09 <= roll < 0.105:
                        dup_record = dict(settle_record)
                        dup_record["settlement_id"] = f"STL{settle_counter:07d}"
                        settle_counter += 1
                        settlements.append(dup_record)

            # Inject a few orphan settlements (gateway settled a txn missing from internal ledger)
            status = "CLOSED" if all_paid else ("DELINQUENT" if has_overdue else "ACTIVE")
            loans.append({
                "loan_id": lid,
                "customer_id": cust["customer_id"],
                "disbursement_date": disb_date.isoformat(),
                "principal_amount": principal,
                "interest_rate": rate,
                "tenure_months": tenure,
                "loan_status": status,
            })

    # Add 15 orphan gateway settlements (no matching ledger txn)
    for _ in range(15):
        gross = round(random.uniform(2500, 18000), 2)
        fee = round(gross * 0.01, 2)
        settlements.append({
            "settlement_id": f"STL{settle_counter:07d}",
            "txn_id": f"TXN99{random.randint(10000, 99999)}",
            "settlement_date": random_date(date(2026, 1, 1), AS_OF_DATE).isoformat(),
            "gross_amount": gross,
            "gateway_fee": fee,
            "net_settled_amount": round(gross - fee, 2),
            "settlement_status": "SETTLED",
        })
        settle_counter += 1

    return loans, schedules, ledger_txns, settlements


def write_csv(filename: str, rows: list):
    path = RAW_DIR / filename
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def build_sqlite_db(customers, loans, schedules, ledger_txns, settlements):
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY,
            signup_date TEXT NOT NULL,
            city_tier TEXT NOT NULL,
            credit_score_band TEXT NOT NULL,
            acquisition_channel TEXT NOT NULL,
            monthly_income REAL NOT NULL
        );

        CREATE TABLE loans (
            loan_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            disbursement_date TEXT NOT NULL,
            principal_amount REAL NOT NULL,
            interest_rate REAL NOT NULL,
            tenure_months INTEGER NOT NULL,
            loan_status TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );

        CREATE TABLE repayment_schedules (
            installment_id TEXT PRIMARY KEY,
            loan_id TEXT NOT NULL,
            installment_no INTEGER NOT NULL,
            due_date TEXT NOT NULL,
            due_amount REAL NOT NULL,
            paid_date TEXT,
            paid_amount REAL NOT NULL,
            FOREIGN KEY (loan_id) REFERENCES loans(loan_id)
        );

        CREATE TABLE ledger_transactions (
            txn_id TEXT PRIMARY KEY,
            loan_id TEXT NOT NULL,
            installment_id TEXT NOT NULL,
            txn_date TEXT NOT NULL,
            txn_amount REAL NOT NULL,
            payment_mode TEXT NOT NULL,
            txn_status TEXT NOT NULL,
            FOREIGN KEY (loan_id) REFERENCES loans(loan_id),
            FOREIGN KEY (installment_id) REFERENCES repayment_schedules(installment_id)
        );

        CREATE TABLE gateway_settlements (
            settlement_id TEXT PRIMARY KEY,
            txn_id TEXT NOT NULL,
            settlement_date TEXT NOT NULL,
            gross_amount REAL NOT NULL,
            gateway_fee REAL NOT NULL,
            net_settled_amount REAL NOT NULL,
            settlement_status TEXT NOT NULL
        );

        CREATE INDEX idx_loans_cust ON loans(customer_id);
        CREATE INDEX idx_sched_loan ON repayment_schedules(loan_id);
        CREATE INDEX idx_ledger_loan ON ledger_transactions(loan_id);
        CREATE INDEX idx_settle_txn ON gateway_settlements(txn_id);
    """)

    def insert_rows(table, rows):
        cols = list(rows[0].keys())
        placeholders = ", ".join(["?"] * len(cols))
        sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
        cur.executemany(sql, [[r[c] if r[c] != "" else None for c in cols] for r in rows])

    insert_rows("customers", customers)
    insert_rows("loans", loans)
    insert_rows("repayment_schedules", schedules)
    insert_rows("ledger_transactions", ledger_txns)
    insert_rows("gateway_settlements", settlements)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    customers = generate_customers(800)
    loans, schedules, ledger_txns, settlements = generate_loans_and_schedules(customers)

    write_csv("customers.csv", customers)
    write_csv("loans.csv", loans)
    write_csv("repayment_schedules.csv", schedules)
    write_csv("ledger_transactions.csv", ledger_txns)
    write_csv("gateway_settlements.csv", settlements)

    build_sqlite_db(customers, loans, schedules, ledger_txns, settlements)

    print("Dataset & SQLite DB generated successfully!")
    print(f"  customers:           {len(customers):,}")
    print(f"  loans:               {len(loans):,}")
    print(f"  repayment_schedules: {len(schedules):,}")
    print(f"  ledger_transactions: {len(ledger_txns):,}")
    print(f"  gateway_settlements: {len(settlements):,}")
    print(f"  DB saved to:         {DB_PATH}")
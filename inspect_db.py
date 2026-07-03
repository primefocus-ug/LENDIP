import sqlite3, os

db_path = os.path.join(os.path.dirname(__file__), "db.sqlite3")
conn = sqlite3.connect(db_path)
c = conn.cursor()

# Show all tables
c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
print("Tables:", [r[0] for r in c.fetchall()])

# Show loanproduct rows raw
try:
    c.execute("SELECT * FROM loans_loanproduct")
    rows = c.fetchall()
    print(f"\nloans_loanproduct: {len(rows)} rows")
    for r in rows:
        print(r)
except Exception as e:
    print("loans_loanproduct error:", e)

# Show loan rows raw
try:
    c.execute("SELECT id, loan_number, principal_amount, interest_rate_monthly FROM loans_loan")
    rows = c.fetchall()
    print(f"\nloans_loan: {len(rows)} rows")
    for r in rows:
        print(r)
except Exception as e:
    print("loans_loan error:", e)

conn.close()

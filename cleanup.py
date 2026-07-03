import sqlite3, os

db_path = os.path.join(os.path.dirname(__file__), "db.sqlite3")
conn = sqlite3.connect(db_path)
c = conn.cursor()

c.execute("DELETE FROM loans_loanproduct")
print(f"Deleted {c.rowcount} loanproduct rows")

c.execute("DELETE FROM loans_loan")
print(f"Deleted {c.rowcount} loan rows")

c.execute("DELETE FROM loans_loanschedule")
print(f"Deleted {c.rowcount} schedule rows")

c.execute("DELETE FROM loans_collateralitem")
print(f"Deleted {c.rowcount} collateral rows")

c.execute("DELETE FROM payments_receipt")
print(f"Deleted {c.rowcount} receipt rows")

c.execute("DELETE FROM payments_payment")
print(f"Deleted {c.rowcount} payment rows")

conn.commit()
conn.close()
print("Done — restart the server")

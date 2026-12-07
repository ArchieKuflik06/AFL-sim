from loaders.checks import db_counts, expected_counts, bad_disposal_rows

want, got = expected_counts(), db_counts()
for table in got:
    status = "OK" if got[table] == want[table] else "MISMATCH"
    print(f"{table}: db={got[table]} csv={want[table]} {status}")
print(f"rows where kicks + handballs != disposals: {bad_disposal_rows()}")
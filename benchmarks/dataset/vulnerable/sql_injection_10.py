def check_coupon(code, db):
    query = "SELECT * FROM coupons WHERE code = '%s'" % code  # VULNERABLE
    return db.execute(query).fetchone()

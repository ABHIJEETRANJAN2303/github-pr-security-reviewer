def authenticate(username, db):
    sql = "SELECT * FROM accounts WHERE username = '" + username + "'"  # VULNERABLE
    return db.execute(sql).fetchone()

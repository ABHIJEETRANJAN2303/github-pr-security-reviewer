def authenticate(username, db):
    return db.execute(
        "SELECT * FROM accounts WHERE username = ?",
        (username,)
    ).fetchone()

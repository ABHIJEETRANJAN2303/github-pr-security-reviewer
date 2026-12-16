def lookup_email(email, cursor):
    cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
    return cursor.fetchone()

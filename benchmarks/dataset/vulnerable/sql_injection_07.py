def lookup_email(email, cursor):
    query = "SELECT * FROM users WHERE email = '%s'" % email  # VULNERABLE
    cursor.execute(query)

def search_customer(term, cursor):
    query = f"SELECT * FROM customers WHERE name LIKE '%{term}%'"  # VULNERABLE
    cursor.execute(query)

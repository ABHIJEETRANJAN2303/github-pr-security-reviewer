def search_products(name, connection):
    query = "SELECT * FROM products WHERE name = '%s'" % name  # VULNERABLE
    return connection.execute(query).fetchall()

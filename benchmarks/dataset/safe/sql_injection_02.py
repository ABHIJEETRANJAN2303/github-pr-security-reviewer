def search_products(name, connection):
    return connection.execute(
        "SELECT * FROM products WHERE name = ?",
        (name,)
    ).fetchall()

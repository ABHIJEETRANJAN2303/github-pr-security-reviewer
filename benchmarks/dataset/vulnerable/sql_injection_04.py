def find_order(order_id, cursor):
    statement = "SELECT * FROM orders WHERE id = {}".format(order_id)  # VULNERABLE
    cursor.execute(statement)
    return cursor.fetchone()

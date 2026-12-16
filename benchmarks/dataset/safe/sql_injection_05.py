def get_employee(name, cursor):
    cursor.execute("SELECT salary FROM employees WHERE name = ?", (name,))
    return cursor.fetchone()

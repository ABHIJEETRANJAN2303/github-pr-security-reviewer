def get_employee(name, cursor):
    sql = f"SELECT salary FROM employees WHERE name='{name}'"  # VULNERABLE
    cursor.execute(sql)
    return cursor.fetchone()

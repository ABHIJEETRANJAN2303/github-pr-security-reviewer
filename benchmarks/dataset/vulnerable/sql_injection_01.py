import sqlite3

def get_user(user_id):
    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    query = f"SELECT * FROM users WHERE id = {user_id}"  # VULNERABLE
    cursor.execute(query)
    return cursor.fetchall()

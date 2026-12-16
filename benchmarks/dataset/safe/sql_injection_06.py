def delete_user(user_id, db):
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))

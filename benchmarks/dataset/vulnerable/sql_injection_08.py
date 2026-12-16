def get_invoice(invoice_id, db):
    sql = "SELECT * FROM invoices WHERE id=" + str(invoice_id)  # VULNERABLE
    return db.execute(sql).fetchone()

import os

SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")

def mail_config():
    return SMTP_PASSWORD

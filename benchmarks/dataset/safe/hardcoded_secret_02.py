import os

DATABASE_PASSWORD = os.environ["DATABASE_PASSWORD"]

def connect():
    return DATABASE_PASSWORD

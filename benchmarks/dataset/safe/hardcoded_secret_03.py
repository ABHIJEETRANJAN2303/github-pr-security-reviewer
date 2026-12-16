import os

AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY")

def get_secret():
    return AWS_SECRET_ACCESS_KEY

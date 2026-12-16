import os

def list_directory(path):
    return os.system("ls " + path)  # VULNERABLE

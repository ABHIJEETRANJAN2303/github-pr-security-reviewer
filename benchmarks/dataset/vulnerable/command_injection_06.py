import os

def archive(folder):
    return os.system("tar -czf backup.tar.gz " + folder)  # VULNERABLE

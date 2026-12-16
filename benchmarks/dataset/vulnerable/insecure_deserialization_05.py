import pickle

def restore_backup(content):
    return pickle.loads(content)  # VULNERABLE

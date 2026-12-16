import pickle

def restore_session(data):
    return pickle.loads(data)  # VULNERABLE

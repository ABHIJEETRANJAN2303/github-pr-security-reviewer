import pickle

def read_object(data):
    return pickle.loads(data)  # VULNERABLE

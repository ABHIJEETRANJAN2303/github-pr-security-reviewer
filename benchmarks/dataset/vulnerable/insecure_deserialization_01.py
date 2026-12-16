import pickle

def load_data(serialized):
    return pickle.loads(serialized)  # VULNERABLE

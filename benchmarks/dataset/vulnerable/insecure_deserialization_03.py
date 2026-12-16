import pickle

def load_cache(blob):
    return pickle.loads(blob)  # VULNERABLE

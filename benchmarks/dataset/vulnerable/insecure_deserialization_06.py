import pickle

def import_record(raw):
    return pickle.loads(raw)  # VULNERABLE

import pickle

def deserialize_payload(payload):
    return pickle.loads(payload)  # VULNERABLE

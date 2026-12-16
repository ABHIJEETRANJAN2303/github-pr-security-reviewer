import pickle

def recover_state(state):
    return pickle.loads(state)  # VULNERABLE

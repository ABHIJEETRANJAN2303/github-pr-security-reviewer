import pickle

def load_job(job_data):
    return pickle.loads(job_data)  # VULNERABLE

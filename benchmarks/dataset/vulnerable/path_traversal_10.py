from pathlib import Path

def get_log(log_name):
    target = Path("/var/log/app") / log_name
    return target.read_text()  # VULNERABLE

from pathlib import Path

def read_config(filename):
    target = Path("configs") / filename
    return target.read_text()  # VULNERABLE

from pathlib import Path

BASE = Path("/var/data").resolve()

def read_file(filename):
    target = (BASE / filename).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_text()

from pathlib import Path

BASE = Path("/backups").resolve()

def get_backup(filename):
    target = (BASE / filename).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_text()

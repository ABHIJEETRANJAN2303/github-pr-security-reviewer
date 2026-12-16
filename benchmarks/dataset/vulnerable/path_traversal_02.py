from pathlib import Path

def load_document(name):
    path = Path("/srv/docs") / name
    return path.read_text()  # VULNERABLE

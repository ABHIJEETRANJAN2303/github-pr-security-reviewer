import subprocess

def list_directory(path):
    return subprocess.run(["ls", path], check=True, capture_output=True)

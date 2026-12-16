import subprocess

def get_metadata(path):
    return subprocess.run("exiftool " + path, shell=True)  # VULNERABLE

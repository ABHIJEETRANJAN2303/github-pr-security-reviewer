import subprocess

def archive(folder):
    return subprocess.run(["tar", "-czf", "backup.tar.gz", folder], check=True)

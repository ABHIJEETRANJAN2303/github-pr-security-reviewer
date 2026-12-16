import subprocess

def lookup(domain):
    return subprocess.run(["nslookup", domain], check=True)

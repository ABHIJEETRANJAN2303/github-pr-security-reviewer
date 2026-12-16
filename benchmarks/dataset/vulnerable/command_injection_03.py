import subprocess

def lookup(domain):
    return subprocess.Popen("nslookup " + domain, shell=True)  # VULNERABLE

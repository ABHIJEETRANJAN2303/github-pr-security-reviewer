import os

def check_file(filename):
    return os.popen("file " + filename).read()  # VULNERABLE

import os

def remove_temp(filename):
    return os.system("rm " + filename)  # VULNERABLE

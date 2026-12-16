def read_file(filename):
    with open("/var/data/" + filename, "r") as file:  # VULNERABLE
        return file.read()

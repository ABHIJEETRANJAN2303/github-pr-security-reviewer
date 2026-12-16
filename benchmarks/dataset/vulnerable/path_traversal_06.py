def get_backup(filename):
    path = "/backups/" + filename
    with open(path) as file:  # VULNERABLE
        return file.read()

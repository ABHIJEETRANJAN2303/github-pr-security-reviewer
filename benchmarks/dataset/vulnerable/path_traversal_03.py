def download_file(user_path):
    return open("/uploads/" + user_path, "rb").read()  # VULNERABLE

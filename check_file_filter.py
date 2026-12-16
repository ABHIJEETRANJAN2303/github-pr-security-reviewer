from app.github_api import is_supported_file

test_files = [
    "app/auth.py",
    "frontend/app.js",
    "database/schema.sql",
    "assets/logo.png",
    "documents/report.pdf",
    "README.MD"
]

for filename in test_files:

    result = is_supported_file(filename)

    print(filename, "->", result)
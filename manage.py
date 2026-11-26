"""Command line tasks.

    python manage.py init-db
    python manage.py create-admin <username> <email>
"""
import getpass
import sqlite3
import sys

from werkzeug.security import generate_password_hash

from app import create_app, repository
from app.blueprints.auth import registration_errors


def main(argv: list) -> int:
    app = create_app()  # creating the app also creates the tables
    if argv == ["init-db"]:
        print(f"Database ready: {app.config['DATABASE']}")
        return 0
    if len(argv) == 3 and argv[0] == "create-admin":
        username, email = argv[1], argv[2]
        password = getpass.getpass("Password: ")
        errors = registration_errors(username, email, password, getpass.getpass("Confirm: "))
        if errors:
            print("\n".join(errors))
            return 1
        with app.app_context():
            try:
                repository.create_user(username, email, generate_password_hash(password), "admin")
            except sqlite3.IntegrityError:
                print("That username or email already exists.")
                return 1
        print(f"Administrator '{username}' created.")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

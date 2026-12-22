
"""Create an administrator from a trusted local terminal."""

from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.database.connection import SessionLocal
from app.schemas.auth import RegistrationFields
from app.services.auth import register_user


def main():
    name = input("Name: ").strip()
    email = input("Email: ").strip()
    password = getpass("Password: ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")
    try:
        data = RegistrationFields(name=name, email=email, password=password)
    except ValidationError as error:
        issues = error.errors(include_input=False, include_context=False)
        raise SystemExit("\n".join(f"{e['loc'][0]}: {e['msg']}" for e in issues)) from None

    with SessionLocal() as db:
        try:
            register_user(db, role="admin", **data.model_dump())
        except (ValueError, IntegrityError):
            raise SystemExit("Cannot create admin. Check whether the email is registered.") from None
    print("Admin account created.")


if __name__ == "__main__":
    main()

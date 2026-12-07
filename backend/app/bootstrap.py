"""Create the first ABMS owner account interactively; never pass passwords on the CLI."""
from getpass import getpass

from sqlalchemy import func, select

from app.main import SessionLocal, User, Role, pwd


def main() -> None:
    with SessionLocal() as db:
        existing = db.scalar(select(func.count(User.id))) or 0
        if existing:
            raise SystemExit("Bootstrap blocked: a user already exists.")
        username = input("Owner username: ").strip()
        full_name = input("Owner full name: ").strip()
        if not username or not full_name:
            raise SystemExit("Username and full name are required.")
        password = getpass("Owner password (minimum 14 characters): ")
        confirm = getpass("Confirm password: ")
        if len(password) < 14:
            raise SystemExit("Password must contain at least 14 characters.")
        if password != confirm:
            raise SystemExit("Passwords do not match.")
        user = User(
            username=username,
            full_name=full_name,
            password_hash=pwd.hash(password),
            role=Role.owner,
        )
        db.add(user)
        db.commit()
        print(f"Owner account created: {username}")


if __name__ == "__main__":
    main()

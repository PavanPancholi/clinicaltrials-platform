"""Command-line tasks: ``python -m app.cli --help``."""

import argparse
import getpass
import os
import sys

from pydantic import ValidationError
from sqlalchemy import select

from app.config import get_settings
from app.ctgov.client import CtGovClient
from app.db import SessionLocal
from app.errors import AppError
from app.logging import configure_logging
from app.models import ImportStatus, Role, User
from app.schemas.auth import RegisterRequest
from app.schemas.imports import ImportCreate
from app.security import hash_password
from app.services.auth import register
from app.services.imports import create_import, run_import


def create_admin(email: str) -> None:
    """Create an admin, or promote an existing account and reset its password."""
    password = os.environ.get("CTIP_ADMIN_PASSWORD") or getpass.getpass("Password: ")
    data = RegisterRequest(email=email, full_name="Administrator", password=password)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == data.email))
        if user is None:
            register(db, data, Role.ADMIN)
        else:
            user.role = Role.ADMIN.value
            user.password_hash = hash_password(data.password)
            db.commit()
    print(f"{data.email} is an admin.")


def import_trials(condition: str, max_studies: int) -> None:
    with SessionLocal() as db, CtGovClient() as client:
        job = create_import(db, None, ImportCreate(condition=condition, max_studies=max_studies))
        result = run_import(db, job.id, client)
    if result is None or result.status == ImportStatus.FAILED:
        sys.exit(f"Import failed: {result.error if result else 'job not found'}")
    print(f"Imported {result.processed - result.skipped} trials for “{condition}”.")


def main() -> None:
    parser = argparse.ArgumentParser(description="ClinicalTrials Intelligence Platform")
    commands = parser.add_subparsers(dest="command", required=True)
    admin = commands.add_parser("create-admin", help="create or promote an admin account")
    admin.add_argument("email")
    load = commands.add_parser("import", help="import trials without the background queue")
    load.add_argument("condition")
    load.add_argument("--max", type=int, default=500)
    args = parser.parse_args()

    configure_logging(get_settings().log_level)
    try:
        if args.command == "create-admin":
            create_admin(args.email)
        else:
            import_trials(args.condition, args.max)
    except ValidationError as exc:
        sys.exit("; ".join(e["msg"] for e in exc.errors()))
    except AppError as exc:
        sys.exit(exc.message)


if __name__ == "__main__":
    main()

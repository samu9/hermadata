#!/usr/bin/env python3
"""
Create an active super user, e.g. the first user of a fresh database.

Reads the settings from $ENV_PATH like the app. Locally:

    ENV_PATH=.env.local uv run python create_test_user.py

In a deployed stage (from its DEPLOY_DIR on the droplet):

    docker compose run --rm -T backend python - < create_test_user.py
    docker compose run --rm -T backend python - --email me@example.com \\
        < create_test_user.py

Without --password a random one is generated and printed: change it after
the first login.
"""

import argparse
import secrets
import sys

from hermadata.dependancies import get_session_maker
from hermadata.repositories.user_repository import (
    SQLUserRepository,
    UpdateUserModel,
)
from hermadata.services.user_service import RegisterUserModel, UserService
from hermadata.settings import settings


def create_super_user(email: str, password: str) -> int:
    with get_session_maker()() as session:
        repository = SQLUserRepository()(session)
        service = UserService(
            repository,
            secret=settings.auth.secret,
            access_token_expire_minutes=(
                settings.auth.access_token_expire_minutes
            ),
            algorithm=settings.auth.algorithm,
        )
        user = service.register(
            RegisterUserModel(
                email=email, password=password, name="Admin", surname="User"
            )
        )
        repository.update(
            user.id, UpdateUserModel(is_superuser=True, is_active=True)
        )
        session.commit()
        return user.id


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--email", default="admin@hermadata.com")
    parser.add_argument(
        "--password", help="default: a random password, printed once"
    )
    args = parser.parse_args()
    password = args.password or secrets.token_urlsafe(12)

    try:
        user_id = create_super_user(args.email, password)
    except Exception as e:
        print(f"Could not create the user: {e}", file=sys.stderr)
        print(
            "The email may already be registered, or the database may not "
            "be migrated yet.",
            file=sys.stderr,
        )
        return 1

    print(f"Created super user {user_id}: {args.email}")
    if not args.password:
        print(f"Password: {password}  (change it after the first login)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

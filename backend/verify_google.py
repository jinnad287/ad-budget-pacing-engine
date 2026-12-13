"""Verify Google customer and sheet reads without exporting or logging data."""

import os
import sys

from fastapi import HTTPException
from .app.services.google import available, call


def main():
    account = os.getenv("GOOGLE_ACCOUNT_ID")
    success = True
    for service in ("ads", "sheets"):
        if not account or not available(account, service):
            print(f"{service} — missing server configuration")
            success = False
            continue
        try:
            result = call(
                account, service, os.environ["GOOGLE_OPERATOR_KEY"], verify_only=True
            )
            print(result["message"])
        except HTTPException as exc:
            print(f"{service} — {exc.detail}")
            success = False
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())

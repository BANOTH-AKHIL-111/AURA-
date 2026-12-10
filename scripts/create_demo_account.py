"""Create an explicitly authorized demo account without sending email."""
import argparse
from getpass import getpass

from dotenv import dotenv_values
from supabase import ClientOptions, create_client


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("--analyst", action="store_true")
    parser.add_argument("--group", default="Service Desk")
    args = parser.parse_args()
    values = dotenv_values(".env")
    url, secret = values.get("SUPABASE_URL"), values.get("SUPABASE_SECRET_KEY")
    if not url or not secret:
        raise SystemExit("Set SUPABASE_URL and SUPABASE_SECRET_KEY for the dedicated AURA+ project in .env.")
    password = getpass("New account password: ")
    if len(password) < 14 or password != getpass("Confirm password: "):
        raise SystemExit("Passwords must match and contain at least 14 characters.")
    metadata = {"aura_access": True, "role": "analyst" if args.analyst else "requester"}
    if args.analyst:
        metadata["assignment_group"] = args.group
    try:
        client = create_client(url, secret, options=ClientOptions(auto_refresh_token=False, persist_session=False))
        client.auth.admin.create_user({"email": args.email, "password": password, "email_confirm": True,
                                       "app_metadata": metadata})
    except Exception as error:
        raise SystemExit(f"Account creation failed ({type(error).__name__}).") from None
    print("Created the authorized demo account. No email was sent.")


if __name__ == "__main__":
    main()

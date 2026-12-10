"""Configure a restricted runtime login using the project's ignored admin DSN."""
import secrets
from pathlib import Path

import psycopg
from dotenv import dotenv_values, set_key
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo


def main():
    values = dotenv_values(".env")
    if values.get("DATABASE_URL"):
        raise SystemExit("DATABASE_URL already exists. Use that connection or deliberately rotate the role separately.")
    admin = values.get("SUPABASE_ADMIN_DATABASE_URL")
    if not admin:
        raise SystemExit("Set SUPABASE_ADMIN_DATABASE_URL in .env using the dedicated project's session pooler DSN.")
    params = conninfo_to_dict(admin)
    user = params.get("user", "")
    if user.split(".")[0] != "postgres" or not params.get("host", "").endswith((".supabase.co", ".supabase.com")):
        raise SystemExit("Use the Supabase Postgres admin role and dedicated Supabase host.")
    ref = values.get("SUPABASE_URL", "").removeprefix("https://").split(".")[0]
    if user not in {f"postgres.{ref}", "postgres"} or (user == "postgres" and ref not in params["host"].split(".")):
        raise SystemExit("The DSN does not identify the configured AURA+ project.")
    password = secrets.token_urlsafe(36)
    runtime_params = {**params, "user": user.replace("postgres", "aura_runtime", 1), "password": password,
                      "sslmode": params.get("sslmode", "require")}
    runtime = make_conninfo(**runtime_params)
    # Save before applying in case connectivity verification has to be retried.
    Path(".aura-local").mkdir(exist_ok=True)
    staged = Path(".aura-local/runtime.pending.env")
    staged.touch(mode=0o600, exist_ok=True)
    set_key(str(staged), "DATABASE_URL", runtime)
    try:
        with psycopg.connect(admin, connect_timeout=8) as conn:
            conn.execute(sql.SQL("ALTER ROLE aura_runtime LOGIN PASSWORD {}").format(sql.Literal(password)))
        with psycopg.connect(runtime, connect_timeout=8) as conn:
            user = conn.execute("SELECT current_user").fetchone()[0]
            if user != "aura_runtime":
                raise SystemExit("Unexpected database identity.")
    except psycopg.Error as error:
        raise SystemExit(f"Runtime credential could not be verified ({type(error).__name__}). "
                         "The last generated candidate is in .aura-local/runtime.pending.env.") from None
    set_key(".env", "DATABASE_URL", runtime)
    staged.unlink()
    print("Verified restricted runtime role and configured DATABASE_URL.")


if __name__ == "__main__":
    main()

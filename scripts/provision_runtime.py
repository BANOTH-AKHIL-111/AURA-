"""Configure a restricted runtime login using the project's ignored admin DSN."""
import secrets
from pathlib import Path

import psycopg
from dotenv import dotenv_values, set_key
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo


def project_admin_options(dsn, ref):
    params = conninfo_to_dict(dsn)
    user = params.get("user", "")
    host = params.get("host", "")
    if not ref or not host.endswith((".supabase.co", ".supabase.com")):
        raise ValueError("Use a Supabase connection string from the dedicated project.")
    if user != f"postgres.{ref}" and not (user == "postgres" and host == f"db.{ref}.supabase.co"):
        raise ValueError("The connection string is not the configured project's Postgres admin connection.")
    if user != "postgres" and params.get("port", "5432") != "5432":
        raise ValueError("Use the Session pooler on port 5432 for provisioning and ingestion.")
    if params.get("sslmode") not in {"verify-ca", "verify-full"}:
        params["sslmode"] = "require"
    return params


def main():
    values = dotenv_values(".env")
    admin = values.get("SUPABASE_ADMIN_DATABASE_URL")
    if not admin:
        raise SystemExit("Set SUPABASE_ADMIN_DATABASE_URL in .env using the dedicated project's session pooler DSN.")
    ref = values.get("SUPABASE_URL", "").removeprefix("https://").split(".")[0]
    try:
        params = project_admin_options(admin, ref)
        if existing := values.get("DATABASE_URL"):
            try:
                project_admin_options(existing, ref)
            except ValueError:
                raise SystemExit("DATABASE_URL already contains a non-admin connection. Leaving it in place.") from None
    except psycopg.ProgrammingError:
        raise SystemExit("The database connection string is malformed.") from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
    user = params["user"]
    password = secrets.token_urlsafe(36)
    runtime_params = {**params, "user": user.replace("postgres", "aura_runtime", 1), "password": password}
    runtime = make_conninfo(**runtime_params)
    Path(".aura-local").mkdir(exist_ok=True)
    staged = Path(".aura-local/runtime.pending.env")
    try:
        with psycopg.connect(make_conninfo(**params), connect_timeout=8) as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('aura-provision-runtime'))")
            role = conn.execute(
                "SELECT rolcanlogin FROM pg_roles WHERE rolname='aura_runtime'"
            ).fetchone()
            if role != (False,):
                raise SystemExit("The runtime login is already enabled or the migrations are missing.")
            if staged.exists():
                raise SystemExit("A runtime credential is already staged in .aura-local/runtime.pending.env.")
            # Keep the candidate available if verification fails after the role is enabled.
            staged.touch(mode=0o600, exist_ok=False)
            set_key(str(staged), "DATABASE_URL", runtime)
            conn.execute(sql.SQL("ALTER ROLE aura_runtime LOGIN PASSWORD {}").format(sql.Literal(password)))
        with psycopg.connect(runtime, connect_timeout=8) as conn:
            user = conn.execute("SELECT current_user").fetchone()[0]
            if user != "aura_runtime":
                raise SystemExit("Unexpected database identity.")
    except psycopg.Error as error:
        note = " The candidate is saved in .aura-local/runtime.pending.env." if staged.exists() else ""
        raise SystemExit(f"Runtime credential could not be verified ({type(error).__name__}).{note}") from None
    set_key(".env", "DATABASE_URL", runtime)
    staged.unlink()
    print("Verified restricted runtime role and configured DATABASE_URL.")


if __name__ == "__main__":
    main()

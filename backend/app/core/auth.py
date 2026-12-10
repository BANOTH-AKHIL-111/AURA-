from dataclasses import dataclass
from uuid import UUID

from supabase import ClientOptions, create_client


@dataclass(frozen=True)
class Actor:
    id: UUID
    role: str = "requester"
    group: str = ""

    @property
    def analyst(self):
        return self.role == "analyst"


class Auth:
    def __init__(self, settings):
        self.settings = settings

    def client(self):
        if not self.settings.supabase_url or not self.settings.supabase_publishable_key.get_secret_value():
            raise AuthenticationUnavailable
        return create_client(
            self.settings.supabase_url,
            self.settings.supabase_publishable_key.get_secret_value(),
            options=ClientOptions(auto_refresh_token=False, persist_session=False),
        )

    def identify(self, token):
        user = self.client().auth.get_user(token).user
        return self.actor(user)

    @staticmethod
    def actor(user):
        metadata = user.app_metadata or {}
        if metadata.get("aura_access") is not True:
            raise AccessDenied
        role = metadata.get("role")
        group = metadata.get("assignment_group")
        return Actor(UUID(str(user.id)), "analyst" if role == "analyst" else "requester",
                     group.strip() if isinstance(group, str) else "")

    def login(self, email, password):
        session = self.client().auth.sign_in_with_password({"email": email, "password": password}).session
        self.actor(session.user)
        return {"access_token": session.access_token, "expires_in": session.expires_in}


class AuthenticationUnavailable(Exception):
    pass


class AccessDenied(Exception):
    pass

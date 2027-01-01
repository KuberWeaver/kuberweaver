import unittest
from datetime import datetime, timedelta, timezone

from app.identity import AgentCredential, IdentityResolver, Principal, Session, generate_agent_token
from app.policy import Action, ProductRole, TechnicalRole, authorize


class FakeSessionStore:
    def __init__(self, sessions: dict[str, Session]) -> None:
        self.sessions = sessions
        self.revoked: set[str] = set()

    def find_active(self, session_id: str) -> Session | None:
        session = self.sessions.get(session_id)
        if session_id in self.revoked or session is None or session.revoked:
            return None
        return session

    def revoke(self, session_id: str) -> None:
        self.revoked.add(session_id)


class FakeAgentCredentialStore:
    def __init__(self, credentials: dict[str, AgentCredential]) -> None:
        self.credentials = credentials
        self.looked_up: list[str] = []

    def find_by_token_hash(self, token_hash: str) -> AgentCredential | None:
        self.looked_up.append(token_hash)
        return self.credentials.get(token_hash)


class AuthorizationTests(unittest.TestCase):
    def test_user_can_request_only_in_their_pool(self) -> None:
        principal = Principal(
            actor_id="user-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.USER}),
            technical_roles=frozenset({TechnicalRole.REQUESTER}),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )

        self.assertTrue(authorize(principal, Action.REQUEST_PLAN, "pool-a"))
        self.assertFalse(authorize(principal, Action.APPROVE_PLAN, "pool-a"))
        self.assertFalse(authorize(principal, Action.REQUEST_PLAN, "pool-b"))

    def test_session_requires_csrf_for_state_changing_actions(self) -> None:
        session = Session(
            session_id="session-1",
            principal=Principal(
                actor_id="human-1",
                pool_id="pool-a",
                product_roles=frozenset({ProductRole.ADMINISTRATOR}),
                technical_roles=frozenset({TechnicalRole.REQUESTER, TechnicalRole.REVIEWER}),
                scopes=frozenset(),
                auth_method="session",
                verified=True,
            ),
            csrf_token="csrf-1",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            revoked=False,
        )
        resolver = IdentityResolver(FakeSessionStore({"session-1": session}), FakeAgentCredentialStore({}))

        self.assertEqual(resolver.from_session("session-1", "GET", None), session.principal)
        self.assertIsNone(resolver.from_session("session-1", "POST", None))
        self.assertIsNone(resolver.from_session("session-1", "POST", "wrong"))
        self.assertEqual(resolver.from_session("session-1", "POST", "csrf-1"), session.principal)
        empty_csrf = Session(
            "empty-csrf", session.principal, "", session.expires_at, False
        )
        empty_resolver = IdentityResolver(
            FakeSessionStore({"empty-csrf": empty_csrf}), FakeAgentCredentialStore({})
        )
        self.assertIsNone(empty_resolver.from_session("empty-csrf", "POST", ""))

    def test_session_expiration_and_revocation_are_rejected(self) -> None:
        now = datetime.now(timezone.utc)
        principal = Principal(
            actor_id="human-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.USER}),
            technical_roles=frozenset({TechnicalRole.REQUESTER}),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )
        expired = Session("expired", principal, "csrf", now - timedelta(seconds=1), False)
        revoked = Session("revoked", principal, "csrf", now + timedelta(minutes=5), True)
        resolver = IdentityResolver(
            FakeSessionStore({"expired": expired, "revoked": revoked}), FakeAgentCredentialStore({})
        )

        self.assertIsNone(resolver.from_session("expired", "GET", None))
        self.assertIsNone(resolver.from_session("revoked", "GET", None))

    def test_product_role_defaults_match_action_matrix(self) -> None:
        admin = Principal(
            actor_id="admin-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.ADMINISTRATOR}),
            technical_roles=frozenset(),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )
        admin_reviewer = Principal(
            actor_id="admin-reviewer-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.ADMINISTRATOR}),
            technical_roles=frozenset({TechnicalRole.REVIEWER}),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )
        technician = Principal(
            actor_id="technician-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.TECHNICIAN}),
            technical_roles=frozenset(),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )

        self.assertTrue(authorize(admin, Action.READ_DEPLOYMENT, "pool-a"))
        self.assertTrue(authorize(admin, Action.REQUEST_PLAN, "pool-a"))
        self.assertTrue(authorize(admin, Action.EXECUTE, "pool-a"))
        self.assertTrue(authorize(admin, Action.MANAGE_ACCOUNTS, "pool-a"))
        self.assertFalse(authorize(admin, Action.APPROVE_PLAN, "pool-a"))
        self.assertTrue(authorize(admin_reviewer, Action.APPROVE_PLAN, "pool-a"))
        self.assertTrue(authorize(technician, Action.READ_DEPLOYMENT, "pool-a"))
        self.assertFalse(authorize(technician, Action.REQUEST_PLAN, "pool-a"))
        manager = Principal(
            actor_id="manager-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.MANAGER}),
            technical_roles=frozenset(),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )
        self.assertTrue(authorize(manager, Action.READ_DEPLOYMENT, "pool-a"))
        self.assertFalse(authorize(manager, Action.EXECUTE, "pool-a"))
        self.assertFalse(authorize(manager, Action.MANAGE_ACCOUNTS, "pool-a"))

    def test_agent_token_cannot_carry_human_reviewer_or_product_roles(self) -> None:
        token = "kwt-secret"
        token_hash = IdentityResolver.hash_agent_token(token)
        principal = Principal(
            actor_id="agent-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.ADMINISTRATOR}),
            technical_roles=frozenset({TechnicalRole.WORKER, TechnicalRole.REVIEWER}),
            scopes=frozenset({"pool:pool-a:decision:approve"}),
            auth_method="agent_token",
            verified=True,
        )
        credential = AgentCredential(principal, datetime.now(timezone.utc) + timedelta(minutes=5), False)
        resolver = IdentityResolver(
            FakeSessionStore({}), FakeAgentCredentialStore({token_hash: credential})
        )

        self.assertIsNone(resolver.from_agent_token(token))
        self.assertFalse(authorize(principal, Action.APPROVE_PLAN, "pool-a"))

    def test_unknown_roles_are_denied_without_exception(self) -> None:
        principal = Principal(
            actor_id="user-1",
            pool_id="pool-a",
            product_roles=frozenset({"unknown-product-role"}),
            technical_roles=frozenset({"unknown-technical-role"}),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )

        self.assertFalse(authorize(principal, Action.REQUEST_PLAN, "pool-a"))

    def test_technician_requires_explicit_requester_or_reviewer_grant(self) -> None:
        technician_requester = Principal(
            actor_id="tech-requester",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.TECHNICIAN}),
            technical_roles=frozenset({TechnicalRole.REQUESTER}),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )
        technician_reviewer = Principal(
            actor_id="tech-reviewer",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.TECHNICIAN}),
            technical_roles=frozenset({TechnicalRole.REVIEWER}),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )

        self.assertTrue(authorize(technician_requester, Action.REQUEST_PLAN, "pool-a"))
        self.assertFalse(authorize(technician_requester, Action.APPROVE_PLAN, "pool-a"))
        self.assertTrue(authorize(technician_reviewer, Action.APPROVE_PLAN, "pool-a"))
        self.assertFalse(authorize(technician_reviewer, Action.REQUEST_PLAN, "pool-a"))

    def test_naive_expiry_timestamps_are_rejected(self) -> None:
        principal = Principal(
            actor_id="human-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.USER}),
            technical_roles=frozenset(),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )
        naive_expiry = datetime.now() + timedelta(minutes=5)
        session = Session("naive", principal, "csrf", naive_expiry, False)
        credential = AgentCredential(
            Principal(
                actor_id="agent-1",
                pool_id="pool-a",
                product_roles=frozenset(),
                technical_roles=frozenset({TechnicalRole.WORKER}),
                scopes=frozenset({"pool:pool-a:job:read"}),
                auth_method="agent_token",
                verified=True,
            ),
            naive_expiry,
            False,
        )
        token = "kwt-naive"
        resolver = IdentityResolver(
            FakeSessionStore({"naive": session}),
            FakeAgentCredentialStore({IdentityResolver.hash_agent_token(token): credential}),
        )

        self.assertIsNone(resolver.from_session("naive", "GET", None))
        self.assertIsNone(resolver.from_agent_token(token))

    def test_session_can_be_revoked_through_identity_provider(self) -> None:
        principal = Principal(
            actor_id="human-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.USER}),
            technical_roles=frozenset(),
            scopes=frozenset(),
            auth_method="session",
            verified=True,
        )
        session = Session(
            "session-1",
            principal,
            "csrf",
            datetime.now(timezone.utc) + timedelta(minutes=5),
            False,
        )
        store = FakeSessionStore({"session-1": session})
        resolver = IdentityResolver(store, FakeAgentCredentialStore({}))

        resolver.revoke_session("session-1")

        self.assertIsNone(resolver.from_session("session-1", "GET", None))

    def test_generated_agent_tokens_are_high_entropy_and_hashable(self) -> None:
        first = generate_agent_token()
        second = generate_agent_token()

        self.assertGreaterEqual(len(first), 40)
        self.assertNotEqual(first, second)
        self.assertEqual(len(IdentityResolver.hash_agent_token(first)), 64)

    def test_unverified_or_unknown_authentication_is_denied(self) -> None:
        principal = Principal(
            actor_id="user-1",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.USER}),
            technical_roles=frozenset(),
            scopes=frozenset(),
            auth_method="request_field",
            verified=False,
        )

        self.assertFalse(authorize(principal, Action.REQUEST_PLAN, "pool-a"))

    def test_agent_token_is_looked_up_by_hash_and_requires_pool_scope(self) -> None:
        token = "kwt-secret"
        token_hash = IdentityResolver.hash_agent_token(token)
        credential = AgentCredential(
            principal=Principal(
                actor_id="agent-1",
                pool_id="pool-a",
                product_roles=frozenset(),
                technical_roles=frozenset({TechnicalRole.WORKER}),
                scopes=frozenset({"pool:pool-a:job:read", "pool:pool-a:plan:validate"}),
                auth_method="agent_token",
                verified=True,
            ),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            revoked=False,
        )
        store = FakeAgentCredentialStore({token_hash: credential})
        resolver = IdentityResolver(FakeSessionStore({}), store)

        self.assertEqual(resolver.from_agent_token(token), credential.principal)
        self.assertEqual(store.looked_up, [token_hash])
        self.assertTrue(authorize(credential.principal, Action.VALIDATE_PLAN, "pool-a"))
        self.assertFalse(authorize(credential.principal, Action.REQUEST_PLAN, "pool-a"))
        self.assertFalse(authorize(credential.principal, Action.READ_JOB, "pool-b"))

import os
import unittest
from unittest.mock import patch

from fastapi import Depends, FastAPI, Request, Response
from fastapi.testclient import TestClient

from app.identity import Principal, ProductRole, TechnicalRole
from app.policy import Action


class FakeIdentityProvider:
    def __init__(self, principal: Principal) -> None:
        self.principal = principal
        self.session_calls: list[tuple[str, str, str | None]] = []
        self.agent_calls: list[str] = []
        self.revoked_sessions: list[str] = []

    def from_session(self, session_id: str, method: str, csrf_token: str | None) -> Principal | None:
        self.session_calls.append((session_id, method, csrf_token))
        if session_id != "verified-session":
            return None
        if method.upper() not in {"GET", "HEAD", "OPTIONS"} and csrf_token != "csrf-ok":
            return None
        return self.principal

    def from_agent_token(self, token: str) -> Principal | None:
        self.agent_calls.append(token)
        return self.principal if token == "verified-agent-token" else None

    def revoke_session(self, session_id: str) -> None:
        self.revoked_sessions.append(session_id)


class FakePlanProvider:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def request_plan(self, principal: Principal, pool_id: str) -> dict[str, str]:
        self.calls.append((principal.actor_id, pool_id))
        return {"actor_id": principal.actor_id, "pool_id": pool_id}


class ApiAuthorizationTests(unittest.TestCase):
    def setUp(self) -> None:
        from app.auth import logout_session, require_action

        self.app = FastAPI()
        self.provider = FakePlanProvider()
        self.app.state.identity_provider = FakeIdentityProvider(
            Principal(
                actor_id="normalized-user",
                pool_id="pool-a",
                product_roles=frozenset({ProductRole.USER}),
                technical_roles=frozenset(),
                scopes=frozenset(),
                auth_method="session",
                verified=True,
            )
        )

        @self.app.post("/pools/{pool_id}/plans")
        def request_plan(
            pool_id: str,
            principal: Principal = Depends(require_action(Action.REQUEST_PLAN)),
        ) -> dict[str, str]:
            return self.provider.request_plan(principal, pool_id)

        @self.app.post("/logout")
        @self.app.get("/logout")
        def logout_get(request: Request, response: Response) -> dict[str, str]:
            logged_out = logout_session(request, response)
            return {"status": "logged_out" if logged_out else "logout_rejected"}

        self.client = TestClient(self.app)

    def test_missing_identity_is_rejected_before_handler(self) -> None:
        response = self.client.post("/pools/pool-a/plans", json={"actor_id": "spoofed-user"})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.provider.calls, [])

    def test_cross_pool_identity_is_rejected_before_handler(self) -> None:
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.post(
            "/pools/pool-b/plans",
            headers={"X-CSRF-Token": "csrf-ok"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.provider.calls, [])

    def test_verified_identity_reaches_handler_not_request_actor(self) -> None:
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.post(
            "/pools/pool-a/plans",
            headers={"X-CSRF-Token": "csrf-ok"},
            json={"actor_id": "spoofed-user"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"actor_id": "normalized-user", "pool_id": "pool-a"})
        self.assertEqual(self.provider.calls, [("normalized-user", "pool-a")])

    def test_session_post_without_csrf_is_rejected_before_handler(self) -> None:
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.post("/pools/pool-a/plans")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.provider.calls, [])

    def test_malformed_bearer_does_not_fall_back_to_session(self) -> None:
        provider = self.app.state.identity_provider
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.post(
            "/pools/pool-a/plans",
            headers={"Authorization": "Basic not-a-bearer", "X-CSRF-Token": "csrf-ok"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(provider.session_calls, [])
        self.assertEqual(self.provider.calls, [])

    def test_missing_identity_provider_fails_closed(self) -> None:
        self.app.state.identity_provider = None
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.post(
            "/pools/pool-a/plans",
            headers={"X-CSRF-Token": "csrf-ok"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.provider.calls, [])

    def test_get_logout_does_not_clear_session_cookie(self) -> None:
        identity_provider = self.app.state.identity_provider
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.get("/logout")

        self.assertEqual(response.status_code, 405)
        self.assertNotIn("set-cookie", response.headers)
        self.assertEqual(identity_provider.revoked_sessions, [])

    def test_logout_revokes_session_and_expires_cookie(self) -> None:
        identity_provider = self.app.state.identity_provider
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.post("/logout", headers={"X-CSRF-Token": "csrf-ok"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(identity_provider.revoked_sessions, ["verified-session"])
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("max-age=0", cookie)
        self.assertIn("httponly", cookie)
        self.assertIn("secure", cookie)
        self.assertIn("samesite=lax", cookie)

    def test_logout_with_invalid_session_expires_dead_cookie(self) -> None:
        identity_provider = self.app.state.identity_provider
        self.client.cookies.set("kwi_session", "expired-session")
        response = self.client.post("/logout", headers={"X-CSRF-Token": "csrf-ok"})

        self.assertEqual(response.status_code, 401)
        self.assertIn("max-age=0", response.headers["set-cookie"].lower())
        self.assertEqual(identity_provider.revoked_sessions, [])

    def test_logout_without_csrf_does_not_revoke_session(self) -> None:
        identity_provider = self.app.state.identity_provider
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.post("/logout")

        self.assertEqual(response.status_code, 401)
        self.assertIn("max-age=0", response.headers["set-cookie"].lower())
        self.assertEqual(identity_provider.revoked_sessions, [])

    def test_session_cookie_is_http_only_secure_and_same_site(self) -> None:
        from app.auth import set_session_cookie

        response = Response()
        with patch.dict(os.environ, {}, clear=True):
            set_session_cookie(response, "opaque-session", 900)
        cookie = response.headers["set-cookie"].lower()

        self.assertIn("httponly", cookie)
        self.assertIn("secure", cookie)
        self.assertIn("samesite=lax", cookie)
        self.assertIn("max-age=900", cookie)

    def test_cookie_secure_false_allows_http_dev_and_clear_matches(self) -> None:
        from app.auth import clear_session_cookie, set_session_cookie

        with patch.dict(os.environ, {"COOKIE_SECURE": "false"}):
            issued = Response()
            set_session_cookie(issued, "opaque-session", 900)
            cleared = Response()
            clear_session_cookie(cleared)

        self.assertNotIn("; secure", issued.headers["set-cookie"].lower())
        self.assertNotIn("; secure", cleared.headers["set-cookie"].lower())
        self.assertIn("httponly", issued.headers["set-cookie"].lower())
        self.assertIn("samesite=lax", cleared.headers["set-cookie"].lower())

    def test_agent_bearer_does_not_require_csrf(self) -> None:
        identity_provider = self.app.state.identity_provider
        identity_provider.principal = Principal(
            actor_id="agent-1",
            pool_id="pool-a",
            product_roles=frozenset(),
            technical_roles=frozenset({TechnicalRole.WORKER}),
            scopes=frozenset({"pool:pool-a:plan:request"}),
            auth_method="agent_token",
            verified=True,
        )
        response = self.client.post(
            "/pools/pool-a/plans",
            headers={"Authorization": "Bearer verified-agent-token"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(identity_provider.agent_calls, ["verified-agent-token"])
        self.assertEqual(identity_provider.session_calls, [])

    def test_require_action_uses_path_pool_and_rejects_missing_path_scope(self) -> None:
        from app.auth import require_action

        app = FastAPI()
        plan_provider = FakePlanProvider()
        identity_provider = FakeIdentityProvider(
            Principal(
                actor_id="normalized-user",
                pool_id="pool-a",
                product_roles=frozenset({ProductRole.USER}),
                technical_roles=frozenset(),
                scopes=frozenset(),
                auth_method="session",
                verified=True,
            )
        )
        app.state.identity_provider = identity_provider

        @app.post("/plans")
        def request_plan(
            principal: Principal = Depends(require_action(Action.REQUEST_PLAN)),
        ) -> dict[str, str]:
            return plan_provider.request_plan(principal, "pool-a")

        client = TestClient(app)
        client.cookies.set("kwi_session", "verified-session")
        response = client.post(
            "/plans?pool_id=pool-a",
            headers={"X-CSRF-Token": "csrf-ok"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(plan_provider.calls, [])

    def test_unverified_provider_principal_is_refused_as_forbidden(self) -> None:
        self.app.state.identity_provider.principal = Principal(
            actor_id="unverified-user",
            pool_id="pool-a",
            product_roles=frozenset({ProductRole.USER}),
            technical_roles=frozenset(),
            scopes=frozenset(),
            auth_method="session",
            verified=False,
        )
        self.client.cookies.set("kwi_session", "verified-session")
        response = self.client.post(
            "/pools/pool-a/plans",
            headers={"X-CSRF-Token": "csrf-ok"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.provider.calls, [])

    def test_agent_request_requires_exact_action_scope(self) -> None:
        identity_provider = self.app.state.identity_provider
        identity_provider.principal = Principal(
            actor_id="agent-1",
            pool_id="pool-a",
            product_roles=frozenset(),
            technical_roles=frozenset({TechnicalRole.WORKER}),
            scopes=frozenset({"pool:pool-a:job:read"}),
            auth_method="agent_token",
            verified=True,
        )
        response = self.client.post(
            "/pools/pool-a/plans",
            headers={"Authorization": "Bearer verified-agent-token"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.provider.calls, [])

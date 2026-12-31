from __future__ import annotations

from enum import StrEnum

from .identity import Principal, ProductRole, TechnicalRole


class Action(StrEnum):
    READ_DEPLOYMENT = "deployment:read"
    READ_PLAN = "plan:read"
    VALIDATE_PLAN = "plan:validate"
    REQUEST_PLAN = "plan:request"
    APPROVE_PLAN = "decision:approve"
    READ_JOB = "job:read"
    EXECUTE = "execution:execute"
    MANAGE_ACCOUNTS = "accounts:manage"


READ_ACTIONS = frozenset({Action.READ_DEPLOYMENT, Action.READ_PLAN, Action.READ_JOB})

# Product-role defaults follow the CDC. Technician privileges beyond read are
# explicit technical-role grants because the CDC says they are case-dependent.
PRODUCT_ROLE_ACTIONS: dict[ProductRole, frozenset[Action]] = {
    ProductRole.ADMINISTRATOR: READ_ACTIONS
    | frozenset({Action.VALIDATE_PLAN, Action.REQUEST_PLAN, Action.EXECUTE, Action.MANAGE_ACCOUNTS}),
    ProductRole.TECHNICIAN: READ_ACTIONS,
    ProductRole.MANAGER: READ_ACTIONS,
    ProductRole.USER: READ_ACTIONS,
}

PRODUCT_ROLE_TECHNICAL_ROLES: dict[ProductRole, frozenset[TechnicalRole]] = {
    ProductRole.ADMINISTRATOR: frozenset({TechnicalRole.REQUESTER}),
    ProductRole.TECHNICIAN: frozenset(),
    ProductRole.MANAGER: frozenset(),
    ProductRole.USER: frozenset({TechnicalRole.REQUESTER}),
}

ROLE_ACTIONS: dict[TechnicalRole, frozenset[Action]] = {
    TechnicalRole.REQUESTER: frozenset(
        {Action.READ_DEPLOYMENT, Action.READ_PLAN, Action.VALIDATE_PLAN, Action.REQUEST_PLAN, Action.READ_JOB}
    ),
    TechnicalRole.REVIEWER: frozenset({Action.READ_DEPLOYMENT, Action.READ_PLAN, Action.APPROVE_PLAN}),
    # Agent automation may read, validate, request and follow; it cannot approve or execute.
    TechnicalRole.WORKER: frozenset(
        {Action.READ_DEPLOYMENT, Action.READ_PLAN, Action.VALIDATE_PLAN, Action.REQUEST_PLAN, Action.READ_JOB}
    ),
}


def authorize(principal: Principal | None, action: Action, pool_id: str) -> bool:
    if principal is None or not principal.verified or not principal.actor_id or not principal.pool_id:
        return False
    if principal.pool_id != pool_id:
        return False
    if principal.auth_method == "agent_token":
        if principal.product_roles or principal.technical_roles != frozenset({TechnicalRole.WORKER}):
            return False
    elif principal.auth_method != "session":
        return False

    if principal.auth_method == "session":
        if any(action in PRODUCT_ROLE_ACTIONS.get(role, frozenset()) for role in principal.product_roles):
            return True
    elif principal.auth_method != "agent_token":
        return False

    effective_roles = set(principal.technical_roles)
    for product_role in principal.product_roles:
        effective_roles.update(PRODUCT_ROLE_TECHNICAL_ROLES.get(product_role, frozenset()))

    if not any(action in ROLE_ACTIONS.get(role, frozenset()) for role in effective_roles):
        return False

    if principal.auth_method == "agent_token":
        required_scope = f"pool:{pool_id}:{action.value}"
        return required_scope in principal.scopes
    return True

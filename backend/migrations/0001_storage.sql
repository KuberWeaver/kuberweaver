CREATE TABLE deployments (
    deployment_id text PRIMARY KEY CHECK (length(deployment_id) > 0),
    pool_id text NOT NULL CHECK (length(pool_id) > 0),
    created_by text NOT NULL CHECK (length(created_by) > 0),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE deployment_revisions (
    deployment_id text NOT NULL REFERENCES deployments (deployment_id),
    revision integer NOT NULL CHECK (revision > 0),
    plan_id text NOT NULL CHECK (length(plan_id) > 0),
    operation text NOT NULL CHECK (operation IN ('apply', 'retire')),
    digest text NOT NULL CHECK (digest ~ '^sha256:[0-9a-f]{64}$'),
    document jsonb NOT NULL CHECK (jsonb_typeof(document) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (deployment_id, revision),
    UNIQUE (deployment_id, revision, plan_id, operation, digest)
);

CREATE TABLE decisions (
    decision_id text PRIMARY KEY CHECK (length(decision_id) > 0),
    deployment_id text NOT NULL,
    revision integer NOT NULL,
    plan_id text NOT NULL,
    operation text NOT NULL,
    digest text NOT NULL,
    reviewer_id text NOT NULL CHECK (length(reviewer_id) > 0),
    decision text NOT NULL CHECK (decision IN ('approved', 'rejected')),
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (deployment_id, revision),
    UNIQUE (decision_id, deployment_id, revision, plan_id, operation, digest),
    FOREIGN KEY (deployment_id, revision, plan_id, operation, digest)
        REFERENCES deployment_revisions (deployment_id, revision, plan_id, operation, digest)
);

CREATE TABLE jobs (
    job_id text PRIMARY KEY CHECK (length(job_id) > 0),
    deployment_id text NOT NULL,
    revision integer NOT NULL,
    plan_id text NOT NULL,
    operation text NOT NULL,
    digest text NOT NULL,
    decision_id text,
    idempotency_key text NOT NULL CHECK (length(idempotency_key) > 0),
    actor_id text NOT NULL CHECK (length(actor_id) > 0),
    state text NOT NULL CHECK (state IN (
        'pending_approval', 'approved', 'running', 'succeeded', 'failed', 'rejected'
    )),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (deployment_id, job_id),
    UNIQUE (deployment_id, idempotency_key),
    UNIQUE (decision_id),
    FOREIGN KEY (deployment_id, revision, plan_id, operation, digest)
        REFERENCES deployment_revisions (deployment_id, revision, plan_id, operation, digest),
    FOREIGN KEY (decision_id, deployment_id, revision, plan_id, operation, digest)
        REFERENCES decisions (decision_id, deployment_id, revision, plan_id, operation, digest)
);

CREATE TABLE owned_resources (
    resource_id text PRIMARY KEY CHECK (length(resource_id) > 0),
    deployment_id text NOT NULL,
    job_id text NOT NULL,
    provider text NOT NULL CHECK (length(provider) > 0),
    external_id text NOT NULL CHECK (length(external_id) > 0),
    resource_type text NOT NULL CHECK (length(resource_type) > 0),
    attributes jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(attributes) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    retired_at timestamptz,
    UNIQUE (provider, external_id),
    FOREIGN KEY (deployment_id, job_id) REFERENCES jobs (deployment_id, job_id)
);

CREATE TABLE audit_events (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id text NOT NULL CHECK (length(actor_id) > 0),
    deployment_id text,
    revision integer,
    job_id text,
    operation text CHECK (operation IN ('apply', 'retire')),
    event_type text NOT NULL CHECK (length(event_type) > 0),
    outcome text NOT NULL CHECK (length(outcome) > 0),
    occurred_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (deployment_id) REFERENCES deployments (deployment_id),
    FOREIGN KEY (deployment_id, revision) REFERENCES deployment_revisions (deployment_id, revision),
    FOREIGN KEY (deployment_id, job_id) REFERENCES jobs (deployment_id, job_id)
);

CREATE INDEX audit_events_deployment_time_idx
    ON audit_events (deployment_id, occurred_at DESC, event_id DESC);
CREATE INDEX jobs_deployment_time_idx
    ON jobs (deployment_id, created_at DESC, job_id);

CREATE TABLE human_sessions (
    session_id_hash text PRIMARY KEY CHECK (session_id_hash ~ '^[0-9a-f]{64}$'),
    actor_id text NOT NULL CHECK (length(actor_id) > 0),
    pool_id text NOT NULL CHECK (length(pool_id) > 0),
    product_roles text[] NOT NULL DEFAULT '{}',
    technical_roles text[] NOT NULL DEFAULT '{}',
    scopes text[] NOT NULL DEFAULT '{}',
    csrf_token text NOT NULL CHECK (length(csrf_token) > 0),
    expires_at timestamptz NOT NULL,
    revoked boolean NOT NULL DEFAULT false,
    verified boolean NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX human_sessions_expiry_idx ON human_sessions (expires_at) WHERE NOT revoked;

CREATE TABLE agent_credentials (
    token_hash text PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    actor_id text NOT NULL CHECK (length(actor_id) > 0),
    pool_id text NOT NULL CHECK (length(pool_id) > 0),
    product_roles text[] NOT NULL DEFAULT '{}',
    technical_roles text[] NOT NULL DEFAULT '{}',
    scopes text[] NOT NULL DEFAULT '{}',
    expires_at timestamptz NOT NULL,
    revoked boolean NOT NULL DEFAULT false,
    verified boolean NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX agent_credentials_expiry_idx ON agent_credentials (expires_at) WHERE NOT revoked;

CREATE FUNCTION reject_immutable_row_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% rows are append-only', TG_TABLE_NAME
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER deployment_revisions_append_only
    BEFORE UPDATE OR DELETE ON deployment_revisions
    FOR EACH ROW EXECUTE FUNCTION reject_immutable_row_mutation();
CREATE TRIGGER decisions_append_only
    BEFORE UPDATE OR DELETE ON decisions
    FOR EACH ROW EXECUTE FUNCTION reject_immutable_row_mutation();
CREATE TRIGGER audit_events_append_only
    BEFORE UPDATE OR DELETE ON audit_events
    FOR EACH ROW EXECUTE FUNCTION reject_immutable_row_mutation();

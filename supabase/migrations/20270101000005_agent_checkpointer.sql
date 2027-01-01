-- Phase 8: LangGraph checkpointer in a non-exposed schema + agent/approval indexes.
-- This schema is intentionally NOT exposed via PostgREST/Data API.

CREATE SCHEMA IF NOT EXISTS agent_checkpoints;

REVOKE ALL ON SCHEMA agent_checkpoints FROM PUBLIC;
REVOKE ALL ON SCHEMA agent_checkpoints FROM anon;
REVOKE ALL ON SCHEMA agent_checkpoints FROM authenticated;

CREATE TABLE IF NOT EXISTS agent_checkpoints.checkpoints (
    thread_id text NOT NULL CHECK (length(thread_id) < 255),
    checkpoint_ns text NOT NULL DEFAULT '',
    checkpoint_id text NOT NULL,
    parent_checkpoint_id text,
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    state_version integer NOT NULL DEFAULT 1 CHECK (state_version >= 1),
    checkpoint jsonb NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
);

CREATE TABLE IF NOT EXISTS agent_checkpoints.checkpoint_writes (
    thread_id text NOT NULL CHECK (length(thread_id) < 255),
    checkpoint_ns text NOT NULL DEFAULT '',
    checkpoint_id text NOT NULL,
    task_id text NOT NULL,
    idx integer NOT NULL,
    channel text NOT NULL,
    value jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
);

CREATE INDEX IF NOT EXISTS agent_checkpoints_user_thread_idx
    ON agent_checkpoints.checkpoints (user_id, thread_id, created_at DESC);

CREATE INDEX IF NOT EXISTS agent_runs_user_created_idx
    ON public.agent_runs (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS approvals_user_status_idx
    ON public.approvals (user_id, status, expires_at);

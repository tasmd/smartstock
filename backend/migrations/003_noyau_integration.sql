-- Noyau SaaS multi-tenant subscription tracking & controlled tenant purge support.
CREATE TABLE noyau_subscriptions (
 workspace_id text PRIMARY KEY REFERENCES workspaces(id) ON DELETE CASCADE,
 api_key text NOT NULL,
 config jsonb NOT NULL DEFAULT '{}',
 active boolean NOT NULL DEFAULT true,
 activated_at timestamptz NOT NULL DEFAULT now(),
 deactivated_at timestamptz
);

CREATE OR REPLACE FUNCTION reject_history_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF current_setting('smartstock.allow_tenant_purge', true) = 'on' THEN
  RETURN OLD;
 END IF;
 RAISE EXCEPTION 'Stock history is append-only';
END; $$;

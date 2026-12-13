CREATE TABLE IF NOT EXISTS advertisers(
 id int PRIMARY KEY, name text NOT NULL, currency text NOT NULL, zone text NOT NULL,
 plan bigint NOT NULL CHECK(plan>0), floor_micros bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS campaigns(
 id int PRIMARY KEY, account int REFERENCES advertisers NOT NULL, name text NOT NULL,
 channel text NOT NULL, budget bigint NOT NULL CHECK(budget>0)
);
CREATE TABLE IF NOT EXISTS metrics(
 campaign int REFERENCES campaigns, day date, cost bigint NOT NULL,
 clicks int NOT NULL, impressions int NOT NULL, conversions numeric NOT NULL,
 PRIMARY KEY (campaign,day)
);
CREATE TABLE IF NOT EXISTS previews(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, campaign int REFERENCES campaigns,
 created timestamptz DEFAULT now(), original bigint NOT NULL, proposed bigint NOT NULL
);

CREATE TABLE IF NOT EXISTS organizations(id int PRIMARY KEY, name text NOT NULL);
INSERT INTO organizations VALUES (1,'Agency Demo'),(2,'Studio West'),(3,'East Collective')
ON CONFLICT DO NOTHING;
ALTER TABLE advertisers ADD COLUMN IF NOT EXISTS org int NOT NULL DEFAULT 1 REFERENCES organizations;
ALTER TABLE advertisers ADD COLUMN IF NOT EXISTS revision bigint NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS accounts_by_org ON advertisers(org,id);
CREATE INDEX IF NOT EXISTS campaigns_by_account ON campaigns(account,id);
CREATE TABLE IF NOT EXISTS users(
 id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY, org int NOT NULL REFERENCES organizations,
 email text UNIQUE NOT NULL, password_hash text NOT NULL,
 role text NOT NULL CHECK(role IN ('admin','editor','viewer'))
);
CREATE TABLE IF NOT EXISTS rules(
 id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY, campaign int NOT NULL REFERENCES campaigns,
 percent int NOT NULL CHECK(percent BETWEEN 1 AND 10),
 status text NOT NULL DEFAULT 'DRY_RUN' CHECK(status IN ('DRY_RUN','LIVE','RETIRED')),
 version int NOT NULL DEFAULT 1
);
ALTER TABLE previews ADD COLUMN IF NOT EXISTS actor text NOT NULL DEFAULT 'legacy';
ALTER TABLE previews ADD COLUMN IF NOT EXISTS action text NOT NULL DEFAULT 'DRY_RUN';
ALTER TABLE previews ADD COLUMN IF NOT EXISTS rule_id int REFERENCES rules;
ALTER TABLE previews ADD COLUMN IF NOT EXISTS version int;
ALTER TABLE previews ADD COLUMN IF NOT EXISTS revision bigint;
CREATE INDEX IF NOT EXISTS history_by_campaign ON previews(campaign,id DESC);
CREATE INDEX IF NOT EXISTS rules_by_campaign ON rules(campaign,status);
CREATE OR REPLACE FUNCTION immutable_audit() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Audit entries are append-only'; END $$;
DROP TRIGGER IF EXISTS protect_history ON previews;
CREATE TRIGGER protect_history BEFORE UPDATE OR DELETE ON previews
FOR EACH ROW EXECUTE FUNCTION immutable_audit();

ALTER TABLE rules ADD COLUMN IF NOT EXISTS metric text DEFAULT 'Always' NOT NULL;
ALTER TABLE rules ADD COLUMN IF NOT EXISTS operator text DEFAULT '>' NOT NULL;
ALTER TABLE rules ADD COLUMN IF NOT EXISTS threshold double precision DEFAULT 0 NOT NULL;
ALTER TABLE advertisers ADD COLUMN IF NOT EXISTS order_value numeric NOT NULL DEFAULT 100;
ALTER TABLE advertisers ADD COLUMN IF NOT EXISTS configured boolean NOT NULL DEFAULT false;
UPDATE advertisers SET order_value=5000 WHERE currency='INR' AND NOT configured;
CREATE TABLE IF NOT EXISTS schedules (
 account int REFERENCES advertisers, kind text CHECK(kind IN ('sync','report')),
 minutes int NOT NULL, due timestamptz NOT NULL, PRIMARY KEY(account,kind));
CREATE TABLE IF NOT EXISTS jobs (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 account int NOT NULL REFERENCES advertisers, kind text NOT NULL, status text NOT NULL,
 started timestamptz NOT NULL DEFAULT now(), finished timestamptz,
 detail text, document text);
CREATE INDEX IF NOT EXISTS jobs_by_account ON jobs(account,kind,id DESC);
CREATE TABLE IF NOT EXISTS read_notices (
 member int REFERENCES users, account int REFERENCES advertisers,
 notice text, PRIMARY KEY(member,account,notice));

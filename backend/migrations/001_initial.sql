CREATE TABLE workspaces (
 id text PRIMARY KEY, name text NOT NULL, timezone text NOT NULL DEFAULT 'UTC',
 locale text NOT NULL DEFAULT 'en' CHECK (locale IN ('en','fr'))
);
CREATE TABLE users (
 id text PRIMARY KEY, workspace_id text NOT NULL REFERENCES workspaces(id),
 name text NOT NULL, email text NOT NULL, password_hash text NOT NULL,
 role text NOT NULL CHECK (role IN ('admin','operator','viewer')), disabled boolean NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX users_email ON users(lower(email));
CREATE TABLE sessions (
 token_hash text PRIMARY KEY, user_id text NOT NULL REFERENCES users(id), csrf_token text NOT NULL,
 expires_at timestamptz NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX sessions_expiry ON sessions(expires_at);
CREATE TABLE login_limits (
 key text PRIMARY KEY, attempts integer NOT NULL, reset_at timestamptz NOT NULL
);
CREATE TABLE products (
 id text PRIMARY KEY, workspace_id text NOT NULL REFERENCES workspaces(id),
 sku text NOT NULL, name text NOT NULL, category text NOT NULL DEFAULT '',
 description text NOT NULL DEFAULT '', unit_mass_g numeric NOT NULL CHECK(unit_mass_g>0),
 minimum integer NOT NULL CHECK(minimum>=0), revision integer NOT NULL DEFAULT 1,
 archived_at timestamptz, UNIQUE(workspace_id,id)
);
CREATE UNIQUE INDEX products_sku ON products(workspace_id,lower(sku));
CREATE TABLE locations (
 id text PRIMARY KEY, workspace_id text NOT NULL REFERENCES workspaces(id),
 code text NOT NULL, name text NOT NULL, description text NOT NULL DEFAULT '',
 UNIQUE(workspace_id,id)
);
CREATE UNIQUE INDEX locations_code ON locations(workspace_id,lower(code));
CREATE TABLE devices (
 id text PRIMARY KEY, workspace_id text NOT NULL REFERENCES workspaces(id),
 external_id text NOT NULL, label text NOT NULL,
 source text NOT NULL CHECK(source IN ('hardware','simulator')),
 sensor_type text NOT NULL CHECK(sensor_type IN ('hx711','fsr','simulated','other')),
 expected_interval_s numeric NOT NULL CHECK(expected_interval_s BETWEEN 0.1 AND 3600),
 calibration_status text NOT NULL DEFAULT 'uncalibrated', calibration_revision integer NOT NULL DEFAULT 0,
 last_seen_at timestamptz, last_valid_at timestamptz, firmware_version text, rssi_dbm integer,
 quality text NOT NULL DEFAULT 'unknown', UNIQUE(workspace_id,id), UNIQUE(workspace_id,external_id)
);
CREATE TABLE calibrations (
 id text PRIMARY KEY, workspace_id text NOT NULL, device_id text NOT NULL,
 revision integer NOT NULL CHECK(revision>0), evidence jsonb NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT now(), recorded_by text NOT NULL REFERENCES users(id),
 FOREIGN KEY(workspace_id,device_id) REFERENCES devices(workspace_id,id),
 UNIQUE(device_id,revision)
);
CREATE TABLE bins (
 id text PRIMARY KEY, workspace_id text NOT NULL, code text NOT NULL, name text NOT NULL,
 location_id text NOT NULL, capacity_g numeric NOT NULL CHECK(capacity_g>0),
 revision integer NOT NULL DEFAULT 1, quantity integer CHECK(quantity>=0),
 gross_weight_g numeric, net_weight_g numeric, quality text NOT NULL DEFAULT 'unknown',
 measured_at timestamptz, candidate integer, consecutive integer NOT NULL DEFAULT 0,
 current_boot text, last_sequence bigint, last_order_at timestamptz,
 FOREIGN KEY(workspace_id) REFERENCES workspaces(id),
 FOREIGN KEY(workspace_id,location_id) REFERENCES locations(workspace_id,id),
 UNIQUE(workspace_id,id)
);
CREATE UNIQUE INDEX bins_code ON bins(workspace_id,lower(code));
CREATE TABLE assignments (
 id text PRIMARY KEY, workspace_id text NOT NULL, bin_id text NOT NULL, product_id text NOT NULL,
 device_id text NOT NULL, revision integer NOT NULL, calibration_revision integer NOT NULL,
 unit_mass_g numeric NOT NULL CHECK(unit_mass_g>0), tare_g numeric NOT NULL CHECK(tare_g>=0),
 minimum integer NOT NULL CHECK(minimum>=0), reason text NOT NULL,
 opened_at timestamptz NOT NULL DEFAULT now(), closed_at timestamptz,
 FOREIGN KEY(workspace_id,bin_id) REFERENCES bins(workspace_id,id),
 FOREIGN KEY(workspace_id,product_id) REFERENCES products(workspace_id,id),
 FOREIGN KEY(workspace_id,device_id) REFERENCES devices(workspace_id,id),
 UNIQUE(workspace_id,id), UNIQUE(bin_id,revision)
);
CREATE UNIQUE INDEX assignments_bin_active ON assignments(bin_id) WHERE closed_at IS NULL;
CREATE UNIQUE INDEX assignments_device_active ON assignments(device_id) WHERE closed_at IS NULL;
CREATE TABLE device_boots (
 device_id text NOT NULL REFERENCES devices(id), boot_id text NOT NULL,
 first_seen_at timestamptz NOT NULL, retired boolean NOT NULL DEFAULT false,
 PRIMARY KEY(device_id,boot_id)
);
CREATE TABLE measurements (
 id text PRIMARY KEY, workspace_id text NOT NULL, bin_id text NOT NULL, device_id text NOT NULL,
 assignment_id text NOT NULL, boot_id text NOT NULL, sequence bigint NOT NULL CHECK(sequence>=0),
 measured_at timestamptz NOT NULL, received_at timestamptz NOT NULL,
 gross_weight_g numeric, net_weight_g numeric, quantity integer CHECK(quantity>=0), quality text NOT NULL,
 source text NOT NULL CHECK(source IN ('hardware','simulator')),
 FOREIGN KEY(workspace_id,bin_id) REFERENCES bins(workspace_id,id),
 FOREIGN KEY(workspace_id,device_id) REFERENCES devices(workspace_id,id),
 FOREIGN KEY(workspace_id,assignment_id) REFERENCES assignments(workspace_id,id),
 UNIQUE(device_id,boot_id,sequence)
);
CREATE INDEX measurements_history ON measurements(workspace_id,measured_at DESC,id);
CREATE TABLE movements (
 id text PRIMARY KEY, workspace_id text NOT NULL, bin_id text NOT NULL, product_id text NOT NULL,
 assignment_id text NOT NULL, kind text NOT NULL CHECK(kind IN ('baseline','stock_in','stock_out','rebaseline')),
 previous_quantity integer, quantity integer NOT NULL CHECK(quantity>=0), delta integer,
 source text NOT NULL CHECK(source IN ('hardware','simulator','manual')),
 occurred_at timestamptz NOT NULL, reason text NOT NULL,
 FOREIGN KEY(workspace_id,bin_id) REFERENCES bins(workspace_id,id),
 FOREIGN KEY(workspace_id,product_id) REFERENCES products(workspace_id,id),
 FOREIGN KEY(workspace_id,assignment_id) REFERENCES assignments(workspace_id,id),
 CHECK ((kind IN ('baseline','rebaseline') AND previous_quantity IS NULL AND delta IS NULL)
 OR (kind IN ('stock_in','stock_out') AND previous_quantity>=0 AND delta=quantity-previous_quantity
 AND ((kind='stock_in' AND delta>0) OR (kind='stock_out' AND delta<0))))
);
CREATE INDEX movements_history ON movements(workspace_id,occurred_at DESC,id);
CREATE TABLE alerts (
 id text PRIMARY KEY, workspace_id text NOT NULL REFERENCES workspaces(id), bin_id text, device_id text,
 title text NOT NULL, message text NOT NULL, type text NOT NULL CHECK(type IN ('stock','offline','quality')),
 severity text NOT NULL CHECK(severity IN ('warning','critical')), state text NOT NULL DEFAULT 'active'
 CHECK(state IN ('active','resolved')), opened_at timestamptz NOT NULL,
 acknowledged_at timestamptz, acknowledged_by text REFERENCES users(id), resolved_at timestamptz,
 FOREIGN KEY(workspace_id,bin_id) REFERENCES bins(workspace_id,id),
 FOREIGN KEY(workspace_id,device_id) REFERENCES devices(workspace_id,id)
);
CREATE UNIQUE INDEX alerts_stock_active ON alerts(bin_id) WHERE type='stock' AND state='active';
CREATE UNIQUE INDEX alerts_device_active ON alerts(device_id,type)
 WHERE type IN ('offline','quality') AND state='active';
CREATE TABLE worker_status (
 id text PRIMARY KEY, heartbeat_at timestamptz NOT NULL, broker_connected boolean NOT NULL,
 last_ingest_at timestamptz
);
CREATE FUNCTION reject_history_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Stock history is append-only'; END; $$;
CREATE TRIGGER movements_immutable BEFORE UPDATE OR DELETE ON movements
 FOR EACH ROW EXECUTE FUNCTION reject_history_mutation();
CREATE TRIGGER measurements_immutable BEFORE UPDATE OR DELETE ON measurements
 FOR EACH ROW EXECUTE FUNCTION reject_history_mutation();

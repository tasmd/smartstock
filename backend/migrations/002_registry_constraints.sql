-- Additive hardening. Never edit an already applied migration's checksum.
ALTER TABLE workspaces ADD CONSTRAINT workspace_topic_identity
 CHECK (id ~ '^[A-Za-z0-9_-]{1,64}$');
ALTER TABLE devices ADD CONSTRAINT device_topic_identity
 CHECK (external_id ~ '^[A-Za-z0-9_-]{1,64}$');
ALTER TABLE devices ADD CONSTRAINT device_calibration_state
 CHECK (calibration_status IN ('uncalibrated','pending','verified','failed')
 AND calibration_revision>=0 AND (calibration_status<>'verified' OR calibration_revision>0));
ALTER TABLE products ADD CONSTRAINT product_mass_bound CHECK(unit_mass_g<=1000000);
ALTER TABLE bins ADD CONSTRAINT bin_capacity_bound CHECK(capacity_g<=1000000000);
ALTER TABLE assignments ADD CONSTRAINT assignment_mass_bound
 CHECK(unit_mass_g<=1000000 AND tare_g<=1000000000);
ALTER TABLE assignments ADD CONSTRAINT assignment_saved_calibration
 FOREIGN KEY(device_id,calibration_revision) REFERENCES calibrations(device_id,revision);
ALTER TABLE calibrations ADD CONSTRAINT calibration_evidence_object
 CHECK(jsonb_typeof(evidence)='object');
ALTER TABLE measurements ADD CONSTRAINT measurement_mass_bounds
 CHECK((gross_weight_g IS NULL OR gross_weight_g BETWEEN -1000000000 AND 1000000000)
 AND (net_weight_g IS NULL OR net_weight_g BETWEEN -1000000000 AND 1000000000));
ALTER TABLE movements ADD CONSTRAINT movement_delta_required
 CHECK(kind IN ('baseline','rebaseline') OR
 (previous_quantity IS NOT NULL AND delta IS NOT NULL));
ALTER TABLE alerts ADD CONSTRAINT incident_target_required
 CHECK((type='stock' AND bin_id IS NOT NULL) OR
 (type IN ('quality','offline') AND device_id IS NOT NULL));

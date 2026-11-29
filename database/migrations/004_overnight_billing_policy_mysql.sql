ALTER TABLE pricing_rules
  ADD COLUMN overnight_policy VARCHAR(20) NOT NULL DEFAULT 'per_night'
  AFTER overnight_charge;

ALTER TABLE pricing_rules
  ADD CONSTRAINT chk_pricing_overnight_policy
  CHECK (overnight_policy IN ('disabled', 'single', 'per_night'));

CREATE TABLE IF NOT EXISTS login_attempts (
  attempt_id INT NOT NULL AUTO_INCREMENT,
  scope_type VARCHAR(20) NOT NULL,
  scope_key VARCHAR(160) NOT NULL,
  failed_count INT NOT NULL DEFAULT 0,
  locked_until DATETIME NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (attempt_id),
  UNIQUE KEY uq_login_attempt_scope (scope_type, scope_key),
  KEY idx_login_attempt_locked_until (locked_until)
) ENGINE=InnoDB;

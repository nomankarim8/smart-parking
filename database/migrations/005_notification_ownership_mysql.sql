ALTER TABLE notifications
  ADD COLUMN recipient_user_id INT NULL AFTER created_by,
  ADD CONSTRAINT fk_notification_recipient
  FOREIGN KEY (recipient_user_id) REFERENCES users(user_id) ON DELETE CASCADE,
  ADD INDEX idx_notification_recipient(recipient_user_id);

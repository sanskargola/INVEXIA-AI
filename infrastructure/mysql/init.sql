CREATE DATABASE IF NOT EXISTS invexia CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS invexia_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

GRANT ALL PRIVILEGES ON invexia.* TO 'invexia'@'%';
GRANT ALL PRIVILEGES ON invexia_test.* TO 'invexia'@'%';
FLUSH PRIVILEGES;


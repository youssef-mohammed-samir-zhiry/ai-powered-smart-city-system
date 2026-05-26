-- ============================================================
-- SmartCityDB - Authentication & Notifications Migration
-- ============================================================
-- Run this in SQL Server Management Studio (SSMS)
-- Database: SmartCityDB
-- ============================================================

USE SmartCityDB;
GO

-- ============================================================
-- 1. Create users table
-- ============================================================
IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'users')
BEGIN
    CREATE TABLE users (
        id INT IDENTITY(1,1) PRIMARY KEY,
        username NVARCHAR(50) NOT NULL UNIQUE,
        email NVARCHAR(100) NOT NULL UNIQUE,
        password_hash NVARCHAR(255) NOT NULL,
        full_name NVARCHAR(100),
        role NVARCHAR(20) NOT NULL DEFAULT 'citizen',  -- 'citizen' or 'admin'
        created_at DATETIME DEFAULT GETDATE(),
        CONSTRAINT CK_role CHECK (role IN ('citizen', 'admin'))
    );
    PRINT '✅ Created users table';
END
ELSE
    PRINT 'ℹ️  users table already exists';
GO

-- ============================================================
-- 2. Create notifications table
-- ============================================================
IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'notifications')
BEGIN
    CREATE TABLE notifications (
        id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL,
        complaint_id INT,
        type NVARCHAR(30) NOT NULL,  -- 'new_complaint', 'status_update', 'new_comment'
        title NVARCHAR(200) NOT NULL,
        message NVARCHAR(500) NOT NULL,
        is_read BIT NOT NULL DEFAULT 0,
        created_at DATETIME DEFAULT GETDATE(),
        CONSTRAINT FK_notif_user FOREIGN KEY (user_id) 
            REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT FK_notif_complaint FOREIGN KEY (complaint_id) 
            REFERENCES complaints(id) ON DELETE SET NULL
    );
    PRINT '✅ Created notifications table';
END
ELSE
    PRINT 'ℹ️  notifications table already exists';
GO

-- ============================================================
-- 3. Add user_id to complaints
-- ============================================================
IF NOT EXISTS (
    SELECT * FROM sys.columns 
    WHERE Name = N'user_id' AND Object_ID = Object_ID(N'complaints')
)
BEGIN
    ALTER TABLE complaints ADD user_id INT NULL;
    PRINT '✅ Added user_id column to complaints';
END
ELSE
    PRINT 'ℹ️  user_id column already exists in complaints';
GO

-- Add foreign key (separate so we can re-run safely)
IF NOT EXISTS (
    SELECT * FROM sys.foreign_keys WHERE name = 'FK_complaints_user'
)
BEGIN
    ALTER TABLE complaints
    ADD CONSTRAINT FK_complaints_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON DELETE SET NULL;
    PRINT '✅ Added FK constraint complaints->users';
END
GO

-- ============================================================
-- 4. Add user_id to comments
-- ============================================================
IF NOT EXISTS (
    SELECT * FROM sys.columns 
    WHERE Name = N'user_id' AND Object_ID = Object_ID(N'comments')
)
BEGIN
    ALTER TABLE comments ADD user_id INT NULL;
    PRINT '✅ Added user_id column to comments';
END
ELSE
    PRINT 'ℹ️  user_id column already exists in comments';
GO

IF NOT EXISTS (
    SELECT * FROM sys.foreign_keys WHERE name = 'FK_comments_user'
)
BEGIN
    ALTER TABLE comments
    ADD CONSTRAINT FK_comments_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON DELETE SET NULL;
    PRINT '✅ Added FK constraint comments->users';
END
GO

-- ============================================================
-- 5. Create indexes for performance
-- ============================================================
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_notifications_user')
BEGIN
    CREATE INDEX IX_notifications_user ON notifications(user_id, is_read, created_at DESC);
    PRINT '✅ Created index on notifications';
END
GO

IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_complaints_user')
BEGIN
    CREATE INDEX IX_complaints_user ON complaints(user_id);
    PRINT '✅ Created index on complaints.user_id';
END
GO

-- ============================================================
-- 6. Insert default admin user
-- ============================================================
-- Default admin credentials:
--   username: admin
--   password: admin123
-- 
-- The password hash below is bcrypt hash of "admin123"
-- IMPORTANT: Change this password after first login!
-- ============================================================
IF NOT EXISTS (SELECT * FROM users WHERE username = 'admin')
BEGIN
    INSERT INTO users (username, email, password_hash, full_name, role)
    VALUES (
        'admin',
        'admin@smartcity.local',
        '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj.MyVkU6/SS',  -- bcrypt hash of 'admin123'
        'System Administrator',
        'admin'
    );
    PRINT '✅ Created default admin user (username: admin, password: admin123)';
END
ELSE
    PRINT 'ℹ️  admin user already exists';
GO

-- ============================================================
-- Verification
-- ============================================================
PRINT '';
PRINT '============================================================';
PRINT 'Migration complete! Summary:';
PRINT '============================================================';

SELECT 'users' AS table_name, COUNT(*) AS row_count FROM users
UNION ALL SELECT 'complaints', COUNT(*) FROM complaints
UNION ALL SELECT 'comments', COUNT(*) FROM comments
UNION ALL SELECT 'notifications', COUNT(*) FROM notifications;

PRINT '';
PRINT '🔐 Default Admin Login:';
PRINT '   Username: admin';
PRINT '   Password: admin123';
PRINT '   ⚠️  CHANGE THIS PASSWORD AFTER FIRST LOGIN!';
GO

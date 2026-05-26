CREATE DATABASE SmartCityDB;
GO

USE SmartCityDB;
GO

CREATE TABLE complaints (
    id INT IDENTITY(1,1) PRIMARY KEY,
    title NVARCHAR(255) NOT NULL,
    description NVARCHAR(MAX) NOT NULL,
    category NVARCHAR(50),
    priority NVARCHAR(20),
    status NVARCHAR(20) DEFAULT 'Pending',
    latitude FLOAT,
    longitude FLOAT,
    created_at DATETIME DEFAULT GETDATE()
);

CREATE TABLE comments (
    id INT IDENTITY(1,1) PRIMARY KEY,
    complaint_id INT NOT NULL,
    content NVARCHAR(MAX) NOT NULL,
    created_at DATETIME DEFAULT GETDATE(),
    CONSTRAINT FK_comments_complaints FOREIGN KEY (complaint_id) 
        REFERENCES complaints(id) ON DELETE CASCADE
);
GO
IF DB_ID(N'Noqta') IS NULL
BEGIN
	CREATE DATABASE [Noqta];
END;
GO

USE [Noqta];
GO

IF OBJECT_ID(N'dbo.Users', N'U') IS NULL
BEGIN
	CREATE TABLE [dbo].[Users]
	(
		[UserId] BIGINT IDENTITY(1,1) NOT NULL,
		[Username] NVARCHAR(40) COLLATE Latin1_General_100_CI_AS_SC NOT NULL,
		[Email] NVARCHAR(254) COLLATE Latin1_General_100_CI_AS_SC NOT NULL,
		[PasswordHash] NVARCHAR(512) NOT NULL,
		[DisplayName] NVARCHAR(80) NOT NULL,
		[CreatedAt] DATETIME2(3) NOT NULL
			CONSTRAINT [DF_Users_CreatedAt] DEFAULT SYSUTCDATETIME(),
		[UpdatedAt] DATETIME2(3) NOT NULL
			CONSTRAINT [DF_Users_UpdatedAt] DEFAULT SYSUTCDATETIME(),
		[IsActive] BIT NOT NULL
			CONSTRAINT [DF_Users_IsActive] DEFAULT (1),
		CONSTRAINT [PK_Users] PRIMARY KEY CLUSTERED ([UserId]),
		CONSTRAINT [CK_Users_Username_NotBlank]
			CHECK (LEN(LTRIM(RTRIM([Username]))) BETWEEN 3 AND 40),
		CONSTRAINT [CK_Users_Email_NotBlank]
			CHECK (LEN(LTRIM(RTRIM([Email]))) BETWEEN 3 AND 254),
		CONSTRAINT [CK_Users_DisplayName_NotBlank]
			CHECK (LEN(LTRIM(RTRIM([DisplayName]))) BETWEEN 1 AND 80)
	);

	CREATE UNIQUE INDEX [UX_Users_Username]
		ON [dbo].[Users] ([Username]);

	CREATE UNIQUE INDEX [UX_Users_Email]
		ON [dbo].[Users] ([Email]);

	CREATE INDEX [IX_Users_CreatedAt]
		ON [dbo].[Users] ([CreatedAt]);
END;
GO

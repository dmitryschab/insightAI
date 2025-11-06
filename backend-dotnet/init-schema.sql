-- Create Documents table
CREATE TABLE IF NOT EXISTS "Documents" (
    "Id" UUID PRIMARY KEY,
    "FileName" VARCHAR(255) NOT NULL,
    "FilePath" VARCHAR(500) NOT NULL,
    "ContentType" VARCHAR(100),
    "FileSize" BIGINT,
    "UploadedAt" TIMESTAMP,
    "Status" VARCHAR(50),
    "ChunkCount" INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS "IX_Documents_UploadedAt" ON "Documents" ("UploadedAt");

-- Create DocumentChunks table
CREATE TABLE IF NOT EXISTS "DocumentChunks" (
    "Id" UUID PRIMARY KEY,
    "DocumentId" UUID NOT NULL,
    "Content" TEXT NOT NULL,
    "ChunkIndex" INTEGER,
    "StartPosition" INTEGER,
    "EndPosition" INTEGER,
    "CreatedAt" TIMESTAMP,
    FOREIGN KEY ("DocumentId") REFERENCES "Documents"("Id") ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS "IX_DocumentChunks_DocumentId" ON "DocumentChunks" ("DocumentId");

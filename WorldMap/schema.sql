CREATE TABLE Schema ( 
    SchemaVersionId INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, 
    ScriptName TEXT NOT NULL UNIQUE, 
    AppliedDateTime DATETIME NOT NULL default CURRENT_TIMESTAMP 
);
CREATE TABLE "Legacy_FullData_V1"(
	 DhSectionPos TEXT NOT NULL PRIMARY KEY
	
	
	,DataDetailLevel TINYINT NULL
	,Checksum INT NULL
	,DataVersion BIGINT NULL
	,WorldGenStep NVARCHAR(32) NULL
	,DataType NVARCHAR(48) NULL
	,BinaryDataFormatVersion TINYINT NULL
	 
    ,Data BLOB NULL
    
    ,CreatedDateTime DATETIME NOT NULL default CURRENT_TIMESTAMP 
    ,LastModifiedDateTime DATETIME NOT NULL default CURRENT_TIMESTAMP 
, MigrationFailed BIT NOT NULL DEFAULT 0);
CREATE TABLE FullData ( 
    
     DetailLevel TINYINT NOT NULL 
    ,PosX INT NOT NULL
    ,PosZ INT NOT NULL
    
    ,MinY INT NOT NULL
    ,DataChecksum INT NOT NULL
    
    ,Data BLOB NULL
    ,ColumnGenerationStep BLOB NULL
    ,ColumnWorldCompressionMode BLOB NULL
    ,Mapping BLOB NULL
    
    ,DataFormatVersion TINYINT NULL
    ,CompressionMode TINYINT NULL
    
    ,ApplyToParent BIT NULL
    
    ,LastModifiedUnixDateTime BIGINT NOT NULL 
    ,CreatedUnixDateTime BIGINT NOT NULL 
    
    , ApplyToChildren BIT NULL, NorthAdjData BLOB NULL, SouthAdjData BLOB NULL, EastAdjData BLOB NULL, WestAdjData BLOB NULL, Regenerate bit null,PRIMARY KEY (DetailLevel, PosX, PosZ)
);
CREATE TABLE ChunkHash(
    
     ChunkPosX INT NOT NULL
    ,ChunkPosZ INT NOT NULL
    
    ,ChunkHash INT NOT NULL
    
    ,LastModifiedUnixDateTime BIGINT NOT NULL 
    ,CreatedUnixDateTime BIGINT NOT NULL 
    
    ,PRIMARY KEY (ChunkPosX, ChunkPosZ)
);
CREATE TABLE BeaconBeam(
    
     BlockPosX INT NOT NULL
    ,BlockPosY INT NOT NULL
    ,BlockPosZ INT NOT NULL
    
    ,ColorR INT NOT NULL
    ,ColorG INT NOT NULL
    ,ColorB INT NOT NULL
    
    ,LastModifiedUnixDateTime BIGINT NOT NULL 
    ,CreatedUnixDateTime BIGINT NOT NULL 
    
    ,PRIMARY KEY (BlockPosX, BlockPosY, BlockPosZ)
);
CREATE INDEX FullDataApplyToChildrenIndex on FullData (ApplyToChildren) where ApplyToChildren = 1;
CREATE INDEX FullDataUpdatedIndex on FullData (ApplyToParent) where ApplyToParent = 1;
CREATE INDEX FullDataRegenerateIndex on FullData (Regenerate) where Regenerate = 1;
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0010-sqlite-createInitialDataTables.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0020-sqlite-createFullDataSourceV2Tables.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0030-sqlite-changeTableJournaling.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0031-sqlite-useSqliteWalJournaling.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0040-sqlite-removeRenderCache.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0050-sqlite-addApplyToParentIndex.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0060-sqlite-createChunkHashTable.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0070-sqlite-createBeaconBeamTable.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0080-sqlite-addApplyToChildrenColumn.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0090-sqlite-addAdjacentFullDataColumns.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0100-sqlite-deleteLowDetailDataForRegen.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0110-sqlite-addApplyToParentIndex.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0120-sqlite-clearChunkHashes.sql');
INSERT INTO Schema(ScriptName) VALUES ('sqlScripts/0130-sqlite-regenerateOldLods.sql');

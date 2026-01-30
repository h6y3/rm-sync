from datetime import datetime
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field

class FileType(str, Enum):
    """File types in reMarkable cloud."""
    DOCUMENT = "Document"
    COLLECTION = "Collection"  # Folder
    UNKNOWN = "Unknown"

class SyncStatus(str, Enum):
    """Status of a file in the sync process."""
    SYNCED = "synced"
    PENDING = "pending"
    FAILED = "failed"
    IGNORED = "ignored"

class CloudFile(BaseModel):
    """Represents a file or folder on the reMarkable cloud."""
    id: str
    parent_id: Optional[str] = None
    name: str
    type: FileType
    last_modified: datetime
    # Path relative to root, e.g., "/Folder/MyNotebook"
    path: str 
    
    # Raw fields from rmapi/api
    raw_data: dict = Field(default_factory=dict)

class LocalFile(BaseModel):
    """Represents a file on the local filesystem."""
    id: str  # The RM ID 
    path: str # Absolute local path
    last_synced: datetime
    content_hash: Optional[str] = None

class SyncReport(BaseModel):
    """Report of a sync operation."""
    files_downloaded: int = 0
    files_converted: int = 0
    files_failed: int = 0
    errors: List[str] = Field(default_factory=list)

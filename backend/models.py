from typing import Optional
from pydantic import BaseModel
from enum import Enum

class StorageType(str, Enum):
    local = "local"
    gdrive = "gdrive"
    onedrive = "onedrive"

class DownloadRequest(BaseModel):
    job_id: str
    destination_type: StorageType
    target_folder_id: Optional[str] = None
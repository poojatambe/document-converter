import os
import shutil
import uuid
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Imports from new structure
from converter import DocumentConverter
from storage_handlers.local import LocalStorage
from storage_handlers.google_drive import GoogleDriveStorage
from storage_handlers.onedrive import OneDriveStorage
from models import DownloadRequest, StorageType

app = FastAPI(
    title="Document Converter API",
    description="Convert PDF, DOCX, and Images with Cloud Integration",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# --- Configuration & Security ---
TEMP_DIR = "api_temp_conversion"
if not os.path.exists(TEMP_DIR):
    os.makedirs(TEMP_DIR)

# Simple token-based auth for demonstration
# In production, use a proper database and hashing (e.g., passlib + python-jose)
SECRET_TOKEN = "secure-api-token"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def get_current_user(token: str = Depends(oauth2_scheme)):
    if token != SECRET_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"username": "admin"}

def remove_file(path: str):
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception as e:
        print(f"Error cleaning up {path}: {e}")

def get_storage_client(storage_type: str, token: Optional[str] = None):
    if storage_type == "gdrive":
        return GoogleDriveStorage(token=token)
    elif storage_type == "onedrive":
        CLIENT_ID = os.getenv("ONEDRIVE_CLIENT_ID", "YOUR_CLIENT_ID")
        CLIENT_SECRET = os.getenv("ONEDRIVE_CLIENT_SECRET", "YOUR_CLIENT_SECRET")
        TENANT_ID = os.getenv("ONEDRIVE_TENANT_ID", "YOUR_TENANT_ID")
        return OneDriveStorage(CLIENT_ID, CLIENT_SECRET, TENANT_ID, token=token)
    return None

# --- Endpoints ---

@app.post("/token")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Get access token. 
    For demo purposes: username='admin', password='password'
    """
    if form_data.username == "admin" and form_data.password == "password":
        return {"access_token": SECRET_TOKEN, "token_type": "bearer"}
    raise HTTPException(status_code=400, detail="Incorrect username or password")

@app.get("/")
def read_root():
    return {"message": "Welcome to Document Converter API. Go to /docs for Swagger UI."}

VALID_INPUT_EXTENSIONS = {'.pdf', '.docx', '.jpg', '.jpeg'}
SUPPORTED_CONVERSIONS = {
    ('.pdf', 'docx'),
    ('.docx', 'pdf'),
    ('.jpg', 'pdf'),
    ('.jpeg', 'pdf'),
}

@app.post("/convert")
async def convert_document(
    background_tasks: BackgroundTasks,
    source_type: StorageType = Form(..., description="Source of the input file"),
    output_format: str = Form(...),
    file: Optional[UploadFile] = File(None),
    file_id: Optional[str] = Form(None, description="Required if source is gdrive or onedrive"),
    cloud_access_token: Optional[str] = Form(None, description="Access token for cloud storage provider"),
    user: dict = Depends(get_current_user)
):
    """
    Step 1: Convert a document from Local, GDrive, or OneDrive.
    Returns a 'job_id' to be used in the /download endpoint.
    """
    unique_id = str(uuid.uuid4())
    local_input_path = ""
    input_filename = ""
    
    try:
        # --- 1. Acquire Input File and Validate ---
        if source_type == StorageType.local:
            if not file:
                raise HTTPException(status_code=400, detail="File upload required for local source")
            input_filename = file.filename
            _, ext = os.path.splitext(file.filename)

            if ext.lower() not in VALID_INPUT_EXTENSIONS:
                raise HTTPException(status_code=400, detail=f"Unsupported input file format: {ext}")

            local_input_path = os.path.join(TEMP_DIR, f"{unique_id}{ext}")
            with open(local_input_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        else:
            if not file_id:
                raise HTTPException(status_code=400, detail="File ID required for cloud source")
            
            if not cloud_access_token:
                raise HTTPException(status_code=400, detail="Cloud access token required for remote storage")

            storage_client = get_storage_client(source_type.value, token=cloud_access_token)
            if not storage_client:
                raise HTTPException(status_code=500, detail="Storage client configuration error")
            
            metadata = storage_client.get_metadata(file_id)
            input_filename = metadata.get('name')
            if not input_filename:
                raise HTTPException(status_code=500, detail="Could not retrieve filename from cloud provider.")

            _, ext = os.path.splitext(input_filename)
            if ext.lower() not in VALID_INPUT_EXTENSIONS:
                raise HTTPException(status_code=400, detail=f"Unsupported input file format: {ext}")

            temp_download_path = os.path.join(TEMP_DIR, f"{unique_id}_raw")
            storage_client.download_file(file_id, temp_download_path)
            
            local_input_path = os.path.join(TEMP_DIR, f"{unique_id}{ext}")
            shutil.move(temp_download_path, local_input_path)

        # --- 2. Check for supported conversion path ---
        input_ext_lower = os.path.splitext(input_filename)[1].lower()
        if (input_ext_lower, output_format) not in SUPPORTED_CONVERSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Conversion from '{input_ext_lower}' to '{output_format}' is not supported."
            )

        # --- 3. Convert ---
        converter = DocumentConverter()
        output_path = converter.convert(local_input_path, output_format)
        
        if not output_path:
            raise HTTPException(status_code=500, detail="Conversion failed")

        # Cleanup input immediately, keep output for download step
        background_tasks.add_task(remove_file, local_input_path)
        
        return {"job_id": os.path.basename(output_path), "status": "ready"}

    except Exception as e:
        if local_input_path:
            remove_file(local_input_path)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/download")
async def download_document(
    request: DownloadRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user)
):
    """
    Step 2: Download the converted file locally or save to cloud.
    """
    file_path = os.path.join(TEMP_DIR, request.job_id)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Job ID not found or expired")

    # Schedule cleanup after this operation
    background_tasks.add_task(remove_file, file_path)

    if request.destination_type == StorageType.local:
        return FileResponse(file_path, filename=request.job_id, media_type="application/octet-stream")
    else:
        storage_client = get_storage_client(request.destination_type.value)
        if not storage_client:
            raise HTTPException(status_code=500, detail="Invalid storage client")
        
        storage_client.upload_file(file_path, request.target_folder_id)
        return {"status": "success", "message": f"File saved to {request.destination_type.value}"}

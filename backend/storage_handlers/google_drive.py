import os
import io
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload
from .base import StorageHandler

class GoogleDriveStorage(StorageHandler):
    SCOPES = ['https://www.googleapis.com/auth/drive']

    def __init__(self, credentials_file='credentials.json'):
        self.creds = None
        if os.path.exists('token.json'):
            self.creds = Credentials.from_authorized_user_file('token.json', self.SCOPES)
        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                self.creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(credentials_file, self.SCOPES)
                self.creds = flow.run_local_server(port=0)
            with open('token.json', 'w') as token:
                token.write(self.creds.to_json())
        
        self.service = build('drive', 'v3', credentials=self.creds)

    def download_file(self, file_id, local_dest):
        print(f"Downloading file ID {file_id} from Google Drive...")
        request = self.service.files().get_media(fileId=file_id)
        fh = io.FileIO(local_dest, 'wb')
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while done is False:
            status, done = downloader.next_chunk()
        print("Download Complete.")
        return local_dest

    def upload_file(self, local_path, folder_id=None):
        print(f"Uploading {local_path} to Google Drive...")
        file_metadata = {'name': os.path.basename(local_path)}
        if folder_id:
            file_metadata['parents'] = [folder_id]
        
        media = MediaFileUpload(local_path, resumable=True)
        file = self.service.files().create(body=file_metadata, media_body=media, fields='id').execute()
        print(f"File ID: {file.get('id')} uploaded.")

    def get_metadata(self, file_id: str) -> dict:
        print(f"Getting metadata for file ID {file_id} from Google Drive...")
        try:
            file_metadata = self.service.files().get(fileId=file_id, fields='name').execute()
            return file_metadata
        except Exception as e:
            print(f"Failed to get metadata: {e}")
            raise e
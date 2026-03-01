import os
import requests
import msal
from .base import StorageHandler

class OneDriveStorage(StorageHandler):
    def __init__(self, client_id, client_secret, tenant_id):
        self.authority = f"https://login.microsoftonline.com/{tenant_id}"
        self.app = msal.ConfidentialClientApplication(
            client_id, authority=self.authority, client_credential=client_secret
        )
        self.scopes = ["https://graph.microsoft.com/.default"]
        self.access_token = self._get_token()

    def _get_token(self):
        result = self.app.acquire_token_silent(self.scopes, account=None)
        if not result:
            result = self.app.acquire_token_for_client(scopes=self.scopes)
        if "access_token" in result:
            return result["access_token"]
        else:
            raise Exception(f"Could not acquire token: {result.get('error_description')}")

    def download_file(self, item_id, local_dest):
        print(f"Downloading item {item_id} from OneDrive...")
        headers = {'Authorization': 'Bearer ' + self.access_token}
        # Endpoint to get file content
        url = f"https://graph.microsoft.com/v1.0/users/me/drive/items/{item_id}/content"
        
        # Note: For 'me', this requires Delegated permissions. 
        # For Application permissions (Daemon), use /users/{user-id}/drive...
        
        r = requests.get(url, headers=headers, stream=True)
        if r.status_code == 200:
            with open(local_dest, 'wb') as f:
                for chunk in r.iter_content(1024):
                    f.write(chunk)
            print("Download Complete.")
            return local_dest
        else:
            raise Exception(f"OneDrive Download failed: {r.text}")

    def upload_file(self, local_path, parent_item_id='root'):
        print(f"Uploading {local_path} to OneDrive...")
        filename = os.path.basename(local_path)
        headers = {'Authorization': 'Bearer ' + self.access_token}
        
        # Simple upload (for small files < 4MB). For larger, use createUploadSession
        with open(local_path, 'rb') as f:
            content = f.read()
            
        url = f"https://graph.microsoft.com/v1.0/users/me/drive/items/{parent_item_id}:/{filename}:/content"
        
        r = requests.put(url, headers=headers, data=content)
        if r.status_code in [200, 201]:
            print("Upload Complete.")
        else:
            print(f"OneDrive Upload failed: {r.text}")

    def get_metadata(self, item_id: str) -> dict:
        print(f"Getting metadata for item {item_id} from OneDrive...")
        headers = {'Authorization': 'Bearer ' + self.access_token}
        url = f"https://graph.microsoft.com/v1.0/me/drive/items/{item_id}?$select=name"
        r = requests.get(url, headers=headers)
        if r.status_code == 200:
            return r.json()
        else:
            raise Exception(f"OneDrive Get Metadata failed: {r.text}")
import shutil
from .base import StorageHandler

class LocalStorage(StorageHandler):
    def download_file(self, file_path, local_dest):
        # For local, download is just copying to the working dir
        if file_path != local_dest:
            shutil.copy(file_path, local_dest)
        return local_dest

    def upload_file(self, local_path, remote_dest):
        # For local, upload is moving/copying to final destination
        shutil.move(local_path, remote_dest)
        print(f"File saved locally at {remote_dest}")
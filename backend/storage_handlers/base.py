from abc import ABC, abstractmethod


class StorageHandler(ABC):
    def download_file(self, file_identifier, local_dest):
        raise NotImplementedError

    def upload_file(self, local_path, remote_dest):
        raise NotImplementedError

        def get_metadata(self, file_identifier: str) -> dict:
            """Returns metadata like filename."""
            raise NotImplementedError
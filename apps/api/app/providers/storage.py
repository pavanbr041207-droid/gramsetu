import os
import uuid
import aiofiles
from app.providers.base import StorageProvider
from app.core.config import settings

class LocalStorageProvider(StorageProvider):
    def __init__(self, base_dir: str = settings.LOCAL_STORAGE_DIR):
        self.base_dir = os.path.abspath(base_dir)
        os.makedirs(self.base_dir, exist_ok=True)

    async def upload(self, file_bytes: bytes, filename: str, content_type: str) -> str:
        ext = os.path.splitext(filename)[1]
        unique_name = f"{uuid.uuid4()}{ext}"
        target_path = os.path.join(self.base_dir, unique_name)

        # Write file async
        with open(target_path, "wb") as f:
            f.write(file_bytes)

        return f"/api/v1/attachments/files/{unique_name}"

    async def delete(self, file_url: str) -> bool:
        filename = file_url.split("/")[-1]
        target_path = os.path.join(self.base_dir, filename)
        if os.path.exists(target_path):
            os.remove(target_path)
            return True
        return False

def get_storage_provider() -> StorageProvider:
    return LocalStorageProvider()

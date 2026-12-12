import os
import shutil
from typing import BinaryIO


class ChunkStore:
    def save_chunk(self, chunk_dir: str, chunk_index: int, file_obj: BinaryIO) -> None:
        os.makedirs(chunk_dir, exist_ok=True)
        chunk_path = os.path.join(chunk_dir, str(chunk_index))
        with open(chunk_path, "wb") as buffer:
            shutil.copyfileobj(file_obj, buffer)

    def is_complete(self, chunk_dir: str, total_chunks: int) -> bool:
        return len(os.listdir(chunk_dir)) == total_chunks


chunk_store = ChunkStore()

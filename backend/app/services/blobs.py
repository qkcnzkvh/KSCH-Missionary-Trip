"""파일(사진·PDF) 저장소. 서버 디스크 대신 Firestore 에 저장합니다.

무료 호스팅(Render)은 재시작할 때 디스크가 비워지므로 파일을 DB 에 둡니다.
Firestore 문서 하나는 1MiB 까지라서 내용을 900KB 조각으로 나눠 file_chunks 에 저장하고,
file_blobs 에 크기·종류·조각 수를 적어 둡니다.
"""
from app.db import store

CHUNK = 900_000


def save(name: str, data: bytes, content_type: str) -> None:
    pieces = [data[i : i + CHUNK] for i in range(0, len(data), CHUNK)] or [b""]
    try:
        for i, piece in enumerate(pieces):
            store.file_chunks.put(f"{name}_{i}", data=piece)
        store.file_blobs.put(name, size=len(data), content_type=content_type, chunks=len(pieces))
    except Exception:
        delete(name, len(pieces))
        raise


def read(name: str) -> bytes | None:
    meta = store.file_blobs.get(name)
    if meta is None:
        return None
    got = store.file_chunks.get_many([f"{name}_{i}" for i in range(meta.chunks)])
    try:
        return b"".join(got[f"{name}_{i}"].data for i in range(meta.chunks))
    except KeyError:
        return None


def exists(name: str) -> bool:
    return store.file_blobs.get(name) is not None


def delete(name: str, chunks: int | None = None) -> None:
    if chunks is None:
        meta = store.file_blobs.get(name)
        chunks = meta.chunks if meta else 0
    for i in range(chunks):
        store.file_chunks.delete(f"{name}_{i}")
    store.file_blobs.delete(name)

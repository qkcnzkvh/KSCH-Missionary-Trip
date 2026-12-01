"""파일을 Firestore 에 저장하는 방식 테스트: 조각 나누기, 큰 사진 압축."""
import io
import os

from PIL import Image

from app.services import blobs
from app.services import photos as photo_service


def test_blob_roundtrip_with_multiple_chunks():
    data = os.urandom(blobs.CHUNK * 2 + 123)  # 3조각
    blobs.save("t" * 32 + ".bin", data, "application/octet-stream")
    assert blobs.read("t" * 32 + ".bin") == data
    blobs.delete("t" * 32 + ".bin")
    assert blobs.read("t" * 32 + ".bin") is None and not blobs.exists("t" * 32 + ".bin")


def test_large_noisy_photo_is_shrunk_below_limit():
    raw = io.BytesIO()
    Image.frombytes("RGB", (3000, 2000), os.urandom(3000 * 2000 * 3)).save(raw, "PNG")  # 압축이 거의 안 되는 큰 PNG
    img = photo_service.process_image(raw.getvalue())
    assert len(img.data) <= photo_service.MAX_STORED_BYTES and max(img.width, img.height) <= photo_service.MAX_SIDE


def test_empty_blob_roundtrip():
    blobs.save("e" * 32 + ".bin", b"", "application/octet-stream")
    assert blobs.read("e" * 32 + ".bin") == b""
    blobs.delete("e" * 32 + ".bin")

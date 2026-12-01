"""교육 사진 처리·저장.

업로드된 파일을 그대로 믿지 않고 항상 다시 만들어 저장합니다.
  - 실제 이미지인지 열어서 확인 (확장자·Content-Type 은 신뢰하지 않음)
  - JPEG / PNG / WebP 만 허용
  - 회전 정보를 반영한 뒤 위치정보(EXIF) 등 메타데이터 제거
  - 긴 변 1600px 로 축소하고 900KB 안으로 압축 (Firestore 문서 한 건에 들어가도록)
  - 저장 파일명은 서버가 새로 생성 (경로 조작 방지)
"""
import io
import re
import uuid
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from app.services import blobs

MAX_BYTES = 10 * 1024 * 1024  # 사진 한 장 10MB
MAX_PHOTOS_PER_POST = 10
MAX_SIDE = 1600
MAX_STORED_BYTES = 900_000  # 저장하는 사진 한 장의 크기 상한
MAX_PIXELS = 50_000_000  # 압축 폭탄 방지

FORMATS = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}
_NAME_RE = re.compile(r"^[0-9a-f]{32}\.(jpg|png|webp)$")


class InvalidImage(ValueError):
    pass


@dataclass
class ProcessedImage:
    data: bytes
    content_type: str
    ext: str
    width: int
    height: int


def _encode(img: Image.Image, fmt: str, quality: int = 85) -> tuple[bytes, str]:
    out = io.BytesIO()
    if fmt == "JPEG":
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        img.save(out, "JPEG", quality=quality, optimize=True)  # exif 를 넘기지 않아 메타데이터 제거
    elif fmt == "PNG":
        img.save(out, "PNG", optimize=True)
        if out.tell() > MAX_STORED_BYTES:  # PNG 가 너무 크면 WebP 로 바꿔 저장
            out = io.BytesIO()
            img.save(out, "WEBP", quality=quality)
            fmt = "WEBP"
    else:
        img.save(out, "WEBP", quality=quality)
    return out.getvalue(), fmt


def process_image(raw: bytes) -> ProcessedImage:
    try:
        with Image.open(io.BytesIO(raw)) as im:
            fmt = im.format
            if fmt not in FORMATS:
                raise InvalidImage("지원하지 않는 형식")
            if im.width * im.height > MAX_PIXELS:
                raise InvalidImage("이미지 해상도가 너무 큼")
            im.load()  # 끝까지 해독해서 손상된 파일을 걸러냄
            img = ImageOps.exif_transpose(im)  # 촬영 방향 반영
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            data, fmt = _encode(img, fmt)
            # 너무 크면 크기를 줄여 가며 다시 압축
            while len(data) > MAX_STORED_BYTES and min(img.size) > 200:
                img = img.resize((int(img.width * 0.8), int(img.height * 0.8)), Image.LANCZOS)
                data, fmt = _encode(img, fmt, quality=75)
            if len(data) > MAX_STORED_BYTES:
                raise InvalidImage("이미지를 줄일 수 없음")
            content_type, ext = FORMATS[fmt]
            return ProcessedImage(data, content_type, ext, img.width, img.height)
    except InvalidImage:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as e:
        raise InvalidImage("이미지를 열 수 없음") from e


def save_file(img: ProcessedImage) -> str:
    name = f"{uuid.uuid4().hex}.{img.ext}"
    blobs.save(name, img.data, img.content_type)
    return name


def check_name(name: str) -> str:
    if not _NAME_RE.match(name):  # DB 값이 오염되어도 이상한 이름은 거부
        raise ValueError("invalid file name")
    return name


def read_file(name: str) -> bytes | None:
    return blobs.read(check_name(name))


def file_exists(name: str) -> bool:
    return blobs.exists(check_name(name))


def delete_files(names: list[str]) -> None:
    for n in names:
        try:
            blobs.delete(check_name(n))
        except ValueError:
            pass

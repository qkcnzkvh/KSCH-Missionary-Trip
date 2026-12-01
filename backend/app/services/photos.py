"""교육 사진 처리·저장.

업로드된 파일을 그대로 믿지 않고 항상 다시 만들어 저장합니다.
  - 실제 이미지인지 열어서 확인 (확장자·Content-Type 은 신뢰하지 않음)
  - JPEG / PNG / WebP 만 허용
  - 회전 정보를 반영한 뒤 위치정보(EXIF) 등 메타데이터 제거
  - 긴 변 2000px 로 축소 (모바일 데이터 절약)
  - 저장 파일명은 서버가 새로 생성 (경로 조작 방지)
"""
import io
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings

MAX_BYTES = 10 * 1024 * 1024  # 사진 한 장 10MB
MAX_PHOTOS_PER_POST = 10
MAX_SIDE = 2000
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

            out = io.BytesIO()
            if fmt == "JPEG":
                if img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")
                img.save(out, "JPEG", quality=85, optimize=True)  # exif 를 넘기지 않아 메타데이터 제거
            elif fmt == "PNG":
                img.save(out, "PNG", optimize=True)
            else:
                img.save(out, "WEBP", quality=85)
            content_type, ext = FORMATS[fmt]
            return ProcessedImage(out.getvalue(), content_type, ext, img.width, img.height)
    except InvalidImage:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as e:
        raise InvalidImage("이미지를 열 수 없음") from e


def upload_dir() -> Path:
    p = Path(settings.upload_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_file(img: ProcessedImage) -> str:
    name = f"{uuid.uuid4().hex}.{img.ext}"
    (upload_dir() / name).write_bytes(img.data)
    return name


def file_path(name: str) -> Path:
    if not _NAME_RE.match(name):  # DB 값이 오염되어도 폴더 밖으로 나가지 못하게
        raise ValueError("invalid file name")
    return upload_dir() / name


def delete_files(names: list[str]) -> None:
    for n in names:
        try:
            file_path(n).unlink(missing_ok=True)
        except (ValueError, OSError):
            pass

import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

Role = Literal["member", "manager", "admin", "owner"]
AssignableRole = Literal["member", "manager", "admin"]  # 웹에서 지정할 수 있는 등급 (owner 는 서버 설정으로만)
Status = Literal["pending", "active", "disabled"]


def normalize_phone(v: str) -> str:
    """010-1234-5678, +82 10 1234 5678 등을 숫자만 있는 01012345678 형태로 통일합니다."""
    digits = re.sub(r"\D", "", v)
    if digits.startswith("82"):
        digits = "0" + digits[2:]
    if not re.fullmatch(r"01[0-9]\d{7,8}", digits):
        raise ValueError("올바른 휴대폰 번호를 입력해 주세요. (예: 010-1234-5678)")
    return digits


def _check_password(v: str) -> str:
    if not re.fullmatch(r"[0-9]{4}", v):  # ASCII 숫자만 (전각 숫자 등 제외)
        raise ValueError("비밀번호는 숫자 4자리로 입력해 주세요.")
    return v


PhoneNumber = Annotated[str, AfterValidator(normalize_phone)]
NewPassword = Annotated[str, AfterValidator(_check_password)]
Name = Annotated[str, Field(min_length=1, max_length=50)]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    phone: str | None  # 아직 가입하지 않은 명단 계정은 전화번호가 없음
    name: str
    role: Role
    status: Status
    created_at: datetime
    unclaimed: bool = False  # 명단·출석 기록만 있고 아직 가입하지 않음
    linked_roster: bool = False  # 가입하면서 기존 명단(출석 기록)과 연결됨


class SignupIn(BaseModel):
    phone: PhoneNumber
    password: NewPassword
    name: Name


class LoginIn(BaseModel):
    phone: PhoneNumber
    password: str = Field(max_length=200)


class ProfileUpdate(BaseModel):
    name: Name | None = None


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: NewPassword


class AdminUserUpdate(BaseModel):
    role: AssignableRole | None = None
    status: Status | None = None

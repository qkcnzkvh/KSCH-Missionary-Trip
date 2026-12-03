"""Firestore 저장소 계층.

PostgreSQL(SQLAlchemy)을 대신해 데이터를 Firestore 에 저장합니다. 라우터는 이 모듈의 Store 를 통해서만
DB 에 접근하고, 권한 검사는 기존처럼 FastAPI 서버 코드가 맡습니다 (Firestore 보안 규칙은 외부 접근 전체 차단).

규칙
- 숫자 ID 가 필요한 데이터(회원·공지·모임…)는 _counters 컬렉션으로 1, 2, 3… 순서대로 발급합니다 (기존 API 의 숫자 ID 유지).
- 같은 회원이 같은 공지를 두 번 기록하는 것을 막는 등 '중복 방지'는 결정적 문서 ID(예: "공지ID_회원ID")로 해결합니다.
- 복합 색인이 필요하지 않도록, 쿼리는 '같음(==) 조건' 또는 '한 필드의 범위+정렬'만 사용하고 나머지는 파이썬에서 정렬합니다.
"""
import base64
import json
import os
import datetime as dt
import threading
from types import SimpleNamespace
from typing import Any

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.core.config import settings

_client: firestore.Client | None = None
_lock = threading.Lock()


def client() -> firestore.Client:
    """로컬은 에뮬레이터(FIRESTORE_EMULATOR_HOST), 운영은 서비스 계정 키(GOOGLE_APPLICATION_CREDENTIALS)로 접속."""
    global _client
    with _lock:
        if _client is None:
            if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
                os.environ.pop("FIRESTORE_EMULATOR_HOST", None)  # 빈 값이면 실제 Firestore 로 접속
            key_b64 = os.environ.get("FIREBASE_KEY_B64", "").strip()
            if key_b64:  # 키 파일 내용을 base64 한 줄로 넣는 방식 (Render 등 호스팅 환경용)
                from google.oauth2 import service_account

                info = json.loads(base64.b64decode(key_b64))
                creds = service_account.Credentials.from_service_account_info(info)
                _client = firestore.Client(project=settings.firebase_project_id, credentials=creds)
            else:
                _client = firestore.Client(project=settings.firebase_project_id)
        return _client


def reset_client() -> None:
    global _client
    with _lock:
        _client = None


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Doc(SimpleNamespace):
    """문서 한 건. 필드를 속성으로 읽고 쓸 수 있습니다 (예: user.name). id 는 숫자 또는 문자열 키."""


@firestore.transactional
def _increment(tx: firestore.Transaction, ref: firestore.DocumentReference) -> int:
    snap = ref.get(transaction=tx)
    value = (snap.get("value") if snap.exists else 0) + 1
    tx.set(ref, {"value": value})
    return value


def next_id(name: str) -> int:
    c = client()
    return _increment(c.transaction(), c.collection("_counters").document(name))


class Store:
    """컬렉션 하나에 대한 CRUD. date/time 필드는 ISO 문자열로 저장하고 읽을 때 되돌립니다."""

    def __init__(self, name: str, date_fields: tuple[str, ...] = (), time_fields: tuple[str, ...] = ()):
        self.name = name
        self.date_fields = date_fields
        self.time_fields = time_fields

    # --- 변환 ---
    def _enc(self, data: dict[str, Any]) -> dict[str, Any]:
        out = {}
        for k, v in data.items():
            if k == "id":
                continue
            if isinstance(v, dt.datetime):
                out[k] = v
            elif isinstance(v, (dt.date, dt.time)):
                out[k] = v.isoformat()
            else:
                out[k] = v
        return out

    def _dec(self, key: str, data: dict[str, Any]) -> Doc:
        d = dict(data)
        for k in self.date_fields:
            if isinstance(d.get(k), str):
                d[k] = dt.date.fromisoformat(d[k])
        for k in self.time_fields:
            if isinstance(d.get(k), str):
                d[k] = dt.time.fromisoformat(d[k])
        return Doc(id=int(key) if key.isdigit() else key, **d)

    @property
    def col(self) -> firestore.CollectionReference:
        return client().collection(self.name)

    # --- 쓰기 ---
    def add(self, **fields: Any) -> Doc:
        """새 숫자 ID 를 발급해 저장합니다."""
        new_id = next_id(self.name)
        self.col.document(str(new_id)).set(self._enc(fields))
        return self._dec(str(new_id), self._enc(fields))

    def put(self, key: str, **fields: Any) -> Doc:
        """정해진 키(예: '3_7')로 저장(덮어쓰기)합니다."""
        self.col.document(key).set(self._enc(fields))
        return self._dec(key, self._enc(fields))

    def create(self, key: str, **fields: Any) -> Doc | None:
        """이미 있으면 만들지 않고 None 을 돌려줍니다 (원자적 중복 방지)."""
        from google.api_core.exceptions import AlreadyExists

        try:
            self.col.document(key).create(self._enc(fields))
        except AlreadyExists:
            return None
        return self._dec(key, self._enc(fields))

    def save(self, doc: Doc) -> None:
        """속성을 바꾼 문서를 통째로 저장합니다."""
        self.col.document(str(doc.id)).set(self._enc(vars(doc)))

    def update(self, key: Any, **fields: Any) -> None:
        self.col.document(str(key)).update(self._enc(fields))

    def delete(self, key: Any) -> None:
        self.col.document(str(key)).delete()

    def delete_where(self, *conds: tuple[str, str, Any]) -> int:
        n = 0
        for d in self._query(conds).stream():
            d.reference.delete()
            n += 1
        return n

    # --- 읽기 ---
    def get(self, key: Any) -> Doc | None:
        if key is None:
            return None
        snap = self.col.document(str(key)).get()
        return self._dec(snap.id, snap.to_dict()) if snap.exists else None

    def get_many(self, keys: list[Any]) -> dict[Any, Doc]:
        keys = list(dict.fromkeys(str(k) for k in keys if k is not None))
        if not keys:
            return {}
        refs = [self.col.document(k) for k in keys]
        out = {}
        for snap in client().get_all(refs):
            if snap.exists:
                doc = self._dec(snap.id, snap.to_dict())
                out[doc.id] = doc
        return out

    def _query(self, conds, order: str | None = None, desc: bool = False, limit: int | None = None, offset: int = 0):
        q: Any = self.col
        for field, op, value in conds:
            if isinstance(value, (list, tuple)):
                value = [v.isoformat() if isinstance(v, (dt.date, dt.time)) and not isinstance(v, dt.datetime) else v for v in value]
            elif isinstance(value, (dt.date, dt.time)) and not isinstance(value, dt.datetime):
                value = value.isoformat()
            q = q.where(filter=FieldFilter(field, op, value))
        if order:
            q = q.order_by(order, direction=firestore.Query.DESCENDING if desc else firestore.Query.ASCENDING)
        if offset:
            q = q.offset(offset)
        if limit:
            q = q.limit(limit)
        return q

    def where(
        self,
        *conds: tuple[str, str, Any],
        order: str | None = None,
        desc: bool = False,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Doc]:
        return [self._dec(s.id, s.to_dict()) for s in self._query(conds, order, desc, limit, offset).stream()]

    def first(self, *conds: tuple[str, str, Any]) -> Doc | None:
        r = self.where(*conds, limit=1)
        return r[0] if r else None

    def count(self, *conds: tuple[str, str, Any]) -> int:
        res = self._query(conds).count().get()
        return int(res[0][0].value)


# --- 컬렉션 ---
users = Store("users")
user_phones = Store("user_phones")  # 전화번호 -> 회원 ID (중복 가입 방지)
notices = Store("notices")
notice_reads = Store("notice_reads")  # 키: "공지ID_회원ID"
meetings = Store("meetings", date_fields=("date",), time_fields=("start_time",))
attendances = Store("attendances")  # 키: "모임ID_회원ID"
absences = Store("absences", date_fields=("absence_date",))
absence_keys = Store("absence_keys")  # 키: "회원ID_날짜" (같은 날짜 중복 제출 방지)
education_posts = Store("education_posts")
education_photos = Store("education_photos")  # 사진 정보(파일 자체는 서버 폴더에 저장)
education_tags = Store("education_tags")  # 교육 자료 태그 (관리자가 만듦: 기후, 음식 …)
education_checks = Store("education_checks")  # 키: "자료ID_회원ID"
ministries = Store("ministries")  # 사역 (제목·소개·상세 설명·전체 대본)
ministry_cuts = Store("ministry_cuts")  # 사역 스토리보드 컷 이미지 정보(파일 자체는 file_blobs/file_chunks 에 저장)
file_blobs = Store("file_blobs")  # 사진·PDF 정보 (파일 이름 → 크기·종류·조각 수)
file_chunks = Store("file_chunks")  # 사진·PDF 내용 조각 (문서 하나 1MiB 제한 때문에 나눠 저장)

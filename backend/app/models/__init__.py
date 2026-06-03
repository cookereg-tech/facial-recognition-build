"""SQLAlchemy models. Importing this package registers every table on ``Base.metadata``."""

from app.models.audit import AuditLog
from app.models.consent import ConsentRecord
from app.models.customer import Customer
from app.models.detection import DetectionEvent
from app.models.embedding import FaceEmbedding
from app.models.photo import CustomerPhoto
from app.models.refresh_token import RefreshToken
from app.models.role import Role, RoleName
from app.models.setting import SystemSetting
from app.models.user import User

__all__ = [
    "AuditLog",
    "ConsentRecord",
    "Customer",
    "CustomerPhoto",
    "DetectionEvent",
    "FaceEmbedding",
    "RefreshToken",
    "Role",
    "RoleName",
    "SystemSetting",
    "User",
]

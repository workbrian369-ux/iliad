import enum


class UserRole(str, enum.Enum):
    RESIDENT = "resident"
    ADMIN = "admin"
    GUARD = "guard"
    TECH = "tech"


class HouseStatus(str, enum.Enum):
    OCCUPIED = "occupied"
    VACANT = "vacant"
    UNDER_MAINTENANCE = "under_maintenance"


class IncidentCategory(str, enum.Enum):
    SECURITY = "security"
    MAINTENANCE = "maintenance"
    UTILITY = "utility"
    NOISE = "noise"
    OTHER = "other"


class IncidentPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentStatus(str, enum.Enum):
    REPORTED = "reported"
    ACKNOWLEDGED = "acknowledged"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class AlertType(str, enum.Enum):
    INCIDENT_CREATED = "incident_created"
    INCIDENT_ESCALATED = "incident_escalated"
    HARDWARE_FAILURE = "hardware_failure"
    GUARD_NO_RESPONSE = "guard_no_response"
    SYSTEM = "system"


class AlertStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    ACKNOWLEDGED = "acknowledged"
    ESCALATED = "escalated"
    CLOSED = "closed"


class ChargeStatus(str, enum.Enum):
    PENDING = "pending"
    PARTIAL = "partial"
    PAID = "paid"
    CANCELLED = "cancelled"


class PaymentMethod(str, enum.Enum):
    CASH = "CASH"
    MPESA = "MPESA"
    BANK = "BANK"
    OTHER = "OTHER"


class SuspenseStatus(str, enum.Enum):
    UNMATCHED = "unmatched"
    MANUALLY_MAPPED = "manually_mapped"


class MpesaRequestStatus(str, enum.Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


"""BL-001/002. Store settings and operation result share one commit."""

from dataclasses import dataclass
from datetime import date
from typing import Literal
from uuid import UUID

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, col, select

from app.api.errors import ApiError
from app.api.types import BIGINT_MAX
from app.core.time import business_date, utc_now
from app.infrastructure.database import read_transaction
from app.modules.auth.sessions import Identity
from app.modules.operations.models import SETUP_OPERATION
from app.modules.operations.service import (
    OperationOutcome,
    OperationResult,
    execute_operation,
)
from app.modules.setup.models import StoreSettings
from app.modules.setup.schemas import SetupInput, SetupResponse

# Reserved single-bigint namespace. All future product/initialization/CSV
# mutations that affect setup must acquire this before the store/product rows.
STORE_LOCK = 731003201


@dataclass(frozen=True)
class BusinessFacts:
    active_count: int
    initialized_count: int
    has_inventory: bool
    has_sales: bool


def business_facts(session: Session) -> BusinessFacts:
    """Temporary schema adapter: zero only for the known pre-business schema.

    Never treat a failed query or a missing table in a later schema as zero.
    Replace this adapter as the business tables are introduced.
    """
    revisions = (
        session.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
    )
    if revisions != ["0003_setup_operations"]:
        raise ApiError("SERVICE_UNAVAILABLE")
    absent = session.execute(
        text(
            "SELECT to_regclass('public.products') IS NULL "
            "AND to_regclass('public.inventories') IS NULL "
            "AND to_regclass('public.sales') IS NULL"
        )
    ).scalar_one()
    if absent is not True:
        raise ApiError("SERVICE_UNAVAILABLE")
    return BusinessFacts(0, 0, False, False)


def setup_response(row: StoreSettings, facts: BusinessFacts) -> SetupResponse:
    if not 0 <= facts.initialized_count <= facts.active_count:
        raise ApiError("SERVICE_UNAVAILABLE")
    status: Literal["unset", "in_progress", "completed"] = "unset"
    if row.start_date is not None:
        status = (
            "completed"
            if facts.active_count > 0 and facts.active_count == facts.initialized_count
            else "in_progress"
        )
    return SetupResponse(
        start_date=row.start_date,
        version=None if row.start_date is None else str(row.version),
        status=status,
        active_count=facts.active_count,
        initialized_count=facts.initialized_count,
        uninitialized_count=facts.active_count - facts.initialized_count,
        can_change_start_date=not (facts.has_inventory or facts.has_sales),
    )


def _settings(session: Session, *, lock: bool) -> StoreSettings:
    query = select(StoreSettings).where(col(StoreSettings.id) == 1)
    if lock:
        query = query.with_for_update()
    row = session.exec(query).one_or_none()
    if row is None:
        raise ApiError("SERVICE_UNAVAILABLE")
    return row


def lock_store(session: Session) -> StoreSettings:
    session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": STORE_LOCK})
    return _settings(session, lock=True)


def read_setup(engine: Engine) -> SetupResponse:
    try:
        with read_transaction(engine) as session:
            return setup_response(
                _settings(session, lock=False), business_facts(session)
            )
    except SQLAlchemyError:
        raise ApiError("SERVICE_UNAVAILABLE") from None


def validate_change(
    row: StoreSettings, facts: BusinessFacts, body: SetupInput, today: date
) -> None:
    current = None if row.start_date is None else str(row.version)
    if body.expected_version != current:
        raise ApiError("VERSION_CONFLICT")
    if facts.has_inventory or facts.has_sales:
        raise ApiError("INVALID_STATE")
    if body.start_date > today:
        raise ApiError("VALIDATION_ERROR")
    if row.version >= BIGINT_MAX:
        raise ApiError("SERVICE_UNAVAILABLE")


def update_setup(
    engine: Engine, identity: Identity, key: UUID, body: SetupInput
) -> OperationOutcome:
    def work(session: Session, _operation_id: int) -> OperationResult:
        row = lock_store(session)
        facts = business_facts(session)
        now = utc_now()
        validate_change(row, facts, body, business_date(now))
        row.start_date = body.start_date
        row.updated_at = now
        row.updated_by = identity.account_id
        row.version += 1
        session.flush()
        return OperationResult(200, setup_response(row, facts).model_dump(mode="json"))

    return execute_operation(
        engine,
        identity,
        key,
        operation_type=SETUP_OPERATION,
        target={"id": "1"},
        normalized_input={"start_date": body.start_date.isoformat()},
        expected_version=body.expected_version,
        work=work,
    )

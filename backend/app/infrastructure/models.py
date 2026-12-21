"""Shared metadata for SQLModel tables and Alembic."""

from sqlalchemy import MetaData
from sqlmodel import SQLModel

# Explicit names remain authoritative for composite and domain constraints.
SQLModel.metadata.naming_convention = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
}

metadata: MetaData = SQLModel.metadata


class DatabaseModel(SQLModel):
    """Base for mapped application tables using the shared metadata."""

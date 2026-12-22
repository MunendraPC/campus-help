import pytest

from app import db


@pytest.fixture
def conn():
    """A connection whose tables live in a throwaway schema, so real data is never touched."""
    with db.connect() as connection:
        connection.autocommit = True
        connection.execute("DROP SCHEMA IF EXISTS test CASCADE; CREATE SCHEMA test")
        connection.execute("SET search_path TO test")
        db.create_tables(connection)
        yield connection
        connection.execute("DROP SCHEMA test CASCADE")

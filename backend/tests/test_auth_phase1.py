import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect, text

from backend.app.database import run_auth_migrations
from backend.app.schemas.auth import AuthResponse, LoginRequest, SignUpRequest
from backend.app.security.passwords import hash_password, verify_password


def test_password_hashing_and_verification():
    pw = "StrongPass123!"
    hashed = hash_password(pw)
    assert hashed.startswith("scrypt$")
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPass123!", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password(pw, "invalid-hash-format") is False


def test_password_length_guards():
    with pytest.raises(ValueError):
        hash_password("")
    with pytest.raises(ValueError):
        hash_password("short")
    with pytest.raises(ValueError):
        hash_password("a" * 129)


def test_idempotent_auth_migration_preserves_existing_users(tmp_path):
    db_file = tmp_path / "legacy.db"
    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    with eng.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, token_hash VARCHAR(64) NOT NULL, created_at DATETIME NOT NULL)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO users (id, token_hash, created_at) VALUES ('u-1', 'hash-1', '2026-01-01 00:00:00')"
            )
        )

    run_auth_migrations(eng)
    run_auth_migrations(eng)  # Second run must be idempotent

    cols = {c["name"] for c in inspect(eng).get_columns("users")}
    assert {"email", "name", "password_hash"}.issubset(cols)
    indexes = {i["name"] for i in inspect(eng).get_indexes("users")}
    assert "ix_users_email" in indexes

    with eng.connect() as conn:
        row = conn.execute(text("SELECT id, token_hash, email FROM users WHERE id='u-1'")).fetchone()
        assert row == ("u-1", "hash-1", None)
    eng.dispose()


def test_auth_schemas_validation():
    req = SignUpRequest(
        name="  Aarav  ",
        email="Aarav@Example.com",
        password="Password123",
        city="Bengaluru",
        diet="veg",
        allergens=["Peanut"],
        budget=500,
    )
    assert req.name == "Aarav"
    assert req.email == "aarav@example.com"
    assert req.allergens == ["peanut"]

    with pytest.raises(ValidationError):
        SignUpRequest(
            name="Aarav",
            email="not-an-email",
            password="Password123",
            city="Bengaluru",
            diet="veg",
            budget=500,
        )

    login = LoginRequest(email="  Aarav@Example.com ", password="Password123")
    assert login.email == "aarav@example.com"

    resp = AuthResponse(token="tok", user_id="u1", email="aarav@example.com", name="Aarav")
    assert resp.user_id == "u1"

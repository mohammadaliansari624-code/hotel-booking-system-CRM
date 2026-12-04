from app.core.security import hash_password, verify_password, create_access_token, decode_access_token


def test_password_hash_round_trip():
    raw = "Strong-Test-Password-123!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert verify_password(raw, hashed)
    assert not verify_password("wrong-password", hashed)


def test_access_token_contains_subject():
    token = create_access_token("00000000-0000-0000-0000-000000000001")
    payload = decode_access_token(token)
    assert payload["sub"] == "00000000-0000-0000-0000-000000000001"

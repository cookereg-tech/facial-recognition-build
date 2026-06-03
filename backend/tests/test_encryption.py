from app.core.encryption import (
    decrypt_embedding,
    decrypt_str,
    encrypt_embedding,
    encrypt_str,
)


def test_string_roundtrip():
    blob = encrypt_str("sensitive@example.com")
    assert isinstance(blob, bytes)
    assert b"sensitive" not in blob  # ciphertext, not plaintext
    assert decrypt_str(blob) == "sensitive@example.com"


def test_embedding_roundtrip():
    vec = [0.01 * i for i in range(512)]
    blob = encrypt_embedding(vec, aad=b"customer-123")
    out = decrypt_embedding(blob, aad=b"customer-123")
    assert len(out) == 512
    assert all(abs(a - b) < 1e-6 for a, b in zip(vec, out, strict=False))


def test_aad_mismatch_fails():
    blob = encrypt_embedding([1.0, 2.0, 3.0], aad=b"owner-A")
    try:
        decrypt_embedding(blob, aad=b"owner-B")
    except Exception:
        return
    raise AssertionError("decryption with wrong AAD must fail")


def test_nonces_differ():
    a = encrypt_str("same")
    b = encrypt_str("same")
    assert a != b  # random nonce per call

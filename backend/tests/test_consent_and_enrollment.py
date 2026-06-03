"""Consent gating, enrolment, identification, and the 'embeddings never leave' guarantee."""

import io


def _make_consent(client, auth, sig="data:image/png;base64,SIGNATURE"):
    return client.post("/api/v1/consent", headers=auth, json={"signature": sig}).json()


def test_cannot_create_customer_without_consent(client, auth):
    resp = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "No Consent", "consent_id": "does-not-exist"},
    )
    assert resp.status_code == 400


def test_consent_cannot_be_reused(client, auth):
    consent = _make_consent(client, auth)
    first = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "First", "consent_id": consent["id"]},
    )
    assert first.status_code == 201
    second = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "Second", "consent_id": consent["id"]},
    )
    assert second.status_code == 409  # consent already bound


def test_full_enrollment_and_identify_flow(client, auth):
    consent = _make_consent(client, auth)
    cust = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "Jane Doe", "consent_id": consent["id"],
              "email": "jane@example.com"},
    ).json()

    # Enrol a photo (stub embedder derives a stable vector from the bytes).
    img = b"\xff\xd8\xff" + b"jane-face-bytes" * 50
    up = client.post(
        f"/api/v1/customers/{cust['id']}/photos", headers=auth,
        files={"files": ("jane.jpg", io.BytesIO(img), "image/jpeg")},
    )
    assert up.status_code == 200

    # Identify the SAME image → should be a high-confidence (Likely) match to Jane.
    res = client.post(
        "/api/v1/recognition/identify", headers=auth,
        files={"file": ("probe.jpg", io.BytesIO(img), "image/jpeg")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "likely"
    assert body["matched_customer_id"] == cust["id"]
    assert body["confidence_pct"] >= 90


def test_unknown_when_no_enrollment(client, auth):
    img = b"\xff\xd8\xff" + b"a-stranger" * 60
    res = client.post(
        "/api/v1/recognition/identify", headers=auth,
        files={"file": ("stranger.jpg", io.BytesIO(img), "image/jpeg")},
    ).json()
    # With an empty / non-matching index the best guess must not be trusted.
    assert res["status"] in {"unknown", "low_confidence"}
    if res["status"] == "low_confidence":
        assert "unreliable" in (res.get("warning") or "").lower()


def test_embeddings_never_exposed(client, auth):
    """No API surface may return a raw embedding/vector field."""
    consent = _make_consent(client, auth)
    cust = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "Secret Person", "consent_id": consent["id"]},
    ).json()
    img = b"\xff\xd8\xff" + b"probe-bytes" * 40
    client.post(
        f"/api/v1/customers/{cust['id']}/photos", headers=auth,
        files={"files": ("v.jpg", io.BytesIO(img), "image/jpeg")},
    )

    detail = client.get(f"/api/v1/customers/{cust['id']}", headers=auth).text.lower()
    for banned in ("embedding", "vector_encrypted", "vector"):
        assert banned not in detail

    res = client.post(
        "/api/v1/recognition/identify", headers=auth,
        files={"file": ("v.jpg", io.BytesIO(img), "image/jpeg")},
    ).text.lower()
    assert "embedding" not in res and "vector" not in res


def test_withdraw_consent_removes_from_recognition(client, auth):
    consent = _make_consent(client, auth)
    cust = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "Withdraw Me", "consent_id": consent["id"]},
    ).json()
    img = b"\xff\xd8\xff" + b"withdraw-face" * 40
    client.post(
        f"/api/v1/customers/{cust['id']}/photos", headers=auth,
        files={"files": ("w.jpg", io.BytesIO(img), "image/jpeg")},
    )
    # Confirm matchable first.
    before = client.post(
        "/api/v1/recognition/identify", headers=auth,
        files={"file": ("w.jpg", io.BytesIO(img), "image/jpeg")},
    ).json()
    assert before["matched_customer_id"] == cust["id"]

    wd = client.post(f"/api/v1/consent/{cust['id']}/withdraw", headers=auth, json={})
    assert wd.status_code == 200

    after = client.post(
        "/api/v1/recognition/identify", headers=auth,
        files={"file": ("w.jpg", io.BytesIO(img), "image/jpeg")},
    ).json()
    assert after["matched_customer_id"] != cust["id"]


def test_consent_signature_not_returned(client, auth):
    consent = _make_consent(client, auth, sig="data:image/png;base64,TOPSECRETSIG")
    assert "signature" not in consent
    assert "TOPSECRETSIG" not in str(consent)

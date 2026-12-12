from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _login(client):
    client.post("/api/auth/login", json={"login": "walseg01", "password": "walseg01"})


def test_ingest_good_segment(client):
    _login(client)
    raw = (ROOT / "fixtures" / "seed_seg_a.bin").read_bytes()
    files = {"file": ("seg.bin", raw, "application/octet-stream")}
    data = {"vol_key": "VOL-SHARD-02", "source_name": "pytest-good", "strict_crc": "true"}
    res = client.post("/api/ingest/upload", data=data, files=files)
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["outcome"]["good_pages"] == 2
    assert body["outcome"]["bad_pages"] == 0


def test_ingest_rejects_bad_crc(client):
    _login(client)
    raw = (ROOT / "fixtures" / "pages" / "page_crc_bad.bin").read_bytes()
    files = {"file": ("bad.bin", raw, "application/octet-stream")}
    data = {"vol_key": "VOL-SHARD-02", "source_name": "pytest-bad", "strict_crc": "true"}
    res = client.post("/api/ingest/upload", data=data, files=files)
    body = res.json()
    assert body["ok"] is True
    assert body["outcome"]["bad_pages"] == 1

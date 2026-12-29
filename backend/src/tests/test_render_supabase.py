"""Settings used when the backend runs on Render with Supabase storage."""

from types import SimpleNamespace

from services import rate_limit, s3_storage


def _request(headers, host="10.0.0.1"):
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


def test_client_ip_defaults_to_x_real_ip(monkeypatch):
    monkeypatch.delenv("CLIENT_IP_HEADER", raising=False)
    request = _request({"x-real-ip": "203.0.113.7"})
    assert rate_limit.client_ip(request) == "203.0.113.7"


def test_client_ip_uses_last_forwarded_for_entry(monkeypatch):
    monkeypatch.setenv("CLIENT_IP_HEADER", "X-Forwarded-For")
    request = _request({"x-forwarded-for": "1.2.3.4, 203.0.113.9"})
    assert rate_limit.client_ip(request) == "203.0.113.9"


def test_client_ip_falls_back_to_socket(monkeypatch):
    monkeypatch.setenv("CLIENT_IP_HEADER", "x-forwarded-for")
    assert rate_limit.client_ip(_request({})) == "10.0.0.1"


def test_s3_client_uses_custom_endpoint(monkeypatch):
    monkeypatch.setenv("S3_ENDPOINT_URL", "https://example.supabase.co/storage/v1/s3")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "key-id")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "secret")
    client = s3_storage._build_client("eu-central-1")
    assert client.meta.endpoint_url == "https://example.supabase.co/storage/v1/s3"
    assert client.meta.config.s3["addressing_style"] == "path"
    assert client.meta.config.signature_version == "s3v4"


def test_s3_client_without_endpoint_uses_aws(monkeypatch):
    monkeypatch.delenv("S3_ENDPOINT_URL", raising=False)
    client = s3_storage._build_client("eu-west-1")
    assert "amazonaws.com" in client.meta.endpoint_url

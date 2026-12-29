"""Settings used when the backend runs on Render with Supabase storage."""

from types import SimpleNamespace
from urllib.parse import urlparse

from services import rate_limit, s3_storage


def _request(headers, host="10.0.0.1"):
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


def test_client_ip_defaults_to_x_real_ip(monkeypatch):
    monkeypatch.delenv("CLIENT_IP_HEADER", raising=False)
    request = _request({"x-real-ip": "203.0.113.7"})
    assert rate_limit.client_ip(request) == "203.0.113.7"


def test_client_ip_uses_last_forwarded_for_entry_by_default(monkeypatch):
    monkeypatch.setenv("CLIENT_IP_HEADER", "X-Forwarded-For")
    monkeypatch.delenv("CLIENT_IP_FORWARDED_HOPS", raising=False)
    request = _request({"x-forwarded-for": "1.2.3.4, 203.0.113.9"})
    assert rate_limit.client_ip(request) == "203.0.113.9"


def test_client_ip_skips_trusted_proxy_hops(monkeypatch):
    monkeypatch.setenv("CLIENT_IP_HEADER", "x-forwarded-for")
    monkeypatch.setenv("CLIENT_IP_FORWARDED_HOPS", "2")
    request = _request({"x-forwarded-for": "198.51.100.1, 203.0.113.9, 10.1.1.1"})
    assert rate_limit.client_ip(request) == "203.0.113.9"


def test_client_ip_can_use_first_forwarded_for_entry(monkeypatch):
    monkeypatch.setenv("CLIENT_IP_HEADER", "x-forwarded-for")
    monkeypatch.setenv("CLIENT_IP_FORWARDED_HOPS", "0")
    request = _request({"x-forwarded-for": "198.51.100.1, 10.1.1.1, 10.2.2.2"})
    assert rate_limit.client_ip(request) == "198.51.100.1"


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
    host = urlparse(client.meta.endpoint_url).hostname or ""
    assert host.endswith(".amazonaws.com")

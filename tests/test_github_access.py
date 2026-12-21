"""GitHub allows 60 anonymous API requests an hour per internet address. Shared addresses (CI runners, mobile and
ISP networks) use them up, so a token may be supplied. It must go to the API only, never to a download host."""
import io
import time
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path

import pytest

from panelctl import fetch
from panelctl.fetch import FetchError, http_open

API_URL = "https://api.github.com/repos/shihabal3amri/DiPlay/releases?per_page=10"
FILE_URL = "https://github.com/shihabal3amri/DiPlay/releases/download/v1/SHA256SUMS.txt"
CDN_URL = "https://release-assets.githubusercontent.com/x/y"


class Network:
    """Stands in for the internet: records each request and answers from a list (bytes, or an error to raise)."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def open(self, request, timeout=None):
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return io.BytesIO(answer)


@pytest.fixture
def network(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)

    def install(*answers):
        net = Network(*answers)
        monkeypatch.setattr(fetch, "_guarded_opener", lambda: net)
        return net

    return install


def refusal(code, reason, **headers):
    message = Message()
    for name, value in headers.items():
        message[name.replace("_", "-")] = str(value)
    return urllib.error.HTTPError(API_URL, code, reason, message, None)


def auth(request):
    return request.get_header("Authorization")


@pytest.mark.parametrize("variable", ["GITHUB_TOKEN", "GH_TOKEN"])
def test_a_token_is_sent_to_the_github_api(network, monkeypatch, variable):
    monkeypatch.setenv(variable, "tok123")
    net = network(b"[]")
    assert http_open(API_URL) == b"[]"
    assert auth(net.requests[0]) == "Bearer tok123"


def test_without_a_token_nothing_is_sent(network):
    net = network(b"[]")
    http_open(API_URL)
    assert auth(net.requests[0]) is None


@pytest.mark.parametrize("url", [FILE_URL, CDN_URL])
def test_the_token_is_never_sent_to_a_download_host(network, monkeypatch, url):
    monkeypatch.setenv("GITHUB_TOKEN", "tok123")
    net = network(b"data")
    http_open(url)
    assert auth(net.requests[0]) is None


def test_the_token_does_not_follow_a_redirect(network, monkeypatch):
    real_opener = fetch._guarded_opener
    monkeypatch.setenv("GITHUB_TOKEN", "tok123")
    net = network(b"[]")
    http_open(API_URL)
    guard = next(h for h in real_opener().handlers if type(h).__name__ == "Guard")
    followed = guard.redirect_request(net.requests[0], None, 302, "Found", Message(), CDN_URL)
    assert auth(followed) is None


def test_the_rate_limit_is_explained(network):
    network(refusal(403, "rate limit exceeded", x_ratelimit_remaining=0, x_ratelimit_reset=int(time.time()) + 600))
    with pytest.raises(FetchError) as caught:
        http_open(API_URL)
    message = str(caught.value)
    assert "hourly limit" in message and "about 10 minutes" in message and "GITHUB_TOKEN" in message
    assert message.isascii()


def test_an_ordinary_403_is_not_called_a_rate_limit(network):
    network(refusal(403, "Forbidden", x_ratelimit_remaining=42))
    with pytest.raises(FetchError, match="download failed: HTTP Error 403: Forbidden"):
        http_open(API_URL)


def test_a_rejected_token_falls_back_to_no_token(network, monkeypatch):
    # An old token left in someone's environment must not break a download that works without one.
    monkeypatch.setenv("GITHUB_TOKEN", "expired")
    net = network(refusal(401, "Unauthorized"), b"[]")
    assert http_open(API_URL) == b"[]"
    assert [auth(r) for r in net.requests] == ["Bearer expired", None]


def test_the_weekly_release_check_is_given_a_token():
    workflow = (Path(__file__).parents[1] / ".github" / "workflows" / "canary.yml").read_text(encoding="utf-8")
    assert "GITHUB_TOKEN: ${{ github.token }}" in workflow
    assert "contents: read" in workflow

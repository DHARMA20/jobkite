"""The app on this computer answers its own pages and the extension, and nobody else."""
from __future__ import annotations

import pytest

from jobkite import server

PC = {"type": "http", "client": ("127.0.0.1", 50000)}


@pytest.mark.parametrize("host, ok", [
    ("localhost:8000", True), ("127.0.0.1:8000", True), ("[::1]:8000", True), ("localhost", True),
    ("evil.example:8000", False),            # a site that points its own name at 127.0.0.1 (DNS rebinding)
    ("localhost.evil.example:8000", False), ("127.0.0.1.evil.example", False), ("", False),
])
def test_only_a_local_address_signs_in_by_itself(host, ok):
    assert server._from_this_computer(PC, {"host": host}) is ok


def test_through_a_tunnel_nobody_is_signed_in():
    assert not server._from_this_computer(PC, {"host": "localhost:8000", "cf-connecting-ip": "203.0.113.5"})
    assert not server._from_this_computer({**PC, "client": ("203.0.113.5", 1)}, {"host": "localhost:8000"})


@pytest.mark.parametrize("headers, refused", [
    ({}, False),                                                                # curl, scripts
    ({"sec-fetch-site": "same-origin"}, False), ({"sec-fetch-site": "none"}, False),
    ({"sec-fetch-site": "cross-site"}, True),                                   # an <img> or a link on another site
    ({"origin": "http://localhost:8000"}, False), ({"origin": "http://127.0.0.1:8000"}, False),
    ({"origin": "chrome-extension://abcdefghijklmnop"}, False),
    ({"origin": "https://evil.example"}, True), ({"origin": "null"}, True),
    ({"origin": "http://localhost:3000"}, True),                                # another program's page on this computer
    ({"origin": "http://localhost.evil.example:8000"}, True),
])
def test_other_sites_get_nothing(headers, refused):
    assert server._from_another_site({"host": "localhost:8000", **headers}) is refused


def test_a_deployed_app_accepts_its_own_name():
    assert not server._from_another_site({"host": "jobs.example.com", "origin": "https://jobs.example.com"})
    assert server._from_another_site({"host": "jobs.example.com", "origin": "https://evil.example"})

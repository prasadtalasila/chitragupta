import pytest

from chitragupta.webapp import _guards as g

PORT = 8123
TOKEN = "t" * 43
GOOD_HOST = {"host": ["127.0.0.1:8123"]}


def test_header_map_lowercases_decodes_and_keeps_duplicates():
    raw = [(b"Host", b"127.0.0.1:8123"), (b"X-A", b"\xe9"), (b"x-a", b"2")]
    assert g.header_map(raw) == {"host": ["127.0.0.1:8123"], "x-a": ["\xe9", "2"]}


@pytest.mark.parametrize(
    "path, expected",
    [
        ("/api", True),
        ("/api/", True),
        ("/api/status", True),
        ("/apix", False),
        ("/", False),
        ("/index.html", False),
        ("//api/status", False),
    ],
)
def test_is_api(path, expected):
    assert g.is_api(path) is expected


@pytest.mark.parametrize("values", [["127.0.0.1:8123"], ["localhost:8123"]])
def test_host_allowed(values):
    assert g.check_host({"host": values}, PORT) is None


@pytest.mark.parametrize(
    "values", [["evil.example:8123"], ["127.0.0.1:9999"], ["127.0.0.1"], [], ["LOCALHOST:8123"]]
)
def test_host_refused(values):
    assert g.check_host({"host": values}, PORT).status == 403


def test_duplicate_host_is_a_bad_request():
    assert g.check_host({"host": ["127.0.0.1:8123"] * 2}, PORT).status == 400


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_method_allowed(method):
    assert g.check_method(method) is None


@pytest.mark.parametrize("method", ["PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"])
def test_method_refused(method):
    assert g.check_method(method).status == 405


@pytest.mark.parametrize(
    "method, origin",
    [("GET", None), ("GET", ["http://localhost:8123"]), ("POST", ["http://127.0.0.1:8123"])],
)
def test_origin_allowed(method, origin):
    headers = {} if origin is None else {"origin": origin}
    assert g.check_origin(method, headers, PORT) is None


@pytest.mark.parametrize(
    "method, origin",
    [
        ("POST", None),
        ("GET", ["http://evil.example"]),
        ("POST", ["null"]),
        ("GET", ["http://127.0.0.1:9999"]),
        ("GET", ["https://127.0.0.1:8123"]),
    ],
)
def test_origin_refused(method, origin):
    headers = {} if origin is None else {"origin": origin}
    assert g.check_origin(method, headers, PORT).status == 403


def test_duplicate_origin_is_a_bad_request():
    headers = {"origin": ["http://127.0.0.1:8123"] * 2}
    assert g.check_origin("GET", headers, PORT).status == 400


def test_token_allowed():
    assert g.check_token({"authorization": [f"Bearer {TOKEN}"]}, TOKEN) is None


@pytest.mark.parametrize(
    "values",
    [
        None,
        ["Bearer"],
        ["Bearer wrong"],
        [f"bearer {TOKEN}"],
        [f"Basic {TOKEN}"],
        [f"Bearer {TOKEN} "],
        ["Bearer \xe9"],
        [f"Bearer {TOKEN}\xe9"],
    ],
)
def test_token_refused(values):
    headers = {} if values is None else {"authorization": values}
    assert g.check_token(headers, TOKEN).status == 401


def test_duplicate_authorization_is_a_bad_request():
    headers = {"authorization": [f"Bearer {TOKEN}"] * 2}
    assert g.check_token(headers, TOKEN).status == 400


@pytest.mark.parametrize(
    "method, length, expected",
    [
        ("GET", None, None),
        ("POST", ["10"], None),
        ("POST", [str(g.MAX_BODY)], None),
        ("POST", [str(g.MAX_BODY + 1)], 413),
        ("POST", None, 411),
        ("POST", ["abc"], 400),
        ("POST", ["-1"], 400),
        ("POST", ["1", "1"], 400),
        ("POST", ["\xb2"], 400),
    ],
)
def test_body_size(method, length, expected):
    headers = {} if length is None else {"content-length": length}
    refusal = g.check_body_size(method, "/api/x", headers)
    assert (refusal and refusal.status) == expected


@pytest.mark.parametrize(
    "path, length, expected",
    [
        (g.UPLOAD, 209_715_200, None),
        (g.UPLOAD, 209_715_201, 413),
        (f"{g.UPLOAD}/", g.MAX_BODY + 1, 413),
        (f"/{g.UPLOAD}", g.MAX_BODY + 1, 413),
        (g.UPLOAD.upper(), g.MAX_BODY + 1, 413),
        (g.UPLOAD.removesuffix("/upload"), g.MAX_BODY + 1, 413),
        ("/api/confirm", g.MAX_BODY + 1, 413),
    ],
)
def test_the_wider_limit_is_the_upload_routes_alone(path, length, expected):
    refusal = g.check_body_size("POST", path, {"content-length": [str(length)]})
    assert (refusal and refusal.status) == expected


def test_only_an_upload_past_its_limit_is_refused_in_words():
    said = [
        g.check_body_size("POST", path, {"content-length": ["209715201"]}).said
        for path in (g.UPLOAD, "/api/x")
    ]
    assert said == [g.TOO_LARGE, ""]
    assert g.TOO_LARGE.startswith("The file is larger than 200 MB")


def test_a_large_upload_still_needs_the_token():
    headers = {**GOOD_HOST, "origin": ["http://127.0.0.1:8123"], "content-length": ["2000000"]}
    assert g.run_checks("POST", g.UPLOAD, headers, PORT, TOKEN).status == 401
    headers["authorization"] = [f"Bearer {TOKEN}"]
    assert g.run_checks("POST", g.UPLOAD, headers, PORT, TOKEN) is None


def test_static_get_needs_neither_token_nor_origin():
    assert g.run_checks("GET", "/index.html", GOOD_HOST, PORT, TOKEN) is None


def test_api_without_token_is_unauthorised():
    assert g.run_checks("GET", "/api/status", GOOD_HOST, PORT, TOKEN).status == 401


def test_host_runs_before_everything():
    headers = {"host": ["evil.example:8123"]}
    assert g.run_checks("PUT", "/index.html", headers, PORT, TOKEN).status == 403


def test_method_runs_before_the_token():
    assert g.run_checks("PUT", "/api/status", GOOD_HOST, PORT, TOKEN).status == 405


def test_origin_runs_before_the_token():
    headers = {**GOOD_HOST, "origin": ["http://evil.example"]}
    assert g.run_checks("GET", "/api/status", headers, PORT, TOKEN).status == 403


def test_a_complete_api_post_passes():
    headers = {
        **GOOD_HOST,
        "origin": ["http://127.0.0.1:8123"],
        "authorization": [f"Bearer {TOKEN}"],
        "content-length": ["2"],
    }
    assert g.run_checks("POST", "/api/status", headers, PORT, TOKEN) is None


def test_an_oversized_api_post_is_refused_after_auth():
    headers = {
        **GOOD_HOST,
        "origin": ["http://127.0.0.1:8123"],
        "authorization": [f"Bearer {TOKEN}"],
        "content-length": [str(g.MAX_BODY + 1)],
    }
    assert g.run_checks("POST", "/api/x", headers, PORT, TOKEN).status == 413


@pytest.mark.parametrize("encoding", [["chunked"], ["gzip, chunked"], ["identity"]])
def test_transfer_encoding_on_a_post_is_refused(encoding):
    headers = {"content-length": ["5"], "transfer-encoding": encoding}
    assert g.check_body_size("POST", g.UPLOAD, headers).status == 400


@pytest.mark.parametrize(
    "path", ["/.vite/manifest.json", "/.vite/", "/assets/.hidden", "/.env", "/a/.b/c.js"]
)
def test_a_hidden_path_is_refused_before_the_app(path):
    assert g.run_checks("GET", path, GOOD_HOST, PORT, TOKEN) == g.Refusal(404, "hidden path")


@pytest.mark.parametrize("path", ["/", "/index.html", "/assets/x.js", "/a.b/c", "/help/x.y.html"])
def test_a_visible_path_passes(path):
    assert g.run_checks("GET", path, GOOD_HOST, PORT, TOKEN) is None


def test_the_host_is_checked_before_the_hidden_path():
    assert g.run_checks("GET", "/.vite/", {"host": ["x:1"]}, PORT, TOKEN).status == 403

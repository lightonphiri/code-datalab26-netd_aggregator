"""Apache sites rendered from the country configuration (packaging P6b, NFR-15).
Run from the repository root: python3 -I tests/test_apache_sites.py

Zambia's configuration must render exactly the files in config/examples/zambia/apache/ (the live sites);
a configuration without a server section must render a single catch-all proxy with no Zambian values."""
import os
import pathlib
import sys
import tempfile

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harvester"))
from netd import config  # noqa: E402


def render_with(path):
    os.environ["NETD_COUNTRY"] = str(path)
    config.load.cache_clear()
    return {name: config.apache_site(name) for name in config.APACHE_SITES}


def check():
    sites = render_with(ROOT / "config" / "examples" / "zambia" / "country.yml")
    for name, text in sites.items():
        want = (ROOT / "config" / "examples" / "zambia" / "apache" / name).read_text(encoding="utf-8")
        assert text == want, f"{name}: rendering differs from config/examples/zambia/apache/{name}"
    data = yaml.safe_load((ROOT / "config" / "examples" / "zambia" / "country.yml").read_text(encoding="utf-8"))
    data.pop("server")                                    # a new installation without a server section
    data["portal"]["host"] = "etd.example.org"
    other = yaml.safe_dump(data)
    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False) as f:
        f.write(other)
    try:
        sites = render_with(f.name)
    finally:
        os.unlink(f.name)
    ssl = sites["netd-le-ssl.conf"]
    assert "ServerName etd.example.org" in ssl and "ServerAlias" not in ssl, ssl
    assert "ServerAdmin datalab@unza.zm" in ssl, ssl                      # contact.email when server.admin is absent
    assert "/etc/letsencrypt/live/etd.example.org/fullchain.pem" in ssl, ssl
    assert "ProxyPass /.well-known !" in ssl and "/ojs" not in ssl and "RedirectMatch" not in ssl, ssl
    assert "https://etd.example.org/$1" in sites["netd.conf"], sites["netd.conf"]
    assert "@" not in ssl.replace("datalab@unza.zm", ""), ssl
    print("apache sites: ok")


if __name__ == "__main__":
    check()

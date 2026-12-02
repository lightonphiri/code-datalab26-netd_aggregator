"""The installation's country configuration (config/country.yml; SRS NFR-15, SDD "Country configuration").

Read once, on first use. Set NETD_COUNTRY to read another file. A missing file or a missing required key stops
with a message naming the file and the key.

    python -m netd.config --env     # the deployment settings as shell assignments (deploy/site.env)
    python -m netd.config --apache netd-le-ssl.conf   # one Apache site from deploy/apache/*.template
"""
import os
import pathlib
import shlex
import sys
from functools import lru_cache
from zoneinfo import ZoneInfo

import yaml

REQUIRED = ("country.name", "country.adjective", "country.time_zone", "portal.name", "portal.wordmark", "portal.host",
            "regulator.name", "regulator.short_name", "regulator.url", "contact.email", "contact.reports_to",
            "mail.from", "mail.sender")
ROOT = pathlib.Path(__file__).resolve().parents[2]
APACHE_SITES = ("netd.conf", "netd-le-ssl.conf")


def path():
    return pathlib.Path(os.environ.get("NETD_COUNTRY") or pathlib.Path(__file__).resolve().parents[2] / "config" / "country.yml")


def _dig(data, key):
    for part in key.split("."):
        data = data.get(part) if isinstance(data, dict) else None
    return data


@lru_cache(maxsize=1)
def load():
    p = path()
    if not p.is_file():
        raise SystemExit(f"NETD: country configuration not found at {p} (copy one from config/examples/; manual chapter 7)")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    missing = [k for k in REQUIRED if _dig(data, k) in (None, "", [])]
    if missing:
        raise SystemExit(f"NETD: {p} lacks {', '.join(missing)}")
    try:
        ZoneInfo(_dig(data, "country.time_zone"))
    except Exception:
        raise SystemExit(f"NETD: {p}: country.time_zone {_dig(data, 'country.time_zone')!r} is not an IANA time zone name")
    return data


def get(key):
    return _dig(load(), key)


def host():
    return get("portal.host")


def base_url():
    return "https://" + host()


def portal_name():
    return get("portal.name")


def country_name():
    return get("country.name")


def time_zone():
    return get("country.time_zone")


def site_env():
    """Settings for the shell scripts in deploy/ (probe, alerts, off-server backup), one NAME=value per line."""
    values = {
        "NETD_HOST": host(),
        "NETD_BASE_URL": base_url(),
        "NETD_PORTAL_NAME": portal_name(),
        "NETD_CONTACT_EMAIL": get("contact.email"),
        "NETD_TIME_ZONE": time_zone(),
        "NETD_BACKUP_REMOTES": " ".join(get("backup.remotes") or []),
        "NETD_BACKUP_FOLDER": get("backup.folder") or "NETD backups",
    }
    head = f"# Written by deploy/deploy.sh from {path()}; do not edit (edit country.yml and deploy again).\n"
    return head + "".join(f"{k}={shlex.quote(str(v))}\n" for k, v in values.items())


def apache_site(name):
    """One Apache site for this installation: deploy/apache/NAME.template with the host name, the portal name and the
    optional server section of the configuration (admin, aliases, certificate, apache_rules); see SDD "Deployment"."""
    if name not in APACHE_SITES:
        raise SystemExit(f"NETD: unknown Apache site {name!r} (one of {', '.join(APACHE_SITES)})")
    server = get("server") or {}
    rules = ROOT / (server.get("apache_rules") or "deploy/apache/proxy-rules.conf")
    if not rules.is_file():
        raise SystemExit(f"NETD: {path()}: server.apache_rules: {rules} not found")
    rules_text = rules.read_text(encoding="utf-8")
    if not rules_text.endswith("\n"):
        rules_text += "\n"
    aliases = server.get("aliases") or []
    values = {"@HOST@": host(), "@PORTAL_NAME@": portal_name(), "@ADMIN@": server.get("admin") or get("contact.email"),
              "@CERTIFICATE@": server.get("certificate") or host(), "@ALIASES@": " ".join(aliases)}
    out = []
    for line in (ROOT / "deploy" / "apache" / f"{name}.template").read_text(encoding="utf-8").splitlines(keepends=True):
        if line.strip() == "@PROXY_RULES@":
            out.append(rules_text)
            continue
        if "@ALIASES@" in line and not aliases:
            continue
        for key, value in values.items():
            line = line.replace(key, str(value))
        out.append(line)
    return "".join(out)


if __name__ == "__main__":
    if sys.argv[1:] == ["--env"]:
        sys.stdout.write(site_env())
    elif len(sys.argv) == 3 and sys.argv[1] == "--apache":
        sys.stdout.write(apache_site(sys.argv[2]))
    else:
        sys.exit(__doc__)

"""Run the actual Suite Compose on an isolated Linux CI runner.

No external accounts or transports, no production volumes. A uniquely named
Compose project, private generated env files, real TLS and Chromium, persisted
data checked after recreating all three containers.
"""
from pathlib import Path
import base64
import hashlib
import json
import os
import secrets
import socket
import subprocess
import tempfile
import time

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from playwright.sync_api import expect, sync_playwright

from joint_console_email_msn import C, D, E, M, PASS, ROOT, login, render, request, reserve_listener

PORTS = {"console": 8090, "email": 8080, "msn": 8776}


def write_env(path, **values):
    # Generated values contain no newlines, and all secret files are outside the checkout.
    content = "".join(f"{key}={value}\n" for key, value in values.items())
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(content)


def ensure_free_ports():
    # Never stop an existing service or reuse a developer/production port.
    for port in PORTS.values():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))


def ready():
    deadline = time.monotonic() + 60
    with httpx.Client(trust_env=False, timeout=2) as h:
        while time.monotonic() < deadline:
            try:
                # Direct backends must be reachable but refuse untrusted callers.
                results = [
                    h.get(f"http://127.0.0.1:{port}/", headers={"Host": f"{name}.{D}"})
                    for name, port in PORTS.items()
                ]
                if all(r.status_code == 403 for r in results):
                    return
            except httpx.HTTPError:
                pass
            time.sleep(.5)
    raise RuntimeError("Three loopback backends did not become ready and fail closed")


def assert_loopback():
    # Host networking is intentional here: none of the actual applications may
    # listen on wildcard, IPv6 wildcard, or a public interface.
    lines = subprocess.check_output(["ss", "-H", "-ltn"], text=True).splitlines()
    for port in PORTS.values():
        addresses = [line.split()[3] for line in lines
                     if line.split()[3].rsplit(":", 1)[-1] == str(port)]
        assert addresses and set(addresses) == {f"127.0.0.1:{port}"}, (port, addresses)


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Run on a disposable GitHub Actions Linux runner, not a deployment host")
    ensure_free_ports()
    with tempfile.TemporaryDirectory(prefix="suite-docker-") as tmp, reserve_listener() as nl:
        d = Path(tmp)
        d.chmod(0o755)
        project = "suite-next-ci-" + secrets.token_hex(8)
        console_env, email_env, msn_env = [d / (name + ".env") for name in PORTS]
        proxy, ep, mp = (secrets.token_urlsafe(32) for _ in range(3))
        env = {**os.environ, "SUITE_CONSOLE_ENV": str(console_env),
               "SUITE_EMAIL_ENV": str(email_env), "SUITE_MSN_ENV": str(msn_env)}
        base = ["docker", "compose", "-f", str(ROOT / "deploy/compose.suite.yaml"), "-p", project]

        def compose(*args, capture=False, check=True, timeout=1200):
            return subprocess.run(base + list(args), cwd=ROOT, env=env, check=check,
                                  text=True, capture_output=capture, timeout=timeout)

        write_env(console_env, CONSOLE_DOMAIN=D, CONSOLE_PROXY_KEY=proxy, CONSOLE_DATA_DIR="/data")
        # Compose reads all env files while validating/building; no service will
        # start with these preliminary settings. Rewrite them before startup.
        write_env(email_env, DATA_DIR="/data", AI_MODE="off", WEB_PUSH_ENABLED="false")
        write_env(msn_env, SKYSKI_MSN_ADMIN_KEY=secrets.token_urlsafe(32))
        nginx = None
        try:
            compose("config", "--quiet")
            compose("build")
            provision = """
import json, os
from console import from_env
s = from_env()
assert os.getuid() == 10001
_, owner = s.provision("owner01", os.environ["CI_PASS"], "admin")
_, member = s.provision("member01", os.environ["CI_PASS"])
with s.db() as c:
    for name, order in (("email", 0), ("msn", 1)):
        host = name + "." + s.domain
        c.execute("INSERT INTO services VALUES(?,?,?,?,?)", (host, name, "Test", 1, order))
        c.execute("INSERT INTO grants SELECT id,? FROM users WHERE role='member'", (host,))
    users = {x["name"]: dict(x) for x in c.execute("SELECT u.id,u.name,i.subject FROM users u JOIN user_subjects i ON i.uid=u.id")}
print(json.dumps({"owner": owner[0], "member": member[0], "users": users}))
"""
            fixture = json.loads(compose("run", "--rm", "--no-deps", "-T", "-e", "CI_PASS="+PASS,
                                         "console", "python", "-c", provision, capture=True).stdout)
            owner_subject = fixture["users"]["owner01"]["subject"]
            member_subject = fixture["users"]["member01"]["subject"]
            write_env(email_env, DATA_DIR="/data", PUBLIC_URL=E, INBOX_MFA_MODE="sso",
                      SKYSKI_EMAIL_GATEWAY_KEY=ep,
                      SKYSKI_SSO_BINDINGS=json.dumps({owner_subject: 1, member_subject: 2}, separators=(",", ":")),
                      AI_MODE="off", WEB_PUSH_ENABLED="false", GMAIL_CLIENT_ID="", GMAIL_CLIENT_SECRET="",
                      OUTLOOK_CLIENT_ID="", OUTLOOK_CLIENT_SECRET="")
            write_env(msn_env, SKYSKI_MSN_GATEWAY_KEY=mp, SKYSKI_MSN_GATEWAY_HOST="msn."+D,
                      SKYSKI_MSN_ADMIN_SUBJECT=owner_subject)
            compose("run", "--rm", "--no-deps", "-T", "email", "python", "-c", """
import os, secrets
import app as mail
assert os.getuid() == 10001
mail.init()
with mail.db() as c:
    mail.add_user(c, "mail-owner", secrets.token_urlsafe(32), "admin")
    mail.add_user(c, "mail-member", secrets.token_urlsafe(32), "agent")
""")
            compose("up", "-d", "--no-build")
            ready()
            assert_loopback()
            for name in PORTS:
                compose("exec", "-T", name, "python", "-c", "import os; assert os.getuid()==10001")
            compose("exec", "-T", "msn", "python", "-c",
                    "import os; from pathlib import Path; assert not (Path('/state').stat().st_mode & 0o077); assert not os.access('/app',os.W_OK)")
            print("PASS: all three actual Compose images run non-root, direct access denied, loopback only", flush=True)

            np = nl.getsockname()[1]
            subprocess.run(["openssl", "req", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1",
                            "-subj", f"/CN=console.{D}", "-addext",
                            f"subjectAltName=DNS:console.{D},DNS:email.{D},DNS:msn.{D}",
                            "-keyout", str(d/"tls.key"), "-out", str(d/"tls.crt")],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            cert = x509.load_pem_x509_certificate((d/"tls.crt").read_bytes())
            spki = base64.b64encode(hashlib.sha256(cert.public_key().public_bytes(
                serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).digest()).decode()
            conf = d/"nginx.conf"
            cfg = render(D, proxy, str(d/"tls.crt"), str(d/"tls.key"),
                         {"email."+D: f"127.0.0.1:{PORTS['email']}",
                          "msn."+D: f"127.0.0.1:{PORTS['msn']}"}, PORTS["console"],
                         listen=f"127.0.0.1:{np} ssl", email_gateway_key=ep, msn_gateway_key=mp)
            conf.write_text(f"pid {d}/nginx.pid; error_log {d}/error.log; events {{ worker_connections 128; }} http {{ access_log off; {cfg} }}", encoding="utf-8")
            conf.chmod(0o600)
            nl.close()
            subprocess.run(["nginx", "-t", "-c", str(conf), "-p", str(d)], check=True)
            nginx = subprocess.Popen(["nginx", "-c", str(conf), "-p", str(d), "-g", "daemon off;"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(.5)
            assert nginx.poll() is None
            with sync_playwright() as p:
                browser = p.chromium.launch(args=["--no-sandbox", "--no-proxy-server",
                    f"--host-resolver-rules=MAP *.{D} 127.0.0.1:{np}",
                    f"--ignore-certificate-errors-spki-list={spki}"])
                def context():
                    ctx = browser.new_context()
                    ctx.route("**/*", lambda route: route.continue_()
                              if route.request.url.startswith((C+"/", E+"/", M+"/")) else route.abort())
                    return ctx
                ctx = context()
                owner = ctx.new_page()
                owner.goto(M)
                assert owner.url.startswith(C+"/enter?")
                login(owner, "owner01", fixture["owner"])
                owner.wait_for_url(M+"/", timeout=15000)
                expect(owner.locator("#workspace")).to_be_visible()
                status = request(owner, "/api/status")
                assert status["status"] == 200 and status["data"]["console"] == "gateway_authenticated"
                assert status["data"]["crosstalk"] == status["data"]["telegram"] == "not_connected"
                room = dict(key="suite-docker", name="Synthetic test room", chat=-100,
                            mode="public", enabled=True, replay_seconds=0, replay_limit=0)
                assert request(owner, "/api/room", room)["status"] == 200
                owner.goto(E)
                expect(owner.locator("#workspace")).to_be_visible()
                assert request(owner, "/api/me")["data"]["role"] == "admin"
                draft = request(owner, "/api/drafts", dict(recipient="test@example.invalid",
                               subject="Suite Docker", body="Synthetic persistence", reply=False))
                assert draft["status"] == 200, draft["status"]
                draft_id = draft["data"]["id"]
                stranger = context()
                member = stranger.new_page()
                member.goto(E)
                login(member, "member01", fixture["member"])
                member.wait_for_url(E+"/", timeout=15000)
                expect(member.locator("#workspace")).to_be_visible()
                assert request(member, "/api/me")["data"]["role"] == "agent"
                assert member.goto(M).status == 403
                assert request(member, "/api/status", headers={"X-Skyski-Subject": owner_subject,
                               "X-Skyski-MSN-Gateway": "forged"})["status"] == 403
                print("PASS: container-backed HTTPS MFA/SSO, independent MSN admin boundary", flush=True)

                # Recreating all three containers must preserve only their own named
                # volumes, including the central session, draft and independent MSN room.
                compose("up", "-d", "--force-recreate", "--no-build")
                ready()
                assert_loopback()
                owner.goto(E)
                expect(owner.locator("#workspace")).to_be_visible()
                assert request(owner, f"/api/drafts/{draft_id}")["data"]["body"] == "Synthetic persistence"
                owner.goto(M)
                expect(owner.locator("#workspace")).to_be_visible()
                rooms = request(owner, "/api/rooms")
                assert rooms["status"] == 200 and any(r["id"] == room["key"] for r in rooms["data"])
                compose("exec", "-T", "console", "python", "-c", """
from console import from_env
s = from_env()
with s.db() as db:
    db.execute("UPDATE services SET active=0 WHERE host=?", ("msn."+s.domain,))
""")
                revoked = request(owner, "/api/status")
                assert revoked["status"] in (401, 403) or revoked["type"] == "opaqueredirect"
                browser.close()
                print("PASS: session/draft/room persistence after all containers recreated, service revocation", flush=True)
        except BaseException:
            # Test data is synthetic. Limit diagnostics to status and bounded service logs.
            compose("ps", check=False, timeout=30)
            compose("logs", "--no-color", "--tail", "40", check=False, timeout=30)
            raise
        finally:
            if nginx is not None:
                nginx.terminate()
                nginx.wait(timeout=10)
            # Only this randomly named CI project and its generated volumes.
            compose("down", "-v", "--remove-orphans", timeout=120)


if __name__ == "__main__":
    main()

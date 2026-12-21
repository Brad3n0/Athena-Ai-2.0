"""Managed Windows NOCA browser runtime, isolated from Athena's model/venv.

Install once during Windows setup. Start only for a visible research session,
using a private loopback HTTPS service and a short-lived credential.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time

from .noca_browser import NocaBrowser, NocaConfig, NocaError

# Reviewed upstream API and source at this exact revision.
NOCA_REV = "ccf20b80fa8633a611d3690a40a612aca763dc09"
NOCA_REPO = "https://github.com/NVIDIA/NOCA.git"


def runtime_root():
    return Path(sys.prefix) / "athena-noca"


def installed():
    root = runtime_root()
    try:
        return ((root / "ready").read_text().strip() == NOCA_REV
                and (root / "source/controllers/browser_controller/main.py").is_file()
                and (root / "venv/Scripts/python.exe").is_file())
    except OSError:
        return False


def install(*, repair=False):
    """Failure does not change the main Athena environment or prevent startup."""
    if sys.platform != "win32" or installed():
        return
    root = runtime_root()
    root.mkdir(parents=True, exist_ok=True)
    failed = root / "install-failed"
    # Avoid repeatedly downloading dependencies on normal startup after a failed setup.
    if not repair and failed.exists() and time.time() - failed.stat().st_mtime < 86400:
        return
    source, venv = root / "source", root / "venv"
    print("Preparing NVIDIA NOCA browser controller (one-time setup)...", flush=True)
    try:
        source.mkdir(exist_ok=True)
        if not (source / ".git").exists():
            subprocess.run(["git", "init", "-q"], cwd=source, check=True, timeout=30)
        # Fetch only the audited revision; don't execute an unpinned moving branch.
        subprocess.run(["git", "fetch", "--depth", "1", NOCA_REPO, NOCA_REV],
                       cwd=source, check=True, timeout=180)
        subprocess.run(["git", "checkout", "--detach", "--force", "FETCH_HEAD"],
                       cwd=source, check=True, timeout=30)
        actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source,
                                         text=True, timeout=20).strip()
        if actual != NOCA_REV:
            raise NocaError("NOCA source revision did not match.")
        if not (venv / "Scripts/python.exe").exists():
            subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, timeout=120)
        python = venv / "Scripts/python.exe"
        # Browser dependencies only; no separate agent model, OpenShell, or desktop/terminal server.
        # Match upstream's Windows browser-use and controller versions.
        subprocess.run([str(python), "-m", "pip", "install",
                        "fastapi~=0.125.0", "starlette>=0.49.1", "pydantic~=2.11.7",
                        "uvicorn~=0.38.0", "httpx~=0.28.1", "browser-use==0.9.1",
                        "playwright==1.64.1", "markdownify>=0.11.0", "markdown>=3.5.1",
                        "Pillow==13.0.0", "aiofiles>=23.0.0", "beautifulsoup4~=4.13.5",
                        "lxml==6.1.3", "clean-text~=0.6.0"],
                       check=True, timeout=900)
        controllers = source / "controllers"
        env = dict(os.environ, PYTHONPATH=str(controllers))
        subprocess.run([str(python), "-c", "from main import app; assert app.title"],
                       cwd=controllers / "browser_controller", env=env, check=True, timeout=90)
        (root / "ready").write_text(NOCA_REV, encoding="utf-8")
        failed.unlink(missing_ok=True)
        print("NVIDIA NOCA browser controller is ready.", flush=True)
    except (OSError, subprocess.SubprocessError, NocaError):
        failed.touch()
        print("NOCA setup could not finish. Athena's recovery browser remains available. "
              "Run setup_windows.py --repair-noca to retry.", flush=True)


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


# Reserve the chosen ports for the lifetime of each managed lane. Without
# this, parallel startup could select a not-yet-bound peer's port.
_port_lock = threading.Lock()
_reserved_ports = set()


def reserve_ports():
    with _port_lock:
        ports = []
        # The OS has just checked availability; reservations prevent clashes
        # between Athena's concurrent managed browser/controller pairs.
        for _ in range(64):
            port = free_port()
            if port not in _reserved_ports and port not in ports:
                ports.append(port)
                if len(ports) == 2:
                    _reserved_ports.update(ports)
                    return tuple(ports)
        raise NocaError("Could not reserve dedicated NOCA browser ports.")


def release_ports(ports):
    with _port_lock:
        _reserved_ports.difference_update(ports)


def credentials(directory):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Athena local NOCA")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .sign(key, hashes.SHA256()))
    cert_path, key_path, token_path = (directory / name for name in ("local.pem", "local-key.pem", "token"))
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
    token = secrets.token_urlsafe(48)
    token_path.write_text(token, encoding="utf-8")
    return cert_path, key_path, token_path, token


class ManagedNoca(NocaBrowser):
    def __init__(self, config, process, directory, ports=()):
        self.process = process
        self.directory = directory
        self.ports = ports
        super().__init__(config)

    def close(self):
        try:
            # The Playwright owner already closes the disposable browser.
            # Do not wait on a controller attempting to close a dead CDP session.
            self.session_id = None
            self.client.close()
        finally:
            try:
                if self.process.poll() is None:
                    self.process.terminate()
                    try:
                        self.process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait(timeout=5)
            finally:
                try:
                    self.directory.cleanup()
                finally:
                    release_ports(self.ports)
                    self.ports=()


def start_managed():
    if not installed():
        return None
    # Never keep a controller loaded while Athena is idle.
    root = runtime_root()
    controllers = root / "source/controllers"
    directory = tempfile.TemporaryDirectory(prefix="athena-noca-")
    process = None
    controller = None
    ports = ()
    try:
        cert, key, token_path, token = credentials(Path(directory.name))
        port, cdp = ports = reserve_ports()
        config = NocaConfig(f"https://127.0.0.1:{port}", token, str(cert), cdp)
        config.check_port()
        # Keep unrelated Athena API keys and user-defined browser/LLM settings
        # out of the independent controller process.
        native_environment = {"PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR",
            "COMSPEC", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
            "APPDATA", "LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
            "PROGRAMDATA", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS", "PATHEXT"}
        env = {k: v for k, v in os.environ.items() if k.upper() in native_environment}
        env.update(PYTHONPATH=str(controllers), ANONYMIZED_TELEMETRY="false",
            BROWSER_USE_TELEMETRY="false",
            BROWSER_CDP_URL=f"http://127.0.0.1:{cdp}",
            BROWSER_DISABLE_SECURITY="false", BROWSER_BYPASS_CSP="false",
            BROWSER_USER_DATA_DIR=str(Path(directory.name) / "unused-profile"),
            BROWSER_DOWNLOADS_PATH=str(Path(directory.name) / "downloads"),
            NOCA_SERVICE_TLS_CERT_FILE=str(cert), NOCA_SERVICE_TLS_KEY_FILE=str(key),
            NOCA_SERVICE_TLS_CA_FILE=str(cert), NOCA_SERVICE_AUTH_TOKEN_FILE=str(token_path),
            NOCA_SERVICE_AUTH_PUBLIC_DOCS="false", MAX_SESSIONS="1",
            NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1",
        )
        # Upstream executable binds 0.0.0.0. Run its actual FastAPI application
        # via Uvicorn instead so the service is reachable only on loopback.
        process = subprocess.Popen([str(root / "venv/Scripts/python.exe"), "-m", "uvicorn", "main:app",
            "--host", "127.0.0.1", "--port", str(port), "--ssl-certfile", str(cert),
            "--ssl-keyfile", str(key), "--log-level", "warning", "--no-access-log"],
            cwd=controllers / "browser_controller", env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        controller = ManagedNoca(config, process, directory, ports)
        deadline = time.monotonic() + 18
        while process.poll() is None and time.monotonic() < deadline:
            try:
                controller.health()
                return controller
            except NocaError:
                time.sleep(.25)
        raise NocaError("Managed NOCA controller did not become ready.")
    except Exception:
        if controller:
            controller.close()
        else:
            try:
                if process and process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
            finally:
                try:
                    directory.cleanup()
                finally:
                    release_ports(ports)
        raise

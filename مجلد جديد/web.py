import argparse
import functools
import json
import ssl
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


def read_cert_metadata(cert_file: Path) -> dict:
    info: dict = {
        "name": cert_file.name,
        "exists": cert_file.is_file(),
        "size_bytes": cert_file.stat().st_size if cert_file.is_file() else 0,
    }
    try:
        decoded = ssl._ssl._test_decode_cert(str(cert_file))
        subject = {k: v for rdn in decoded.get("subject", ()) for k, v in rdn}
        issuer = {k: v for rdn in decoded.get("issuer", ()) for k, v in rdn}
        san = [f"{kind}: {val}" for kind, val in decoded.get("subjectAltName", ())]
        info.update(
            {
                "common_name": subject.get("commonName", "-"),
                "organization": subject.get("organizationName", "-"),
                "issuer": issuer.get("commonName", "-"),
                "serial_number": decoded.get("serialNumber", "-"),
                "not_before": decoded.get("notBefore", "-"),
                "not_after": decoded.get("notAfter", "-"),
                "san": san,
            }
        )
    except Exception:
        pass
    return info


class PortalRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, portal_config: dict, **kwargs):
        self.portal_config = portal_config
        super().__init__(*args, directory=str(portal_config["root_dir"]), **kwargs)

    def _is_blocked_path(self, req_path: str) -> bool:
        clean = unquote(urlsplit(req_path).path).lstrip("/")
        parts = [p for p in clean.split("/") if p]
        if any(p == "__pycache__" or p.startswith(".") for p in parts):
            return True
        target = (self.portal_config["root_dir"] / clean).resolve()
        key_path = self.portal_config["key_file"].resolve()
        return target == key_path or target.name.lower() == "key.pem"

    def do_HEAD(self) -> None:
        req_path = urlsplit(self.path).path
        if self._is_blocked_path(req_path):
            self.send_error(HTTPStatus.FORBIDDEN, "Access denied")
            return
        if req_path == "/" and (self.portal_config["root_dir"] / "we.html").is_file():
            self.path = "/we.html"
        super().do_HEAD()

    def do_GET(self) -> None:
        req_path = urlsplit(self.path).path
        if req_path == "/api/status":
            self._handle_status()
            return
        if self._is_blocked_path(req_path):
            self.send_error(HTTPStatus.FORBIDDEN, "Private key access is forbidden")
            return
        if req_path == "/" and (self.portal_config["root_dir"] / "we.html").is_file():
            self.path = "/we.html"
        super().do_GET()

    def _handle_status(self) -> None:
        cfg = self.portal_config
        root_dir: Path = cfg["root_dir"]
        key_file: Path = cfg["key_file"]
        cert_file: Path = cfg["cert_file"]

        tls_version = "TLS"
        if hasattr(self.connection, "version"):
            tls_version = self.connection.version() or "TLS"

        files = []
        for entry in sorted(root_dir.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_file():
                continue
            if entry.name.startswith(".") or entry.resolve() == key_file.resolve() or entry.name.lower() == "key.pem":
                continue
            files.append(
                {
                    "name": entry.name,
                    "size_bytes": entry.stat().st_size,
                    "is_html": entry.suffix.lower() in {".html", ".htm"},
                }
            )

        payload = {
            "status": "running",
            "protocol": "HTTPS",
            "tls_version": tls_version,
            "host": cfg["host"],
            "port": cfg["port"],
            "url": f"https://{cfg['host']}:{cfg['port']}/",
            "uptime_seconds": max(0, int(time.time() - cfg["started_at"])),
            "default_page": "we.html",
            "certificate": read_cert_metadata(cert_file),
            "private_key": {
                "name": key_file.name,
                "exists": key_file.is_file(),
                "size_bytes": key_file.stat().st_size if key_file.is_file() else 0,
                "protected": True,
                "status": "loaded",
            },
            "files": files,
        }

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a local HTTPS web server for files in this directory."
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--cert", default="cert.pem")
    parser.add_argument("--key", default="key.pem")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root_dir = Path(__file__).resolve().parent
    cert_file = Path(args.cert).resolve()
    key_file = Path(args.key).resolve()

    if not 1 <= args.port <= 65535:
        raise SystemExit("error: --port must be between 1 and 65535")
    if not cert_file.is_file():
        raise SystemExit(f"error: certificate file not found: {cert_file}")
    if not key_file.is_file():
        raise SystemExit(f"error: private key file not found: {key_file}")
    if cert_file.stat().st_size == 0:
        raise SystemExit(f"error: certificate file is empty: {cert_file}")
    if key_file.stat().st_size == 0:
        raise SystemExit(f"error: private key file is empty: {key_file}")

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    try:
        context.load_cert_chain(certfile=str(cert_file), keyfile=str(key_file))
    except (OSError, ssl.SSLError) as exc:
        raise SystemExit(
            "error: could not load the HTTPS certificate and private key. "
            "Use a valid PEM certificate and its matching PEM private key. "
            f"Details: {exc}"
        ) from exc

    portal_config = {
        "root_dir": root_dir,
        "host": args.host,
        "port": args.port,
        "cert_file": cert_file,
        "key_file": key_file,
        "started_at": time.time(),
    }
    handler = functools.partial(PortalRequestHandler, portal_config=portal_config)

    server = ThreadingHTTPServer(
        (args.host, args.port),
        handler,
    )
    server.socket = context.wrap_socket(server.socket, server_side=True)

    print(f"Serving HTTPS at https://{args.host}:{args.port}/")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
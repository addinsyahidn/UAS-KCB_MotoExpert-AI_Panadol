"""
Server Pengembangan Lokal MotoExpert AI (Windows / macOS / Linux)
=================================================================
Menjalankan frontend `public/index.html` dan backend `api/index.py` secara lokal
dengan perilaku yang sama persis seperti saat di-deploy ke Vercel.

Cara menjalankan:
  python dev_server.py
"""

from __future__ import annotations

import mimetypes
import socket
import threading
import webbrowser
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from api.index import handler as ApiHandler

ROOT_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = ROOT_DIR / "public"


class LocalDevHandler(ApiHandler):
    """Menyajikan file statis di public/ dan meneruskan /api/* ke Vercel handler."""

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            super().do_GET()
            return

        rel = "index.html" if parsed.path in {"/", ""} else parsed.path.lstrip("/")
        file_path = (PUBLIC_DIR / rel).resolve()
        if not str(file_path).startswith(str(PUBLIC_DIR.resolve())) or not file_path.is_file():
            file_path = PUBLIC_DIR / "index.html"

        raw = file_path.read_bytes()
        ctype, _ = mimetypes.guess_type(str(file_path))
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def cari_port_tersedia(port_awal: int = 8765) -> int:
    for port in range(port_awal, port_awal + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return 0


def main() -> None:
    port = cari_port_tersedia(8765)
    server = ThreadingHTTPServer(("127.0.0.1", port), LocalDevHandler)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"

    print("=" * 68)
    print("  MotoExpert AI — Local Dev Server (Vercel + Supabase Ready)")
    print("=" * 68)
    print(f"  Aplikasi berjalan di : {url}")
    print("  Tekan Ctrl+C untuk menghentikan server.")
    print("=" * 68)

    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

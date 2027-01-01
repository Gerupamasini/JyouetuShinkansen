#!/usr/bin/env python3
"""サイトを組み立てて、この PC で開けるようにします。

使い方:
    python3 tools/serve.py               組み立てて http://localhost:8000/ で開けるようにする
    python3 tools/serve.py --lan         同じ Wi-Fi のスマホなどからも開けるようにする
    python3 tools/serve.py --no-build    前に組み立てたものをそのまま使う

`python3 -m http.server` との違い: ファイルの種類を Windows の設定に頼らずに決めます（設定によっては .js が
ただの文字として送られ、画面が動きません）。また、ブラウザに古いファイルを使わせません。
"""

from __future__ import annotations

import argparse
import functools
import http.server
import socket
import sys
from pathlib import Path

import build_site

TYPES = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
    ".json": "application/json", ".glb": "model/gltf-binary", ".webp": "image/webp", ".png": "image/png",
    ".jpg": "image/jpeg", ".hdr": "application/octet-stream", ".bin": "application/octet-stream", ".gz": "application/gzip",
}


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, **TYPES}

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_request(self, code="-", size="-"):
        if str(getattr(code, "value", code))[0] in "45":           # 失敗だけを出す
            super().log_request(code, size)


def address() -> str:
    """この PC の、同じネットワークの中での IP アドレス（何も送らない）"""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "この PC の IP アドレス"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=build_site.ROOT / "_site", help="組み立てる場所（既存の中身は消します）")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--lan", action="store_true", help="同じネットワークのほかの機器からも開けるようにする")
    ap.add_argument("--no-build", action="store_true", help="組み立てずに、前のものを使う")
    args = ap.parse_args()

    out = args.out.resolve()
    if not args.no_build:
        print("組み立てています…", flush=True)
        build_site.build(out)
    elif not (out / "index.html").exists():
        raise SystemExit(f"{out} がありません。--no-build を外してください")
    with http.server.ThreadingHTTPServer(("0.0.0.0" if args.lan else "127.0.0.1", args.port), functools.partial(Handler, directory=str(out))) as srv:
        print(f"http://localhost:{args.port}/ を開いてください（止めるときは Ctrl+C）", flush=True)
        if args.lan:
            print(f"ほかの機器からは http://{address()}:{args.port}/", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Exercise proxy routing with a fixed proxy and two fixtures on loopback."""

import argparse
import importlib.util
import io
import sys
import wave
from collections import Counter
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch

import requests
from yt_dlp import YoutubeDL


LOOPBACK = "127.0.0.1"
TIMEOUT = 5
PROBE_PATH = "/probe.bin"
MEDIA_PATH = "/sample.wav"


def sample_audio():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        audio.writeframes(bytes(16000))
    return buffer.getvalue()


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def serve_bytes(self, content_type, body):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # The wrapper's speed probe closes the response after reading a sample.
            pass


@contextmanager
def local_server(handler):
    with ThreadingHTTPServer((LOOPBACK, 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def probe_with_wrapper(wrapper_file, origin_url, proxy_port):
    spec = importlib.util.spec_from_file_location("local_proxy_wrapper", wrapper_file)
    wrapper = importlib.util.module_from_spec(spec)
    with patch.object(sys, "path", [str(wrapper_file.parent), *sys.path]):
        spec.loader.exec_module(wrapper)

    candidate = {"host": LOOPBACK, "port": proxy_port, "country": "Local"}
    provider = SimpleNamespace(fetch_proxies=lambda: [candidate])
    with requests.Session() as session:
        session.trust_env = False
        local_requests = SimpleNamespace(get=session.get, RequestException=requests.RequestException)
        with patch.object(wrapper, "SPEEDTEST_URL", origin_url + PROBE_PATH):
            with patch.object(wrapper, "requests", local_requests):
                results = wrapper.get_best_proxies([provider], max_workers=1)

    if len(results) != 1:
        raise RuntimeError("The wrapper did not select the loopback proxy.")
    proxy_url = wrapper.construct_proxy_string(results[0])
    if proxy_url != f"http://{LOOPBACK}:{proxy_port}":
        raise RuntimeError("The wrapper returned an unexpected proxy address.")
    return proxy_url


def run_local_test(wrapper_file):
    media = sample_audio()
    fixtures = {MEDIA_PATH: ("audio/wav", media), PROBE_PATH: ("application/octet-stream", bytes(5 * 1024**2))}
    routed = Counter()

    class Origin(FixtureHandler):
        def do_GET(self):
            if self.path not in fixtures:
                self.send_error(404)
                return
            self.serve_bytes(*fixtures[self.path])

    with local_server(Origin) as origin_port:
        origin_url = f"http://{LOOPBACK}:{origin_port}"
        allowed = {origin_url + path: path for path in fixtures}

        class Proxy(FixtureHandler):
            def do_GET(self):
                path = allowed.get(self.path)
                if path is None:
                    self.send_error(403, "Only the built-in loopback fixtures are supported")
                    return
                origin = HTTPConnection(LOOPBACK, origin_port, timeout=TIMEOUT)
                try:
                    origin.request("GET", path)
                    response = origin.getresponse()
                    if response.status != 200:
                        self.send_error(502)
                        return
                    content_type = response.getheader("Content-Type")
                    body = response.read()
                finally:
                    origin.close()
                routed[path] += 1
                self.serve_bytes(content_type, body)

        with local_server(Proxy) as proxy_port:
            proxy_url = f"http://{LOOPBACK}:{proxy_port}"
            if wrapper_file is not None:
                proxy_url = probe_with_wrapper(wrapper_file, origin_url, proxy_port)
                if routed[PROBE_PATH] != 1:
                    raise RuntimeError("The wrapper's probe did not reach the loopback proxy.")
                print("PASS: yt-dlp-proxy probed and selected the loopback proxy.")
            with YoutubeDL({"proxy": proxy_url, "socket_timeout": TIMEOUT, "quiet": True}) as downloader:
                with downloader.urlopen(origin_url + MEDIA_PATH) as response:
                    downloaded = response.read(len(media) + 1)
            if routed[MEDIA_PATH] != 1 or downloaded != media:
                raise RuntimeError("yt-dlp did not receive the expected media through the loopback proxy.")
            print(f"PASS: yt-dlp received the loopback audio fixture through the proxy ({len(media):,} bytes).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wrapper-file", type=Path, help="Path to main.py in a trusted local yt-dlp-proxy checkout")
    args = parser.parse_args()
    if args.wrapper_file is None:
        print("Running the yt-dlp routing check. Pass --wrapper-file to exercise the wrapper's local probe too.")
    elif args.wrapper_file.suffix.lower() != ".py" or not args.wrapper_file.is_file():
        parser.error("--wrapper-file must point to an existing Python source file")
    try:
        run_local_test(args.wrapper_file.resolve() if args.wrapper_file is not None else None)
    except Exception as error:
        parser.exit(1, f"FAIL: {error}\n")


if __name__ == "__main__":
    main()

"""Opt-in live check: synthetic videos only; deletes exactly the assets it creates.

Run from the repository root: python tests/verify_partnership_formats.py
Requires configured Cloudinary credentials and FFmpeg/FFprobe. Never edits published media.
"""

import json
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

import cloudinary
import cloudinary.uploader
import requests
from django.conf import settings
from django.test import RequestFactory

from apps.core.views import creator_partnership_upload_signature


class TestEditor:
    pk = -123456
    is_authenticated = True
    is_active = True
    is_staff = True

    def has_perm(self, permission):
        return True


def run(command):
    result = subprocess.run(command, capture_output=True, timeout=90)
    if result.returncode:
        raise RuntimeError("Fixture generation or playback probing failed: " + result.stderr.decode(errors="replace")[-600:])
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", action="append", help="Run only a named format/case (repeatable).")
    parser.add_argument("--retry-chunks", action="store_true", help="Resend each chunk to simulate lost acknowledgements.")
    args = parser.parse_args()
    if not all((settings.CLOUDINARY_CLOUD_NAME, settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET)):
        raise SystemExit("Cloudinary credentials must be configured for this opt-in check.")
    cloudinary.config(cloud_name=settings.CLOUDINARY_CLOUD_NAME, api_key=settings.CLOUDINARY_API_KEY,
                      api_secret=settings.CLOUDINARY_API_SECRET, secure=True)
    # Include upload-only containers, non-H.264 codecs, HEVC phone footage, and a silent video.
    profiles = {
        "mp4": ["-c:v", "libx264", "-c:a", "aac"],
        "mov": ["-c:v", "libx265", "-tag:v", "hvc1", "-c:a", "aac"],
        "webm": ["-c:v", "libvpx-vp9", "-c:a", "libopus"],
        "mkv": ["-c:v", "ffv1", "-c:a", "pcm_s16le"],
        "avi": ["-c:v", "mpeg4", "-c:a", "mp3"],
        "wmv": ["-c:v", "wmv2", "-c:a", "wmav2"],
        "flv": ["-c:v", "flv", "-c:a", "mp3", "-ar", "44100"],
        "mpeg": ["-c:v", "mpeg2video", "-c:a", "mp2", "-f", "mpeg"],
        "ts": ["-c:v", "libx264", "-c:a", "aac", "-f", "mpegts"],
        "mxf": ["-c:v", "mpeg2video", "-pix_fmt", "yuv422p", "-b:v", "50000k", "-c:a", "pcm_s16le", "-ar", "48000"],
        "ogv": ["-c:v", "libtheora", "-c:a", "libvorbis"],
        "3gp": ["-c:v", "mpeg4", "-c:a", "aac", "-ar", "16000", "-ac", "1"],
        "silent.mp4": ["-c:v", "libx264", "-an"],
        "chunked.avi": ["-c:v", "rawvideo", "-pix_fmt", "bgr24", "-c:a", "pcm_s16le"],
    }
    if args.format:
        if any(item not in profiles for item in args.format):
            parser.error("Unknown format/case")
        profiles = {item: profiles[item] for item in args.format}
    failures = []
    with tempfile.TemporaryDirectory(prefix="partnership-formats-", dir=Path.cwd() / "tmp") as folder:
        root = Path(folder)
        for extension, codecs in profiles.items():
            created_ids = []
            try:
                filename = "fixture." + extension
                source = root / filename
                # MXF requires a standard broadcast frame size/rate.
                size = "720x576" if extension == "mxf" else "320x240" if extension == "chunked.avi" else "160x120"
                duration = "1.08" if extension == "chunked.avi" else "0.4"
                run([settings.FFMPEG_BINARY, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                     f"testsrc2=size={size}:rate=25", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                     "-t", duration, "-threads", "1", *codecs, str(source)])
                total = source.stat().st_size
                for recovery in range(2):
                    request = RequestFactory().post("/admin/creator-partnerships/upload-signature/",
                        json.dumps({"filename": filename, "size": total}), content_type="application/json")
                    request.user = TestEditor()
                    response = creator_partnership_upload_signature(request)
                    if response.status_code != 200:
                        raise RuntimeError(f"Signer returned HTTP {response.status_code}")
                    configuration = json.loads(response.content)
                    public_id = configuration["params"]["public_id"]
                    assert public_id not in created_ids, "Recovery must use a fresh upload identity"
                    created_ids.append(public_id)
                    with source.open("rb") as video:
                        for start in range(0, total, configuration["chunk_bytes"]):
                            chunk = video.read(configuration["chunk_bytes"])
                            for attempt in range(2 if args.retry_chunks and recovery == 0 else 1):
                                uploaded = requests.post(configuration["upload_url"],
                                    data={**configuration["params"], "signature": configuration["signature"], "api_key": configuration["api_key"]},
                                    files={"file": (filename, chunk, "application/octet-stream")},
                                    headers={"X-Unique-Upload-Id": public_id.split("/")[-1], "Content-Range": f"bytes {start}-{start+len(chunk)-1}/{total}"},
                                    timeout=(120, 180))
                                result = uploaded.json()
                                if args.retry_chunks:
                                    print(json.dumps({"recovery": recovery, "chunk_start": start, "attempt": attempt + 1,
                                        "http": uploaded.status_code, "done": result.get("done"), "bytes": result.get("bytes"),
                                        "expected_bytes": total, "existing": result.get("existing")}), flush=True)
                                if uploaded.status_code != 200:
                                    raise RuntimeError(f"Upload HTTP {uploaded.status_code}: {result.get('error', {}).get('message', 'unknown')}")
                    if result.get("done") is False and recovery == 0:
                        print("Recovering a lost final acknowledgement with a fresh upload, as the browser does.", flush=True)
                        continue
                    break
                assert result.get("done") is not False, "Final response is incomplete"
                assert result["public_id"] == public_id, "Response refers to a different asset"
                assert result["bytes"] == total, f"Byte count mismatch: {result['bytes']} != {total}"
                assert result["resource_type"] == "video" and result["width"] > 0, "Response has no video stream"
                rendition = next(item for item in result["eager"] if item.get("format") == "mp4" and item.get("secure_url"))
                delivered = requests.get(rendition["secure_url"], timeout=(20, 90))
                delivered.raise_for_status()
                playback = root / "playback.mp4"
                playback.write_bytes(delivered.content)
                streams = json.loads(run([settings.FFPROBE_BINARY, "-v", "error", "-show_streams", "-of", "json", str(playback)]))["streams"]
                assert next(stream for stream in streams if stream["codec_type"] == "video")["codec_name"] == "h264"
                audio = [stream for stream in streams if stream["codec_type"] == "audio"]
                assert extension == "silent.mp4" or (audio and audio[0]["codec_name"] == "aac")
                print(f"PASS {extension}: signed upload, MP4 delivery, H.264/AAC playback", flush=True)
            except Exception as error:
                failures.append(extension)
                # Errors report format/provider diagnostics, never configuration or credentials.
                print(f"FAIL {extension}: {type(error).__name__}: {str(error)[:450]}", flush=True)
            finally:
                for public_id in created_ids:
                    try:
                        removed = cloudinary.uploader.destroy(public_id, resource_type="video", invalidate=True, timeout=30)
                        if removed.get("result") not in {"ok", "not found"}:
                            raise RuntimeError("Cleanup not acknowledged")
                    except Exception:
                        failures.append(extension + " cleanup")
                        print(f"FAIL cleanup for test asset {public_id}", flush=True)
        print(f"Live formats checked: {len(profiles)}; failures: {len(failures)}", flush=True)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())

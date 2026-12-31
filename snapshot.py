"""Return one new JPEG per request, with no frame cache or recording."""
import hmac
from itertools import count
import os
import subprocess
import sys
import threading
import time

from waitress import serve


SNAPSHOT = f"/{os.environ['SNAPSHOT_KEY']}/snapshot.jpg"
STREAM = f"rtmp://127.0.0.1:1935/{os.environ['MTX_PATH']}"
DECODERS = threading.BoundedSemaphore(2)
REQUEST_IDS = count(1)


def log_event(message):
    # One unbuffered write per line. Never include request paths or FFmpeg arguments.
    timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    sys.stdout.write(f"{timestamp} {message}\n")


def capture():
    # Connect at request time. Discard audio and decode just the next keyframe.
    command = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-rtmp_live", "live",
        "-probesize", "32768", "-analyzeduration", "100000", "-skip_frame", "nokey",
        "-threads", "1", "-i", STREAM, "-map", "0:v:0", "-frames:v", "1",
        "-threads", "1", "-c:v", "mjpeg", "-q:v", "2", "-f", "image2pipe", "pipe:1",
    ]
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=6, check=True)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        return None
    data = result.stdout
    return data if data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9") else None


def app(environ, start_response):
    def respond(status, data, mime="text/plain", extra=()):
        start_response(status, [("Content-Type", mime), ("Content-Length", str(len(data))),
                                ("Cache-Control", "no-store"), *extra])
        return [data]

    path = environ["PATH_INFO"]
    if environ["REQUEST_METHOD"] != "GET":
        return respond("405 Method Not Allowed", b"GET only\n", extra=[("Allow", "GET")])
    if path == "/healthz":
        return respond("200 OK", b"Receiver running\n")
    if not path.isascii() or not hmac.compare_digest(path, SNAPSHOT):
        if path.endswith("/snapshot.jpg"):
            log_event("JPEG request rejected status=404")
        return respond("404 Not Found", b"Not found\n")

    request_id = next(REQUEST_IDS)
    started = time.monotonic()
    log_event(f"JPEG requested id={request_id}")
    if not DECODERS.acquire(blocking=False):
        log_event(f"JPEG unavailable id={request_id} status=503 reason=busy")
        return respond("503 Service Unavailable", b"Busy\n", extra=[("Retry-After", "1")])
    try:
        image = capture()
    finally:
        DECODERS.release()
    elapsed_ms = round((time.monotonic() - started) * 1000)
    if not image:
        log_event(f"JPEG unavailable id={request_id} status=503 reason=no_frame elapsed_ms={elapsed_ms}")
        return respond("503 Service Unavailable", b"No live frame. Check the RTMP publisher.\n",
                       extra=[("Retry-After", "2")])
    log_event(f"JPEG ready id={request_id} status=200 bytes={len(image)} elapsed_ms={elapsed_ms}")
    return respond("200 OK", image, "image/jpeg")


if __name__ == "__main__":
    serve(app, host="0.0.0.0", port=8080, threads=4, connection_limit=24,
          channel_timeout=10, max_request_body_size=1024, max_request_header_size=8192)

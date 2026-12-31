# Streamfeed

Get a fresh JPEG from a live RTMP stream on your private network. Point a camera or encoder at Streamfeed, then open a URL whenever you need a photo.

Streamfeed accepts one publisher at a time. MediaMTX keeps the stream in memory. Each snapshot request starts FFmpeg to extract the next video keyframe at the stream's resolution. Streamfeed discards audio and saves no video or photos. If you want to keep a photo, save it on the device that requested it.

## Capture a photo

Use the URLs in `private/connections.txt` after [setting up the receiver](#deploy-with-portainer).

1. Paste the **RTMP publish URL** into your camera or encoder and start streaming. If it asks for two fields, use `rtmp://HOST:1935/live` as the server and the publish key as the stream key.
2. Open the **JPEG snapshot URL** in a browser. Refresh for a new photo, or save the image to keep a copy.
3. Stop the publisher when you're done. While the stream is offline, snapshot requests return HTTP 503 so you can tell when a fresh image is unavailable.

Any HTTP client can request a photo. For example, set `SNAPSHOT_URL` to the private JPEG URL in your environment, then run the following command.

```sh
curl --fail --show-error --output photo.jpg "$SNAPSHOT_URL"
```

A 1080p stream yields a 1920 × 1080 JPEG. With a two-second keyframe interval, a request may wait about two seconds for the next frame.

## Deploy with Portainer

The [Portainer stack](portainer-stack.yml) runs on Docker Standalone. The publisher sends RTMP directly to the Docker host on TCP port 1935. Clients request photos over HTTPS through Traefik.

- Point an internal DNS name at the Docker host's LAN address. Both the publisher and the clients must be able to resolve it.
- The stack expects an external Docker network named `traefik_proxy`, a Traefik entrypoint named `websecure` and a TLS certificate resolver named `cloudflare`. Adjust the stack if your names differ.
- **Keep RTMP on a trusted network.** The stream and publish key travel unencrypted. Keep the RTMP port closed to the internet.

### 1. Generate private settings

On a trusted computer with Python 3, replace the example hostname, Docker host IPv4 address and permitted client network with your own values.

```sh
git clone https://github.com/DoIRun/streamfeed.git
cd streamfeed
python configure.py camera.example.net 192.168.1.10 192.168.1.0/24
```

The helper creates two local files. Keep both private.

| File | Use |
| --- | --- |
| `private/portainer.env` | Load these settings in Portainer. They include separate publish and snapshot keys. |
| `private/connections.txt` | Copy the publish URL to the encoder and the snapshot URL to clients. Each URL grants access to its corresponding operation. |

Use `--port 1936` to choose a different RTMP port. The helper refuses to overwrite an existing directory. To rotate keys, generate settings in a new private location, reload the stack variables and update both URLs.

### 2. Deploy the stack

In Portainer, choose **Stacks → Add stack → Repository** and enter these settings.

| Setting | Value |
| --- | --- |
| Name | `streamfeed` |
| Repository URL | `https://github.com/DoIRun/streamfeed.git` |
| Git authentication | Off |
| Repository reference | `refs/heads/main` |
| Compose path | `portainer-stack.yml` |

Under **Environment variables**, load `private/portainer.env` and deploy the stack. The stack pulls `ghcr.io/doirun/streamfeed:main`. To pin a build, set `STREAMFEED_TAG` to `sha-<full Git commit>` and redeploy.

### 3. Check the receiver

Open the **Receiver health URL** from `private/connections.txt`. You should see `Receiver running` even before you start streaming. Then [capture a photo](#capture-a-photo).

| Request or response | What to expect |
| --- | --- |
| `GET /healthz` | Checks the receiver independently of the publisher. |
| `GET /SNAPSHOT_KEY/snapshot.jpg` | Returns one JPEG with `Cache-Control: no-store`. |
| HTTP 403 | Check the client IP address seen by Traefik against `STREAMFEED_LAN`. |
| HTTP 404 | Check the path and snapshot key. The publish key cannot read photos. |
| HTTP 503 | Check that the stream is live and sends a usable keyframe within six seconds. If two requests are already decoding frames, retry after the delay in `Retry-After`. |

If the publisher cannot connect, check DNS, network isolation and the Docker host's firewall. The stack disables Traefik access logs for this router. Browser history and client logs can still contain private URLs.

## View activity

In Portainer, open **Containers**, select the Streamfeed container and choose **Logs**. Times are in UTC. Stream events come from the RTMP publisher, so you can see when it connects and disconnects even if nobody requests a photo.

```text
2026-06-01T12:00:00Z Stream started
2026-06-01T12:00:05Z JPEG requested id=1
2026-06-01T12:00:06Z JPEG ready id=1 status=200 bytes=184320 elapsed_ms=897
2026-06-01T12:01:00Z Stream stopped
```

Match each request to its result by ID. A 503 includes `reason=no_frame` or `reason=busy`. A rejected snapshot URL produces a 404 entry. These events omit URLs, keys and image data. Health checks stay silent.

## Test locally

Run `python tests/smoke.py` with Python 3.11 or newer and Docker Compose v2. The test builds the image, publishes a synthetic H.264 stream with silent AAC, checks that two JPEGs differ, verifies key isolation and checks offline responses before and after streaming. It also checks stream and snapshot events and verifies that neither key appears in the logs. It removes the test stack when finished.

For manual testing, set distinct `PUBLISH_KEY` and `SNAPSHOT_KEY` values and run `docker compose up --build`. Each key must contain 16–64 letters, digits, hyphens or underscores. The [development stack](compose.yaml) listens on loopback by default, with RTMP on port 1935 and HTTP on port 8787.

GitHub Actions runs the smoke test before publishing Linux AMD64 and ARM64 images for pushes to `main`.

## License

Streamfeed's own code is available under the [MIT License](LICENSE). The image also includes [MediaMTX](third_party/mediamtx/LICENSE), [FFmpeg](https://ffmpeg.org/legal.html), Python, Waitress and other Alpine packages. Each dependency retains its own license.

# Authenticated Iris phone access

This optional Caddy site exposes only the Iris phone page, its voice APIs and
the static files those pages need. Caddy terminates HTTPS and asks the browser
for Basic Auth credentials. It proxies to Waku on loopback; `/iris/admin`, the
dashboard APIs and the database console are not on the allowlist.

## Configure the Linux host

1. Keep Waku bound to `127.0.0.1:7777`. The dashboard is not authenticated, so
   do not bind it to the LAN.
2. Use Caddy v2.8 or newer for the `basic_auth` directive in this example.
3. Choose a stable LAN address or hostname that the Android phone can resolve.
   Reserve it in the router if you use an IP address.
4. Create an environment file readable only by the Caddy service. Set:

   ```text
   IRIS_HOST=192.168.1.20
   IRIS_USER=iris
   IRIS_PASSWORD_HASH=<output from caddy hash-password>
   ```

   Replace the example address. Generate the password hash interactively with
   `caddy hash-password`; do not put a plaintext password in the Caddyfile.
   Keep the environment file outside the repository and restrict its file
   permissions to the Caddy service account.
5. Install `Caddyfile.example` as the Caddy service's Caddyfile and provide the
   environment file to that service. Validate the configuration before
   restarting Caddy:

   ```bash
   caddy validate --config /etc/caddy/Caddyfile --envfile /etc/caddy/iris.env
   ```

   The site uses Caddy's internal CA. Caddy's admin API is disabled, and
   automatic HTTP redirects are disabled so the phone route is HTTPS-only.
6. Install Caddy's public root certificate (`root.crt`) on the Android phone
   as a CA certificate, using a trusted transfer method. Do not copy the CA
   private key. Caddy's internal CA files live in its data directory; the path
   depends on how Caddy is installed and which service account runs it.
7. Open `https://<IRIS_HOST>/iris` on the phone and enter the Basic Auth
   username and password. Confirm the certificate is trusted before entering
   credentials. After authentication, every path outside the allowlist returns
   404; no dashboard route is proxied.

Caddy's internal CA requires its root certificate to be installed on each
remote device. The Android menu names vary by vendor and OS release; Google
documents certificate installation under Settings → Security & privacy →
Encryption & credentials. See [Caddy local HTTPS](https://caddyserver.com/docs/automatic-https#local-https),
[Caddy Basic Auth](https://caddyserver.com/docs/caddyfile/directives/basic_auth),
and [Google's certificate instructions](https://support.google.com/pixelphone/answer/2844832?hl=en).

This configuration has not been exercised on the user's Linux host or phone.
Record the actual hostname, certificate trust, authentication result and route
allowlist check in the Iris ticket log before marking phone access accepted.

## Optional Trúc Ly voice on Linux

Use the [VieNeu Rust 0.2.1 release](https://github.com/vuisme/VieNeu-TTS-Rust/releases/tag/v0.2.1)
with the Nano preset pack. In its extracted directory run:

```sh
./vieneu download --model nano
RAYON_NUM_THREADS=2 OMP_NUM_THREADS=2 ./vieneu serve --model nano --host 127.0.0.1 --port 18462 --idle-timeout 20
```

Keep this unauthenticated port on loopback. Only enable Waku after verifying
that the trusted local service owns the port. Set `WAKU_IRIS_NANO=1` in the
dashboard process environment and restart Waku. All other gateways keep their
existing speech behavior. Unset this option and restart to disable it.

For instant greeting playback place a short, non-private WAV file of Trúc Ly
saying “Chào anh Vũ, anh cần gì không?” at `$WAKU_HOME/iris-truc-ly.wav`.
Use a regular file up to 480000 bytes. The page embeds it on load. Reload
the phone page after replacing it and tap “Nghe thử Trúc Ly”.

For new replies the phone asks the existing speech endpoint for audio.
Waku sends the spoken text to Nano, wraps 24 kHz mono PCM in WAV and returns
the complete clip. The original transcript stays unchanged. Browser voices
remain the fallback for missing audio, a busy or unavailable local service,
or messages longer than 500 characters. The source label shows which voice
played. The first synthesis after idle can include a model reload.

## Vietnamese wake phrase

Set these variables in the dashboard process before startup for the Vivo trial.

```sh
export WAKU_WAKE_WORD="Chúc Ly ơi,Chuc Ly oi,Trúc Ly ơi,Truc Ly oi"
export WAKU_WAKE_LANG=vi
export WAKU_IRIS_WAKE_HINT="Chúc Ly"
```

The first phrase labels the button. The other phrases are optional aliases.
Remove the Trúc Ly variants if they wake on conversations. The language applies to
Iris recordings. Only standby audio gets the Whisper hint. Without these
settings Iris keeps Hey Iris and Hey Irys with automatic language detection.

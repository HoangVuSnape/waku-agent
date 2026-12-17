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

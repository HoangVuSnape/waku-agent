"""Google Calendar — read and explicitly authorized actions on your schedule.

Two OAuth-client sources:

  DEFAULT   waku's own OAuth client, shipped below. Click, approve in the
            browser, done. No files to download.

  OVERRIDE  your own `.waku/credentials.json`, when present. This replaces the
            OAuth client configuration only.

Why the client can live in a public repo: for Google's "Desktop app" OAuth
client type the secret is not confidential, and Google says so. It identifies
the app, it does not authorise anything. Every user still grants access in
their browser and their token is stored only on their machine.

Everything here is best-effort and honest: a missing dependency, a refused
consent or an expired token returns a sentence explaining what to do, never an
exception, because a calendar hiccup must not take down a chat turn.
"""

from __future__ import annotations

import datetime as _dt
import logging
from pathlib import Path

READONLY_SCOPE = "https://www.googleapis.com/auth/calendar.events.readonly"
WRITE_SCOPE = "https://www.googleapis.com/auth/calendar.events"
DEFAULT_SCOPES = [READONLY_SCOPE]
WRITE_SCOPES = [WRITE_SCOPE]
TIMEOUT = 30
_log = logging.getLogger(__name__)

# waku's own OAuth client (Desktop app).
# TODO: Fill in the project-owned Google OAuth client ID and secret before
# release. Desktop-app client secrets are identifiers, not confidential
# credentials; every user must still grant access in their own browser.
BUNDLED_CLIENT_CONFIG = {
    "installed": {
        "client_id": "",
        "client_secret": "",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": ["http://localhost"],
    }
}

_INSTALL_HINT = (
    "Google Calendar support is not installed — run: pip install -e '.[gcal]'"
)
_SETUP_HINT = (
    "Google Calendar is not connected yet. Type `/connect google` in the "
    "dashboard chat, or run `waku connect google` in a terminal — either opens "
    "your browser to sign in."
)
_WRITE_SETUP_HINT = "Google Calendar edit access is not connected. Run `/connect google-write`."


def _token_path(home: Path) -> Path:
    return home / "google-token.json"


def _write_token_path(home: Path) -> Path:
    return home / "google-write-token.json"


def _legacy_token_path(home: Path) -> Path:
    return home / "token.json"


def _load_credentials(home: Path, scopes: list[str], *, write: bool = False):
    """Cached token → refresh if stale → None. Never launches a browser: that
    only happens in connect(), so a chat turn can never block on a consent
    screen the user cannot see."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
    except ImportError:
        return None

    paths = [_write_token_path(home)] if write else [
        _token_path(home), _write_token_path(home), _legacy_token_path(home)
    ]
    for path in paths:
        if not path.exists():
            continue
        try:
            creds = Credentials.from_authorized_user_file(str(path))
        except Exception as exc:
            _log.debug("Google Calendar token could not be loaded (%s)", type(exc).__name__)
            continue
        has_scopes = getattr(creds, "has_scopes", None)
        if (scopes and callable(has_scopes) and not has_scopes(scopes)
                and (write or not has_scopes(WRITE_SCOPES))):
            continue
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                path.write_text(creds.to_json(), encoding="utf-8")
            except Exception as exc:
                _log.debug("Google Calendar token refresh failed (%s)", type(exc).__name__)
                continue
        if creds and creds.valid:
            return creds
    return None


def connect(home: Path, *, write: bool = False) -> str:
    """Open the browser, get consent, cache the token. The ONE place a browser
    window is allowed to appear — called from the CLI/dashboard, never mid-turn.

    Uses waku's bundled client by default. If you dropped your own
    `.waku/credentials.json` in place, that OAuth client configuration wins.
    Read and write consents use separate token files."""
    scopes = WRITE_SCOPES if write else DEFAULT_SCOPES
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        return _INSTALL_HINT

    own = home / "credentials.json"
    try:
        if own.exists():
            flow = InstalledAppFlow.from_client_secrets_file(
                str(own), scopes=scopes
            )
            client_source = "credentials.json override"
        else:
            bundled = BUNDLED_CLIENT_CONFIG.get("installed", {})
            if not bundled.get("client_id") or not bundled.get("client_secret"):
                return (
                    "Google Calendar's bundled OAuth client is not configured "
                    f"yet. Add {home / 'credentials.json'} to use your own "
                    "Desktop OAuth client."
                )
            flow = InstalledAppFlow.from_client_config(
                BUNDLED_CLIENT_CONFIG,
                scopes=scopes,
            )
            client_source = "bundled OAuth client"
        # port=0 = any free local port. The redirect lands back on this machine,
        # so no server and no public URL are involved anywhere.
        creds = flow.run_local_server(port=0)
    except Exception as exc:
        return f"Google sign-in failed or was cancelled ({type(exc).__name__}). Nothing was saved."

    path = _write_token_path(home) if write else _token_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json(), encoding="utf-8")
    return (
        f"Google Calendar connected ({'edit access' if write else 'read-only'} via {client_source}). "
        f"Token cached at {path}."
    )


def connect_write(home: Path) -> str:
    """Explicitly request event modification access in a separate consent flow."""
    return connect(home, write=True)


def list_google_events(home: Path, start: str = "", end: str = "", limit: int = 20) -> str:
    """Events from the user's PRIMARY Google calendar between two dates.

    `start`/`end` are YYYY-MM-DD; empty means today. Returns one event per line
    as `title | start | attendees`, or a sentence saying why it could not.
    """
    try:
        from googleapiclient.discovery import build
    except ImportError:
        return _INSTALL_HINT

    creds = _load_credentials(home, DEFAULT_SCOPES)
    if creds is None:
        return _SETUP_HINT

    today = _dt.date.today().isoformat()
    s = (start or today)[:10]
    e = (end or s)[:10]
    # Google wants RFC3339 with an offset; local midnight to local midnight+1d
    # so "today" means the user's today, not UTC's.
    tz = _dt.datetime.now().astimezone().tzinfo
    lo = _dt.datetime.fromisoformat(s).replace(tzinfo=tz)
    hi = _dt.datetime.fromisoformat(e).replace(tzinfo=tz) + _dt.timedelta(days=1)

    try:
        service = build("calendar", "v3", credentials=creds, cache_discovery=False)
        resp = service.events().list(
            calendarId="primary",
            timeMin=lo.isoformat(),
            timeMax=hi.isoformat(),
            singleEvents=True,          # expand recurring series into instances
            orderBy="startTime",
            maxResults=max(1, min(int(limit or 20), 100)),
        ).execute()
    except Exception as exc:
        return f"Google Calendar unavailable ({type(exc).__name__}: {str(exc)[:120]})"

    items = resp.get("items", [])
    if not items:
        return f"No Google Calendar events between {s} and {e}."
    lines = []
    for ev in items:
        when = ev.get("start", {})
        at = when.get("dateTime") or when.get("date") or "?"
        who = ", ".join(a.get("email", "") for a in ev.get("attendees", []) if a.get("email"))
        lines.append(f"[google:{ev.get('id', '')}] {ev.get('summary', '(no title)')} | {at}"
                     + (f" | {who}" if who else ""))
    return "\n".join(lines)


def _event_service(home: Path, *, write: bool = False):
    """Build a Calendar client without prompting during a chat turn."""
    try:
        import httplib2
        from google_auth_httplib2 import AuthorizedHttp
        from googleapiclient.discovery import build
    except ImportError:
        raise RuntimeError(_INSTALL_HINT) from None
    credentials = _load_credentials(
        home, WRITE_SCOPES if write else DEFAULT_SCOPES, write=write
    )
    if credentials is None:
        action = "write" if write else "read"
        command = "/connect google-write" if write else "/connect google"
        message = _WRITE_SETUP_HINT if write else f"Google Calendar {action} access is not connected. Run {command}."
        raise RuntimeError(message)
    transport = AuthorizedHttp(credentials, http=httplib2.Http(timeout=TIMEOUT))
    return build("calendar", "v3", http=transport, cache_discovery=False)


def get_google_event(home: Path, event_id: str) -> dict:
    return _event_service(home).events().get(
        calendarId="primary", eventId=event_id
    ).execute()


def edit_google_event(home: Path, event_id: str, changes: dict, *, etag: str = "") -> dict:
    request = _event_service(home, write=True).events().patch(
        calendarId="primary", eventId=event_id, body=changes, sendUpdates="none"
    )
    if etag:
        request.headers["If-Match"] = etag
    return request.execute()


def delete_google_event(home: Path, event_id: str, *, etag: str = "") -> None:
    request = _event_service(home, write=True).events().delete(
        calendarId="primary", eventId=event_id, sendUpdates="none"
    )
    if etag:
        request.headers["If-Match"] = etag
    request.execute()


def is_connected(home: Path) -> bool:
    """True when a usable token exists. Cheap and side-effect free: callers use
    this to decide whether to even mention Google, so it must never trigger a
    browser or a network call."""
    return any(path.exists() for path in (
        _token_path(home), _write_token_path(home), _legacy_token_path(home)
    ))

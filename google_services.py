"""Read-only Google Calendar and Gmail.

One-time setup:
  1. In Google Cloud Console enable the Calendar and Gmail APIs.
  2. Create an OAuth client of type "Desktop app" and save its JSON as
     google_client.json next to this file.
  3. Run:  python google_services.py
"""
import base64
import datetime
import hashlib
import http.server
import json
import os
import secrets
import time
import urllib.parse
import urllib.request
import webbrowser

from paths import BASE_DIR, DATA_DIR

CLIENT_PATH = os.path.join(BASE_DIR, "google_client.json")
TOKEN_PATH = os.path.join(DATA_DIR, "google_token.json")
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
# gmail.metadata exposes headers only, never message bodies
SCOPES = ("https://www.googleapis.com/auth/calendar.readonly "
          "https://www.googleapis.com/auth/gmail.metadata")
NOT_CONNECTED = ("Sir, Google is not connected yet. Save your OAuth client as google_client.json "
                 "and run 'python google_services.py'.")


def is_connected() -> bool:
    return os.path.exists(TOKEN_PATH) and os.path.exists(CLIENT_PATH)


def load_client() -> dict:
    with open(CLIENT_PATH) as f:
        data = json.load(f)
    return data.get("installed", data)


def save_token(token: dict):
    os.makedirs(os.path.dirname(TOKEN_PATH), mode=0o700, exist_ok=True)
    fd = os.open(TOKEN_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(token, f)


def post_form(url: str, fields: dict) -> dict:
    request = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode())
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def access_token() -> str:
    with open(TOKEN_PATH) as f:
        token = json.load(f)
    if time.time() > token.get("expires_at", 0) - 60:
        client = load_client()
        fresh = post_form(TOKEN_URL, {"client_id": client["client_id"], "client_secret": client["client_secret"],
                                      "refresh_token": token["refresh_token"], "grant_type": "refresh_token"})
        token.update(access_token=fresh["access_token"], expires_at=time.time() + fresh["expires_in"])
        save_token(token)
    return token["access_token"]


def api_get(url: str, params: list) -> dict:
    request = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}",
                                     headers={"Authorization": f"Bearer {access_token()}"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def calendar_today(now: datetime.datetime = None) -> str:
    if not is_connected():
        return NOT_CONNECTED
    now = (now or datetime.datetime.now()).astimezone()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        data = api_get("https://www.googleapis.com/calendar/v3/calendars/primary/events",
                       [("timeMin", start.isoformat()), ("timeMax", (start + datetime.timedelta(days=1)).isoformat()),
                        ("singleEvents", "true"), ("orderBy", "startTime"), ("maxResults", 10)])
    except Exception as error:
        return f"Sir, I could not read your calendar ({error})."
    lines = []
    for event in data.get("items", []):
        when = event.get("start", {}).get("dateTime")
        clock = when[11:16] if when else "All day:"
        lines.append(f"{clock} {event.get('summary', '(no title)')}")
    return "Today's events:\n" + "\n".join(lines) if lines else "Your calendar is clear today, sir."


def unread_mail(limit: int = 5) -> str:
    if not is_connected():
        return NOT_CONNECTED
    base = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    try:
        listing = api_get(base, [("labelIds", "INBOX"), ("labelIds", "UNREAD"), ("maxResults", limit)])
        lines = []
        for number, item in enumerate(listing.get("messages", []), 1):
            message = api_get(f"{base}/{urllib.parse.quote(item['id'])}",
                              [("format", "metadata"), ("metadataHeaders", "From"), ("metadataHeaders", "Subject")])
            headers = {h["name"].lower(): h["value"] for h in message.get("payload", {}).get("headers", [])}
            sender = headers.get("from", "Unknown").split("<")[0].strip().strip('"') or headers.get("from")
            lines.append(f"{number}. {sender}: {headers.get('subject', '(no subject)')}")
    except Exception as error:
        return f"Sir, I could not read your mail ({error})."
    return "Unread mail:\n" + "\n".join(lines) if lines else "You have no unread mail, sir."


def authorize():
    """Browser sign-in using the loopback redirect with PKCE."""
    client = load_client()
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    result = {}

    class Callback(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if query.get("state") == state:
                result.update(query)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"You can close this tab and return to the terminal.")

        def log_message(self, *args):
            pass  # the URL carries the authorisation code

    with http.server.HTTPServer(("127.0.0.1", 0), Callback) as server:
        redirect = f"http://127.0.0.1:{server.server_port}"
        url = AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code",
            "scope": SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
            "access_type": "offline", "prompt": "consent"})
        print(f"Opening your browser. If nothing happens, visit:\n{url}")
        webbrowser.open(url)
        while not result:
            server.handle_request()

    if "code" not in result:
        raise SystemExit(f"Sign-in was not completed: {result.get('error', 'no code returned')}")
    token = post_form(TOKEN_URL, {"client_id": client["client_id"], "client_secret": client["client_secret"],
                                  "code": result["code"], "code_verifier": verifier,
                                  "redirect_uri": redirect, "grant_type": "authorization_code"})
    token["expires_at"] = time.time() + token.pop("expires_in")
    save_token(token)
    print("Google Calendar and Gmail are connected.")


if __name__ == "__main__":
    if not os.path.exists(CLIENT_PATH):
        raise SystemExit(__doc__)
    authorize()

"""
Upload finished videos to YouTube, as private drafts for Cypress to check and publish.

    python3 studio/youtube.py login            # once: prints a code to enter at google.com/device
    python3 studio/youtube.py whoami           # which channel uploads go to
    python3 studio/youtube.py upload FILE --title "..." [--description-file F] [--tags a,b]
                                         [--privacy private|unlisted] [--dry-run] [--again]

Sign-in is Google's device flow, so it works from the headless NAS: the command
shows a short code, Cypress enters it on any device, and the token stays here.
It needs an OAuth client of type "TVs and Limited Input devices" with the YouTube
Data API v3 enabled; its JSON goes in YOUTUBE_HOME/client.json. The device flow
only allows the broad "youtube" scope (not youtube.upload).

Uploads are never public: the default is private, and Cypress publishes in YouTube
Studio. No Google audit is needed for that (since November 2, 2026 uploads from
unverified projects aren't held private). Each upload is logged in uploads.jsonl by
the file's hash, so the same file isn't uploaded twice by accident.

YOUTUBE_HOME defaults to ~/.config/youtube-upload; nothing secret is in the repo.
Only urllib; tests swap the Http class.
"""

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from gphotos import HttpError, reason, said, tls_context

SCOPE = "https://www.googleapis.com/auth/youtube"
DEVICE_URL = "https://oauth2.googleapis.com/device/code"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
CHUNK = 8 << 20
CATEGORIES = {"people": "22", "howto": "26", "education": "27", "nonprofit": "29", "travel": "19"}


class Http:
    """The network. request -> (status, headers dict with lower-case keys, body)."""

    def __init__(self):
        self.tls = tls_context()

    def request(self, method, url, headers=None, data=None, timeout=60):
        req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=self.tls) as res:
                return res.status, {k.lower(): v for k, v in res.headers.items()}, res.read()
        except urllib.error.HTTPError as e:
            return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()
        except urllib.error.URLError as e:
            raise OSError(reason(e)) from e


class YouTube:
    def __init__(self, home=None, http=None, clock=time.time, sleep=time.sleep, out=print):
        self.home = Path(home or os.environ.get("YOUTUBE_HOME") or
                         Path.home() / ".config" / "youtube-upload")
        self.http = http or Http()
        self.clock, self.sleep, self.out = clock, sleep, out

    # --- sign-in -----------------------------------------------------------
    def client(self):
        path = self.home / "client.json"
        if not path.is_file():
            raise SystemExit(f"No OAuth client yet: save the JSON downloaded from Google Cloud as {path}")
        data = json.loads(path.read_text())
        data = data.get("installed") or data.get("web") or data
        return data["client_id"], data.get("client_secret", "")

    def _token_path(self):
        return self.home / "token.json"

    def _save_token(self, tok):
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self._token_path().with_suffix(".tmp")
        tmp.write_text(json.dumps(tok))
        os.chmod(tmp, 0o600)
        tmp.replace(self._token_path())

    def _form(self, url, fields):
        data = urllib.parse.urlencode(fields).encode()
        status, _, body = self.http.request(
            "POST", url, {"Content-Type": "application/x-www-form-urlencoded"}, data)
        return status, json.loads(body or b"{}")

    def login(self):
        client_id, secret = self.client()
        status, dev = self._form(DEVICE_URL, {"client_id": client_id, "scope": SCOPE})
        if status != 200:
            raise SystemExit(f"Google refused to start sign-in: {said(json.dumps(dev).encode())}")
        self.out(f"Open {dev['verification_url']} and enter the code {dev['user_code']}")
        self.out("Choose the account or Brand Account that owns the channel.")
        wait = int(dev.get("interval", 5))
        deadline = self.clock() + int(dev.get("expires_in", 1800))
        while self.clock() < deadline:
            self.sleep(wait)
            status, tok = self._form(TOKEN_URL, {
                "client_id": client_id, "client_secret": secret, "device_code": dev["device_code"],
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
            if status == 200:
                tok["expires_at"] = self.clock() + float(tok.get("expires_in", 3600)) - 60
                self._save_token(tok)
                self.out("Signed in.")
                return tok
            error = tok.get("error")
            if error == "slow_down":
                wait += 5
            elif error != "authorization_pending":
                raise SystemExit(f"Sign-in failed: {error} {tok.get('error_description', '')}".strip())
        raise SystemExit("The code expired before it was entered. Run login again.")

    def access_token(self):
        path = self._token_path()
        tok = json.loads(path.read_text()) if path.is_file() else {}
        if not tok.get("refresh_token"):
            raise SystemExit("Not signed in. Run: python3 studio/youtube.py login")
        if tok.get("access_token") and tok.get("expires_at", 0) > self.clock():
            return tok["access_token"]
        client_id, secret = self.client()
        status, fresh = self._form(TOKEN_URL, {"client_id": client_id, "client_secret": secret,
                                               "grant_type": "refresh_token",
                                               "refresh_token": tok["refresh_token"]})
        if status != 200:
            # invalid_grant: revoked, or a "Testing" consent screen's 7-day limit.
            raise SystemExit(f"Google sign-in has expired ({fresh.get('error')}). Run login again.")
        fresh["refresh_token"] = fresh.get("refresh_token") or tok["refresh_token"]
        fresh["expires_at"] = self.clock() + float(fresh.get("expires_in", 3600)) - 60
        self._save_token(fresh)
        return fresh["access_token"]

    def _api(self, method, url, headers=None, data=None, timeout=60):
        h = {"Authorization": f"Bearer {self.access_token()}", **(headers or {})}
        return self.http.request(method, url, h, data, timeout)

    def whoami(self):
        status, _, body = self._api("GET", f"{API}/channels?part=snippet&mine=true")
        if status != 200:
            raise HttpError(status, body)
        items = json.loads(body).get("items", [])
        return [(c["id"], " ".join(filter(None, (c["snippet"]["title"], c["snippet"].get("customUrl")))))
                for c in items]

    # --- upload --------------------------------------------------------------
    def _log_path(self):
        return self.home / "uploads.jsonl"

    def uploaded(self, digest):
        path = self._log_path()
        if not path.is_file():
            return None
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row.get("sha256") == digest:
                return row
        return None

    def upload(self, file, title, description="", tags=(), category="22", privacy="private",
               dry_run=False, again=False):
        file = Path(file)
        if privacy not in ("private", "unlisted"):
            raise SystemExit("Uploads are private or unlisted; publish from YouTube Studio.")
        if not file.is_file():
            raise SystemExit(f"No such file: {file}")
        if not title.strip() or len(title) > 100 or "<" in title or ">" in title:
            raise SystemExit("The title must be 1-100 characters, without < or >.")
        if len(description.encode()) > 5000:
            raise SystemExit("The description is over YouTube's 5000-byte limit.")
        digest = sha256(file)
        before = self.uploaded(digest)
        if before and not again:
            self.out(f"Already uploaded on {before['at'][:10]}: https://youtu.be/{before['id']}"
                     " (add --again to upload it anyway)")
            return before
        meta = {
            "snippet": {"title": title.strip(), "description": description,
                        "tags": [t for t in tags if t], "categoryId": category},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
        }
        size = file.stat().st_size
        if dry_run:
            self.out(f"Would upload {file.name} ({size / 1e6:.1f} MB) as {privacy}:")
            self.out(json.dumps(meta, indent=2, ensure_ascii=False))
            return None

        status, headers, body = self._api(
            "POST", f"{UPLOAD_URL}?uploadType=resumable&part=snippet,status",
            {"Content-Type": "application/json; charset=UTF-8",
             "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"},
            json.dumps(meta).encode())
        if status != 200 or "location" not in headers:
            raise HttpError(status, body)
        video = self._send(headers["location"], file, size)
        row = {"id": video["id"], "sha256": digest, "file": str(file), "title": title,
               "privacy": privacy, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self.home.mkdir(parents=True, exist_ok=True)
        with open(self._log_path(), "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.out(f"Uploaded as {privacy}: https://youtu.be/{video['id']}")
        self.out(f"Check and publish it: https://studio.youtube.com/video/{video['id']}/edit")
        return row

    def _send(self, session, file, size):
        """Send the file in chunks, resuming after a dropped connection."""
        offset, failures = 0, 0
        with open(file, "rb") as f:
            while True:
                f.seek(offset)
                chunk = f.read(CHUNK)
                end = offset + len(chunk) - 1
                try:
                    status, headers, body = self._api(
                        "PUT", session, {"Content-Range": f"bytes {offset}-{end}/{size}",
                                         "Content-Type": "video/mp4"}, chunk, timeout=300)
                except OSError:
                    status, headers, body = 0, {}, b""
                if status in (200, 201):
                    return json.loads(body)
                if status == 308:
                    got = headers.get("range")
                    offset = int(got.rsplit("-", 1)[1]) + 1 if got else 0
                    failures = 0
                    self.out(f"  {offset * 100 // size}%")
                    continue
                if status in (0, 500, 502, 503, 504) and failures < 5:
                    failures += 1
                    self.sleep(2 ** failures)
                    status, headers, body = self._api(
                        "PUT", session, {"Content-Range": f"bytes */{size}"}, b"")
                    if status in (200, 201):
                        return json.loads(body)
                    got = headers.get("range") if status == 308 else None
                    offset = int(got.rsplit("-", 1)[1]) + 1 if got else 0
                    continue
                raise HttpError(status, body)


def sha256(file):
    h = hashlib.sha256()
    with open(file, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def main(argv=None):
    p = argparse.ArgumentParser(description="Upload videos to YouTube as private drafts.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("login", help="sign in with a code entered at google.com/device")
    sub.add_parser("whoami", help="show the channel uploads go to")
    up = sub.add_parser("upload", help="upload a video (private unless --privacy unlisted)")
    up.add_argument("file")
    up.add_argument("--title", required=True)
    up.add_argument("--description", default="")
    up.add_argument("--description-file", help="read the description from a text file")
    up.add_argument("--tags", default="", help="comma-separated")
    up.add_argument("--category", default="people", help=f"{', '.join(CATEGORIES)} or an id")
    up.add_argument("--privacy", default="private", choices=["private", "unlisted"])
    up.add_argument("--dry-run", action="store_true", help="show what would be sent, send nothing")
    up.add_argument("--again", action="store_true", help="upload even if this file was uploaded before")
    a = p.parse_args(argv)
    yt = YouTube()
    if a.cmd == "login":
        yt.login()
    elif a.cmd == "whoami":
        for cid, title in yt.whoami():
            print(f"{title}  (https://www.youtube.com/channel/{cid})")
    else:
        description = Path(a.description_file).read_text() if a.description_file else a.description
        yt.upload(a.file, a.title, description, [t.strip() for t in a.tags.split(",")],
                  CATEGORIES.get(a.category, a.category), a.privacy, a.dry_run, a.again)
    return 0


if __name__ == "__main__":
    sys.exit(main())

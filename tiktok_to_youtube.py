"""Post your own TikToks to your own YouTube channel, a few a day.

  python tiktok_to_youtube.py get       download your videos from TikTok's data export
  python tiktok_to_youtube.py list      show what is waiting (uploads nothing)
  python tiktok_to_youtube.py test      upload ONE video as private, to check it works
  python tiktok_to_youtube.py post      upload videos, spread out over the coming days

YouTube itself makes each video public at its time, so the computer can be off.
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ---------------- SETTINGS YOU CAN CHANGE ----------------
POST_TIMES = ["09:00", "12:00", "15:00", "18:00", "21:00"]  # your computer's local time
MAX_UPLOADS_PER_RUN = 50     # YouTube may stop you earlier; just run it again the next day
OLDEST_FIRST = True          # False = newest TikToks first
EXTRA_DESCRIPTION = ""       # added under every caption
CATEGORY_ID = "22"           # 17 = Sports, 20 = Gaming, 22 = People, 24 = Entertainment
MADE_FOR_KIDS = False
# ---------------------------------------------------------

HERE = Path(__file__).resolve().parent
VIDEOS = HERE / "videos"
EXPORT = HERE / "user_data_tiktok.json"
CAPTIONS = HERE / "captions.json"
STATE = HERE / "posted.json"
SECRET = HERE / "client_secret.json"
TOKEN = HERE / "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TYPES = {".mp4", ".mov", ".webm"}


def load(path):
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        # Never treat a damaged history as empty: that would post everything twice.
        sys.exit(f"{path.name} is damaged. Restore a backup instead of deleting it.")


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


# ---------- getting the videos ----------
def find_posts(node):
    """Find your posted videos, wherever this version of the export keeps them."""
    found = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "VideoList" and isinstance(value, list):
                # Watch history, likes and favourites also use this name, but their
                # entries lack "Likes". Those are other people's videos.
                found += [v for v in value
                          if isinstance(v, dict) and "Likes" in v and "Link" in v]
            else:
                found += find_posts(value)
    elif isinstance(node, list):
        for value in node:
            found += find_posts(value)
    return found


def get():
    import requests

    if not EXPORT.exists():
        sys.exit("Put user_data_tiktok.json in this folder first (see README).")
    VIDEOS.mkdir(exist_ok=True)
    captions = load(CAPTIONS)
    posts = find_posts(load(EXPORT))
    if not posts:
        sys.exit("No posted videos found in the export. Did you choose JSON and include your posts?")

    print(f"Found {len(posts)} posts.")
    new = private = photos = failed = 0
    used = {}
    for post in sorted(posts, key=lambda p: str(p.get("Date"))):
        who = str(post.get("WhoCanView") or "").strip().lower()
        if who and not who.startswith(("public", "everyone")):
            private += 1
            continue
        stamp = re.sub(r"\D+", "-", str(post.get("Date") or "undated")).strip("-") or "undated"
        used[stamp] = used.get(stamp, 0) + 1
        name = f"{stamp}_{used[stamp]}.mp4"
        target = VIDEOS / name
        caption = post.get("Title") or post.get("Description") or ""
        if caption and str(caption).upper() != "N/A":
            captions[name] = str(caption)
        if target.exists():
            continue
        part = target.with_suffix(".part")
        try:
            with requests.get(post["Link"], stream=True, timeout=60) as r:
                r.raise_for_status()
                kind = r.headers.get("content-type", "")
                if kind.startswith("image/"):
                    photos += 1
                    continue
                if kind.startswith("text/") or "json" in kind:
                    raise ValueError("link has expired")
                size = 0
                with open(part, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        size += len(chunk)
                        f.write(chunk)
                expected = r.headers.get("content-length")
                if size == 0 or (expected and not r.headers.get("content-encoding")
                                 and size != int(expected)):
                    raise ValueError("download was cut off")
            os.replace(part, target)
            new += 1
            print("  saved", name)
        except (requests.RequestException, ValueError) as e:
            failed += 1
            part.unlink(missing_ok=True)
            print("  failed", name, "-", type(e).__name__ if not isinstance(e, ValueError) else e)
        time.sleep(0.3)
    save(CAPTIONS, captions)
    print(f"\nSaved {new}. Skipped {private} not public and {photos} photo posts. Failed {failed}.")
    if failed:
        print("Run 'get' again. If they still fail, the links expired: ask TikTok for a new export.")


# ---------- working out what to post ----------
def title_and_description(path, captions):
    caption = captions.get(path.name)
    if caption is None:
        caption = "" if re.fullmatch(r"[\d_\-]+|undated_\d+", path.stem) else path.stem
    caption = re.sub(r"[<>]", "", caption).strip()
    title = re.sub(r"\s+", " ", re.sub(r"#\w+", "", caption)).strip()
    title = title or re.sub(r"\s+", " ", caption) or "Short"
    if len(title) > 95:
        title = title[:95].rsplit(" ", 1)[0]
    description = "\n\n".join(x for x in (caption, EXTRA_DESCRIPTION) if x)
    # YouTube's description limit is 5000 bytes, not letters.
    return title, description.encode()[:4900].decode(errors="ignore")


def waiting(state):
    files = [p for p in VIDEOS.glob("*") if p.suffix.lower() in TYPES] if VIDEOS.exists() else []
    files.sort(key=lambda p: p.name, reverse=not OLDEST_FIRST)
    return [p for p in files if p.name not in state]


def free_slots(state, now=None):
    """Endless future posting times that no earlier upload has taken."""
    now = now or datetime.now(timezone.utc)
    taken = {datetime.fromisoformat(v["public_at"]) for v in state.values() if v.get("public_at")}
    day = now.astimezone().date()
    while True:
        for t in sorted(POST_TIMES):
            hour, minute = map(int, t.split(":"))
            slot = datetime(day.year, day.month, day.day, hour, minute).astimezone(timezone.utc)
            if slot > now + timedelta(minutes=30) and slot not in taken:
                yield slot
        day += timedelta(days=1)


def show():
    state, captions = load(STATE), load(CAPTIONS)
    files = waiting(state)
    print(f"{len(files)} waiting, {len(state)} already done.\n")
    for path, slot in zip(files, free_slots(state)):
        print(f"{slot.astimezone():%a %d %b %H:%M}  {title_and_description(path, captions)[0]}")


# ---------- uploading ----------
def youtube():
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and not creds.valid:
        try:
            creds.refresh(Request())
        except RefreshError:
            creds = None
    if not creds:
        if not SECRET.exists():
            sys.exit("client_secret.json is missing (see README).")
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES).run_local_server(port=0)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(service, path, captions, slot):
    from googleapiclient.http import MediaFileUpload

    title, description = title_and_description(path, captions)
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": MADE_FOR_KIDS}
    if slot:
        status["publishAt"] = slot.strftime("%Y-%m-%dT%H:%M:%SZ")
    request = service.videos().insert(
        part="snippet,status",
        body={"snippet": {"title": title, "description": description, "categoryId": CATEGORY_ID},
              "status": status},
        media_body=MediaFileUpload(str(path), chunksize=8 << 20, resumable=True))
    response = None
    while response is None:
        # Retrying a chunk resumes the same upload, so it can't create a second video.
        _, response = request.next_chunk(num_retries=5)
    return response["id"]


def run(test=False):
    from googleapiclient.errors import HttpError

    state, captions = load(STATE), load(CAPTIONS)
    files = waiting(state)
    if not files:
        print("Nothing left to post.")
        return
    service = youtube()
    slots = free_slots(state)
    done = 0
    for path in files[:1 if test else MAX_UPLOADS_PER_RUN]:
        slot = None if test else next(slots)
        # Written first: if the connection dies at the end, it is checked by hand, not posted twice.
        state[path.name] = {"status": "unsure"}
        save(STATE, state)
        try:
            video_id = upload(service, path, captions, slot)
        except HttpError as e:
            if e.resp.status < 500:      # YouTube clearly said no, so nothing was posted
                del state[path.name]
                save(STATE, state)
            text = str(e)
            if "uploadLimitExceeded" in text or "quota" in text.lower() or "rateLimit" in text:
                print("YouTube's daily limit is reached. Run this again tomorrow.")
            else:
                print(f"YouTube refused {path.name}:\n{text}")
            break
        except (Exception, KeyboardInterrupt) as e:
            print(f"Stopped during {path.name}: {type(e).__name__}: {e}")
            break
        state[path.name] = {"status": "private test" if test else "scheduled", "id": video_id,
                            "public_at": slot.isoformat() if slot else None}
        save(STATE, state)
        done += 1
        when = f"goes public {slot.astimezone():%a %d %b %H:%M}" if slot else "PRIVATE test"
        print(f"  {path.name}  {when}  https://youtube.com/shorts/{video_id}")
    print(f"\nUploaded {done}. Still waiting: {len(waiting(state))}.")
    unsure = [n for n, v in state.items() if v["status"] == "unsure"]
    if unsure:
        print("Look for these in YouTube Studio. If one isn't there, remove it from posted.json:")
        print("  " + "\n  ".join(unsure))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # emoji on Windows
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    actions = {"get": get, "list": show, "test": lambda: run(test=True), "post": run}
    if command not in actions:
        sys.exit(__doc__)
    actions[command]()

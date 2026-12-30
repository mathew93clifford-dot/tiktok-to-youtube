# TikTok to YouTube Shorts

Move your own TikToks to your own YouTube channel, a few a day. Free, no subscription, and it runs on your computer.

- Gets your videos from TikTok's official data export
- Keeps your captions as titles and descriptions
- Schedules the videos (5 a day by default), and YouTube publishes them even when your computer is off
- Remembers what it has uploaded, so nothing is posted twice
- Skips private videos and photo posts

## Why this exists

I ride and film motocross, and I have hundreds of videos on TikTok that I wanted on YouTube too. The tools I tried either charged a monthly fee or stopped after a few free posts, and uploading hundreds of videos by hand takes forever.

So this is a free one that anyone can use, read and change. Creators shouldn't have to pay a subscription to move videos they already own.

## How it works

1. **Get:** reads TikTok's official data export and downloads only the public videos you posted. Your watch history and likes are in the same file, and it leaves those alone.
2. **Plan:** turns each caption into a title and description that fit YouTube's limits, and gives every video its own free time slot.
3. **Upload:** sends each video through YouTube's official API as private, with a time to go public. YouTube does the rest.

It's built to be careful with your channel:

- **No double posts.** Each upload is written down before it starts. If the connection drops halfway, the video is marked for you to check instead of being sent again.
- **No passwords.** You approve access on Google's own page, and it asks only for permission to upload.
- **No middleman.** Your videos and keys stay on your computer and go only to YouTube.

**Status: early version.** The automated tests use a simulated YouTube and a made-up TikTok export. Upload one private test video before you post for real, and please open an issue if something breaks.

**Only use this for videos you made.** Music licensed on TikTok isn't automatically licensed on YouTube, so songs may be claimed.

## 1. Install

**Windows:** press **Code > Download ZIP**, unzip it somewhere permanent, open `START.bat` and press **1**. If it installs Python, close the window, open it again and press **1** once more.

**Mac or Linux** (Python 3.9 or newer):

```
pip install -r requirements.txt
```

## 2. Get your videos from TikTok

1. In TikTok, open **Settings and privacy > Account > Download your data**.
2. Choose only your posts, and pick **JSON**, not TXT. It can take a few days.
3. Download it as soon as it's ready, because the links expire.
4. Unzip it and put `user_data_tiktok.json` in this folder.
5. Press **2** in the menu, or run `python tiktok_to_youtube.py get`.

Already have the video files? Put them in a folder called `videos`. Each file name becomes the title.

## 3. Connect YouTube (once, about 10 minutes)

1. Make a project at [console.cloud.google.com](https://console.cloud.google.com).
2. Search for **YouTube Data API v3** and enable it.
3. Open **Google Auth Platform**, press **Get started** and choose **External**.
4. Under **Audience**, press **Publish app**. Otherwise Google logs you out every 7 days.
5. Under **Clients**, create a **Desktop app** client and download its JSON file.
6. Rename it `client_secret.json` and put it in this folder.

Google will warn that the app isn't verified, because it's your own project.

> **Never share `client_secret.json` or `token.json`.** They work like a key to your channel. The `.gitignore` keeps them out of git commits, but not out of files you upload by hand.

## 4. Post

| Menu | Command | What it does |
|---|---|---|
| 3 | `python tiktok_to_youtube.py list` | Shows titles and times, uploads nothing |
| 4 | `python tiktok_to_youtube.py test` | Uploads one private video |
| 5 | `python tiktok_to_youtube.py post` | Uploads up to 50 and schedules them |
| 6 | | Repeats step 5 every day (Windows, computer on and logged in) |

Posting times, category and order are at the top of `tiktok_to_youtube.py`. To change a video that's already uploaded, use YouTube Studio. Keep `posted.json`, because it's what prevents double posts.

## Tests

```
python test_tiktok_to_youtube.py
```

## Contributing

Bug reports and pull requests are welcome. Good places to start: a simple window instead of the menu, a Mac and Linux version of `START.bat`, and picking up new TikToks automatically.

Not affiliated with TikTok or YouTube. Released under the [MIT licence](LICENSE).

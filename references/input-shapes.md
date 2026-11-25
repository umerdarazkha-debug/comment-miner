# Input shapes

Checked 2026-11-26.

## Generic CSV

Columns (any case): `text` (or comment), `author` (or username), `video` (or video_id, post), `date` (or published, timestamp), optional `likes`.

## YouTube Data API `commentThreads.list` (JSON)

```
{"items": [{"snippet": {"videoId": "...", "topLevelComment": {"snippet": {
   "textOriginal" | "textDisplay": "...", "authorDisplayName": "...", "publishedAt": "...", "likeCount": 0}}},
  "replies": {"comments": [{"snippet": {...same fields...}}]}}]}
```

Source: https://developers.google.com/youtube/v3/docs/commentThreads (thread shape, `snippet.videoId`, `replies.comments`) and https://developers.google.com/youtube/v3/docs/comments (comment `snippet` fields: authorDisplayName, textDisplay, textOriginal, likeCount, publishedAt). verified: true. Replies may be a partial list (the docs say so). HTML in `textDisplay` is stripped.

## Instagram Graph API comments (JSON)

```
{"data": [{"id": "...", "text": "...", "timestamp": "2017-08-31T19:16:02+0000", "username": "..."}]}
```

Source: https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media/comments . `id`, `text`, `timestamp` are documented; `username` comes from expanding `from` or requesting it, and is verified: false. Nested `replies.data` is read. `like_count` is read if present.

## Instagram "Download your information" (JSON)

A list of `{"string_map_data": {"Comment": {"value": "..."}, "Media Owner": {"value": "..."}, "Time": {"timestamp": 1763900000}}}`.

verified: false. No official page documents this file. It also holds comments YOU wrote, not comments on your posts. Use it only if that is what you want to mine. Check your file and adjust `from_ig_download` in `scripts/mine.py` if the keys differ.

## Folders

`--input` takes files and folders. Every `.csv` and `.json` inside is read, and all comments are pooled.

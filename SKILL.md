---
name: comment-miner
description: Turn a comments export into video ideas. A script normalises comments (YouTube Data API commentThreads JSON, Instagram comment JSON, or a generic text,author,video,date CSV), removes duplicates, spam and emoji-only comments, then groups repeated questions, requests and objections by shared words and ranks groups by count and recency. Claude then names each group, writes 3 video ideas with hook lines for each top group, and lists the objections to answer. Use when the user says "what are my viewers asking", "mine my comments for ideas", "comment analysis", "what should I make next", "turn comments into video ideas", "what do people want from my channel".
---

# Comment miner

The script finds the repeated asks. You turn them into ideas. Do not invent comments or counts.

## Steps

1. Get the export. Accept any of: YouTube Data API `commentThreads` JSON, Instagram Graph API comments JSON, a CSV with `text,author,video,date` (see `references/input-shapes.md`). A folder of several files works. If the user has none, ask them to copy comments into a CSV by hand (50 or more is useful).
2. Run from the skill folder:

```bash
python3 scripts/mine.py --input EXPORT_FILE_OR_DIR --out OUT_DIR [--min-size 2] [--top 10] [--now YYYY-MM-DD]
```

   It writes `clusters.json`, `mined.md`, `excluded.csv` and `comments-clean.csv`, and prints `mined.md`.
3. Check the cleaning. Open `excluded.csv`. Tell the user how many were dropped and why (counts are in `clusters.json` under `stats`). If a real comment was dropped, say which rule did it (`references/spam-rules.md`) and offer to loosen it. Do not re-add spam to make counts bigger.
4. Read `clusters.json`. For each of the top 5 question/request clusters (ids Q1, Q2 ...):
   - Name it in plain words, from the example comments, not from the keywords alone. Example: keywords `microphone` + examples "which mic do you use?" become "Which microphone do you use".
   - State the evidence: number of comments, number of authors, latest date, how many in the last 14 days.
   - Write 3 video ideas. Each has a working title and a hook line of 12 words or fewer, spoken or on screen in the first 3 seconds. The three should differ in format (for example one tutorial, one story, one list). Base them on what the comments ask, and quote one example comment as the reason.
5. For each objection cluster (O1 ...), name the doubt in one line and write how a video can answer it (a proof, a number, a side-by-side). List these under "Objections to answer".
6. Mention what the clustering could not group: `unclustered_questions` comments were singles. Read a few and say if any deserve their own idea. Say plainly that a cluster of 3 comments is a hint, not demand.
7. Write the result to `ideas.md` in OUT_DIR in this shape, then show it:

```
## Q1: <name>  (N comments, M authors, latest DATE)
Why: "<example comment>"
1. <title>. Hook: "<line>"
2. ...
3. ...
## Objections to answer
- O1 <doubt>: <how to answer on video>
```

## Rules

- Use only comments in the export. Quote exact text for examples. Do not name or tag commenters in public copy.
- Counts come from the script. If you change a grouping by hand, say so.
- Keep the language plain. No hype words in titles or hooks.

## Limits

- Grouping is by shared words (stdlib only, no ML). Different wording for the same question can land in separate clusters. Add pairs to `references/synonyms.json` and re-run.
- A comment goes in one cluster only.
- The Instagram "Download your information" shape is unverified and holds your own comments, not comments on your posts.

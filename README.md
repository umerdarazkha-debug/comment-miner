# comment-miner

A Claude Code skill that finds what your viewers keep asking for and turns it into video ideas.

## Install

```bash
git clone https://github.com/umerdarazkha-debug/comment-miner ~/.claude/skills/comment-miner
```

Copy the folder to `~/.claude/skills/comment-miner/`. The script uses only the Python standard library (Python 3.9 or newer).

## Use

```bash
python3 scripts/mine.py --input comments.csv --out mined/
```

Output in `mined/`:

- `clusters.json`: ranked groups with counts, authors, latest date, last-14-day count and example comments. Names and ideas are blank for Claude to fill.
- `mined.md`: the same in readable form.
- `excluded.csv`: every dropped comment with the reason (spam, emoji-only, duplicate).
- `comments-clean.csv`: what was kept.

Then ask Claude: "mine my comments". It names each group, writes three video ideas with hook lines for the top groups, and lists the objections to answer, using the steps in `SKILL.md`.

## Inputs

- YouTube Data API `commentThreads` JSON (verified against the API reference).
- Instagram Graph API comments JSON (`data` list with `text`, `timestamp`; `username` if requested).
- Instagram "Download your information" comment JSON (unverified shape, holds comments you wrote).
- Generic CSV: `text,author,video,date` with optional `likes`.

Details and sources: `references/input-shapes.md`. Not tested: calling the APIs yourself to get the files.

## How grouping works

Questions, requests and objections are picked out by simple patterns, then grouped by the words they share (with a small synonym list). Rules and limits: `references/spam-rules.md`. Short version: it finds repeated asks well, and misses the same ask phrased with different words.

## Tests

`bash tests/run.sh` (offline, made-up comments). Asserts cluster sizes and order, that the spam, emoji-only and duplicate comments are excluded and never appear in a cluster, and that all three input shapes give the expected counts.

## Who made this

Built by [Umer Daraz Khan](https://umerdarazkha-debug.github.io/), an SEO and AI search consultant. More free tools are on [my site](https://umerdarazkha-debug.github.io/#tools).

## License

MIT

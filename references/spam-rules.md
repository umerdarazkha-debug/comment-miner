# What gets excluded

Applied in this order. The first match sets the reason in `excluded.csv`.

1. `empty`: no text.
2. `emoji-only`: no letters or digits at all (emoji, punctuation, a lone dot).
3. `spam:url`: contains a web address (http, www, bit.ly, t.me, wa.me, or a name ending .com/.net/.org/.io/.ly/.co followed by a slash). Real viewers rarely paste links.
4. `spam:self-promo`: sub4sub, check out my channel/page/profile, follow me, dm me, dm for, message me on, whatsapp, telegram, promo code, giveaway, free followers, subscribe to my.
5. `spam:money-scam`: crypto, forex, bitcoin, earn $, earn money, make money fast, investment, passive income, signals.
6. `spam:phone-number`: a long phone-style number.
7. `spam:character-flood`: the same character eight or more times in a row.
8. `spam:copy-paste-many-authors`: the same text (20+ characters) from 3 or more different authors.
9. `duplicate`: same author, same text (case and punctuation ignored). The first one is kept.

These are blunt rules. Open `excluded.csv` and read it. A real comment that was dropped is a rule to loosen (edit the lists in `scripts/mine.py`). `comments-clean.csv` holds what was kept.

# How comments are grouped

1. A comment goes in the question/request pool if it has a "?", starts with a question word, or has a request phrase (please make, can you, do a, tutorial, part 2, breakdown, link, would love, I need ...). It goes in the objection pool if it has words like expensive, scam, doesn't work, wrong, not worth, misleading, but, however. A comment can be in both pools.
2. Words are lower-cased, mapped through `synonyms.json` (mic -> microphone, subtitles -> caption, price -> cost), lightly stemmed (captions -> caption), and common words are dropped.
3. The most shared term (a word or a pair of neighbouring words) among comments not yet grouped starts a cluster. Every ungrouped comment containing it joins. Repeat until no term is shared by `--min-size` comments (default 2).
4. Clusters are ranked by comment count, then by latest comment date. Each shows the number of comments in the last 14 days.

Limits: a comment sits in one cluster only (the first term that claims it). Two different questions that share one common word can merge. Paraphrases with no shared word do not group. Add pairs to `synonyms.json` when you see a miss. Non-English comments cluster only when the same words repeat.

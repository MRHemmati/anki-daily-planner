# Daily Study Planner (Learning Science Edition)

An Anki add-on designed to calculate your daily review time by accounting for **cognitive fatigue** and generating an actionable, **spaced-repetition study schedule**.

## How It Works (The Methodology)

Most Anki time estimators use a simple formula: `Total Cards × Average Speed`. However, human cognition doesn't work like a calculator (not always!). The 400th card you review will naturally take longer than the 10th card because of mental fatigue.

This add-on implements three core cognitive science principles:

### 1. The Adaptive Fatigue Multiplier
The algorithm securely parses your past 30 days of review history (`revlog`) to find your exact baseline speed for *each specific deck*. It also reconstructs your review sessions and learns whether your answer speed slows down later in a session.
- It splits review history into sessions after long breaks.
- It normalizes review time by deck and review type so difficult decks do not masquerade as fatigue.
- It aggregates conservatively by session/day, so one unusually large review day cannot dominate the model just because it contains more `revlog` rows.
- It measures post-fatigue dose using `max(25 cards, 10% of your typical daily reviews)`, while the actual penalty sizes come from observed `revlog` slowdowns rather than hand-set constants.
- When there is enough repeated long-session history, it learns a personal non-linear fatigue curve and shows a transparent message such as: "Based on your last 30 days, your slowdown usually starts around ~420 cards/session."
- When there is not enough data yet, it falls back to the conservative default curve: no penalty for the first 100 cards, then +5% per extra 100 cards, capped at +30%.

### 2. Distributed Practice (Spacing Effect)
Cramming 3 hours of reviews into one sitting is terrible for long-term retention. Rather than giving you a massive block of time, the planner algorithm divides your total fatigue-adjusted time into manageable **~30-minute focus blocks**.
It then chronologically distributes these blocks across your day (Morning, Afternoon, Evening, Night) to maximize memory consolidation.

### 3. Interleaved Practice
Instead of telling you to study "Deck A" and then "Deck B", the planner suggests distributing your blocks and mixing your decks within those time periods. Mixing topics forces your brain to work harder to retrieve different schemas, which dramatically strengthens neural pathways (a concept known as interleaving).

## Features
- **Accurate Deck Breakdown:** Explicitly view your historical average speed (seconds/card) for every active deck.
- **True Limits:** Directly interfaces with Anki's internal scheduler tree to perfectly respect your daily limits (e.g., if you set a deck's daily limit to 0, it contributes 0 time to your estimate).
- **Dark Mode Support:** The UI seamlessly and automatically matches your Anki/OS dark mode preferences.

## What it is supposed to do:
- ⏱️ Estimates today's review time from your actual per-deck speed
- 🧠 The Adaptive Fatigue Multiplier learned from your past sessions
- 🛡️ Uses conservative session/day statistics so one unusual review day does not dominate the model
- 📈 Increases fatigue dose dynamically after your learned slowdown point, with penalty sizes learned from your review history
- 📊 NEW: Uses your retention rate to predict re-review overhead
- 📅 Splits your session into ~30-min spaced blocks
- 🚀 Speed Simulator — slide to see time savings at a faster pace

## 🚀 Installation
- *(Add AnkiWeb download instructions or GitHub clone instructions here)*
- *Go to Tools → Daily Study Plan*

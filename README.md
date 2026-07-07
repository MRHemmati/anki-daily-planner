# Daily Study Planner (Learning Science Edition)

An Anki add-on designed by a learning scientist that moves beyond simple math. It calculates your daily review time by accounting for **cognitive fatigue** and generates an actionable, **spaced-repetition study schedule**.

## 🧠 How It Works (The Methodology)

Most Anki time estimators use a simple formula: `Total Cards × Average Speed`. However, human cognition doesn't work like a calculator. The 400th card you review will naturally take longer than the 10th card because of mental fatigue. 

This add-on implements three core cognitive science principles:

### 1. The Fatigue Multiplier
The algorithm securely parses your past 30 days of review history (`revlog`) to find your exact baseline speed for *each specific deck*. 
- For the first 100 cards, it uses your true baseline speed.
- For every 100 cards *after* the first 100, the engine applies a non-linear **Cognitive Fatigue Penalty** (adding a 5% time penalty per 100 cards, capped at 30%). 
- This results in a highly accurate, realistic time estimate for heavy review days.

### 2. Distributed Practice (Spacing Effect)
Cramming 3 hours of reviews into one sitting is terrible for long-term retention. Rather than giving you a massive block of time, the planner algorithm divides your total fatigue-adjusted time into manageable **~30-minute focus blocks**. 
It then chronologically distributes these blocks across your day (Morning, Afternoon, Evening, Night) to maximize memory consolidation.

### 3. Interleaved Practice
Instead of telling you to study "Deck A" and then "Deck B", the planner suggests distributing your blocks and mixing your decks within those time periods. Mixing topics forces your brain to work harder to retrieve different schemas, which dramatically strengthens neural pathways (a concept known as interleaving).

## ✨ Features
- **Accurate Deck Breakdown:** Explicitly view your historical average speed (seconds/card) for every active deck.
- **True Limits:** Directly interfaces with Anki's internal scheduler tree to perfectly respect your daily limits (e.g., if you set a deck's daily limit to 0, it contributes 0 time to your estimate).
- **Dark Mode Support:** The UI seamlessly and automatically matches your Anki/OS dark mode preferences.

## 🚀 Installation
*(Add AnkiWeb download instructions or GitHub clone instructions here)*

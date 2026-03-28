# Customer Feedback Telegram Bot with Sentiment Scoring

## The Problem

Businesses collect customer feedback across a dozen channels — and most of it sits unread. When they do read it, the analysis is subjective: "seems like people are unhappy about delivery times" isn't actionable intelligence.

This bot turns a Telegram channel into a structured feedback pipeline. Customers send messages, the bot scores sentiment in real-time, stores everything in a database, and serves daily reports to admins. No more guessing what customers think.

## Approach

1. **Message handler** captures all incoming text in a configured feedback group/channel
2. **Sentiment analyser** scores each message on a [-1.0, +1.0] scale using keyword-based NLP (upgradeable to transformer models)
3. **Category classifier** tags feedback into buckets: product, delivery, support, pricing, other
4. **Database layer** stores every message with metadata, sentiment score, and category
5. **Admin reporting** — on-demand `/report` command shows daily/weekly sentiment trends, top issues, and flagged messages

## Tech Stack

- **Python 3.10+** with `python-telegram-bot` (async)
- `sqlite3` — lightweight local storage (swap for PostgreSQL in production)
- Custom sentiment scoring — lexicon-based with intensity modifiers
- `dataclasses` — structured message models
- `asyncio` — non-blocking message processing

## Architecture

```
User Message
    │
    ▼
[Telegram Bot API]
    │
    ▼
[Message Handler] ──→ [Sentiment Analyser] ──→ [Category Classifier]
    │                                                    │
    ▼                                                    ▼
[Database Layer] ◄───────────────────────────────────────┘
    │
    ▼
[Admin Report Generator] ──→ /report command
```

## Sample Interaction

```
Customer: "Your delivery took 3 weeks. Absolutely unacceptable."
Bot (internal): sentiment=-0.82, category=delivery, flagged=true

Customer: "Love the new packaging design, much better than before!"
Bot (internal): sentiment=+0.71, category=product, flagged=false

Admin: /report
Bot: "📊 Daily Feedback Report
      Messages: 47 | Avg Sentiment: -0.12
      🔴 Delivery: -0.45 (12 msgs) ← needs attention
      🟢 Product: +0.38 (8 msgs)
      🟡 Support: -0.08 (15 msgs)
      ⚠️ 3 messages flagged for urgent review"
```

## What This Demonstrates

- Production bot architecture: handlers, middleware, database, reporting
- Real-time NLP pipeline with scoring and classification
- Clean async patterns for Telegram bot development
- Database schema design for analytics workloads
- Admin tooling baked into the bot itself

## Running It

```bash
pip install python-telegram-bot
python bot.py  # runs in demo mode with mock messages — no token needed
```

---

*This is an architectural sample. Production deployment requires a Telegram Bot Token, persistent database, and hosting. The sentiment engine can be upgraded to use transformers (BERT/DistilBERT) for significantly better accuracy.*

"""
Customer Feedback Telegram Bot with Sentiment Scoring
======================================================

Architectural sample — demonstrates bot structure, sentiment analysis,
database patterns, and admin reporting. Runs in demo mode without a token.

Author: CASHMO Portfolio Sample
"""

import sqlite3
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
from enum import Enum

# ─── In production, uncomment:
# from telegram import Update
# from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes


# ─── Data Models ─────────────────────────────────────────────────

class Category(Enum):
    PRODUCT = "product"
    DELIVERY = "delivery"
    SUPPORT = "support"
    PRICING = "pricing"
    OTHER = "other"


@dataclass
class FeedbackMessage:
    user_id: int
    username: str
    text: str
    timestamp: datetime
    sentiment_score: float = 0.0
    category: Category = Category.OTHER
    flagged: bool = False
    message_id: Optional[int] = None


# ─── Sentiment Analyser ─────────────────────────────────────────

class SentimentAnalyser:
    """
    Lexicon-based sentiment scoring with intensity modifiers.

    Scores range from -1.0 (very negative) to +1.0 (very positive).
    In production, swap this for a fine-tuned DistilBERT model.
    """

    # Weighted word lists — positive words score +, negative score -
    POSITIVE_WORDS = {
        "love": 0.8, "great": 0.7, "excellent": 0.9, "amazing": 0.85,
        "good": 0.5, "better": 0.6, "best": 0.8, "happy": 0.7,
        "fast": 0.5, "helpful": 0.6, "perfect": 0.9, "fantastic": 0.85,
        "impressed": 0.7, "smooth": 0.5, "recommend": 0.6, "thanks": 0.4,
        "easy": 0.5, "quick": 0.5, "nice": 0.4, "beautiful": 0.6,
    }

    NEGATIVE_WORDS = {
        "terrible": -0.9, "awful": -0.85, "bad": -0.6, "horrible": -0.9,
        "slow": -0.5, "broken": -0.7, "worst": -0.9, "hate": -0.8,
        "disappointed": -0.7, "unacceptable": -0.8, "poor": -0.6,
        "frustrating": -0.7, "useless": -0.8, "waste": -0.6, "never": -0.3,
        "wrong": -0.5, "late": -0.5, "damaged": -0.7, "rude": -0.7,
        "expensive": -0.4, "overpriced": -0.6, "refund": -0.4,
    }

    # Intensity modifiers amplify the next word's score
    INTENSIFIERS = {"very": 1.3, "extremely": 1.5, "absolutely": 1.4, "really": 1.2, "so": 1.2}
    NEGATORS = {"not", "no", "never", "don't", "doesn't", "didn't", "isn't", "wasn't", "won't"}

    def score(self, text: str) -> float:
        """Compute sentiment score for a text string."""
        words = re.findall(r"\b\w+\b", text.lower())
        if not words:
            return 0.0

        total_score = 0.0
        modifier = 1.0
        negate = False

        for word in words:
            # Check for negators (flip the sign of the next sentiment word)
            if word in self.NEGATORS:
                negate = True
                continue

            # Check for intensifiers (amplify the next sentiment word)
            if word in self.INTENSIFIERS:
                modifier = self.INTENSIFIERS[word]
                continue

            # Score the word
            if word in self.POSITIVE_WORDS:
                score = self.POSITIVE_WORDS[word] * modifier
                total_score += -score if negate else score
                modifier = 1.0
                negate = False
            elif word in self.NEGATIVE_WORDS:
                score = self.NEGATIVE_WORDS[word] * modifier
                total_score += -score if negate else score
                modifier = 1.0
                negate = False

        # Normalise to [-1, 1] range
        normalised = max(-1.0, min(1.0, total_score / max(len(words) * 0.1, 1)))
        return round(normalised, 2)


# ─── Category Classifier ────────────────────────────────────────

class CategoryClassifier:
    """Keyword-based category detection. Simple but effective for structured feedback."""

    CATEGORY_KEYWORDS = {
        Category.DELIVERY: {"delivery", "shipping", "arrived", "late", "package", "tracking", "dispatch", "courier", "weeks"},
        Category.PRODUCT: {"product", "quality", "design", "packaging", "broken", "defective", "color", "size", "material"},
        Category.SUPPORT: {"support", "service", "agent", "response", "call", "email", "chat", "help", "representative", "rude"},
        Category.PRICING: {"price", "expensive", "cheap", "cost", "value", "overpriced", "discount", "refund", "money"},
    }

    def classify(self, text: str) -> Category:
        """Assign the most likely category based on keyword overlap."""
        words = set(re.findall(r"\b\w+\b", text.lower()))
        scores = {}

        for category, keywords in self.CATEGORY_KEYWORDS.items():
            overlap = words & keywords
            scores[category] = len(overlap)

        if max(scores.values()) == 0:
            return Category.OTHER

        return max(scores, key=scores.get)


# ─── Database Layer ──────────────────────────────────────────────

class FeedbackDatabase:
    """SQLite storage for feedback messages. Swap for PostgreSQL in production."""

    def __init__(self, db_path: str = ":memory:"):
        self.conn = sqlite3.connect(db_path)
        self._create_tables()

    def _create_tables(self) -> None:
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                text TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                sentiment_score REAL,
                category TEXT,
                flagged BOOLEAN DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_feedback_timestamp
            ON feedback(timestamp)
        """)
        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_feedback_category
            ON feedback(category)
        """)
        self.conn.commit()

    def store(self, msg: FeedbackMessage) -> int:
        """Insert a feedback record. Returns the row ID."""
        cursor = self.conn.execute(
            """INSERT INTO feedback (user_id, username, text, timestamp, sentiment_score, category, flagged)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (msg.user_id, msg.username, msg.text, msg.timestamp.isoformat(),
             msg.sentiment_score, msg.category.value, msg.flagged),
        )
        self.conn.commit()
        return cursor.lastrowid

    def get_daily_stats(self, target_date: Optional[datetime] = None) -> dict:
        """Aggregate daily feedback statistics."""
        if target_date is None:
            target_date = datetime.now()

        date_str = target_date.strftime("%Y-%m-%d")
        cursor = self.conn.execute(
            """SELECT category, COUNT(*) as count, AVG(sentiment_score) as avg_sentiment,
                      SUM(CASE WHEN flagged THEN 1 ELSE 0 END) as flagged_count
               FROM feedback
               WHERE timestamp LIKE ?
               GROUP BY category""",
            (f"{date_str}%",),
        )

        stats = {}
        total_messages = 0
        total_sentiment = 0.0

        for row in cursor.fetchall():
            category, count, avg_sentiment, flagged = row
            stats[category] = {
                "count": count,
                "avg_sentiment": round(avg_sentiment, 2),
                "flagged": flagged,
            }
            total_messages += count
            total_sentiment += avg_sentiment * count

        return {
            "date": date_str,
            "total_messages": total_messages,
            "avg_sentiment": round(total_sentiment / max(total_messages, 1), 2),
            "categories": stats,
            "flagged_total": sum(s["flagged"] for s in stats.values()),
        }


# ─── Report Generator ───────────────────────────────────────────

def format_daily_report(stats: dict) -> str:
    """Format stats into a Telegram-friendly report message."""
    if stats["total_messages"] == 0:
        return "📊 No feedback received today."

    lines = [
        f"📊 *Daily Feedback Report — {stats['date']}*",
        f"Messages: {stats['total_messages']} | Avg Sentiment: {stats['avg_sentiment']:+.2f}",
        "",
    ]

    # Sort categories by sentiment (worst first — those need attention)
    sorted_cats = sorted(
        stats["categories"].items(),
        key=lambda x: x[1]["avg_sentiment"],
    )

    for category, data in sorted_cats:
        sentiment = data["avg_sentiment"]
        if sentiment < -0.3:
            emoji = "🔴"
            note = " ← needs attention"
        elif sentiment < 0.1:
            emoji = "🟡"
            note = ""
        else:
            emoji = "🟢"
            note = ""

        lines.append(
            f"{emoji} {category.title()}: {sentiment:+.2f} ({data['count']} msgs){note}"
        )

    if stats["flagged_total"] > 0:
        lines.append(f"\n⚠️ {stats['flagged_total']} messages flagged for urgent review")

    return "\n".join(lines)


# ─── Bot Handlers (Telegram Integration) ────────────────────────
# In production, these connect to the Telegram Bot API

"""
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    '''Process incoming feedback messages.'''
    text = update.message.text
    user = update.effective_user

    # Score and classify
    sentiment = analyser.score(text)
    category = classifier.classify(text)
    flagged = sentiment < -0.6  # auto-flag very negative feedback

    msg = FeedbackMessage(
        user_id=user.id,
        username=user.username or user.first_name,
        text=text,
        timestamp=datetime.now(),
        sentiment_score=sentiment,
        category=category,
        flagged=flagged,
    )

    db.store(msg)

    # Auto-acknowledge flagged messages
    if flagged:
        await update.message.reply_text(
            "Thank you for your feedback. We've flagged this for priority review."
        )


async def handle_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    '''Admin command: generate daily report.'''
    stats = db.get_daily_stats()
    report = format_daily_report(stats)
    await update.message.reply_text(report, parse_mode="Markdown")


def run_bot(token: str) -> None:
    '''Start the Telegram bot.'''
    app = Application.builder().token(token).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CommandHandler("report", handle_report))
    app.run_polling()
"""


# ─── Demo Mode ───────────────────────────────────────────────────

SAMPLE_MESSAGES = [
    (101, "alice", "Your delivery took 3 weeks. Absolutely unacceptable."),
    (102, "bob", "Love the new packaging design, much better than before!"),
    (103, "charlie", "Product quality is great but the price seems a bit high."),
    (104, "diana", "Support agent was extremely helpful, resolved my issue in minutes."),
    (105, "eve", "Package arrived damaged. Very disappointed with the shipping."),
    (106, "frank", "Easy to use, fast delivery, happy customer!"),
    (107, "grace", "The worst customer service I've ever experienced. Rude and unhelpful."),
    (108, "henry", "Good product overall. Nothing special but does the job."),
    (109, "iris", "Tried to get a refund for weeks. Still waiting. Terrible experience."),
    (110, "james", "Really impressed with the build quality. Recommend to everyone."),
    (111, "kate", "Late delivery again. This is the third time."),
    (112, "leo", "Amazing value for the price. Best purchase this month."),
]


def run_demo():
    """Run the full pipeline with sample data — no Telegram token needed."""
    print("=" * 60)
    print("Customer Feedback Bot — Demo Mode")
    print("=" * 60)

    analyser = SentimentAnalyser()
    classifier = CategoryClassifier()
    db = FeedbackDatabase()  # in-memory for demo

    print(f"\nProcessing {len(SAMPLE_MESSAGES)} sample messages...\n")

    for user_id, username, text in SAMPLE_MESSAGES:
        sentiment = analyser.score(text)
        category = classifier.classify(text)
        flagged = sentiment < -0.6

        msg = FeedbackMessage(
            user_id=user_id,
            username=username,
            text=text,
            timestamp=datetime.now(),
            sentiment_score=sentiment,
            category=category,
            flagged=flagged,
        )

        db.store(msg)

        flag_indicator = " ⚠️ FLAGGED" if flagged else ""
        print(f"  [{sentiment:+.2f}] [{category.value:>10}] @{username}: {text[:60]}...{flag_indicator}")

    # Generate report
    stats = db.get_daily_stats()
    report = format_daily_report(stats)

    print(f"\n{'─' * 40}")
    print(report)
    print(f"\n✓ Demo complete. In production, this runs as a live Telegram bot.")


if __name__ == "__main__":
    run_demo()

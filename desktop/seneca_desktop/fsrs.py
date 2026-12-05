"""FSRS (Free Spaced Repetition Scheduler) matching packages/core/src/fsrs.ts."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

FSRSRating = Literal[1, 2, 3, 4]  # 1=Again, 2=Hard, 3=Good, 4=Easy
FSRSStateName = Literal["new", "learning", "review", "relearning"]

DEFAULT_WEIGHTS: tuple[float, ...] = (
    0.4872, 1.4003, 3.7145, 13.8206, 5.1618, 1.2298, 0.8975, 0.031,
    1.6474, 0.1367, 1.0461, 2.1072, 0.0793, 0.3246, 1.587, 0.2272, 2.8755,
)
REQUEST_RETENTION = 0.9
MAXIMUM_INTERVAL = 36500
FSRS_FACTOR = 19.0 / 81.0
FSRS_DECAY = -0.5


def _now_utc(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        dt = datetime.fromisoformat(normalized)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


@dataclass(slots=True)
class FSRSCardState:
    question_id: str
    quiz_id: str
    state: FSRSStateName
    stability: float
    difficulty: float
    elapsed_days: int
    scheduled_days: int
    reps: int
    lapses: int
    due: str
    last_review: str | None
    updated_at: str


@dataclass(slots=True)
class QuizQuestionRef:
    id: str
    quiz_id: str
    topic: str
    difficulty: int
    question: str


@dataclass(slots=True)
class DailyQueueItem:
    question_id: str
    quiz_id: str
    topic: str
    question: str
    state: FSRSStateName
    due: str
    retrievability: float
    is_new: bool


@dataclass(slots=True)
class WeakTopicSummary:
    topic: str
    question_count: int
    attempts: int
    correct_count: int
    accuracy: float
    total_lapses: int
    avg_difficulty: float
    avg_retrievability: float
    weakness_score: float


def create_initial_card_state(question_id: str, quiz_id: str, now: datetime | None = None) -> FSRSCardState:
    ts = _iso(_now_utc(now))
    return FSRSCardState(
        question_id=question_id,
        quiz_id=quiz_id,
        state="new",
        stability=0.0,
        difficulty=5.0,
        elapsed_days=0,
        scheduled_days=0,
        reps=0,
        lapses=0,
        due=ts,
        last_review=None,
        updated_at=ts,
    )


def forgetting_curve(elapsed_days: float, stability: float) -> float:
    if stability <= 0:
        return 0.0
    return math.pow(1.0 + (FSRS_FACTOR * max(0.0, elapsed_days)) / stability, FSRS_DECAY)


def card_retrievability(card: FSRSCardState, now: datetime | None = None) -> float:
    if card.state == "new" or not card.last_review or card.stability <= 0:
        return 0.0
    last_dt = _parse_iso(card.last_review)
    if not last_dt:
        return 0.0
    elapsed = max(0.0, (_now_utc(now) - last_dt).total_seconds() / 86400.0)
    return forgetting_curve(elapsed, card.stability)


def _init_difficulty(rating: int, w: tuple[float, ...]) -> float:
    return _clamp(w[4] - (rating - 3) * w[5], 1.0, 10.0)


def _init_stability(rating: int, w: tuple[float, ...]) -> float:
    return max(0.1, w[rating - 1])


def _next_difficulty(d: float, rating: int, w: tuple[float, ...]) -> float:
    nxt = d - w[6] * (rating - 3)
    return _clamp(w[7] * _init_difficulty(3, w) + (1.0 - w[7]) * nxt, 1.0, 10.0)


def _next_recall_stability(d: float, s: float, r: float, rating: int, w: tuple[float, ...]) -> float:
    hard_penalty = w[15] if rating == 2 else 1.0
    easy_bonus = w[16] if rating == 4 else 1.0
    growth = math.exp(w[8]) * (11.0 - d) * math.pow(s, -w[9]) * (math.exp((1.0 - r) * w[10]) - 1.0) * hard_penalty * easy_bonus
    return max(0.1, s * (1.0 + growth))


def _next_forget_stability(d: float, s: float, r: float, w: tuple[float, ...]) -> float:
    return max(0.1, w[11] * math.pow(d, -w[12]) * (math.pow(s + 1.0, w[13]) - 1.0) * math.exp((1.0 - r) * w[14]))


def _next_interval_days(stability: float, request_retention: float = REQUEST_RETENTION, max_interval: int = MAXIMUM_INTERVAL) -> int:
    raw = (stability / FSRS_FACTOR) * (math.pow(request_retention, 1.0 / FSRS_DECAY) - 1.0)
    return int(_clamp(round(raw), 1, max_interval))


def schedule_fsrs(
    previous: FSRSCardState,
    rating: FSRSRating,
    now: datetime | None = None,
    weights: tuple[float, ...] = DEFAULT_WEIGHTS,
    request_retention: float = REQUEST_RETENTION,
    maximum_interval: int = MAXIMUM_INTERVAL,
) -> FSRSCardState:
    current = _now_utc(now)
    last_dt = _parse_iso(previous.last_review)
    elapsed_days = max(0, int((current - last_dt).total_seconds() // 86400)) if last_dt else 0

    lapses = previous.lapses
    if previous.state == "new" or previous.reps == 0 or previous.stability <= 0:
        next_diff = _init_difficulty(rating, weights)
        next_stab = _init_stability(rating, weights)
        if rating == 1:
            next_state: FSRSStateName = "learning"
            scheduled_days = 0
            lapses += 1
        elif rating == 2:
            next_state = "learning"
            scheduled_days = 1
        else:
            next_state = "review"
            scheduled_days = _next_interval_days(next_stab, request_retention, maximum_interval)
    else:
        r = forgetting_curve(elapsed_days, previous.stability)
        next_diff = _next_difficulty(previous.difficulty, rating, weights)
        if rating == 1:
            next_stab = _next_forget_stability(next_diff, previous.stability, r, weights)
            next_state = "relearning"
            scheduled_days = 0
            lapses += 1
        else:
            next_stab = _next_recall_stability(next_diff, previous.stability, r, rating, weights)
            next_state = "review"
            scheduled_days = max(1, _next_interval_days(next_stab, request_retention, maximum_interval))

    due_dt = current + timedelta(minutes=10) if scheduled_days == 0 else current + timedelta(days=scheduled_days)
    now_iso = _iso(current)

    return FSRSCardState(
        question_id=previous.question_id,
        quiz_id=previous.quiz_id,
        state=next_state,
        stability=round(next_stab, 4),
        difficulty=round(next_diff, 4),
        elapsed_days=elapsed_days,
        scheduled_days=scheduled_days,
        reps=previous.reps + 1,
        lapses=lapses,
        due=_iso(due_dt),
        last_review=now_iso,
        updated_at=now_iso,
    )


def daily_quiz_queue(
    questions: list[QuizQuestionRef],
    states_by_qid: dict[str, FSRSCardState],
    now: datetime | None = None,
    limit: int = 20,
) -> list[DailyQueueItem]:
    current = _now_utc(now)
    due_items: list[DailyQueueItem] = []
    for q in questions:
        st = states_by_qid.get(q.id) or create_initial_card_state(q.id, q.quiz_id, current)
        due_dt = _parse_iso(st.due)
        if due_dt and due_dt > current:
            continue
        due_items.append(
            DailyQueueItem(
                question_id=q.id,
                quiz_id=q.quiz_id,
                topic=q.topic,
                question=q.question,
                state=st.state,
                due=st.due,
                retrievability=card_retrievability(st, current),
                is_new=(st.state == "new"),
            )
        )

    due_items.sort(
        key=lambda item: (
            1 if item.is_new else 0,
            round(item.retrievability, 4) if not item.is_new else 0.0,
            item.due,
        )
    )
    return due_items[: max(1, limit)]


def compute_weak_topics(
    questions: list[QuizQuestionRef],
    states_by_qid: dict[str, FSRSCardState],
    reviews: list[dict],
    now: datetime | None = None,
) -> list[WeakTopicSummary]:
    current = _now_utc(now)
    buckets: dict[str, dict] = {}
    q_to_topic: dict[str, str] = {}

    for q in questions:
        topic = q.topic.strip() or "General"
        q_to_topic[q.id] = topic
        b = buckets.setdefault(
            topic,
            {"qids": set(), "attempts": 0, "correct": 0, "lapses": 0, "diff_sum": 0.0, "diff_cnt": 0, "ret_sum": 0.0, "ret_cnt": 0},
        )
        b["qids"].add(q.id)
        st = states_by_qid.get(q.id)
        if st:
            b["lapses"] += st.lapses
            b["diff_sum"] += st.difficulty
            b["diff_cnt"] += 1
            if st.state != "new":
                b["ret_sum"] += card_retrievability(st, current)
                b["ret_cnt"] += 1

    for rev in reviews:
        topic = q_to_topic.get(str(rev.get("question_id", "")))
        if not topic or topic not in buckets:
            continue
        buckets[topic]["attempts"] += 1
        if rev.get("correct"):
            buckets[topic]["correct"] += 1

    summaries: list[WeakTopicSummary] = []
    for topic, b in buckets.items():
        attempts = b["attempts"]
        accuracy = (b["correct"] / attempts) if attempts > 0 else 0.5
        avg_diff = (b["diff_sum"] / b["diff_cnt"]) if b["diff_cnt"] > 0 else 5.0
        avg_ret = (b["ret_sum"] / b["ret_cnt"]) if b["ret_cnt"] > 0 else 0.0
        error_rate = (1.0 - accuracy) if attempts > 0 else 0.35
        weakness = round(error_rate * 50.0 + b["lapses"] * 12.0 + (avg_diff / 10.0) * 20.0 + (1.0 - avg_ret) * 18.0, 2)
        summaries.append(
            WeakTopicSummary(
                topic=topic,
                question_count=len(b["qids"]),
                attempts=attempts,
                correct_count=b["correct"],
                accuracy=round(accuracy, 4),
                total_lapses=b["lapses"],
                avg_difficulty=round(avg_diff, 2),
                avg_retrievability=round(avg_ret, 4),
                weakness_score=weakness,
            )
        )

    summaries.sort(key=lambda s: (-s.weakness_score, s.accuracy, s.topic))
    return summaries

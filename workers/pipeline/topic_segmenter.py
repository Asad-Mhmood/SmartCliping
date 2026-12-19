"""
Stage 4 — Topic Segmentation
Chunk the transcript, ask the LLM to find topic boundaries, and persist TopicRows.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import List

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# Rough chars-per-token estimate for token budgeting without tiktoken
_CHARS_PER_TOKEN = 4


def segment_topics(video_id: str, segments: List[dict], db: Session) -> List[dict]:
    """
    Identify topic blocks from word-level segments.
    Returns a list of topic dicts with keys: id, start_sec, end_sec, summary, text.
    """
    from database import TopicRow

    # Cache check — if topics already exist, return them
    existing = db.query(TopicRow).filter(TopicRow.video_id == video_id).all()
    if existing:
        logger.info("Topic cache hit for video %s (%d topics)", video_id, len(existing))
        return [_row_to_dict(r) for r in existing]

    # Build sentence-level chunks with timestamps
    sentences = _build_sentences(segments)
    windows = _make_windows(sentences)

    logger.info("Segmenting %d windows for video %s", len(windows), video_id)

    all_topics = []
    for window in windows:
        topics = _call_planner(window)
        all_topics.extend(topics)

    # Merge duplicate/overlapping topics from window overlaps
    merged = _merge_topics(all_topics, sentences)

    # Persist
    for t in merged:
        row = TopicRow(
            id=t["id"],
            video_id=video_id,
            start_sec=t["start_sec"],
            end_sec=t["end_sec"],
            summary=t["summary"],
            text=t["text"],
        )
        db.add(row)
    db.commit()

    logger.info("Topics stored: %d for video %s", len(merged), video_id)
    return merged


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_sentences(segments: List[dict]) -> List[dict]:
    """
    Group word-level segments into sentence-level chunks
    by splitting on sentence-ending punctuation.
    """
    sentences = []
    current_words = []
    current_start = None

    for seg in segments:
        if current_start is None:
            current_start = seg["start"]
        current_words.append(seg["text"])
        text = " ".join(current_words).strip()

        if text.endswith((".", "!", "?", "...", '."', '!"', '?"')):
            sentences.append({
                "start": current_start,
                "end": seg["end"],
                "text": text,
            })
            current_words = []
            current_start = None

    # Flush any remaining words
    if current_words:
        sentences.append({
            "start": current_start,
            "end": segments[-1]["end"],
            "text": " ".join(current_words).strip(),
        })

    return sentences


def _make_windows(sentences: List[dict]) -> List[dict]:
    """
    Slide a token window over the sentences list.
    Each window: { text, start_sec, end_sec, sentence_indices }.
    """
    from config import settings

    target_tokens = settings.topic_window_tokens
    overlap_tokens = settings.topic_window_overlap_tokens

    windows = []
    i = 0
    while i < len(sentences):
        window_sents = []
        token_count = 0
        j = i
        while j < len(sentences):
            tokens = len(sentences[j]["text"]) // _CHARS_PER_TOKEN
            if token_count + tokens > target_tokens and window_sents:
                break
            window_sents.append(sentences[j])
            token_count += tokens
            j += 1

        windows.append({
            "start_sec": window_sents[0]["start"],
            "end_sec": window_sents[-1]["end"],
            "text": " ".join(s["text"] for s in window_sents),
            "sentence_indices": list(range(i, j)),
        })

        # Overlap: step back by overlap_tokens worth of sentences
        overlap_chars = overlap_tokens * _CHARS_PER_TOKEN
        stepped = 0
        while j > i + 1 and stepped < overlap_chars:
            j -= 1
            stepped += len(sentences[j]["text"])
        i = j

    return windows


def _call_planner(window: dict) -> List[dict]:
    """Call the LangGraph planner node for this window."""
    from agent.nodes.planner import run_planner

    return run_planner(
        text=window["text"],
        start_sec=window["start_sec"],
        end_sec=window["end_sec"],
    )


def _merge_topics(topics: List[dict], sentences: List[dict]) -> List[dict]:
    """
    Remove duplicates from window overlaps by merging topics whose
    time ranges overlap by more than 50%.
    """
    if not topics:
        return []

    topics = sorted(topics, key=lambda t: t["start_sec"])
    merged = [topics[0].copy()]

    for t in topics[1:]:
        last = merged[-1]
        overlap = min(last["end_sec"], t["end_sec"]) - max(last["start_sec"], t["start_sec"])
        last_dur = last["end_sec"] - last["start_sec"]
        if last_dur > 0 and overlap / last_dur > 0.5:
            # Extend the existing topic
            last["end_sec"] = max(last["end_sec"], t["end_sec"])
            last["text"] = last["text"] + " " + t.get("text", "")
        else:
            merged.append(t.copy())

    # Assign stable IDs
    for t in merged:
        if "id" not in t or not t["id"]:
            t["id"] = uuid.uuid4().hex

    return merged


def _row_to_dict(row) -> dict:
    return {
        "id": row.id,
        "start_sec": row.start_sec,
        "end_sec": row.end_sec,
        "summary": row.summary,
        "text": row.text,
    }

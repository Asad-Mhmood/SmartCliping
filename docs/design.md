# Design Notes

This file captures implementation decisions that deviate from or extend the original design document.

## SQLite WAL mode
WAL (Write-Ahead Log) mode is enabled at engine connect time so reads and writes can happen concurrently without blocking. This is important because pipeline stages write rows while the API serves polling requests.

## LLM logging
Every LLM input and output is written to `data/llm_logs/<date>_<call_id>.json`. This supports both debugging and offline evaluation without re-running the pipeline.

## Transcript caching
Both transcription and topic segmentation check the database before running. If a row already exists for a video, the stage is skipped. This makes reruns fast during development.

## Scorer before critic
The scorer runs on all candidates. The critic only runs on the top `CRITIC_TOP_K` by final_score. This controls LLM cost while still catching bad clips in the set that will actually be shown to the user.

## Candidate deduplication
Before persisting, candidates with more than 80% temporal overlap are deduplicated. This prevents the ranker from selecting near-identical clips from adjacent topic windows.

## Face tracking fallback
MediaPipe face detection samples 4 frames evenly distributed across the clip. If no face is detected in any frame, the crop falls back to centre. This handles slides, screencasts, and b-roll without crashing.

## Feature flags
YouTube publishing is disabled by default via `ENABLE_YOUTUBE_PUBLISHING=false`. This prevents accidental uploads during development and keeps the OAuth flow out of the critical path.

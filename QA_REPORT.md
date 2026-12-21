# Boljup v2 — Verification record

Date: 2026-12-21

## Changes from the initial package

- Explicit mentor-approved Google News RSS integration; safe XML parsing, limits, deduplication, publisher and timestamps.
- Independent MCP worker deadlines, bounded retries, partial results, sanitized error reporting.
- Constrained local planner with rule fallback, session follow-ups, explicit missing city handling.
- Read-only services with fixed endpoints, no API keys, no fact generation by LLM.
- Streamlit progress feedback, live source labeling, trace, and test-only synthetic UI verification.
- Submission builder refuses a placeholder video URL and excludes dependency environments and caches.

## Development verification

Environment: Linux, Python 3.12.16, MCP SDK 1.29.0, Streamlit 1.68.0. Intended target: Windows PowerShell, Python 3.11.9, local Ollama.

The full automated suite (routing, data parsing, real local MCP stdio protocol, Streamlit AppTest) passed: 44 tests. These tests include mocked upstream responses and synthetic UI fixtures; they are not evidence of actual current weather or news.

Live smoke was attempted in the development environment. Both real MCP processes initialized and called their tools. Both upstream services returned `upstream_unavailable` after a retry; the smoke check reported FAILED. External source reachability and the local Qwen3 route remain to be verified on the student's Windows laptop. No successful live data retrieval or model-answer generation is claimed.

## Before submission

Run all tests and `smoke.py` on the Windows laptop, then exercise the README's interactive examples. Record actual live results and update this report with the verified target-machine outcome if desired. Insert a real public video URL using video_link.txt; test access in an incognito browser.

## Windows interactive verification (student log)

Eight browser scenarios were observed: current weather, tomorrow follow-up, AI news, Python news (ambiguous results), combined weather/news, unknown city, empty news and Russian weather. Response times: 6.45, 3.19, 6.45, 3.59, 12.11, 8.53, 3.22, 4.22 seconds. Both live sources and Ollama routing were observed. The separate smoke command and Windows automated suite were not supplied.

Boljup branding and Python search disambiguation / duplicate excerpt suppression were added afterward; rerun tests and live checks. The unknown-city trace showed two attempts, but does not identify the first failure; existing retry policy is unchanged.

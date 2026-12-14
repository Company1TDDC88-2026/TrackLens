# Nightly quality report

Pipeline 261000 · commit 01234567 · 2026-11-05T02:25:00+00:00

| Goal | Measure | Value | Target | Met | Requirement |
|---|---|---|---|---|---|
| Performance | Notification latency p95 | 0.62 s | <= 1 s | yes | NFR-001 |
| Performance | Clip latency p95 | 15.8 s | <= 2 s | no | NFR-002 \| #122 |
| Performance | Replay runs completed | – | – | – | – |
| Pipeline | Nightly pipeline ran | 1 | 1 | yes | Test plan: testing on main |

Suites without results (missing): capacity
Suites without results (invalid): fuzz

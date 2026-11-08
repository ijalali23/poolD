# Style Evaluation - v2 After Days 1-2

Status: scheduled for 2026-11-12 01:43 Eastern, before the Day 4 run.

## Question

Did the v2 visual style (multi-shot scenes, varied camera moves, impact zoom, scene transitions) hurt growth compared with the Page's recent videos?
If it did, switch back to v1 for Days 4-10.
Either way, v2 stays in the template and can be turned on again with one edit (`"style"` in `videos/manifest.json`).

## Data

Facebook, through Upload-Post, reports only views, likes and comments per video.
It gives no watch time or retention, so the comparison uses:

- Views per video.
- Engagement rate: (likes + comments) / views.

Series videos: Day 01 and Day 02, from `post_request_id` in `usage/ledger.csv`.
Day 01 will be about 64 hours old and Day 02 about 40 hours old.

Baseline: the Page's 10 most recent videos before the series, listed in `usage/baseline-posts.json`.
They are 4-11 days old, so most of their views are already in.

## Decision rule

Switch to v1 only if both are true:

1. The median views of Days 01-02 are below 70% of the baseline median views.
2. The Days 01-02 engagement rate is below the baseline's median engagement rate.

Otherwise keep v2.
If either series video failed to post, make no change and say so.

## Caveats

- Two videos are a very small sample, and the topic and posting day move views far more than visual style does.
- Days 01-02 are younger than the baseline videos, which biases the comparison against v2; the 70% threshold allows for that.
- The baseline videos came from a different pipeline and covered different topics.
- Treat the result as a guard against a clear drop, not as proof that one style is better.

## Result

To be filled in by the evaluation run.

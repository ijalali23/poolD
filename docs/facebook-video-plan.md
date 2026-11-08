# Facebook Video Series - 10-Day Execution Plan

Status: approved and scheduled.
Last updated: 2026-11-07.
The template, scripts and daily procedure live in `facebook-series/` (see `facebook-series/RUNBOOK.md`).

## Goal

Publish one explainer video per day for 10 days on Facebook only.
Audience: mostly aged 45-66+, 56% in the USA.
Style: Remotion motion graphics plus photoreal 3D (real photos and AI stills given depth and camera motion).
Every video gets a recorded token and credit cost so we can drive cost per video down over the series.

## Why these topics fit the audience

- Social Security, Medicare and retirement are the top money concerns for people 55+, and they search for them directly.
- Scams are a high-share topic: people share warnings with parents and friends, which is the main way Facebook distributes video to this age group.
- Election and stock market explainers ride news that is already in their feed, which lifts reach in the first hours.
- Severe weather safety is practical, evergreen and highly shareable.
- All of these are "explain it to me plainly" topics, which suits a calm 2-3 minute narrated format with large captions.

## Schedule

Day 0 (the reusable template) was built and test-rendered on 2026-11-07; Days 1-10 each produce one video.
Topics are ordered so the most time-sensitive ones go first.

| Day | Date | Topic | Why this slot |
| --- | --- | --- | --- |
| 0 | Sat Nov 7 | Build template, brand kit, voice, pipeline | Done, logged separately |
| 1 | Mon Nov 9 | Why Did Americans Just Vote the Way They Did? | Midterms were Nov 3, interest fades fast |
| 2 | Tue Nov 10 | Medicare Explained: What Every American Over 60 Should Know | Open enrollment ends Dec 7 |
| 3 | Wed Nov 11 | Social Security 2027: How Much More Will Americans Receive? | 2027 COLA was announced in October |
| 4 | Thu Nov 12 | How to Recognise the Latest Scams Targeting American Seniors | Holiday scam season starts now |
| 5 | Fri Nov 13 | Why Is the US Stock Market Moving? Explained in 3 Minutes | Uses that week's real market data |
| 6 | Sat Nov 14 | The Retirement Mistake That Could Cost You Thousands | Ties to the Dec 31 RMD deadline |
| 7 | Sun Nov 15 | What to Do When a Tornado (or Winter Storm) Warning Hits | November is off-season for tornadoes, so add winter storms |
| 8 | Mon Nov 16 | 2027 Tax Changes for Americans Over 65 | Approved proposal |
| 9 | Tue Nov 17 | Required Minimum Distributions: The December 31 Deadline Explained | Approved proposal |
| 10 | Wed Nov 18 | How to Cut Your Winter Heating Bill (and Get Help Paying It) | Approved proposal |

## Format

- Aspect ratio 4:5 (1080x1350) for the Facebook feed, where this age group watches most.
- Length 2-3 minutes, hook in the first 3 seconds, the answer stated within the first 20 seconds.
- Burned-in captions at a large size and high contrast, since most feed video plays muted.
- Calm, clear American English voiceover at a slightly slower pace.
- Every number shown on screen is sourced, with the source on screen and in the post text.

## How the "realistic 3D" works

Fully modelled photoreal 3D is slow and expensive to render and still looks synthetic for people and places.
The approach that reads as real on a phone screen is:

1. Real photos first: public-domain US government imagery (NOAA, NWS, SSA, CMS, Library of Congress) and Wikimedia Commons with compatible licenses.
2. AI stills only where no real photo exists, generated photoreal and never depicting real, identifiable people.
   ElevenLabs (Seedream 5 Pro) generates them until Higgsfield has credits again, and each run checks the Higgsfield balance and switches automatically.
3. Each still gets a slow perspective camera move in Remotion, which gives a convincing 3D feel.
4. True 3D in Remotion (`@remotion/three`) only for objects and data: coins, a Social Security card, a 3D bar chart, a US map with extruded states.
5. AI-generated imagery is labelled in the post per Meta's AI content policy.

The election video uses only real photos and real results data, and stays strictly non-partisan.

## Pipeline per video

Each daily run does the same fixed steps, with no exploration:

1. Research: at most 5 web searches, facts written to `videos/dayNN/facts.json` with source links.
2. Script: written to `videos/dayNN/script.json` as scenes (narration, on-screen text, visual brief).
3. Assets: photos fetched and AI stills generated only for scenes that need them.
4. Voiceover: one ElevenLabs generation with a fixed voice chosen on Day 0.
5. Render: `npm run render -- --day NN` using the Day 0 template, so no new Remotion code is written per day.
6. QA: `npm run qa -- --day NN` extracts one frame per scene and checks duration and loudness, then the run reviews the frames.
7. Publish: upload to the "Wired That Way" Page and schedule for 10:00 AM Eastern, automatically, as approved.
8. Log: append usage to `usage/ledger.csv`.

## Scheduler

- One scheduled task per day, each starting a fresh cloud session, so no single session grows large and expensive.
- Production starts at 2:41 AM Eastern, well before the posting slot, so a failed run can be retried the same day.
- The video is scheduled to go live at 10:00 AM Eastern (7:00 AM Pacific), when older US users are most active on Facebook.
- The schedule reads from `videos/manifest.json`, so changing a topic or date is a one-line edit, not a new task.
- If a run fails, it posts nothing and reports the failure instead of publishing a half-finished video.

## Token and cost tracking

Every run records one row in `usage/ledger.csv`:

| Column | Source |
| --- | --- |
| day, topic | manifest |
| input, output, cache read, cache write tokens | the session's final result event |
| model, cost in USD | the session's final result event |
| ElevenLabs and Higgsfield credits used | account balance before and after the run |
| render time, video length | render step |

Each run reads its own totals from the session API before it finishes, and the next run overwrites them with the final numbers.
A one-off close-out run on Nov 19 records Day 10's final totals and summarises the series.
Day 0 setup is logged as its own row so it is not hidden inside Day 1.

## How we reduce usage

- Build once, fill daily: the template and render script are written on Day 0, and daily runs only produce small JSON files.
- Short daily prompt that points to a fixed runbook in the repo, instead of re-explaining the task every day.
- A smaller, cheaper model for daily runs, with the larger model only for Day 0 template work.
- Capped research (5 searches) and no repeat generations of media.
- Reuse assets across videos: logo, intro, outro, lower thirds, the voice, background plates.
- Review the ledger after Days 3 and 6 and cut whichever step costs the most.

## Visual style v2

Added on 2026-11-08, adapted from ideas in an open-source short-video pipeline (curiosity-loop scripts, shot pacing, camera moves, transitions, a structured image prompt).

- Each photo scene cuts to a new shot about every 5 seconds, alternating wide shots and close-ups, instead of one image held for 15-25 seconds.
- Each shot has a named camera move (push in, pull out, pan, tilt, static), and consecutive shots never repeat a move.
- Key facts get a short punch-in zoom, and big numbers punch in when the count lands.
- Scenes change with a short dip through the background colour, or occasionally a slide.
- AI stills use a fixed five-part photoreal prompt with a standard list of things to avoid.
- Scripts follow curiosity-loop formulas, where each scene ends on the question the next one answers.

The original look is kept as style v1.
`"style"` in `facebook-series/videos/manifest.json` picks the style for every remaining day.
After Days 1-2, a check compares views and engagement with the Page's recent videos and switches back to v1 if growth clearly dropped (see `facebook-series/usage/style-evaluation.md`).

## Decisions

- Page: Wired That Way (not Wired Desi).
- Publishing: automatic, no manual approval step.
- Days 8-10: the proposed topics.
- AI stills: ElevenLabs now, Higgsfield once its credits are back.
- Voice: ElevenLabs "Chris - Calm Instructor", a warm, middle-aged American male voice.

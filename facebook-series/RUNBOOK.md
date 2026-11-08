# Daily Run - Wired That Way Explainer Series

This is the fixed procedure for each scheduled daily run.
Follow it step by step and do not explore beyond it, because every extra tool call costs tokens.
The plan and the reasons behind it are in `../docs/facebook-video-plan.md`.

## Ground rules

- Facebook only, Page "Wired That Way" (Upload-Post user `Shorts`, page id `1257317190807401`).
- The Page owner approved automatic publishing for this series on 2026-11-07, so call `upload_video` with `confirmed: true` once QA passes.
- Never publish a video that failed QA, and never publish twice: if the manifest says `posted`, stop.
- Every number on screen and in the post must come from a source you fetched today, recorded in `facts.json`.
- Strictly non-partisan for politics.
- No AI images of real, identifiable people, and none in the election video.
- Label AI images on screen (`aiGenerated: true`) and in the post text.
- Never retry a paid generation call.
  If one fails, use a real photo or a plain scene instead.
- Budget: at most 5 web searches, at most 3 AI stills, and 1 voiceover take (`generations_count: 1`).

## Steps

### 1. Set up

1. Check that the connector tools are present: use ToolSearch for `select:mcp__ElevenLabs__creative_generate_speech,mcp__CP_Posting__upload_video`.
   If either is missing, record `status=failed notes="connectors missing on scheduled task"` in the ledger, push, and stop.
   Do nothing else, because without them the video cannot be voiced or published.
2. Call `get_session` with no arguments and note your `session_id`.
3. Read `videos/manifest.json` and pick the entry whose `date` is today in `America/New_York`.
   If none matches, or its status is `posted`, stop and report that there was nothing to do.
4. Record the previous day's final usage: read its `session_id` from `usage/ledger.csv`, call `get_session` with it, and write the final `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens` and `cost_usd` with `npm run ledger -- day=NN ...`.
5. Write today's start row: `npm run ledger -- day=NN date=... topic="..." session_id=... model=... status=started`.
6. Run `npm ci` and `npm test`.

### 2. Research

Use at most 5 web searches.
Prefer primary sources: SSA, CMS/Medicare.gov, IRS, FTC, FBI IC3, NOAA/NWS, AP results, Federal Reserve and official exchange data.
Write `videos/dayNN/facts.json` as a list of `{ "claim", "value", "source", "url", "retrieved" }`.

### 3. Script

Write `videos/dayNN/script.json` in the same shape as `videos/day00/script.json`.
Do not set a `style` field: the render takes it from the manifest, so one edit there switches every remaining day.

Structure:

- 7 to 10 scenes and 330 to 420 words of narration in total (about 2.5 minutes).
- Scene 1 is a `title` scene, and its narration states the hook and promises the answer within 3 seconds.
- The direct answer to the title comes within the first 20 seconds.
- Use `stat` for the one key number, `bars3d` for any comparison over time, and `list` for steps or warning signs.
- End with an `outro` scene: heading "Follow Wired That Way", sub "A plain-English explainer every day".

Curiosity loop: every scene's last sentence opens the question the next scene answers, so viewers keep watching.
Pick the formula that fits the topic:

- Myth-buster: state the common belief, ask "but is that true?", explain the mechanism, then the real answer.
  Example: "You have probably heard Social Security is running out of money. Is that actually true?"
- Hidden cost: "Most people make this mistake without knowing it. It can cost thousands. Here is how it happens."
- What happens next: "Your 2027 check is going up. But one deduction comes out first. So how much do you really keep?"

Keep it calm and factual.
The hook creates curiosity, never fear, and never promises something the video does not deliver.

Writing for the ear: short sentences, plain words, numbers written as they are spoken ("two point eight percent").
Each scene's narration must end at the end of a sentence.

Shots (style v2): a scene with a photo cuts to a new shot about every 5 seconds.
Give each photo scene a `shots` list instead of a single `image`:

- Use 2-3 different photos per scene where good ones exist; one photo is also fine, because it is reused as a wide shot and then a close-up.
- `focus` is the point of interest as `[x%, y%]` of the image (for example a face, a sign or a document), which close-ups zoom towards.
- `move` is optional (`push_in`, `pull_out`, `pan_left`, `pan_right`, `tilt_up`, `tilt_down`, `static`); leave it out to let the template vary moves.
- Set `impact: true` on the shot that lands the key fact, for a short punch-in zoom.
  Use it at most twice per video.
- Each shot carries its own `credit` and `aiGenerated`.

Add a `post` object: `title` (under 100 characters), `description` (3-5 short lines plus the sources, and "Some images are AI-generated." when true) and `firstComment` (the full source list with links).

### 4. Images

All images go in `videos/dayNN/assets/`.

1. Real photos first: Wikimedia Commons (`https://commons.wikimedia.org/wiki/Special:FilePath/<File>?width=1600`), NOAA, NWS, SSA, CMS and other US government sites (public domain).
   Credit each photo in the scene's `credit` field with author and license.
2. For a scene with no suitable photo, generate an AI still.
   - Call Higgsfield `balance` first.
     If credits are above 0, use Higgsfield `generate_image` for stills from now on and update `aiStills.primary` in the manifest.
   - Otherwise call ElevenLabs `creative_generate_image` with `model_id: "bytedance-seedream-5-pro"` and `generations_count: 1`.
     Run it once with `estimate_only: true` first and record the credits.
   - Write every prompt in five parts, in this order:
     1. Subject and action: what is in frame and what is happening, concretely (for example "a retired couple's hands sorting printed Medicare letters on a kitchen table").
     2. Setting anchor: the American place and season, so images in one video feel like one world (for example "suburban Ohio kitchen, late autumn").
     3. Style: "photorealistic documentary photograph, natural colour, real textures".
     4. Lighting and camera: "soft window light, 35mm lens, eye level, shallow depth of field, vertical 4:5 composition, subject in the upper two thirds".
     5. Background and atmosphere: what sits behind the subject and the mood ("calm, uncluttered, warm").
   - End every prompt with: "Avoid: text, letters, logos, watermarks, recognisable real people, celebrities, politicians, distorted hands, extra fingers, cartoon, illustration, 3D render, CGI look, oversaturated colours."
   - Prefer hands, objects, places and people seen from behind or at a distance over close-up faces, which look artificial most often.
   - Poll `creative_get_flow_run_status`, then download the result URL with `curl -sSL -o`.
3. Check each image with `file`, and confirm it is a JPEG or PNG at least 1000 pixels wide.

### 5. Voiceover

1. Join every scene's `narration` with a blank line between scenes.
2. Call ElevenLabs `creative_generate_speech` with `voice_id: "Ybl2rQl8xw5yygQNwMmk"`, `model_id: "eleven_v4"` and `generations_count: 1`, after an `estimate_only` call to record the credits.
3. Poll `creative_get_flow_run_status`, then download the audio to `videos/dayNN/voiceover.mp3`.

### 6. Render and QA

1. Run `npm run render -- --day NN`, which takes about 3-6 minutes.
2. Run `npm run qa -- --day NN`.
   It extracts one frame per scene into `out/dayNN-qa/` and checks duration and loudness.
3. Look at every QA frame with the Read tool, at their small size.
   Frames are taken mid-scene, so with style v2 they show one shot of each scene; also check that close-ups are sharp and frame the subject rather than empty space.
   Check that the text is readable, nothing is clipped, captions do not cover headings, and there are no image artefacts.
4. If something is wrong, fix `script.json` (shorter heading, different image) and render again, at most twice.
   If QA still fails, set status `failed`, do not publish, and go to step 8.

### 7. Publish

1. `create_media_upload` with the file size from `stat -c %s out/dayNN.mp4`, then `curl -sS -X PUT -H "Content-Type: video/mp4" --data-binary @out/dayNN.mp4 "<upload_url>"`, then `complete_media_upload`.
2. Call `upload_video` with:
   - `user: "Shorts"`, `platforms: ["facebook"]` and `confirmed: true`
   - `title` and `description` from `script.json`'s `post`, and `firstComment` from `post.firstComment`
   - `platformOptions: { facebookPageId: "1257317190807401", facebookMediaType: "VIDEO" }`
   - `scheduledDate: "<date>T10:00:00"` and `timezone: "America/New_York"`.
     If it is already past 09:50 Eastern, omit `scheduledDate` to post now.
3. Poll `get_status` until it succeeds, then note the `request_id`.

### 8. Record and hand off

1. Call `get_session` again and write today's usage so far, plus `elevenlabs_credits`, `higgsfield_credits`, `images_generated`, `web_searches`, `video_seconds`, `render_seconds`, `post_request_id`, `style` (from the render output) and `status` (`scheduled`, `posted` or `failed`).
   The next run overwrites the token numbers with the final totals.
2. Set the day's `status` in `videos/manifest.json`.
3. Commit only `videos/dayNN/` (script, facts, timing, assets, voiceover) and the ledger and manifest changes, with a message like `Day NN: <topic>`.
   Do not commit `out/`.
   Then push to `claude/facebook-video-content-plan-zfuds8`, rebasing on the remote branch first.
4. On Day 10, also disable the daily scheduled task (`scheduler.dailyTriggerId` in the manifest) with `update_trigger` (`enabled: false`) so it does not fire again next November.
5. Finish with a summary of 5 lines or fewer: topic, status, post time, cost (tokens, USD, credits) and any problem.

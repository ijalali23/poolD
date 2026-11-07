import assert from "node:assert/strict";
import { test } from "node:test";
import { buildTimeline, chunkCaption, parseSilences, sceneBoundaries } from "./timing.mjs";

test("parseSilences reads ffmpeg silencedetect output", () => {
  const stderr = [
    "[silencedetect @ 0x1] silence_start: 4.21",
    "[silencedetect @ 0x1] silence_end: 5.02 | silence_duration: 0.81",
    "[silencedetect @ 0x1] silence_start: -0.01",
    "[silencedetect @ 0x1] silence_end: 0.2 | silence_duration: 0.21",
  ].join("\n");
  assert.deepEqual(parseSilences(stderr), [
    { start: 4.21, end: 5.02, duration: 0.81 },
    { start: 0, end: 0.2, duration: 0.21 },
  ]);
});

test("sceneBoundaries snaps to the pause nearest each estimate", () => {
  const narrations = ["a".repeat(100), "b".repeat(100)];
  const silences = [
    { start: 3.0, end: 3.4, duration: 0.4 },
    { start: 9.6, end: 10.4, duration: 0.8 },
  ];
  assert.deepEqual(sceneBoundaries(narrations, 20, silences), [10]);
});

test("sceneBoundaries falls back to the estimate when there are no pauses", () => {
  const narrations = ["a".repeat(50), "b".repeat(150)];
  assert.deepEqual(sceneBoundaries(narrations, 20, []), [5]);
});

test("sceneBoundaries stays monotonic and never reuses a pause", () => {
  const narrations = ["x".repeat(10), "y".repeat(10), "z".repeat(10)];
  const silences = [{ start: 3.2, end: 3.6, duration: 0.4 }];
  const [first, second] = sceneBoundaries(narrations, 10, silences);
  assert.ok(second > first);
});

test("chunkCaption keeps captions short and never crosses sentences", () => {
  const chunks = chunkCaption("Medicare open enrollment ends December seventh this year. Here is what to check first.");
  assert.ok(chunks.every((c) => c.split(" ").length <= 7 && c.length <= 40));
  assert.ok(chunks.some((c) => c.endsWith("year.")));
});

test("buildTimeline covers every frame without gaps", () => {
  const scenes = [
    { type: "title", heading: "A", narration: "One two three four. Five six." },
    { type: "outro", heading: "B", narration: "Seven eight nine ten." },
  ];
  const timeline = buildTimeline({ scenes, speechSeconds: 6, silences: [], fps: 30 });
  assert.equal(timeline.scenes[0].startFrame, 0);
  assert.equal(
    timeline.scenes[0].startFrame + timeline.scenes[0].durationInFrames,
    timeline.scenes[1].startFrame,
  );
  assert.equal(timeline.durationInFrames, Math.round(7.5 * 30));
  const lastCue = timeline.captions[timeline.captions.length - 1];
  assert.equal(lastCue.endFrame, 6 * 30);
});

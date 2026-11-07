// Pure timing helpers: scene boundaries from voiceover silences, and caption cues.

const MIN_SILENCE_SECONDS = 0.3;
const MAX_CAPTION_WORDS = 7;
const MAX_CAPTION_CHARS = 40;

export const parseSilences = (ffmpegStderr) => {
  const silences = [];
  let start = null;
  for (const line of ffmpegStderr.split("\n")) {
    const s = line.match(/silence_start: (-?[\d.]+)/);
    if (s) start = Math.max(0, Number(s[1]));
    const e = line.match(/silence_end: ([\d.]+) \| silence_duration: ([\d.]+)/);
    if (e && start !== null) {
      silences.push({ start, end: Number(e[1]), duration: Number(e[2]) });
      start = null;
    }
  }
  return silences;
};

const weight = (text) => Math.max(text.trim().length, 1);

// Expected boundary times if speech were evenly paced by character count.
export const estimateBoundaries = (narrations, totalSeconds) => {
  const total = narrations.reduce((sum, n) => sum + weight(n), 0);
  const out = [];
  let acc = 0;
  for (let i = 0; i < narrations.length - 1; i++) {
    acc += weight(narrations[i]);
    out.push((acc / total) * totalSeconds);
  }
  return out;
};

// For each expected boundary, snap to the nearest real pause after the
// previous boundary. Falls back to the estimate when no pause is near.
export const sceneBoundaries = (narrations, totalSeconds, silences) => {
  const estimates = estimateBoundaries(narrations, totalSeconds);
  const window = totalSeconds / narrations.length / 2;
  const candidates = silences.filter((s) => s.duration >= MIN_SILENCE_SECONDS);
  const result = [];
  let previous = 0;
  for (const estimate of estimates) {
    let best = null;
    for (const s of candidates) {
      const mid = (s.start + s.end) / 2;
      if (mid <= previous + 0.5) continue;
      const distance = Math.abs(mid - estimate);
      if (distance > window) continue;
      if (!best || distance < best.distance) best = { mid, distance };
    }
    const boundary = best ? best.mid : Math.max(estimate, previous + 0.5);
    result.push(boundary);
    previous = boundary;
  }
  return result;
};

const splitSentences = (text) =>
  text
    .replace(/\s+/g, " ")
    .trim()
    .split(/(?<=[.!?])\s+/)
    .filter(Boolean);

export const chunkCaption = (text) => {
  const chunks = [];
  for (const sentence of splitSentences(text)) {
    let current = [];
    for (const word of sentence.split(" ")) {
      const candidate = [...current, word].join(" ");
      if (current.length >= MAX_CAPTION_WORDS || (current.length > 0 && candidate.length > MAX_CAPTION_CHARS)) {
        chunks.push(current.join(" "));
        current = [];
      }
      current.push(word);
    }
    if (current.length) chunks.push(current.join(" "));
  }
  return chunks;
};

export const captionCues = (narration, startFrame, durationInFrames) => {
  const chunks = chunkCaption(narration);
  const total = chunks.reduce((sum, c) => sum + weight(c), 0);
  const cues = [];
  let cursor = startFrame;
  chunks.forEach((text, i) => {
    const isLast = i === chunks.length - 1;
    const length = isLast
      ? startFrame + durationInFrames - cursor
      : Math.round((weight(text) / total) * durationInFrames);
    cues.push({ text, startFrame: cursor, endFrame: cursor + length });
    cursor += length;
  });
  return cues;
};

// Builds the full props for the composition.
// speechSeconds is the voiceover length; tailSeconds holds the final scene.
export const buildTimeline = ({ scenes, speechSeconds, silences, fps, tailSeconds = 1.5 }) => {
  const narrations = scenes.map((s) => s.narration);
  const boundaries = sceneBoundaries(narrations, speechSeconds, silences);
  const edges = [0, ...boundaries, speechSeconds + tailSeconds].map((t) => Math.round(t * fps));
  const timed = scenes.map((scene, i) => ({
    scene,
    startFrame: edges[i],
    durationInFrames: edges[i + 1] - edges[i],
  }));
  const captions = timed.flatMap((t, i) => {
    // Captions follow speech, so the last scene's tail stays caption-free.
    const speechEnd = i === timed.length - 1 ? Math.round(speechSeconds * fps) : t.startFrame + t.durationInFrames;
    return captionCues(t.scene.narration, t.startFrame, speechEnd - t.startFrame);
  });
  return { scenes: timed, captions, durationInFrames: edges[edges.length - 1] };
};

// Narration pace used when there is no voiceover yet (silent previews).
export const WORDS_PER_SECOND = 2.5;

export const estimateSpeechSeconds = (scenes) =>
  scenes.reduce((sum, s) => sum + s.narration.trim().split(/\s+/).length, 0) / WORDS_PER_SECOND;

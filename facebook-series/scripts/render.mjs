// Usage: npm run render -- --day 01 [--preview] [--style v1|v2]
// Renders videos/dayNN/script.json (+ voiceover.mp3 if present) to out/dayNN.mp4.
// Style comes from --style, else script.json "style", else manifest "style", else v1.
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { buildTimeline, estimateSpeechSeconds, parseSilences } from "./timing.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const FPS = 30;
const HEADLESS_SHELL = "/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell";

const args = process.argv.slice(2);
const dayArg = args[args.indexOf("--day") + 1];
if (!args.includes("--day") || !dayArg) {
  console.error("Usage: npm run render -- --day 01 [--preview] [--style v1|v2]");
  process.exit(1);
}
const day = `day${dayArg.padStart(2, "0")}`;
const preview = args.includes("--preview");
const dayDir = path.join(root, "videos", day);
const script = JSON.parse(readFileSync(path.join(dayDir, "script.json"), "utf8"));
const manifest = JSON.parse(readFileSync(path.join(root, "videos", "manifest.json"), "utf8"));
const STYLES = ["v1", "v2"];
const styleArg = args.includes("--style") ? args[args.indexOf("--style") + 1] : undefined;
const style = styleArg ?? script.style ?? manifest.style ?? "v1";
if (!STYLES.includes(style)) {
  console.error(`Unknown style "${style}". Use one of: ${STYLES.join(", ")}`);
  process.exit(1);
}

const probeSeconds = (file) =>
  Number(
    execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", file])
      .toString()
      .trim(),
  );

// Loudness-normalise the voiceover to -16 LUFS (the usual target for social video)
// and measure its pauses so scene cuts land between sentences.
let audio = null;
let speechSeconds;
let silences = [];
const voiceover = path.join(dayDir, "voiceover.mp3");
if (existsSync(voiceover)) {
  const normalised = path.join(dayDir, "voiceover-norm.m4a");
  execFileSync("ffmpeg", ["-y", "-v", "error", "-i", voiceover, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", normalised]);
  audio = "voiceover-norm.m4a";
  speechSeconds = probeSeconds(normalised);
  const detect = spawnSync("ffmpeg", ["-i", normalised, "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"], { encoding: "utf8" });
  silences = parseSilences(detect.stderr);
} else if (preview) {
  speechSeconds = estimateSpeechSeconds(script.scenes);
  console.warn(`No voiceover.mp3: rendering a silent preview with estimated pacing (${speechSeconds.toFixed(1)}s).`);
} else {
  console.error(`Missing ${voiceover}. Add the voiceover, or pass --preview for a silent preview.`);
  process.exit(1);
}

const timeline = buildTimeline({ scenes: script.scenes, speechSeconds, silences, fps: FPS });
const inputProps = { title: script.title, style, audio, ...timeline };
writeFileSync(path.join(dayDir, "timing.json"), JSON.stringify({ speechSeconds, silences, ...timeline }, null, 2));

const serveUrl = await bundle({ entryPoint: path.join(root, "src", "index.ts"), publicDir: dayDir });
const composition = await selectComposition({ serveUrl, id: "Explainer", inputProps });
const outDir = path.join(root, "out");
mkdirSync(outDir, { recursive: true });
const outputLocation = path.join(outDir, `${day}${preview && !audio ? "-preview" : ""}${styleArg ? `-${style}` : ""}.mp4`);
const started = Date.now();
let lastLogged = -1;
await renderMedia({
  composition,
  serveUrl,
  codec: "h264",
  crf: 18,
  pixelFormat: "yuv420p",
  audioCodec: "aac",
  outputLocation,
  inputProps,
  browserExecutable: existsSync(HEADLESS_SHELL) ? HEADLESS_SHELL : null,
  chromiumOptions: { gl: "swangle" },
  onProgress: ({ progress }) => {
    const pct = Math.floor(progress * 10) * 10;
    if (pct !== lastLogged) {
      lastLogged = pct;
      console.log(`render ${pct}%`);
    }
  },
});
const renderSeconds = Math.round((Date.now() - started) / 1000);
const videoSeconds = (timeline.durationInFrames / FPS).toFixed(1);
console.log(JSON.stringify({ output: path.relative(root, outputLocation), style, videoSeconds: Number(videoSeconds), renderSeconds }));

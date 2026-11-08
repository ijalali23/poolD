// Usage: npm run qa -- --day 01 [--preview]
// Extracts one frame from the middle of every scene and checks loudness and duration,
// so a run can inspect a handful of stills instead of watching the whole video.
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const dayArg = args[args.indexOf("--day") + 1];
const day = `day${String(dayArg).padStart(2, "0")}`;
const styleSuffix = args.includes("--style") ? `-${args[args.indexOf("--style") + 1]}` : "";
const video = path.join(root, "out", `${day}${args.includes("--preview") ? "-preview" : ""}${styleSuffix}.mp4`);
if (!existsSync(video)) {
  console.error(`Missing ${video}. Render it first.`);
  process.exit(1);
}
const timing = JSON.parse(readFileSync(path.join(root, "videos", day, "timing.json"), "utf8"));
const framesDir = path.join(root, "out", `${day}${styleSuffix}-qa`);
mkdirSync(framesDir, { recursive: true });

const problems = [];
const frames = timing.scenes.map((s, i) => {
  const seconds = (s.startFrame + s.durationInFrames / 2) / 30;
  const file = path.join(framesDir, `scene${String(i + 1).padStart(2, "0")}-${s.scene.type}.jpg`);
  execFileSync("ffmpeg", ["-y", "-v", "error", "-ss", seconds.toFixed(2), "-i", video, "-frames:v", "1", "-vf", "scale=540:-1", "-q:v", "4", file]);
  if (s.durationInFrames < 60) problems.push(`scene ${i + 1} is under 2 seconds`);
  return path.relative(root, file);
});

const duration = Number(
  execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video]).toString().trim(),
);
if (duration < 60 || duration > 240) problems.push(`duration ${duration.toFixed(1)}s is outside 60-240s`);

const hasAudio = execFileSync("ffprobe", ["-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", video]).toString().trim() !== "";
let loudness = null;
if (hasAudio) {
  const r = spawnSync("ffmpeg", ["-i", video, "-af", "ebur128", "-f", "null", "-"], { encoding: "utf8" });
  const m = [...r.stderr.matchAll(/I:\s+(-?[\d.]+) LUFS/g)].pop();
  loudness = m ? Number(m[1]) : null;
  if (loudness === null || loudness < -19 || loudness > -13) problems.push(`loudness ${loudness} LUFS is outside -19 to -13`);
} else if (!args.includes("--preview")) {
  problems.push("video has no audio track");
}

console.log(JSON.stringify({ video: path.relative(root, video), duration: Number(duration.toFixed(1)), loudness, frames, problems }, null, 2));
process.exit(problems.length ? 2 : 0);

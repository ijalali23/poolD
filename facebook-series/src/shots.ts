// Pure planning for the v2 style: shots within a scene, camera moves and
// scene transitions. No React or Remotion imports, so it is unit-testable.

export type Style = "v1" | "v2";

export type CameraMove =
  | "push_in"
  | "pull_out"
  | "pan_left"
  | "pan_right"
  | "tilt_up"
  | "tilt_down"
  | "static";

export type ShotInput = {
  image: string;
  credit?: string;
  aiGenerated?: boolean;
  move?: CameraMove;
  // 1 shows the whole photo; higher values frame a closer detail.
  zoom?: number;
  // Point of interest as percentages of the image, used for close-ups.
  focus?: [number, number];
  impact?: boolean;
};

export type PlannedShot = Required<Omit<ShotInput, "credit" | "aiGenerated">> & {
  credit?: string;
  aiGenerated?: boolean;
  startFrame: number;
  durationInFrames: number;
};

export type TransitionKind = "fade" | "slide";

// Shots change every 4-6 seconds: brisker than one long hold, but calm
// enough for an older audience.
export const TARGET_SHOT_SECONDS = 5;
export const MIN_SHOT_SECONDS = 3.5;
export const MAX_SHOTS_PER_SCENE = 5;
export const SHOT_CROSSFADE_FRAMES = 8;
export const SCENE_TRANSITION_FRAMES = 14;

const MOVE_CYCLE: CameraMove[] = ["push_in", "pan_right", "tilt_down", "pull_out", "pan_left", "tilt_up"];
// Mostly gentle dips, with an occasional slide to mark a change of topic.
const TRANSITION_CYCLE: TransitionKind[] = ["fade", "slide", "fade"];

export const transitionFor = (sceneIndex: number): TransitionKind =>
  TRANSITION_CYCLE[(sceneIndex - 1 + TRANSITION_CYCLE.length) % TRANSITION_CYCLE.length];

export const shotCount = (durationInFrames: number, fps: number) => {
  const seconds = durationInFrames / fps;
  const byPace = Math.max(1, Math.round(seconds / TARGET_SHOT_SECONDS));
  const byMinimum = Math.max(1, Math.floor(seconds / MIN_SHOT_SECONDS));
  return Math.min(byPace, byMinimum, MAX_SHOTS_PER_SCENE);
};

// Expands the scene's images into timed shots. With fewer images than shots,
// each photo is reused as alternating wide and close-up framings, so a single
// photo still gives a wide shot followed by a detail shot.
export const planShots = (
  inputs: ShotInput[],
  durationInFrames: number,
  fps: number,
  sceneIndex: number,
): PlannedShot[] => {
  if (inputs.length === 0) return [];
  const count = shotCount(durationInFrames, fps);
  const base = Math.floor(durationInFrames / count);
  const shots: PlannedShot[] = [];
  for (let i = 0; i < count; i++) {
    const input = inputs[i % inputs.length];
    const reuse = Math.floor(i / inputs.length);
    const isClose = reuse % 2 === 1;
    const startFrame = i * base;
    shots.push({
      image: input.image,
      credit: input.credit,
      aiGenerated: input.aiGenerated,
      move: input.move && reuse === 0 ? input.move : MOVE_CYCLE[(sceneIndex * 2 + i) % MOVE_CYCLE.length],
      zoom: reuse === 0 ? (input.zoom ?? 1) : isClose ? 1.55 : 1.15,
      focus: input.focus ?? [50, 45],
      impact: reuse === 0 ? (input.impact ?? false) : false,
      startFrame,
      durationInFrames: i === count - 1 ? durationInFrames - startFrame : base,
    });
  }
  return shots;
};

// Camera transform for a shot at progress t (0..1). Values are deliberately
// small: the goal is a steady, documentary feel, not motion for its own sake.
export const cameraTransform = (move: CameraMove, t: number, zoom: number) => {
  const lerp = (a: number, b: number) => a + (b - a) * t;
  const baseScale = 1.1 * zoom;
  switch (move) {
    case "push_in":
      return { scale: baseScale * lerp(1, 1.14), x: 0, y: 0, rotateX: lerp(1.5, 0), rotateY: 0 };
    case "pull_out":
      return { scale: baseScale * lerp(1.14, 1), x: 0, y: 0, rotateX: lerp(0, 1.5), rotateY: 0 };
    case "pan_left":
      return { scale: baseScale * 1.08, x: lerp(40, -40), y: 0, rotateX: 0, rotateY: lerp(-2.5, 2.5) };
    case "pan_right":
      return { scale: baseScale * 1.08, x: lerp(-40, 40), y: 0, rotateX: 0, rotateY: lerp(2.5, -2.5) };
    case "tilt_up":
      return { scale: baseScale * 1.08, x: 0, y: lerp(36, -36), rotateX: lerp(-2.5, 2.5), rotateY: 0 };
    case "tilt_down":
      return { scale: baseScale * 1.08, x: 0, y: lerp(-36, 36), rotateX: lerp(2.5, -2.5), rotateY: 0 };
    case "static":
      return { scale: baseScale * 1.04, x: 0, y: 0, rotateX: 0, rotateY: 0 };
  }
};

// A short punch-in at the start of an impact shot: up 6% then settle.
export const impactScale = (frame: number, fps: number) => {
  const t = frame / (fps * 0.5);
  if (t >= 1) return 1;
  return 1 + 0.06 * Math.sin(Math.PI * t);
};

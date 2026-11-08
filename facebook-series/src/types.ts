import type { ShotInput, Style } from "./shots";

export type SceneBase = {
  narration: string;
  // v2 only: extra images for this scene. When absent, `image` is used.
  shots?: ShotInput[];
};

export type TitleScene = SceneBase & {
  type: "title";
  heading: string;
  sub?: string;
  image?: string;
  credit?: string;
};

export type PhotoScene = SceneBase & {
  type: "photo";
  heading?: string;
  image: string;
  credit?: string;
  aiGenerated?: boolean;
};

export type StatScene = SceneBase & {
  type: "stat";
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  label: string;
  source?: string;
  image?: string;
};

export type Bar = { label: string; value: number };

export type Bars3dScene = SceneBase & {
  type: "bars3d";
  heading: string;
  bars: Bar[];
  prefix?: string;
  suffix?: string;
  decimals?: number;
  source?: string;
};

export type ListScene = SceneBase & {
  type: "list";
  heading: string;
  items: string[];
  image?: string;
};

export type OutroScene = SceneBase & {
  type: "outro";
  heading: string;
  sub?: string;
};

export type Scene =
  | TitleScene
  | PhotoScene
  | StatScene
  | Bars3dScene
  | ListScene
  | OutroScene;

export type CaptionCue = {
  text: string;
  startFrame: number;
  endFrame: number;
};

export type TimedScene = {
  scene: Scene;
  startFrame: number;
  durationInFrames: number;
};

export type VideoProps = {
  title: string;
  style: Style;
  scenes: TimedScene[];
  captions: CaptionCue[];
  audio: string | null;
  durationInFrames: number;
};

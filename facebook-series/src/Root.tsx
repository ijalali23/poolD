import React from "react";
import { Composition } from "remotion";
import { FPS, HEIGHT, WIDTH } from "./theme";
import type { VideoProps } from "./types";
import { Video } from "./Video";

const placeholder: VideoProps = {
  title: "Preview",
  style: "v1",
  scenes: [
    {
      scene: { type: "title", heading: "Run npm run render to load a day", narration: "" },
      startFrame: 0,
      durationInFrames: FPS * 3,
    },
  ],
  captions: [],
  audio: null,
  durationInFrames: FPS * 3,
};

export const Root: React.FC = () => (
  <Composition
    id="Explainer"
    component={Video}
    width={WIDTH}
    height={HEIGHT}
    fps={FPS}
    durationInFrames={placeholder.durationInFrames}
    defaultProps={placeholder}
    calculateMetadata={({ props }) => ({ durationInFrames: props.durationInFrames })}
  />
);

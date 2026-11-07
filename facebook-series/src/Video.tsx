import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame } from "remotion";
import { Bars3d } from "./scenes/Bars3d";
import { List, Outro, Photo, Stat, Title } from "./scenes/Basic";
import { theme } from "./theme";
import type { CaptionCue, Scene, VideoProps } from "./types";
import { BrandBadge } from "./ui";

const SceneView: React.FC<{ scene: Scene; seed: number }> = ({ scene, seed }) => {
  switch (scene.type) {
    case "title":
      return <Title scene={scene} seed={seed} />;
    case "photo":
      return <Photo scene={scene} seed={seed} />;
    case "stat":
      return <Stat scene={scene} seed={seed} />;
    case "bars3d":
      return <Bars3d scene={scene} />;
    case "list":
      return <List scene={scene} seed={seed} />;
    case "outro":
      return <Outro scene={scene} />;
  }
};

const Captions: React.FC<{ cues: CaptionCue[] }> = ({ cues }) => {
  const frame = useCurrentFrame();
  const cue = cues.find((c) => frame >= c.startFrame && frame < c.endFrame);
  if (!cue) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: theme.side - 16,
        right: theme.side - 16,
        bottom: 96,
        display: "flex",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          backgroundColor: "rgba(0,0,0,0.78)",
          borderRadius: 18,
          padding: "18px 30px",
          fontFamily: theme.font,
          fontWeight: 700,
          fontSize: 54,
          lineHeight: 1.22,
          color: theme.white,
          textAlign: "center",
        }}
      >
        {cue.text}
      </div>
    </div>
  );
};

export const Video: React.FC<VideoProps> = ({ scenes, captions, audio }) => (
  <AbsoluteFill style={{ backgroundColor: theme.navyDeep }}>
    {scenes.map((timed, i) => (
      <Sequence
        key={i}
        from={timed.startFrame}
        durationInFrames={timed.durationInFrames}
        premountFor={30}
      >
        <SceneView scene={timed.scene} seed={i} />
      </Sequence>
    ))}
    <BrandBadge />
    <Captions cues={captions} />
    {audio ? <Audio src={/^https?:\/\//.test(audio) ? audio : staticFile(audio)} /> : null}
  </AbsoluteFill>
);

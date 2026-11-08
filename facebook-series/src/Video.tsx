import React from "react";
import { AbsoluteFill, Audio, Easing, interpolate, Sequence, staticFile, useCurrentFrame } from "remotion";
import { Bars3d } from "./scenes/Bars3d";
import { List, Outro, Photo, Stat, Title } from "./scenes/Basic";
import { theme } from "./theme";
import type { CaptionCue, Scene, VideoProps } from "./types";
import { SCENE_TRANSITION_FRAMES, transitionFor, type TransitionKind } from "./shots";
import { BrandBadge, StyleContext } from "./ui";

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

// v2: the incoming scene animates in over the outgoing one, centred on the
// cut point, so scene timing (and voiceover sync) is unchanged.
// "fade" dips through the background colour so two headings never overlap.
const EnterTransition: React.FC<{ kind: TransitionKind; children: React.ReactNode }> = ({ kind, children }) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [0, SCENE_TRANSITION_FRAMES], [0, 1], {
    easing: Easing.inOut(Easing.cubic),
    extrapolateRight: "clamp",
  });
  if (kind === "slide") {
    return (
      <AbsoluteFill style={{ overflow: "hidden", transform: `translateX(${(1 - p) * 100}%)` }}>{children}</AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <AbsoluteFill style={{ backgroundColor: theme.navyDeep, opacity: interpolate(p, [0, 0.5], [0, 1], { extrapolateRight: "clamp" }) }} />
      <AbsoluteFill style={{ opacity: interpolate(p, [0.5, 1], [0, 1], { extrapolateLeft: "clamp" }) }}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Video: React.FC<VideoProps> = ({ style, scenes, captions, audio }) => {
  const half = style === "v2" ? Math.floor(SCENE_TRANSITION_FRAMES / 2) : 0;
  return (
    <StyleContext.Provider value={style}>
      <AbsoluteFill style={{ backgroundColor: theme.navyDeep }}>
        {scenes.map((timed, i) => {
          const lead = i > 0 ? half : 0;
          const trail = i < scenes.length - 1 ? SCENE_TRANSITION_FRAMES - half : 0;
          const view = <SceneView scene={timed.scene} seed={i} />;
          return (
            <Sequence
              key={i}
              from={timed.startFrame - lead}
              durationInFrames={timed.durationInFrames + lead + (style === "v2" ? trail : 0)}
              premountFor={30}
            >
              {style === "v2" && i > 0 ? <EnterTransition kind={transitionFor(i)}>{view}</EnterTransition> : view}
            </Sequence>
          );
        })}
        <BrandBadge />
        <Captions cues={captions} />
        {audio ? <Audio src={/^https?:\/\//.test(audio) ? audio : staticFile(audio)} /> : null}
      </AbsoluteFill>
    </StyleContext.Provider>
  );
};

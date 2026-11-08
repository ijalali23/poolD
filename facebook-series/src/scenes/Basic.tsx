import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { theme } from "../theme";
import type {
  ListScene,
  OutroScene,
  PhotoScene,
  StatScene,
  TitleScene,
} from "../types";
import { impactScale } from "../shots";
import { AccentBar, Content, Heading, PlainBackdrop, SceneBackground, StyleContext, useEnter } from "../ui";

export const Title: React.FC<{ scene: TitleScene; seed: number }> = ({
  scene,
  seed,
}) => {
  const sub = useEnter(12);
  return (
    <AbsoluteFill>
      <SceneBackground image={scene.image} credit={scene.credit} shots={scene.shots} seed={seed} dim={0.55} />
      <Content top={330}>
        <AccentBar />
        <Heading size={96}>{scene.heading}</Heading>
        {scene.sub ? (
          <div
            style={{
              marginTop: 32,
              fontFamily: theme.font,
              fontWeight: 700,
              fontSize: 44,
              color: theme.amber,
              opacity: sub,
            }}
          >
            {scene.sub}
          </div>
        ) : null}
      </Content>
    </AbsoluteFill>
  );
};

export const Photo: React.FC<{ scene: PhotoScene; seed: number }> = ({
  scene,
  seed,
}) => (
  <AbsoluteFill>
    <SceneBackground
      image={scene.image}
      credit={scene.credit}
      aiGenerated={scene.aiGenerated}
      shots={scene.shots}
      seed={seed}
      dim={scene.heading ? 0.45 : 0.2}
    />
    {scene.heading ? (
      <Content top={300}>
        <AccentBar />
        <Heading>{scene.heading}</Heading>
      </Content>
    ) : null}
  </AbsoluteFill>
);

const formatNumber = (value: number, decimals: number) =>
  value.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });

export const Stat: React.FC<{ scene: StatScene; seed: number }> = ({
  scene,
  seed,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const decimals = scene.decimals ?? 0;
  const progress = interpolate(frame, [6, 6 + fps * 1.4], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: (t) => 1 - Math.pow(1 - t, 3),
  });
  const label = useEnter(18);
  const style = React.useContext(StyleContext);
  const countEnd = 6 + Math.round(fps * 1.4);
  const punch = style === "v2" ? impactScale(Math.max(frame - countEnd, 0), fps) : 1;
  return (
    <AbsoluteFill>
      <SceneBackground
        image={scene.image}
        shots={scene.shots}
        seed={seed}
        dim={0.7}
        extraCredit={scene.source ? `Source: ${scene.source}` : undefined}
      />
      <Content top={330}>
        <AccentBar />
        <div
          style={{
            fontFamily: theme.font,
            fontWeight: 800,
            fontSize: 200,
            lineHeight: 1,
            color: theme.amber,
            letterSpacing: -4,
            fontVariantNumeric: "tabular-nums",
            transform: `scale(${punch})`,
            transformOrigin: "0% 50%",
          }}
        >
          {scene.prefix ?? ""}
          {formatNumber(scene.value * progress, decimals)}
          {scene.suffix ?? ""}
        </div>
        <div
          style={{
            marginTop: 28,
            fontFamily: theme.font,
            fontWeight: 700,
            fontSize: 56,
            lineHeight: 1.15,
            color: theme.white,
            opacity: label,
            transform: `translateY(${(1 - label) * 30}px)`,
          }}
        >
          {scene.label}
        </div>
      </Content>
    </AbsoluteFill>
  );
};

const ListItem: React.FC<{ text: string; index: number; delay: number }> = ({
  text,
  index,
  delay,
}) => {
  const p = useEnter(delay);
  return (
    <div
      style={{
        display: "flex",
        alignItems: "flex-start",
        gap: 24,
        marginTop: 34,
        opacity: p,
        transform: `translateX(${(1 - p) * 60}px)`,
      }}
    >
      <div
        style={{
          flex: "0 0 64px",
          height: 64,
          borderRadius: 32,
          backgroundColor: theme.amber,
          color: theme.navyDeep,
          fontFamily: theme.font,
          fontWeight: 800,
          fontSize: 36,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {index + 1}
      </div>
      <div
        style={{
          fontFamily: theme.font,
          fontWeight: 700,
          fontSize: 48,
          lineHeight: 1.2,
          color: theme.white,
          paddingTop: 4,
        }}
      >
        {text}
      </div>
    </div>
  );
};

export const List: React.FC<{ scene: ListScene; seed: number }> = ({
  scene,
  seed,
}) => {
  const { durationInFrames } = useVideoConfig();
  // Spread item reveals across the first 70% of the scene so each lands
  // roughly when the narrator reaches it.
  const step = (durationInFrames * 0.7) / Math.max(scene.items.length, 1);
  return (
    <AbsoluteFill>
      <SceneBackground image={scene.image} shots={scene.shots} seed={seed} dim={0.75} />
      <Content top={240}>
        <AccentBar />
        <Heading size={68}>{scene.heading}</Heading>
        {scene.items.map((item, i) => (
          <ListItem key={item} text={item} index={i} delay={10 + i * step} />
        ))}
      </Content>
    </AbsoluteFill>
  );
};

export const Outro: React.FC<{ scene: OutroScene }> = ({ scene }) => {
  const sub = useEnter(14);
  return (
    <AbsoluteFill>
      <PlainBackdrop />
      <Content top={380}>
        <AccentBar />
        <Heading size={88}>{scene.heading}</Heading>
        {scene.sub ? (
          <div
            style={{
              marginTop: 36,
              fontFamily: theme.font,
              fontWeight: 700,
              fontSize: 46,
              lineHeight: 1.25,
              color: theme.amber,
              opacity: sub,
            }}
          >
            {scene.sub}
          </div>
        ) : null}
      </Content>
    </AbsoluteFill>
  );
};

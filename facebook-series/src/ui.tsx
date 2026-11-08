import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  interpolate,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { cameraTransform, impactScale, planShots, SHOT_CROSSFADE_FRAMES, type PlannedShot, type ShotInput, type Style } from "./shots";
import { theme } from "./theme";

export const StyleContext = React.createContext<Style>("v1");

const assetSrc = (path: string) =>
  /^https?:\/\//.test(path) ? path : staticFile(path);

// Slow camera move through a still with perspective, giving it depth.
// The move direction is seeded so consecutive scenes do not repeat.
export const Backdrop: React.FC<{
  image: string;
  seed?: number;
  dim?: number;
}> = ({ image, seed = 0, dim = 0.45 }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const t = interpolate(frame, [0, durationInFrames], [0, 1], {
    easing: Easing.inOut(Easing.ease),
    extrapolateRight: "clamp",
  });
  const dir = seed % 2 === 0 ? 1 : -1;
  const scale = 1.12 + 0.12 * t;
  const rotateY = dir * interpolate(t, [0, 1], [-3, 3]);
  const rotateX = interpolate(t, [0, 1], [2, -1]);
  const panX = dir * interpolate(t, [0, 1], [-24, 24]);

  return (
    <AbsoluteFill style={{ backgroundColor: theme.navyDeep, perspective: 1400 }}>
      <AbsoluteFill
        style={{
          transform: `translateX(${panX}px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale(${scale})`,
          transformOrigin: "50% 50%",
        }}
      >
        <Img
          src={assetSrc(image)}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      <AbsoluteFill
        style={{
          background: `linear-gradient(180deg, rgba(6,17,28,${dim * 0.6}) 0%, rgba(6,17,28,${dim}) 45%, rgba(6,17,28,0.92) 100%)`,
        }}
      />
    </AbsoluteFill>
  );
};

// v2: a scene's images become timed shots, each with its own camera move,
// joined by short crossfades. Close-ups zoom towards the shot's focus point.
const ShotLayer: React.FC<{ shot: PlannedShot; fadeIn: boolean }> = ({ shot, fadeIn }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = interpolate(frame, [0, shot.durationInFrames + SHOT_CROSSFADE_FRAMES], [0, 1], {
    easing: Easing.inOut(Easing.ease),
    extrapolateRight: "clamp",
  });
  const cam = cameraTransform(shot.move, t, shot.zoom);
  const punch = shot.impact ? impactScale(frame, fps) : 1;
  const opacity = fadeIn ? interpolate(frame, [0, SHOT_CROSSFADE_FRAMES], [0, 1], { extrapolateRight: "clamp" }) : 1;
  return (
    <AbsoluteFill style={{ opacity, perspective: 1400 }}>
      <AbsoluteFill
        style={{
          transform: `translate(${cam.x}px, ${cam.y}px) rotateX(${cam.rotateX}deg) rotateY(${cam.rotateY}deg) scale(${cam.scale * punch})`,
          transformOrigin: `${shot.focus[0]}% ${shot.focus[1]}%`,
        }}
      >
        <Img src={assetSrc(shot.image)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: `${shot.focus[0]}% ${shot.focus[1]}%` }} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const ShotBackdrop: React.FC<{ shots: PlannedShot[]; dim: number }> = ({ shots, dim }) => (
  <AbsoluteFill style={{ backgroundColor: theme.navyDeep, overflow: "hidden" }}>
    {shots.map((shot, i) => (
      <Sequence
        key={i}
        from={shot.startFrame}
        durationInFrames={shot.durationInFrames + (i < shots.length - 1 ? SHOT_CROSSFADE_FRAMES : 0)}
      >
        <ShotLayer shot={shot} fadeIn={i > 0} />
      </Sequence>
    ))}
    <AbsoluteFill
      style={{
        background: `linear-gradient(180deg, rgba(6,17,28,${dim * 0.6}) 0%, rgba(6,17,28,${dim}) 45%, rgba(6,17,28,0.92) 100%)`,
      }}
    />
  </AbsoluteFill>
);

const ShotCredit: React.FC<{ shots: PlannedShot[]; extra?: string }> = ({ shots, extra }) => {
  const frame = useCurrentFrame();
  const shot = [...shots].reverse().find((s) => frame >= s.startFrame) ?? shots[0];
  return <Attribution lines={[extra, creditText(shot?.credit, shot?.aiGenerated)]} />;
};

export const creditText = (credit?: string, aiGenerated?: boolean) =>
  [credit, aiGenerated ? "AI-generated image" : null].filter(Boolean).join(" · ") || undefined;

export const Attribution: React.FC<{ lines: (string | undefined)[] }> = ({ lines }) => {
  const shown = lines.filter(Boolean);
  if (shown.length === 0) return null;
  return (
    <SmallPrint>
      {shown.map((line) => (
        <div key={line}>{line}</div>
      ))}
    </SmallPrint>
  );
};

// Background for any scene with photos. v1 keeps the original single slow
// move; v2 cuts between shots. Falls back to the plain backdrop.
export const SceneBackground: React.FC<{
  image?: string;
  credit?: string;
  aiGenerated?: boolean;
  shots?: ShotInput[];
  seed: number;
  dim: number;
  extraCredit?: string;
}> = ({ image, credit, aiGenerated, shots, seed, dim, extraCredit }) => {
  const style = React.useContext(StyleContext);
  const { durationInFrames, fps } = useVideoConfig();
  const inputs: ShotInput[] = shots?.length ? shots : image ? [{ image, credit, aiGenerated }] : [];
  if (inputs.length === 0) {
    return (
      <>
        <PlainBackdrop />
        <Attribution lines={[extraCredit]} />
      </>
    );
  }
  if (style === "v1") {
    return (
      <>
        <Backdrop image={inputs[0].image} seed={seed} dim={dim} />
        <Attribution lines={[extraCredit, creditText(inputs[0].credit, inputs[0].aiGenerated)]} />
      </>
    );
  }
  const planned = planShots(inputs, durationInFrames, fps, seed);
  return (
    <>
      <ShotBackdrop shots={planned} dim={dim} />
      <ShotCredit shots={planned} extra={extraCredit} />
    </>
  );
};

export const PlainBackdrop: React.FC = () => (
  <AbsoluteFill
    style={{
      background: `radial-gradient(circle at 30% 20%, #16314D 0%, ${theme.navy} 55%, ${theme.navyDeep} 100%)`,
    }}
  />
);

export const useEnter = (delay = 0) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - delay, fps, config: { damping: 200 } });
};

export const Heading: React.FC<{
  children: React.ReactNode;
  size?: number;
  delay?: number;
}> = ({ children, size = 76, delay = 0 }) => {
  const p = useEnter(delay);
  return (
    <div
      style={{
        fontFamily: theme.font,
        fontWeight: 800,
        fontSize: size,
        lineHeight: 1.08,
        color: theme.white,
        letterSpacing: -1,
        textShadow: "0 4px 24px rgba(0,0,0,0.5)",
        opacity: p,
        transform: `translateY(${(1 - p) * 40}px)`,
      }}
    >
      {children}
    </div>
  );
};

export const AccentBar: React.FC<{ delay?: number }> = ({ delay = 0 }) => {
  const p = useEnter(delay);
  return (
    <div
      style={{
        width: 120 * p,
        height: 10,
        borderRadius: 5,
        backgroundColor: theme.amber,
        marginBottom: 28,
      }}
    />
  );
};

export const SmallPrint: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => (
  <div
    style={{
      position: "absolute",
      right: theme.side,
      top: 132,
      fontFamily: theme.font,
      fontWeight: 500,
      fontSize: 24,
      color: theme.muted,
      opacity: 0.85,
      textAlign: "right",
      maxWidth: 700,
    }}
  >
    {children}
  </div>
);

export const BrandBadge: React.FC = () => (
  <div
    style={{
      position: "absolute",
      left: theme.side,
      top: 60,
      display: "flex",
      alignItems: "center",
      gap: 14,
      fontFamily: theme.font,
      fontWeight: 800,
      fontSize: 28,
      letterSpacing: 3,
      color: theme.white,
    }}
  >
    <div
      style={{
        width: 18,
        height: 18,
        borderRadius: 9,
        backgroundColor: theme.amber,
      }}
    />
    WIRED THAT WAY
  </div>
);

export const Content: React.FC<{
  children: React.ReactNode;
  top?: number;
}> = ({ children, top = 260 }) => (
  <div
    style={{
      position: "absolute",
      left: theme.side,
      right: theme.side,
      top,
    }}
  >
    {children}
  </div>
);

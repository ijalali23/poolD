import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { theme } from "./theme";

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

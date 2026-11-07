import React, { useMemo } from "react";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { theme } from "../theme";
import type { Bars3dScene } from "../types";
import { AccentBar, Content, Heading, PlainBackdrop, SmallPrint } from "../ui";

const CANVAS_TOP = 380;
const CANVAS_HEIGHT = 820;
const MAX_BAR_HEIGHT = 4;
const BAR_WIDTH = 1.1;
const GAP = 0.6;
const FOV = 35;

const cameraPosition = (frame: number, duration: number) => {
  const angle = interpolate(frame, [0, duration], [-0.32, 0.18]);
  const radius = 11.5;
  return new THREE.Vector3(
    Math.sin(angle) * radius,
    4.6,
    Math.cos(angle) * radius,
  );
};
const LOOK_AT = new THREE.Vector3(0, 1.6, 0);

const formatValue = (value: number, scene: Bars3dScene) =>
  `${scene.prefix ?? ""}${value.toLocaleString("en-US", {
    minimumFractionDigits: scene.decimals ?? 0,
    maximumFractionDigits: scene.decimals ?? 0,
  })}${scene.suffix ?? ""}`;

export const Bars3d: React.FC<{ scene: Bars3dScene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps, width, durationInFrames } = useVideoConfig();
  const max = Math.max(...scene.bars.map((b) => b.value), 1e-9);
  const span = scene.bars.length * BAR_WIDTH + (scene.bars.length - 1) * GAP;

  const bars = scene.bars.map((bar, i) => {
    const grow = spring({
      frame: frame - 10 - i * 6,
      fps,
      config: { damping: 18, mass: 0.8 },
    });
    const height = Math.max((bar.value / max) * MAX_BAR_HEIGHT * grow, 0.001);
    const x = -span / 2 + BAR_WIDTH / 2 + i * (BAR_WIDTH + GAP);
    return { ...bar, x, height, grow, highlight: i === scene.bars.length - 1 };
  });

  const camPos = cameraPosition(frame, durationInFrames);

  // Mirror the scene camera so HTML labels sit exactly on the 3D bars.
  const projector = useMemo(() => new THREE.PerspectiveCamera(FOV, width / CANVAS_HEIGHT, 0.1, 100), [width]);
  projector.position.copy(camPos);
  projector.lookAt(LOOK_AT);
  projector.updateMatrixWorld();
  const toScreen = (v: THREE.Vector3) => {
    const p = v.clone().project(projector);
    return { x: ((p.x + 1) / 2) * width, y: ((1 - p.y) / 2) * CANVAS_HEIGHT + CANVAS_TOP };
  };

  return (
    <AbsoluteFill>
      <PlainBackdrop />
      {scene.source ? <SmallPrint>Source: {scene.source}</SmallPrint> : null}
      <Content top={240}>
        <AccentBar />
        <Heading size={64}>{scene.heading}</Heading>
      </Content>
      <div style={{ position: "absolute", top: CANVAS_TOP, left: 0, width, height: CANVAS_HEIGHT }}>
        <ThreeCanvas width={width} height={CANVAS_HEIGHT} camera={{ fov: FOV, position: camPos.toArray() }}>
          <CameraRig position={camPos} />
          <ambientLight intensity={0.55} />
          <directionalLight position={[5, 10, 7]} intensity={1.6} />
          <directionalLight position={[-6, 4, -4]} intensity={0.35} color="#8FB8FF" />
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}>
            <planeGeometry args={[span + 4, 6]} />
            <meshStandardMaterial color="#10263D" roughness={0.9} />
          </mesh>
          {bars.map((bar) => (
            <mesh key={bar.label} position={[bar.x, bar.height / 2, 0]}>
              <boxGeometry args={[BAR_WIDTH, bar.height, BAR_WIDTH]} />
              <meshStandardMaterial
                color={bar.highlight ? theme.amber : "#5C86B0"}
                roughness={0.35}
                metalness={0.15}
              />
            </mesh>
          ))}
        </ThreeCanvas>
      </div>
      {bars.map((bar) => {
        const top = toScreen(new THREE.Vector3(bar.x, bar.height + 0.25, 0));
        const base = toScreen(new THREE.Vector3(bar.x, 0, BAR_WIDTH / 2 + 0.35));
        return (
          <React.Fragment key={bar.label}>
            <div
              style={{
                position: "absolute",
                left: top.x,
                top: top.y,
                transform: "translate(-50%, -100%)",
                fontFamily: theme.font,
                fontWeight: 800,
                fontSize: 40,
                color: bar.highlight ? theme.amber : theme.white,
                opacity: bar.grow,
                whiteSpace: "nowrap",
              }}
            >
              {formatValue(bar.value, scene)}
            </div>
            <div
              style={{
                position: "absolute",
                left: base.x,
                top: base.y,
                transform: "translate(-50%, 0)",
                fontFamily: theme.font,
                fontWeight: 700,
                fontSize: 30,
                color: theme.muted,
                whiteSpace: "nowrap",
              }}
            >
              {bar.label}
            </div>
          </React.Fragment>
        );
      })}
    </AbsoluteFill>
  );
};


const CameraRig: React.FC<{ position: THREE.Vector3 }> = ({ position }) => {
  const camera = useThree((state) => state.camera);
  camera.position.copy(position);
  camera.lookAt(LOOK_AT);
  camera.updateProjectionMatrix();
  return null;
};

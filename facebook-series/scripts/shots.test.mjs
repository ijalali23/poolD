import assert from "node:assert/strict";
import { test } from "node:test";
import { cameraTransform, impactScale, planShots, shotCount, transitionFor } from "../src/shots.ts";

const FPS = 30;

test("shotCount paces shots at about five seconds", () => {
  assert.equal(shotCount(4 * FPS, FPS), 1);
  assert.equal(shotCount(10 * FPS, FPS), 2);
  assert.equal(shotCount(20 * FPS, FPS), 4);
  assert.equal(shotCount(60 * FPS, FPS), 5);
});

test("shotCount never makes shots shorter than the minimum", () => {
  assert.equal(shotCount(6 * FPS, FPS), 1);
});

test("planShots covers the scene exactly with no gaps", () => {
  const shots = planShots([{ image: "a.jpg" }, { image: "b.jpg" }], 17 * FPS, FPS, 0);
  assert.equal(shots[0].startFrame, 0);
  for (let i = 1; i < shots.length; i++) {
    assert.equal(shots[i].startFrame, shots[i - 1].startFrame + shots[i - 1].durationInFrames);
  }
  const last = shots[shots.length - 1];
  assert.equal(last.startFrame + last.durationInFrames, 17 * FPS);
});

test("a single photo alternates a wide shot and a close-up", () => {
  const shots = planShots([{ image: "a.jpg", focus: [30, 40] }], 15 * FPS, FPS, 0);
  assert.equal(shots.length, 3);
  assert.equal(shots[0].zoom, 1);
  assert.equal(shots[1].zoom, 1.55);
  assert.deepEqual(shots[1].focus, [30, 40]);
});

test("consecutive shots never repeat the same camera move", () => {
  const shots = planShots([{ image: "a.jpg" }], 25 * FPS, FPS, 2);
  for (let i = 1; i < shots.length; i++) assert.notEqual(shots[i].move, shots[i - 1].move);
});

test("explicit move and impact apply only to the first use of an image", () => {
  const shots = planShots([{ image: "a.jpg", move: "static", impact: true }], 10 * FPS, FPS, 0);
  assert.equal(shots[0].move, "static");
  assert.equal(shots[0].impact, true);
  assert.equal(shots[1].impact, false);
});

test("planShots returns nothing without images", () => {
  assert.deepEqual(planShots([], 10 * FPS, FPS, 0), []);
});

test("camera moves stay subtle", () => {
  for (const move of ["push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "static"]) {
    for (const t of [0, 0.5, 1]) {
      const c = cameraTransform(move, t, 1);
      assert.ok(c.scale >= 1.1 && c.scale <= 1.3, `${move} scale ${c.scale}`);
      assert.ok(Math.abs(c.rotateX) <= 3 && Math.abs(c.rotateY) <= 3);
    }
  }
});

test("impact punch-in rises and returns to rest within half a second", () => {
  assert.equal(impactScale(0, FPS), 1);
  assert.ok(impactScale(7, FPS) > 1.05);
  assert.equal(impactScale(15, FPS), 1);
});

test("transitions cycle and favour gentle fades", () => {
  assert.deepEqual([1, 2, 3, 4, 5].map(transitionFor), ["fade", "slide", "fade", "fade", "slide"]);
});

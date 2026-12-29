import { expect, test } from "vitest";
import { aim, magnify, makeLens, near, stepLens } from "./lens";

const settle = (l: ReturnType<typeof makeLens>) => { let i = 0; while (stepLens(l) && i < 1000) i++; return i; };

test("a lente cresce com o mouse, para sozinha e some sem deixar deformação", () => {
  const l = makeLens();
  expect(magnify(l, [30, 0], 100)).toEqual([30, 0]);
  aim(l, [0, 0]);
  expect(settle(l)).toBeLessThan(200);
  expect(near(l, [0, 0], 100)).toBe(1);
  expect(magnify(l, [30, 0], 100)[0]).toBeGreaterThan(40);
  expect(magnify(l, [150, 0], 100)).toEqual([150, 0]);
  l.on = false;
  expect(settle(l)).toBeLessThan(200);
  expect(magnify(l, [30, 0], 100)).toEqual([30, 0]);
});
test("a ampliação nunca inverte a ordem das notas em um fio", () => {
  const l = makeLens(); aim(l, [0, 0]); settle(l);
  let last = -1;
  for (let x = 0; x <= 130; x += 2) { const v = magnify(l, [x, 0], 120)[0]; expect(v).toBeGreaterThan(last); last = v; }
});

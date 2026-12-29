import { expect, test } from "vitest";
import { dur, polar, polygon } from "./format";

test("primeiro eixo aponta para cima", () => {
  const [x, y] = polar(0, 20, 100);
  expect(x).toBeCloseTo(0);
  expect(y).toBeCloseTo(-100);
});
test("valores são limitados a 0..100", () => expect(polygon([500, -3, 50, 0], 10).split(" ")[0]).toBe("0.00,-10.00"));
test("duração", () => expect([dur(5), dur(600), dur(3900)]).toEqual(["5 s", "10 min", "1h05"]));

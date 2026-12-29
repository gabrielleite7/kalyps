import { expect, test } from "vitest";
import { dur, polar } from "./format";

test("primeiro eixo aponta para cima", () => {
  const [x, y] = polar(0, 20, 100);
  expect(x).toBeCloseTo(0);
  expect(y).toBeCloseTo(-100);
});
test("duração", () => expect([dur(5), dur(600), dur(3900)]).toEqual(["5 s", "10 min", "1h05"]));

import { expect, test } from "vitest";
import { polar } from "./format";
import { makeWeb, onThread, pluck, RINGS, shock, stepWeb } from "./web";

const settle = (web: ReturnType<typeof makeWeb>) => { let i = 0; while (stepWeb(web) && i < 2000) i++; return i; };

test("a teia se tece, para sozinha e deixa cada nota na posição exata", () => {
  const web = makeWeb(20, 200, true);
  expect(Math.hypot(...onThread(web, 3, 100, 200))).toBeCloseTo(0);
  expect(settle(web)).toBeLessThan(600);
  for (const v of [0, 16.2, 50, 100]) onThread(web, 3, v, 200).forEach((c, d) => expect(c).toBeCloseTo(polar(3, 20, v * 2)[d]));
});
test("notas fora de 0 a 100 são limitadas", () => { const web = makeWeb(5, 200, false); expect(onThread(web, 0, 500, 200)[1]).toBeCloseTo(-200); expect(Math.abs(onThread(web, 0, -3, 200)[1])).toBe(0); });
test("puxar um nó arrasta os vizinhos, sem passar do limite, e tudo volta", () => {
  const web = makeWeb(20, 200, false);
  web.grab = { axis: 0, ring: RINGS, to: [900, 0] };
  for (let i = 0; i < 60; i++) expect(stepWeb(web)).toBe(true);
  expect(onThread(web, 0, 100, 200)[0]).toBeLessThanOrEqual(71);
  expect(onThread(web, 0, 75, 200)[0]).toBeGreaterThan(5);
  web.grab = null;
  expect(settle(web)).toBeLessThan(600);
  expect(onThread(web, 0, 100, 200)[0]).toBeCloseTo(0);
});
test("um toque vibra e para, mesmo com só três competências", () => { const web = makeWeb(3, 200, false); pluck(web, 1, 2); expect(stepWeb(web)).toBe(true); expect(settle(web)).toBeLessThan(600); });
test("um clique solta uma onda para fora e a teia volta ao lugar", () => {
  const web = makeWeb(20, 200, false);
  shock(web, 200, [0, 0], 9); stepWeb(web);
  expect(onThread(web, 0, 50, 200)[1]).toBeLessThan(-100);
  expect(settle(web)).toBeLessThan(700);
  expect(onThread(web, 0, 50, 200)[1]).toBeCloseTo(-100);
});

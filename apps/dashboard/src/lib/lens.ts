import type { Point } from "./format";

/** Lente que segue o mouse: tudo perto do cursor cresce e abre espaço. `s` vai de 0 (ausente) a 1. */
export type Lens = { x: number; y: number; s: number; to: Point; on: boolean };
export const makeLens = (): Lens => ({ x: 0, y: 0, s: 0, to: [0, 0], on: false });

export function aim(lens: Lens, to: Point) {
  if (lens.s < 0.01) [lens.x, lens.y] = to;  // surge onde o mouse entrou, sem atravessar o desenho
  lens.to = to; lens.on = true;
}

/** Avança 1/60 s. Devolve falso quando parou. */
export function stepLens(lens: Lens): boolean {
  const goal = lens.on ? 1 : 0, dx = lens.to[0] - lens.x, dy = lens.to[1] - lens.y;
  lens.s += (goal - lens.s) * 0.13; lens.x += dx * 0.24; lens.y += dy * 0.24;
  if (Math.abs(goal - lens.s) > 0.004 || (lens.on && Math.hypot(dx, dy) > 0.15)) return true;
  lens.s = goal; [lens.x, lens.y] = lens.to;
  return false;
}

/** Proximidade do cursor, de 0 a 1. */
export const near = (lens: Lens, [x, y]: Point, radius: number) => { const d = Math.hypot(x - lens.x, y - lens.y); return d < radius ? lens.s * (1 - d / radius) ** 2 : 0; };

/** Afasta o ponto do cursor como uma lupa. Com `gain` abaixo de 3, a ordem dos pontos nunca se inverte. */
export function magnify(lens: Lens, p: Point, radius: number, gain = 0.9): Point {
  const k = gain * near(lens, p, radius);
  return [p[0] + (p[0] - lens.x) * k, p[1] + (p[1] - lens.y) * k];
}

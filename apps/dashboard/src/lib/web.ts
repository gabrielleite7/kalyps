import { type Point, polar } from "./format";

/** Teia elástica do radar. Guarda só o deslocamento de cada nó: em repouso ele é zero e a leitura é exata. */
export const RINGS = 8;
const SAG = 0.1, LIMIT = 70;
export type Web = { n: number; u: Float64Array; v: Float64Array; grab: { axis: number; ring: number; to: Point } | null };

const at = (n: number, axis: number, ring: number) => 2 * (((axis % n) + n) % n * RINGS + ring - 1);

/** `folded`: começa recolhida no centro e se tece ao soltar. */
export function makeWeb(n: number, radius: number, folded: boolean): Web {
  const web: Web = { n, u: new Float64Array(n * RINGS * 2), v: new Float64Array(n * RINGS * 2), grab: null };
  if (folded) for (let a = 0; a < n; a++) for (let r = 1; r <= RINGS; r++) { const [x, y] = polar(a, n, (r / RINGS) * radius), k = at(n, a, r); web.u[k] = -x; web.u[k + 1] = -y; }
  return web;
}

/** Avança 1/60 s. Devolve falso quando a teia parou, para o laço de animação também parar. */
export function stepWeb(web: Web): boolean {
  const { n, u, v, grab } = web;
  let most = 0;
  for (let a = 0; a < n; a++) for (let r = 1; r <= RINGS; r++) {
    const k = at(n, a, r), sides = [at(n, a - 1, r), at(n, a + 1, r)];
    if (r < RINGS) sides.push(at(n, a, r + 1));
    for (const d of [0, 1]) {
      let pull = r === 1 ? -u[k + d] : u[at(n, a, r - 1) + d] - u[k + d];
      for (const s of sides) pull += u[s + d] - u[k + d];
      v[k + d] = (v[k + d] + pull * 0.09 - u[k + d] * 0.02) * 0.93;
    }
  }
  for (let k = 0; k < u.length; k++) { u[k] += v[k]; most = Math.max(most, Math.abs(u[k]), Math.abs(v[k])); }
  if (grab) {
    const k = at(n, grab.axis, grab.ring), size = Math.hypot(...grab.to), cut = size > LIMIT ? LIMIT / size : 1;
    for (const d of [0, 1]) { u[k + d] += (grab.to[d] * cut - u[k + d]) * 0.5; v[k + d] = 0; }
    return true;
  }
  if (most > 0.05) return true;
  u.fill(0); v.fill(0);
  return false;
}

/** Toque lateral em um fio, como um dedo em uma corda. */
export function pluck(web: Web, axis: number, force: number) {
  const [x, y] = polar(axis, web.n, 1);
  for (let r = 3; r <= RINGS; r++) { const k = at(web.n, axis, r); web.v[k] -= y * force; web.v[k + 1] += x * force; }
}

/** Onda de choque a partir de um ponto: empurra os nós para longe, mais forte perto do clique. */
export function shock(web: Web, radius: number, from: Point, force: number) {
  for (let a = 0; a < web.n; a++) for (let r = 1; r <= RINGS; r++) {
    const [x, y] = polar(a, web.n, (r / RINGS) * radius), dx = x - from[0], dy = y - from[1], d = Math.hypot(dx, dy) || 1, k = at(web.n, a, r), f = force * Math.exp(-d / 90);
    web.v[k] += (dx / d) * f; web.v[k + 1] += (dy / d) * f;
  }
}

/** Posição da nota `value` (0 a 100) ao longo do fio, acompanhando a deformação. */
export function onThread(web: Web, axis: number, value: number, radius: number): Point {
  const v = Math.max(0, Math.min(100, value)) / 100 * RINGS, low = Math.floor(v), t = v - low, [x, y] = polar(axis, web.n, (v / RINGS) * radius);
  const shift = (d: number) => (low ? web.u[at(web.n, axis, low) + d] : 0) * (1 - t) + (t ? web.u[at(web.n, axis, low + 1) + d] : 0) * t;
  return [x + shift(0), y + shift(1)];
}

/** Fio fechado que cede em direção ao centro entre um raio e outro. */
export const strand = (points: Point[]) => points.map(([x, y], i) => {
  const [p, q] = points[(i + 1) % points.length], k = (1 - SAG) / 2;
  return `${i ? "" : `M${x.toFixed(1)} ${y.toFixed(1)}`}Q${((x + p) * k).toFixed(1)} ${((y + q) * k).toFixed(1)} ${p.toFixed(1)} ${q.toFixed(1)}`;
}).join("") + "Z";

import * as d3 from "d3";
import { useEffect, useRef } from "react";
import { aim, magnify, makeLens, near as close, stepLens } from "../lib/lens";
import { useStore } from "../lib/store";

export type GNode = { id: string; name: string; r: number; color: string; dim?: boolean; [k: string]: any };

/** Grafo com física em canvas: zoom, arraste e uma lente que amplia os nós ao redor do cursor. */
export default function ForceGraph({ nodes, links, onPick, find }: { nodes: GNode[]; links: { source: string; target: string }[]; onPick: (n: GNode) => void; find?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const memory = useRef(new Map<string, { x: number; y: number }>());
  const pick = useRef(onPick);
  pick.current = onPick;
  const query = useRef(find);
  query.current = find?.toLowerCase();
  const paint = useRef<() => void>(() => undefined);
  const calm = useStore((s) => s.settings?.ui.reduced_motion);
  useEffect(() => paint.current(), [find]);
  useEffect(() => {
    const canvas = ref.current!, ctx = canvas.getContext("2d")!;
    const N: any[] = nodes.map((n) => ({ ...n, ...memory.current.get(n.id) }));
    const L: any[] = links.map((l) => ({ ...l }));
    const near = new Map<string, Set<string>>(N.map((n) => [n.id, new Set([n.id])]));
    for (const l of links) { near.get(l.source)?.add(l.target); near.get(l.target)?.add(l.source); }
    let t = d3.zoomIdentity, hover: any = null, w = 0, h = 0, touched = false, raf = 0, flow = 0, drift = 0, clock = 0, moved = 0;
    const rings: { x: number; y: number; t: number }[] = [];
    const lens = makeLens(), REACH = 190;
    const fit = () => {
      if (touched || !N.length || !w) return;
      const [x0, x1] = d3.extent(N, (n) => n.x) as number[], [y0, y1] = d3.extent(N, (n) => n.y) as number[];
      const k = Math.min(1.6, (w - 90) / (x1 - x0 + 1), (h - 70) / (y1 - y0 + 1));
      t = d3.zoomIdentity.translate((w - k * (x0 + x1)) / 2, (h - k * (y0 + y1)) / 2).scale(k);
      (canvas as any).__zoom = t;
    };
    const draw = () => {
      fit();
      const dpr = devicePixelRatio || 1;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h); ctx.translate(t.x, t.y); ctx.scale(t.k, t.k);
      const q = query.current, lit = (n: any) => hover ? near.get(hover.id)!.has(n.id) : q ? n.name.toLowerCase().includes(q) : true;
      // a lente trabalha em pixels de tela para ter o mesmo tamanho em qualquer zoom
      const reach = REACH / t.k;
      N.forEach((n, i) => { const f = drift * 3.2 / t.k; [n.sx, n.sy] = magnify(lens, [n.x + Math.sin(clock * 1.3 + i * 1.7) * f, n.y + Math.cos(clock * 1.1 + i * 2.3) * f], reach, 2); n.up = close(lens, [n.x, n.y], reach); n.sr = n.r * (1 + n.up * 1.7); });
      for (const l of L) { const on = hover ? l.source.id === hover.id || l.target.id === hover.id : !q; ctx.strokeStyle = hover && on ? "#00E5FF" : "#33455f"; ctx.globalAlpha = on ? (hover ? 0.8 : 0.45) : 0.08; ctx.lineWidth = 1 / t.k; ctx.beginPath(); ctx.moveTo(l.source.sx, l.source.sy); ctx.lineTo(l.target.sx, l.target.sy); ctx.stroke();
        if (hover && on && !calm) { const [a, b] = l.source.id === hover.id ? [l.source, l.target] : [l.target, l.source]; ctx.globalAlpha = 1 - flow; ctx.fillStyle = "#CFFAFF"; ctx.beginPath(); ctx.arc(a.sx + (b.sx - a.sx) * flow, a.sy + (b.sy - a.sy) * flow, 2.4 / t.k, 0, 7); ctx.fill(); } }
      for (const n of N) {
        if (n.up > 0.02) { ctx.globalAlpha = n.up * 0.34; ctx.fillStyle = n.color; ctx.beginPath(); ctx.arc(n.sx, n.sy, n.sr * 1.8, 0, 7); ctx.fill(); }
        ctx.globalAlpha = lit(n) ? 1 : 0.15 + n.up * 0.5; ctx.beginPath(); ctx.arc(n.sx, n.sy, n.sr, 0, 7);
        if (n.dim) { ctx.fillStyle = "#0B1018"; ctx.fill(); ctx.strokeStyle = n.color; ctx.lineWidth = 1.5; ctx.stroke(); } else { ctx.fillStyle = n.color; ctx.fill(); }
      }
      for (const r of rings) { ctx.globalAlpha = 0.7 * (1 - r.t); ctx.strokeStyle = "#00E5FF"; ctx.lineWidth = 2 / t.k; ctx.beginPath(); ctx.arc(r.x, r.y, (10 + r.t * 150) / t.k, 0, 7); ctx.stroke(); }
      ctx.textAlign = "center"; ctx.fillStyle = "#F1F5F9"; const type = 11 / Math.max(t.k, 0.8);
      for (const n of N) if ((lit(n) && (t.k > 1.1 || n.r > 8 || hover || q)) || (!hover && n.up > 0.4)) { ctx.font = `${type * (1 + n.up * 0.5)}px Inter`; ctx.globalAlpha = n.dim && !hover && !q ? 0.6 : 1; ctx.fillText(n.name, n.sx, n.sy + n.sr + type * 1.1 * (1 + n.up * 0.5)); }
      ctx.globalAlpha = 1;
    };
    paint.current = draw;
    // sem uso recente do mouse, o laço termina
    const wake = () => {
      if (raf || calm) return;
      let past = performance.now(), debt = 0;
      const loop = (now: number) => {
        debt = Math.min(debt + now - past, 50); flow = (flow + Math.min(now - past, 50) / 900) % 1; clock += Math.min(now - past, 50) / 1000;
        for (const r of rings) r.t += Math.min(now - past, 50) / 800;
        while (rings[0]?.t >= 1) rings.shift();
        past = now;
        let alive = true;
        for (; debt >= 1000 / 60 && alive; debt -= 1000 / 60) alive = stepLens(lens);
        // os nós flutuam só enquanto o mouse foi usado há pouco
        const live = lens.on && now - moved < 6000;
        drift += ((live ? 1 : 0) - drift) * 0.04;
        draw();
        raf = alive || rings.length || (hover && live) || drift > 0.01 ? requestAnimationFrame(loop) : 0;
      };
      raf = requestAnimationFrame(loop);
    };
    const sim = d3.forceSimulation(N).force("link", d3.forceLink(L).id((d: any) => d.id).distance(52).strength(0.5)).force("charge", d3.forceManyBody().strength(-130)).force("x", d3.forceX().strength(0.05)).force("y", d3.forceY().strength(0.07)).force("hit", d3.forceCollide((d: any) => d.r + 6))
      .on("tick", () => { for (const n of N) memory.current.set(n.id, { x: n.x, y: n.y }); draw(); });
    if (calm) { sim.stop(); sim.tick(250); }
    const at = (e: any) => { const b = canvas.getBoundingClientRect(); const [x, y] = [(e.clientX - b.left - t.x) / t.k, (e.clientY - b.top - t.y) / t.k]; return N.findLast((n) => Math.hypot((n.sx ?? n.x) - x, (n.sy ?? n.y) - y) < (n.sr ?? n.r) + 5); };
    const sel = d3.select(canvas);
    sel.call(d3.drag<HTMLCanvasElement, unknown>().container(canvas).subject((e) => at(e.sourceEvent.touches?.[0] ?? e.sourceEvent)).on("start", (e) => { touched = true; if (!e.active) sim.alphaTarget(0.25).restart(); }).on("drag", (e) => { const b = canvas.getBoundingClientRect(), s = e.sourceEvent.touches?.[0] ?? e.sourceEvent; e.subject.fx = (s.clientX - b.left - t.x) / t.k; e.subject.fy = (s.clientY - b.top - t.y) / t.k; }).on("end", (e) => { if (!e.active) sim.alphaTarget(0); e.subject.fx = e.subject.fy = null; }));
    sel.call(d3.zoom<HTMLCanvasElement, unknown>().scaleExtent([0.3, 5]).filter((e) => e.type === "wheel" || !at(e.touches?.[0] ?? e)).on("zoom", (e) => { if (e.sourceEvent) touched = true; t = e.transform; draw(); }));
    canvas.onmousemove = (e) => { moved = performance.now(); const b = canvas.getBoundingClientRect(); if (!calm) { aim(lens, [(e.clientX - b.left - t.x) / t.k, (e.clientY - b.top - t.y) / t.k]); wake(); } const n = at(e); if (n !== hover) { hover = n ?? null; canvas.style.cursor = n ? "pointer" : "grab"; draw(); } };
    canvas.onmouseleave = () => { hover = null; lens.on = false; draw(); wake(); };
    canvas.onpointerdown = (e) => { if (calm) return; const b = canvas.getBoundingClientRect(); rings.push({ x: (e.clientX - b.left - t.x) / t.k, y: (e.clientY - b.top - t.y) / t.k, t: 0 }); wake(); };
    canvas.onclick = (e) => { const n = at(e); if (n) pick.current(n); };
    const ro = new ResizeObserver(() => { w = canvas.clientWidth; h = canvas.clientHeight; const d = devicePixelRatio || 1; canvas.width = w * d; canvas.height = h * d; draw(); });
    ro.observe(canvas);
    return () => { cancelAnimationFrame(raf); sim.stop(); ro.disconnect(); sel.on(".zoom", null).on(".drag", null); };
  }, [nodes, links, calm]);
  return <canvas ref={ref} className="h-full w-full" role="img" aria-label={`Grafo com ${nodes.length} itens e ${links.length} conexões`} />;
}

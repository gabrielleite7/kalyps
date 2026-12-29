import { animate } from "framer-motion";
import { useEffect, useRef } from "react";
import { num } from "./format";
import { useStore } from "./store";

export const useCalm = () => useStore((s) => Boolean(s.settings?.ui.reduced_motion)) || matchMedia("(prefers-reduced-motion: reduce)").matches;

const still = () => document.body.classList.contains("calm") || matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Camada acima de tudo, inclusive de diálogos, que não recebe cliques. Quem cria remove. */
function stage() {
  const el = document.createElement("div");
  el.className = "fx"; el.ariaHidden = "true"; el.popover = "manual";
  document.body.append(el);
  el.showPopover?.();
  return el;
}

/** Liga os efeitos que dependem do mouse: luz nos cartões, botões com ímã, menu em doca e onda no clique. */
export function followMouse() {
  let dock: HTMLElement | null = null, magnet: HTMLElement | null = null;
  const settle = () => { dock?.querySelectorAll<HTMLElement>(".nav").forEach((a) => a.style.removeProperty("--near")); dock = null; };
  const move = (e: PointerEvent) => {
    if (still()) return;
    const on = e.target as Element;
    for (let el = on.closest?.<HTMLElement>(".glow"); el; el = el.parentElement?.closest<HTMLElement>(".glow") ?? null) {
      const b = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${e.clientX - b.left}px`); el.style.setProperty("--my", `${e.clientY - b.top}px`);
    }
    const btn = on.closest?.<HTMLElement>(".btn") ?? null;
    if (magnet && magnet !== btn) { magnet.style.removeProperty("--tx"); magnet.style.removeProperty("--ty"); }
    magnet = btn;
    if (btn) { const b = btn.getBoundingClientRect(), pull = (d: number) => `${Math.max(-7, Math.min(7, d * 0.22)).toFixed(1)}px`; btn.style.setProperty("--tx", pull(e.clientX - b.left - b.width / 2)); btn.style.setProperty("--ty", pull(e.clientY - b.top - b.height / 2)); }
    const nav = on.closest?.<HTMLElement>("nav") ?? null;
    if (nav !== dock) settle();
    dock = nav;
    nav?.querySelectorAll<HTMLElement>(".nav").forEach((a) => { const b = a.getBoundingClientRect(), d = Math.abs(e.clientY - b.top - b.height / 2); a.style.setProperty("--near", d < 100 ? ((1 - d / 100) ** 1.6).toFixed(3) : "0"); });
  };
  const press = (e: PointerEvent) => {
    if (still() || !(e.target as Element).closest?.("button, a, summary, label, [role=button]")) return;
    const top = stage(), dot = document.createElement("i");
    dot.className = "ripple"; dot.style.left = `${e.clientX}px`; dot.style.top = `${e.clientY}px`;
    dot.onanimationend = () => top.remove();
    top.append(dot);
  };
  addEventListener("pointermove", move, { passive: true });
  addEventListener("pointerdown", press, { passive: true });
  document.documentElement.addEventListener("pointerleave", settle);
  return () => { removeEventListener("pointermove", move); removeEventListener("pointerdown", press); document.documentElement.removeEventListener("pointerleave", settle); };
}

/** Explosão de partículas para comemorar um acerto. */
export function burst(el: Element | null) {
  if (!el || still()) return;
  const b = el.getBoundingClientRect(), top = stage();
  setTimeout(() => top.remove(), 1400);
  for (let i = 0; i < 34; i++) {
    const p = document.createElement("i"), a = Math.random() * 2 * Math.PI, d = 70 + Math.random() * 190;
    p.className = "spark"; p.style.cssText = `left:${b.left + b.width / 2}px;top:${b.top + b.height / 2}px;background:${["#00E5FF", "#00E676", "#3B82F6", "#FFB020"][i % 4]}`;
    top.append(p);
    const fly = (k: number, fall: number) => `translate(${Math.cos(a) * d * k}px, ${Math.sin(a) * d * k + fall}px)`;
    p.animate([{ transform: "scale(1.4)", opacity: 1, easing: "cubic-bezier(.1,.7,.4,1)" }, { transform: `${fly(0.9, 0)} scale(1)`, opacity: 1, offset: 0.45, easing: "ease-in" }, { transform: `${fly(1, 90)} scale(.2)`, opacity: 0 }], { duration: 900 + Math.random() * 450, fill: "forwards" });
  }
}
export const Burst = () => { const el = useRef<HTMLSpanElement>(null); useEffect(() => burst(el.current), []); return <span ref={el} aria-hidden />; };

/** Título que se decifra ao aparecer. */
export function Decode({ text }: { text: string }) {
  const el = useRef<HTMLSpanElement>(null);
  const calm = useCalm();
  useEffect(() => {
    const show = (s: string) => { if (el.current) el.current.textContent = s; };
    show(text);
    if (calm) return;
    const c = animate(0, text.length, { duration: 0.35 + text.length * 0.018, ease: "linear", onUpdate: (n) => show(text.slice(0, n) + [...text.slice(n)].map((x) => x === " " ? x : "01<>/#{}[]$_"[Math.floor(Math.random() * 12)]).join("")), onComplete: () => show(text) });
    return () => c.stop();
  }, [text, calm]);
  return <><span ref={el} aria-hidden /><span className="sr-only">{text}</span></>;
}

/** Malha de pontos atrás do aplicativo, que se liga ao cursor. Dorme pouco depois que o mouse para. */
export function Backdrop() {
  const ref = useRef<HTMLCanvasElement>(null);
  const calm = useCalm();
  useEffect(() => {
    const cv = ref.current!, ctx = cv.getContext("2d")!;
    let raf = 0, seen = 0, past = 0, s = 0, mx = 0, my = 0, dots: { x: number; y: number; vx: number; vy: number }[] = [];
    const draw = () => {
      ctx.clearRect(0, 0, cv.width, cv.height);
      ctx.fillStyle = "#4d668f";
      for (const d of dots) { const k = Math.max(0, 1 - Math.hypot(d.x - mx, d.y - my) / 230) * s; ctx.globalAlpha = 0.22 + k * 0.7; ctx.beginPath(); ctx.arc(d.x, d.y, 1.1 + k * 2.4, 0, 7); ctx.fill(); }
      if (s < 0.02) return;
      const close = dots.filter((d) => Math.hypot(d.x - mx, d.y - my) < 230);
      ctx.strokeStyle = "#3B82F6"; ctx.lineWidth = 1;
      close.forEach((a, i) => {
        const k = (1 - Math.hypot(a.x - mx, a.y - my) / 230) * s;
        ctx.globalAlpha = k * 0.5; ctx.beginPath(); ctx.moveTo(mx, my); ctx.lineTo(a.x, a.y); ctx.stroke();
        for (const b of close.slice(i + 1)) { const l = Math.hypot(a.x - b.x, a.y - b.y); if (l < 130) { ctx.globalAlpha = k * 0.6 * (1 - l / 130); ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); } }
      });
    };
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      if (now - past < 30) return;  // 30 quadros por segundo bastam para o fundo
      past = now;
      const live = now - seen < 1600 && !document.hidden;
      s += ((live ? 1 : 0) - s) * 0.12;
      for (const d of dots) { d.x = (d.x + d.vx + cv.width) % cv.width; d.y = (d.y + d.vy + cv.height) % cv.height; }
      if (!live && s < 0.02) { s = 0; cancelAnimationFrame(raf); raf = 0; }
      draw();
    };
    const size = () => { cv.width = innerWidth; cv.height = innerHeight; dots = Array.from({ length: Math.min(110, Math.round(innerWidth * innerHeight / 15000)) }, () => ({ x: Math.random() * cv.width, y: Math.random() * cv.height, vx: (Math.random() - 0.5) * 0.7, vy: (Math.random() - 0.5) * 0.7 })); draw(); };
    const move = (e: PointerEvent) => { mx = e.clientX; my = e.clientY; seen = performance.now(); if (!raf) raf = requestAnimationFrame(loop); };
    size(); addEventListener("resize", size);
    if (!calm) addEventListener("pointermove", move, { passive: true });
    return () => { cancelAnimationFrame(raf); removeEventListener("resize", size); removeEventListener("pointermove", move); };
  }, [calm]);
  return <canvas ref={ref} aria-hidden className="pointer-events-none fixed inset-0 -z-10" />;
}

/** Número que corre do valor anterior até o atual. Leitores de tela recebem só o valor final. */
export function Count({ v }: { v: number }) {
  const el = useRef<HTMLSpanElement>(null), from = useRef(0);
  const calm = useCalm();
  useEffect(() => {
    const show = (x: number) => { from.current = x; if (el.current) el.current.textContent = num(Number.isInteger(v) ? Math.round(x) : x); };
    if (calm) { show(v); return; }
    const c = animate(from.current, v, { duration: 0.9, ease: "easeOut", onUpdate: show, onComplete: () => show(v) });
    return () => c.stop();
  }, [v, calm]);
  return <><span ref={el} aria-hidden /><span className="sr-only">{num(v)}</span></>;
}

/** Barra de 0 a 100 que se enche ao aparecer. */
export const Bar = ({ v, className = "" }: { v: number; className?: string }) => <span className={`block h-1.5 overflow-hidden rounded-full bg-raised ${className}`}><span className="bar block h-full rounded-full bg-[#3B82F6]" style={{ width: `${v}%` }} /></span>;

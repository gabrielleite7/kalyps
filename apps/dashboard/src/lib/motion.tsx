import { animate } from "framer-motion";
import { useEffect, useRef } from "react";
import { num } from "./format";
import { useStore } from "./store";

export const useCalm = () => useStore((s) => Boolean(s.settings?.ui.reduced_motion)) || matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Guarda em `--mx` e `--my` onde o mouse está dentro do cartão ou botão, para a luz do CSS segui-lo. */
export function followMouse() {
  const move = (e: PointerEvent) => {
    for (let el = (e.target as Element).closest?.<HTMLElement>(".glow"); el; el = el.parentElement?.closest<HTMLElement>(".glow") ?? null) {
      const b = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${e.clientX - b.left}px`); el.style.setProperty("--my", `${e.clientY - b.top}px`);
    }
  };
  addEventListener("pointermove", move, { passive: true });
  return () => removeEventListener("pointermove", move);
}

/** Número que corre do valor anterior até o atual. Leitores de tela recebem só o valor final. */
export function Count({ v }: { v: number }) {
  const el = useRef<HTMLSpanElement>(null), from = useRef(0);
  const calm = useCalm();
  useEffect(() => {
    const show = (x: number) => { from.current = x; if (el.current) el.current.textContent = num(x); };
    if (calm) { show(v); return; }
    const c = animate(from.current, v, { duration: 0.9, ease: "easeOut", onUpdate: show, onComplete: () => show(v) });
    return () => c.stop();
  }, [v, calm]);
  return <><span ref={el} aria-hidden /><span className="sr-only">{num(v)}</span></>;
}

/** Barra de 0 a 100 que se enche ao aparecer. */
export const Bar = ({ v, className = "" }: { v: number; className?: string }) => <span className={`block h-1.5 overflow-hidden rounded-full bg-raised ${className}`}><span className="bar block h-full rounded-full bg-[#3B82F6]" style={{ width: `${v}%` }} /></span>;

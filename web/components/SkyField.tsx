"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { api, label, type Place } from "@/lib/api";

/**
 * The background: every placed entity as a faint point, India drawn by its own heritage, like a night sky.
 * Drawn once on a canvas and moved only by a slow CSS drift (cheap for the GPU); barely visible on paper, softly
 * luminous in the dark theme. Hidden where the Atlas and the Graph draw their own canvases, still under reduced
 * motion, and absent when the server cannot be reached (it is decoration, never information).
 *
 * On the home page it also answers the pointer, where the device can afford it: over empty background a lantern
 * lights the points around the cursor, nudges them aside (they spring back), and names the nearest place with the
 * number of documents about it. On touch screens, under reduced motion, with Data Saver on or on low-memory
 * devices, the sky stays a still image.
 */

// India's frame, placed off-centre to the right like a figure in a margin.
const LON0 = 66;
const LON1 = 99;
const LAT0 = 5;
const LAT1 = 38;
// The lantern: how far it lights, how far it pushes, and how near a point must be to be named (CSS pixels).
const LIGHT = 150;
const PUSH = 60;
const NAME = 16;

interface Star {
  x: number;
  y: number;
  bright: boolean;
  name: string;
  documents: number;
  // The lantern's push: offset from the true position, and its velocity.
  dx: number;
  dy: number;
  vx: number;
  vy: number;
}

function canAnswer(): boolean {
  if (typeof window === "undefined") return false;
  if (!window.matchMedia("(pointer: fine)").matches) return false;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return false;
  const nav = navigator as Navigator & { connection?: { saveData?: boolean }; deviceMemory?: number };
  if (nav.connection?.saveData) return false;
  if ((nav.deviceMemory ?? 8) < 4) return false;
  return true;
}

/** True when the pointer is over the page's empty background, not over text, a card or a control. */
function overBackground(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  return (
    target === document.documentElement ||
    target === document.body ||
    target.tagName === "MAIN" ||
    target.classList.contains("page")
  );
}

export function SkyField() {
  const path = usePathname() ?? "/";
  const field = useRef<HTMLCanvasElement>(null);
  const lens = useRef<HTMLCanvasElement>(null);
  const caption = useRef<HTMLDivElement>(null);
  const hidden = path.startsWith("/atlas") || path.startsWith("/graph");
  const home = path === "/";

  useEffect(() => {
    if (hidden) return;
    let live = true;
    let places: Place[] = [];
    let stars: Star[] = [];
    let W = 0;
    let H = 0;

    const size = () => {
      // Drawn a little larger than the window so the drift never shows an edge.
      W = window.innerWidth * 1.15;
      H = window.innerHeight * 1.15;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      for (const el of [field.current, lens.current]) {
        if (!el) continue;
        el.width = W * dpr;
        el.height = H * dpr;
        el.style.width = `${W}px`;
        el.style.height = `${H}px`;
        el.getContext("2d")?.setTransform(dpr, 0, 0, dpr, 0, 0);
      }
    };

    const place = () => {
      const side = Math.min(W * 0.62, H * 1.05);
      const ox = W - side * 1.02;
      const oy = (H - side) / 2 + H * 0.04;
      stars = [];
      for (const p of places) {
        if (p.lon < LON0 || p.lon > LON1 || p.lat < LAT0 || p.lat > LAT1) continue;
        stars.push({
          x: ox + ((p.lon - LON0) / (LON1 - LON0)) * side,
          y: oy + ((LAT1 - p.lat) / (LAT1 - LAT0)) * side,
          // A deterministic sprinkle of brighter points, from the coordinates, not chance.
          bright: Math.abs(Math.sin(p.lat * 12.9898 + p.lon * 78.233)) > 0.93,
          name: label(p.labels, p.id),
          documents: p.documents,
          dx: 0,
          dy: 0,
          vx: 0,
          vy: 0,
        });
      }
    };

    const ink = () => getComputedStyle(document.documentElement).getPropertyValue("--ink").trim() || "#1b1a17";

    const drawField = () => {
      const ctx = field.current?.getContext("2d");
      if (!ctx || !live) return;
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = ink();
      for (const s of stars) {
        ctx.globalAlpha = s.bright ? 0.9 : 0.45;
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.bright ? 1.3 : 0.8, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    // ---- the lantern (home page, capable devices only) ----
    const answer = home && canAnswer();
    let cursor: { x: number; y: number } | null = null;
    let view: DOMRect | null = null; // where the drifting canvas sits on screen, for keeping names in the window
    let glow = 0; // the lantern's brightness, eased in and out
    let frame = 0;

    const step = () => {
      frame = 0;
      const ctx = lens.current?.getContext("2d");
      if (!ctx || !live) return;
      glow += ((cursor ? 1 : 0) - glow) * 0.12;
      let moving = Math.abs((cursor ? 1 : 0) - glow) > 0.01;
      for (const s of stars) {
        if (cursor) {
          const ex = s.x + s.dx - cursor.x;
          const ey = s.y + s.dy - cursor.y;
          const d = Math.hypot(ex, ey);
          if (d < PUSH && d > 0.01) {
            const f = (1 - d / PUSH) * 0.9;
            s.vx += (ex / d) * f;
            s.vy += (ey / d) * f;
          }
        }
        // A damped spring back to where the place really is.
        s.vx = (s.vx - s.dx * 0.06) * 0.82;
        s.vy = (s.vy - s.dy * 0.06) * 0.82;
        s.dx += s.vx;
        s.dy += s.vy;
        if (Math.abs(s.dx) + Math.abs(s.dy) + Math.abs(s.vx) + Math.abs(s.vy) > 0.05) moving = true;
      }

      ctx.clearRect(0, 0, W, H);
      if (glow > 0.01 || moving) {
        const colour = ink();
        ctx.fillStyle = colour;
        const at = cursor ?? { x: -1e6, y: -1e6 };
        let nearest: Star | undefined;
        let nearestD = NAME;
        for (const s of stars) {
          const x = s.x + s.dx;
          const y = s.y + s.dy;
          const d = Math.hypot(x - at.x, y - at.y);
          if (d > LIGHT) continue;
          ctx.globalAlpha = glow * Math.pow(1 - d / LIGHT, 1.4) * 0.85;
          ctx.beginPath();
          ctx.arc(x, y, s.bright ? 1.8 : 1.2, 0, Math.PI * 2);
          ctx.fill();
          // Named by where the place really is, so the name does not jump as the point is pushed.
          const truth = Math.hypot(s.x - at.x, s.y - at.y);
          if (truth < nearestD) {
            nearestD = truth;
            nearest = s;
          }
        }
        const s = nearest;
        const tag = caption.current;
        if (s && glow > 0.5) {
          const x = s.x + s.dx;
          const y = s.y + s.dy;
          ctx.globalAlpha = glow;
          ctx.beginPath();
          ctx.arc(x, y, 3, 0, Math.PI * 2);
          ctx.fill();
          if (tag && view) {
            // The name is a small label in front of the page, so it stays legible wherever it falls; near the
            // window's right edge it goes to the left of its point.
            const docs = `${s.documents.toLocaleString("en-IN")} ${s.documents === 1 ? "document" : "documents"}`;
            tag.textContent = `${s.name} · ${docs}`;
            const sx = view.left + (x * view.width) / W;
            const sy = view.top + (y * view.height) / H;
            const left = sx + 10 + tag.offsetWidth > window.innerWidth - 8;
            tag.style.transform = `translate(${Math.round(left ? sx - 10 - tag.offsetWidth : sx + 10)}px, ${Math.round(sy - 26)}px)`;
            tag.style.opacity = "1";
          }
        } else if (tag) {
          tag.style.opacity = "0";
        }
      } else if (caption.current) {
        caption.current.style.opacity = "0";
      }
      if (glow > 0.01 || moving) frame = requestAnimationFrame(step);
    };

    const wake = () => {
      if (!frame) frame = requestAnimationFrame(step);
    };

    const onMove = (e: PointerEvent) => {
      const el = lens.current;
      if (!el || !stars.length) return;
      if (!overBackground(e.target)) {
        if (cursor) {
          cursor = null;
          wake();
        }
        return;
      }
      // The canvas drifts and scales slowly (CSS), so the pointer is mapped through its current box.
      const box = el.getBoundingClientRect();
      view = box;
      cursor = { x: ((e.clientX - box.left) * W) / box.width, y: ((e.clientY - box.top) * H) / box.height };
      wake();
    };
    const onLeave = () => {
      cursor = null;
      wake();
    };

    const redraw = () => {
      size();
      place();
      drawField();
    };

    api.places().then(
      (ps) => {
        if (!live) return;
        places = ps;
        redraw();
      },
      () => {
        /* no server, no sky */
      },
    );
    window.addEventListener("resize", redraw);
    if (answer) {
      window.addEventListener("pointermove", onMove, { passive: true });
      document.documentElement.addEventListener("pointerleave", onLeave);
    }
    const mo = new MutationObserver(drawField);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    media.addEventListener("change", drawField);
    return () => {
      live = false;
      if (frame) cancelAnimationFrame(frame);
      window.removeEventListener("resize", redraw);
      window.removeEventListener("pointermove", onMove);
      document.documentElement.removeEventListener("pointerleave", onLeave);
      mo.disconnect();
      media.removeEventListener("change", drawField);
    };
  }, [hidden, home]);

  if (hidden) return null;
  return (
    <>
      <div className="sky" aria-hidden>
        <div className="sky-glow" />
        <canvas ref={field} className="sky-field" />
        {home ? <canvas ref={lens} className="sky-field sky-lens" /> : null}
      </div>
      {home ? <div ref={caption} className="sky-name" aria-hidden /> : null}
    </>
  );
}

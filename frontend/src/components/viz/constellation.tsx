"use client";

import { scaleTime } from "d3-scale";
import { useMemo, useState } from "react";

import type { ChangeEvent, FactClaim, Relation } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { date, humanize } from "@/lib/format";

type Role = "winning" | "superseded" | "conflicting";

interface Node {
  claim: FactClaim;
  role: Role;
  x: number;
  y: number;
}

const W = 760;
const H = 380;
const CX = W / 2;
const CY = 150;
const R = 128;
const AXIS_Y = 330;

/** Arc (in degrees) each role occupies around the fact. 0 degrees points right. */
const ARCS: Record<Role, [number, number]> = {
  winning: [-55, 55],
  superseded: [125, 235],
  conflicting: [70, 110],
};

function place(claims: FactClaim[], role: Role): Node[] {
  const [from, to] = ARCS[role];
  return claims.map((claim, i) => {
    const t = claims.length === 1 ? 0.5 : i / (claims.length - 1);
    const angle = ((from + (to - from) * t) * Math.PI) / 180;
    return { claim, role, x: CX + R * 1.45 * Math.cos(angle), y: CY + R * Math.sin(angle) };
  });
}

// Lime and amber stay light in both themes, so the text on them is always dark ink.
const ON_LIGHT = { text: "#0d0e0e", sub: "rgb(13 14 14 / 0.66)", stroke: "#0d0e0e" };
const ROLE_STYLE: Record<Role, { fill: string; stroke: string; text: string; sub: string; label: string; dash?: string }> = {
  winning: { fill: "var(--lime)", ...ON_LIGHT, label: "current" },
  superseded: { fill: "var(--paper-sunken)", stroke: "var(--graphite)", text: "var(--ink)", sub: "var(--graphite)", label: "out of date", dash: "4 3" },
  conflicting: { fill: "var(--amber)", ...ON_LIGHT, label: "disputed" },
};

/** Break a value into at most `lines` lines of about `width` characters, on word boundaries. */
function wrap(text: string, width: number, lines: number): string[] {
  const out: string[] = [];
  let current = "";
  for (const word of text.split(/\s+/)) {
    if (current && (current + " " + word).length > width) {
      out.push(current);
      current = word;
    } else {
      current = current ? `${current} ${word}` : word;
    }
  }
  if (current) out.push(current);
  if (out.length > lines) {
    out.length = lines;
    out[lines - 1] = `${short(out[lines - 1]!, width - 1)}...`.replace("......", "...");
  }
  return out.map((line) => short(line, width + 2));
}

function short(text: string, max = 16): string {
  return text.length > max ? `${text.slice(0, max - 1)}...` : text;
}

/**
 * The fact in the middle; its claims around it by role; the changelog events that judged them
 * on a time axis below, linked by the relations the evidence graph recorded. Every node is
 * keyboard-focusable and opens its passage.
 */
export function FactConstellation({
  currentValue,
  winning,
  superseded,
  conflicting,
  relations,
  events,
  onOpenClaim,
}: {
  currentValue: string;
  winning: FactClaim[];
  superseded: FactClaim[];
  conflicting: FactClaim[];
  relations: Relation[];
  events: ChangeEvent[];
  onOpenClaim: (claim: FactClaim) => void;
}) {
  const [focus, setFocus] = useState<string | null>(null);
  const nodes = useMemo(
    () => [...place(winning, "winning"), ...place(superseded, "superseded"), ...place(conflicting, "conflicting")],
    [winning, superseded, conflicting],
  );
  const byClaim = new Map(nodes.map((n) => [n.claim.claim_id, n]));

  const times = events.map((e) => new Date(`${e.effective_date}T00:00:00Z`));
  const domain: [Date, Date] = times.length
    ? [new Date(Math.min(...times.map(Number)) - 2.6e9), new Date(Math.max(...times.map(Number)) + 2.6e9)]
    : [new Date(), new Date()];
  const x = scaleTime().domain(domain).range([80, W - 80]);
  const eventPos = new Map(events.map((e) => [e.event_id, { x: x(new Date(`${e.effective_date}T00:00:00Z`)), y: AXIS_Y }]));

  return (
    <figure className="w-full">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="h-auto w-full"
        role="group"
        aria-label="How the claims about this fact relate to each other and to the changelog"
      >
        <defs>
          <radialGradient id="fact-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--lime)" stopOpacity="0.55" />
            <stop offset="100%" stopColor="var(--lime)" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Relation lines from claims to the events that judged them */}
        {relations.map((relation, i) => {
          const from = byClaim.get(relation.from_claim_id);
          const to = relation.to_event_id ? eventPos.get(relation.to_event_id) : relation.to_claim_id ? byClaim.get(relation.to_claim_id) : undefined;
          if (!from || !to) return null;
          const active = focus === relation.from_claim_id;
          const midY = (from.y + to.y) / 2 + 30;
          return (
            <path
              key={i}
              d={`M ${from.x} ${from.y} Q ${(from.x + to.x) / 2} ${midY} ${to.x} ${to.y}`}
              fill="none"
              stroke={relation.type === "confirmed_by" ? "var(--lime-deep)" : "var(--graphite)"}
              strokeWidth={active ? 2 : 1}
              strokeDasharray={relation.type === "superseded_by" || relation.type === "stale_assertion" ? "5 4" : undefined}
              opacity={focus && !active ? 0.15 : 0.7}
            >
              <title>{humanize(relation.type)}</title>
            </path>
          );
        })}

        {/* Spokes from claims to the fact */}
        {nodes.map((node) => (
          <line
            key={`spoke-${node.claim.claim_id}`}
            x1={CX}
            y1={CY}
            x2={node.x}
            y2={node.y}
            stroke={node.role === "winning" ? "var(--ink)" : "var(--graphite)"}
            strokeWidth={node.role === "winning" ? 1.5 : 1}
            strokeDasharray={ROLE_STYLE[node.role].dash}
            opacity={focus && focus !== node.claim.claim_id ? 0.15 : 0.55}
          />
        ))}

        {/* The fact */}
        <circle cx={CX} cy={CY} r={78} fill="url(#fact-glow)" />
        <circle cx={CX} cy={CY} r={50} fill="var(--ink)" />
        <title>{`Current value: ${currentValue}`}</title>
        <text x={CX} y={CY - 14} textAnchor="middle" className="fill-[var(--paper)] text-[10px] opacity-70">
          current
        </text>
        {wrap(currentValue, 11, 2).map((line, i) => (
          <text key={i} x={CX} y={CY + 4 + i * 15} textAnchor="middle" className="fill-[var(--paper)] text-[12.5px] font-medium">
            {line}
          </text>
        ))}

        {/* Claims */}
        {nodes.map((node) => {
          const style = ROLE_STYLE[node.role];
          const dim = focus && focus !== node.claim.claim_id;
          return (
            <g
              key={node.claim.claim_id}
              transform={`translate(${node.x} ${node.y})`}
              role="button"
              tabIndex={0}
              aria-label={`${style.label}: ${node.claim.value_text}, from ${node.claim.doc_id}. Open the passage.`}
              onClick={() => onOpenClaim(node.claim)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  onOpenClaim(node.claim);
                }
              }}
              onMouseEnter={() => setFocus(node.claim.claim_id)}
              onMouseLeave={() => setFocus(null)}
              onFocus={() => setFocus(node.claim.claim_id)}
              onBlur={() => setFocus(null)}
              className={cn("cursor-pointer outline-none transition-opacity", dim && "opacity-30")}
            >
              <rect x={-58} y={-20} width={116} height={40} rx={10} fill={style.fill} stroke={style.stroke} strokeDasharray={style.dash} />
              <text y={-3} textAnchor="middle" fill={style.text} className="text-[12px] font-medium">
                {short(node.claim.value_text)}
              </text>
              <text y={12} textAnchor="middle" fill={style.sub} className="text-[10px]">
                {short(node.claim.doc_id, 20)}
              </text>
            </g>
          );
        })}

        {/* Changelog axis */}
        {events.length > 0 && (
          <g>
            <line x1={60} x2={W - 60} y1={AXIS_Y} y2={AXIS_Y} stroke="var(--line-strong)" />
            <text x={60} y={AXIS_Y + 34} className="fill-[var(--graphite)] text-[10px]">
              changelog
            </text>
            {events.map((event) => {
              const pos = eventPos.get(event.event_id)!;
              return (
                <g key={event.event_id} transform={`translate(${pos.x} ${pos.y})`}>
                  <rect x={-7} y={-7} width={14} height={14} transform="rotate(45)" fill="var(--lime)" stroke="var(--ink)" />
                  <text y={26} textAnchor="middle" className="fill-[var(--ink)] text-[10.5px]">
                    {date(event.effective_date)}
                  </text>
                  <title>
                    {`${humanize(event.kind)} on ${event.effective_date}: ${event.old_value ?? "?"} to ${event.new_value ?? "?"}`}
                  </title>
                </g>
              );
            })}
          </g>
        )}
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-body-s text-muted">
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-xs bg-lime ring-1 ring-ink" aria-hidden /> current value
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-xs border border-dashed border-graphite bg-paper-sunken" aria-hidden /> out of date
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-xs bg-amber ring-1 ring-ink" aria-hidden /> disputed
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rotate-45 bg-lime ring-1 ring-ink" aria-hidden /> changelog event
        </span>
      </figcaption>
    </figure>
  );
}

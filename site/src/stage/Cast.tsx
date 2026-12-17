// The four figures on the stage. Each is drawn in one stroke weight so they read as a set.

export type Role = "understudy" | "conductor" | "principal" | "audience";

export const ROLES: readonly Role[] = ["understudy", "conductor", "principal", "audience"];

interface FigureProps {
  /** The conductor lowers the baton when it stops a take. */
  batonDown?: boolean;
}

function Eyes({ x, y }: { x: number; y: number }) {
  return (
    <g className="eyes" fill="currentColor" stroke="none">
      <circle cx={x - 4.5} cy={y} r="1.7" />
      <circle cx={x + 4.5} cy={y} r="1.7" />
    </g>
  );
}

function Understudy() {
  return (
    <svg viewBox="0 0 80 112" aria-hidden="true">
      <circle cx="36" cy="50" r="12" />
      <Eyes x={36} y={49} />
      <path d="M22 104V82a14 14 0 0 1 28 0v22" />
      {/* The part it was handed. */}
      <g transform="rotate(9 58 82)">
        <rect x="49" y="70" width="17" height="22" rx="2.5" />
        <path d="M53 77h9M53 82h9M53 87h5" strokeWidth="1.4" />
      </g>
    </svg>
  );
}

function Conductor({ batonDown = false }: FigureProps) {
  return (
    <svg viewBox="0 0 80 112" aria-hidden="true">
      <circle cx="34" cy="36" r="12" />
      <Eyes x={34} y={35} />
      <path d="M20 100V68a14 14 0 0 1 28 0v32" />
      <path d="M34 82v18" strokeWidth="1.4" />
      <g className={batonDown ? "baton baton-down" : "baton"}>
        <path d="M47 66l12-13" />
        <path d="M59 53l13-21" strokeWidth="1.4" />
      </g>
      <rect x="12" y="100" width="44" height="6" rx="1.5" />
    </svg>
  );
}

function Principal() {
  return (
    <svg viewBox="0 0 80 112" aria-hidden="true">
      <path
        className="star"
        d="M40 2l2 5.2 5.2 2-5.2 2-2 5.2-2-5.2-5.2-2 5.2-2z"
        fill="currentColor"
        stroke="none"
      />
      <circle cx="40" cy="34" r="12" />
      <Eyes x={40} y={33} />
      <path d="M25 104V66a15 15 0 0 1 30 0v38" />
      <path d="M35 58l5 4 5-4v8l-5-4-5 4z" strokeWidth="1.4" />
    </svg>
  );
}

function Audience() {
  return (
    <svg viewBox="0 0 80 112" aria-hidden="true">
      {[14, 40, 66].map((x) => (
        <g key={x}>
          <circle cx={x} cy="72" r="8.5" />
          <path d={`M${x - 11} 104V96a11 11 0 0 1 22 0v8`} />
        </g>
      ))}
    </svg>
  );
}

export function Figure({ role, batonDown }: FigureProps & { role: Role }) {
  switch (role) {
    case "understudy":
      return <Understudy />;
    case "conductor":
      return <Conductor batonDown={batonDown} />;
    case "principal":
      return <Principal />;
    case "audience":
      return <Audience />;
  }
}

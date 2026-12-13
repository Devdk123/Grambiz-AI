import type { HTMLAttributes } from "react";

interface Hyperlocal3DEcosystemProps extends HTMLAttributes<HTMLDivElement> {
  variant?: "hero" | "compact" | "empty";
}

/**
 * Lightweight, zero-WebGL isometric 3D illustration of an Indian hyperlocal
 * business ecosystem (shops, pharmacy, school, map grid, location pin, and
 * spatial cluster ring) with CSS motion honoring prefers-reduced-motion.
 */
export function Hyperlocal3DEcosystem({
  variant = "hero",
  className = "",
  ...props
}: Hyperlocal3DEcosystemProps) {
  const heightClass =
    variant === "hero"
      ? "h-72 sm:h-80 lg:h-96"
      : variant === "compact"
        ? "h-44 sm:h-52"
        : "h-36";

  return (
    <div
      className={`relative w-full select-none overflow-hidden rounded-2xl ${heightClass} ${className}`}
      aria-hidden="true"
      {...props}
    >
      <svg
        viewBox="0 0 560 360"
        className="h-full w-full"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <linearGradient id="gb-iso-ground" x1="80" y1="90" x2="480" y2="310" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#0f172a" />
            <stop offset="100%" stopColor="#1e293b" />
          </linearGradient>
          <linearGradient id="gb-iso-emerald" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#10b981" />
            <stop offset="100%" stopColor="#047857" />
          </linearGradient>
          <linearGradient id="gb-iso-teal" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#2dd4bf" />
            <stop offset="100%" stopColor="#0f766e" />
          </linearGradient>
          <linearGradient id="gb-iso-amber" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#fbbf24" />
            <stop offset="100%" stopColor="#d97706" />
          </linearGradient>
        </defs>

        {/* Isometric Map Base Diamond */}
        <polygon
          points="280,58 500,178 280,298 60,178"
          fill="url(#gb-iso-ground)"
          stroke="#334155"
          strokeWidth="1.5"
        />
        <polygon
          points="60,178 280,298 280,316 60,196"
          fill="#09101d"
        />
        <polygon
          points="500,178 280,298 280,316 500,196"
          fill="#0d172a"
        />

        {/* Isometric Road / Grid Lines */}
        <g stroke="#334155" strokeWidth="1" strokeDasharray="4 4" opacity="0.65">
          <line x1="170" y1="118" x2="390" y2="238" />
          <line x1="390" y1="118" x2="170" y2="238" />
          <line x1="115" y1="148" x2="335" y2="268" />
          <line x1="225" y1="88" x2="445" y2="208" />
        </g>

        {/* DBSCAN Spatial Cluster Ring */}
        <ellipse
          cx="280"
          cy="182"
          rx="112"
          ry="60"
          fill="#10b981"
          fillOpacity="0.08"
          stroke="#10b981"
          strokeWidth="1.5"
          strokeDasharray="6 4"
        />

        {/* Connection Arcs Between Businesses */}
        <path
          d="M175 186 Q225 140 280 176"
          stroke="#34d399"
          strokeWidth="1.75"
          strokeDasharray="4 3"
          opacity="0.8"
        />
        <path
          d="M280 176 Q335 145 385 182"
          stroke="#2dd4bf"
          strokeWidth="1.75"
          strokeDasharray="4 3"
          opacity="0.8"
        />
        <path
          d="M280 176 Q280 218 232 232"
          stroke="#fbbf24"
          strokeWidth="1.5"
          strokeDasharray="4 3"
          opacity="0.75"
        />

        {/* 3D Isometric Retail Shop (Left) */}
        <g>
          <polygon points="145,172 180,152 215,172 180,192" fill="#34d399" />
          <polygon points="145,172 180,192 180,224 145,204" fill="#059669" />
          <polygon points="180,192 215,172 215,204 180,224" fill="#047857" />
          {/* Shop Awning */}
          <polygon points="142,180 180,200 180,208 142,188" fill="#ecfdf5" opacity="0.9" />
        </g>

        {/* 3D Isometric Pharmacy / Clinic (Right) */}
        <g>
          <polygon points="348,166 384,146 420,166 384,186" fill="#5eead4" />
          <polygon points="348,166 384,186 384,222 348,202" fill="#0d9488" />
          <polygon points="384,186 420,166 420,202 384,222" fill="#0f766e" />
          <rect x="379" y="159" width="10" height="3" rx="1" fill="#0f172a" />
          <rect x="382.5" y="155.5" width="3" height="10" rx="1" fill="#0f172a" />
        </g>

        {/* 3D Isometric School / Coaching Building (Bottom-Left) */}
        <g>
          <polygon points="200,214 232,196 264,214 232,232" fill="#fcd34d" />
          <polygon points="200,214 232,232 232,258 200,240" fill="#d97706" />
          <polygon points="232,232 264,214 264,240 232,258" fill="#b45309" />
        </g>

        {/* Central 3D Hub Pin */}
        <g className="animate-gb-float">
          <ellipse cx="280" cy="180" rx="14" ry="7" fill="#10b981" fillOpacity="0.35" />
          <path
            d="M280 96 C264 96 252 108 252 124 C252 145 280 174 280 174 C280 174 308 145 308 124 C308 108 296 96 280 96 Z"
            fill="url(#gb-iso-emerald)"
            stroke="#ecfdf5"
            strokeWidth="2"
          />
          <circle cx="280" cy="124" r="10" fill="#0f172a" />
          <circle cx="280" cy="124" r="4.5" fill="#34d399" />
        </g>

        {/* Floating Analytical Card (Top-Left) */}
        {variant !== "empty" && (
          <g className="animate-gb-float" style={{ animationDelay: "0.8s" }}>
            <rect
              x="44"
              y="56"
              width="142"
              height="54"
              rx="10"
              fill="#0b1324"
              fillOpacity="0.92"
              stroke="#334155"
            />
            <circle cx="62" cy="75" r="5" fill="#10b981" />
            <text x="74" y="79" fill="#f8fafc" fontSize="11" fontWeight="600">
              Hyperlocal POIs
            </text>
            <text x="56" y="97" fill="#94a3b8" fontSize="10">
              1–2 km OSM Radius
            </text>
          </g>
        )}

        {/* Floating Cluster & Scenario Card (Top-Right) */}
        {variant === "hero" && (
          <g className="animate-gb-float" style={{ animationDelay: "1.6s" }}>
            <rect
              x="374"
              y="50"
              width="148"
              height="58"
              rx="10"
              fill="#0b1324"
              fillOpacity="0.92"
              stroke="#334155"
            />
            <circle cx="392" cy="69" r="5" fill="#2dd4bf" />
            <text x="404" y="73" fill="#f8fafc" fontSize="11" fontWeight="600">
              DBSCAN + ROI
            </text>
            <text x="386" y="93" fill="#94a3b8" fontSize="10">
              Spatial Clusters &amp; Break-Even
            </text>
          </g>
        )}
      </svg>
    </div>
  );
}

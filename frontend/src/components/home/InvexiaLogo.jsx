import React from "react";

export default function InvexiaLogo({ variant = "auto" }) {
  const forceWhite = variant === "white";
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <svg
        width="34"
        height="34"
        viewBox="0 0 36 36"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="ixRoyalGrad" x1="0" y1="0" x2="36" y2="36" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#3F5BD9" />
            <stop offset="100%" stopColor="#2A42B8" />
          </linearGradient>
        </defs>
        <rect
          width="36"
          height="36"
          rx="10"
          fill={forceWhite ? "rgba(63, 91, 217, 0.25)" : "url(#ixRoyalGrad)"}
          stroke={forceWhite ? "rgba(143, 164, 255, 0.55)" : "none"}
        />
        <path
          d="M9 24L15.5 17.5L20 21L27 12"
          stroke="#FFFFFF"
          strokeWidth="2.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M22.5 12H27V16.5"
          stroke="#93C5FD"
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span
        className={`text-xl font-extrabold tracking-tight ${
          forceWhite
            ? "text-white"
            : "text-[#3F5BD9] dark:text-[#7C95FF]"
        }`}
      >
        Invexia
      </span>
    </div>
  );
}

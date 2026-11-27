import React from "react";

interface AptivoxLogoProps {
  size?: number;
  className?: string;
}

export function AptivoxLogo({ size = 28, className = "" }: AptivoxLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="Aptivox Logo"
    >
      <defs>
        <linearGradient id="aptivox-bg" x1="0" y1="0" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#34D399" />
          <stop offset="50%" stopColor="#14B8A6" />
          <stop offset="100%" stopColor="#06B6D4" />
        </linearGradient>
        <linearGradient id="aptivox-shine" x1="6" y1="4" x2="30" y2="32" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="32" height="32" rx="9" fill="url(#aptivox-bg)" />
      <rect x="2.5" y="2.5" width="31" height="31" rx="8.5" stroke="url(#aptivox-shine)" strokeWidth="1" />
      {/* Stylized 'A' + pulse/voxel apex */}
      <path
        d="M18 8.5L26.5 26.5H22.2L20.5 22.6H15.5L13.8 26.5H9.5L18 8.5ZM18 14.3L16.5 18.8H19.5L18 14.3Z"
        fill="#06120E"
      />
      <circle cx="26.5" cy="9.5" r="2.2" fill="#06120E" fillOpacity="0.85" />
    </svg>
  );
}

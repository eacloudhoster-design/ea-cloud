import { useId } from "react";
import { monogram } from "../lib/branding";
import "./OrbitalLogo.css";

// Coordinates follow the metal in the 1000 × 560 transparent source.
// The hidden sections carry the light between the two exposed arcs.
const orbit = "M530 94 C706 12 885 -14 950 50 C1005 111 923 206 840 267 Q608 441 434 494 C295 537 129 552 61 503 C-12 450 70 364 152 296 Q355 167 530 94Z";

export function OrbitalLogo({ className }: { className: string }) {
  const clip = useId();
  return (
    <svg className={className} viewBox="0 0 1000 560" role="img" aria-label="EA Host">
      <image href={monogram} width="1000" height="560" />
      <clipPath id={clip}>
        <path transform="translate(-110 -255)" d="M627 351C826 257 1029 230 1084 312C1133 383 1040 479 961 540L941 507C1027 420 1092 317 988 288C905 260 760 302 658 351Z M272 542C137 640 67 742 170 785C259 826 432 796 560 746L577 722C417 777 222 798 170 733Q138 686 257 563Z" />
      </clipPath>
      <g clipPath={`url(#${clip})`} className="orbital-light" fill="none" strokeLinecap="round">
        <path d={orbit} pathLength="1000" stroke="#3284FF" strokeWidth="16" opacity=".45" />
        <path d={orbit} pathLength="1000" stroke="#F5F7FA" strokeWidth="9" />
      </g>
    </svg>
  );
}

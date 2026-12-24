import React from "react";

export default function Book() {
  return (
    <svg className="art" viewBox="0 0 320 186" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="left" x2="1" y2=".4">
          <stop stopColor="#e0f2e9" />
          <stop offset=".6" stopColor="#fffef7" />
          <stop offset="1" stopColor="#c9ebdf" />
        </linearGradient>
        <linearGradient id="right" x2="1" y2=".5">
          <stop stopColor="#a1d7c8" />
          <stop offset=".28" stopColor="#edf8ec" />
          <stop offset="1" stopColor="#fefefa" />
        </linearGradient>
        <radialGradient id="shade">
          <stop stopColor="#317863" stopOpacity=".23" />
          <stop offset="1" stopColor="#83c8b1" stopOpacity="0" />
        </radialGradient>
        <path
          id="star"
          d="M0 -14 Q1 -1 12 0 Q1 1 0 14 Q-1 1 -12 0 Q-1 -1 0 -14Z"
        />
      </defs>
      <ellipse cx="159" cy="155" rx="122" ry="20" fill="url(#shade)" />
      <g stroke="#8dc1ac" strokeDasharray="2 5" strokeLinecap="round">
        <ellipse
          cx="160"
          cy="94"
          rx="146"
          ry="49"
          transform="rotate(-15 160 94)"
        />
      </g>
      <g stroke="#155a4a" strokeLinejoin="round" strokeWidth="1.7">
        <path d="M58 72L157 89 259 63 268 130 163 158 51 132Z" fill="#126450" />
        <path
          d="M54 125L63 66Q115 64 161 91Q209 57 255 59L264 123Q210 127 162 151Q110 125 54 125Z"
          fill="#78bba8"
        />
        <path
          d="M60 120L68 61Q123 62 161 87Q203 52 248 53L257 117Q205 124 162 149Q113 122 60 120Z"
          fill="#e4f6ee"
        />
        <path
          d="M162 147Q128 117 68 113L76 48Q128 48 160 83Z"
          fill="url(#left)"
        />
        <path
          d="M162 147Q190 115 250 109L240 40Q187 44 160 83Z"
          fill="url(#right)"
        />
      </g>
      <g stroke="#529888" strokeWidth="2" strokeLinecap="round">
        {[0, 1, 2, 3].map((i) => (
          <path
            key={i}
            transform={"translate(0 " + i * 9 + ")"}
            d="M93 69q29 5 51 21M180 88q19 -17 46 -23"
          />
        ))}
      </g>
      <path
        d="M209 62l9 61 7 -8 9 5 -10 -64z"
        fill="#e7a642"
        stroke="#996520"
      />
      <g fill="#17735c">
        <use href="#star" x="154" y="35" />
        <use href="#star" transform="translate(271 76) scale(.64)" />
        <circle cx="65" cy="35" r="2" />
      </g>
      <g fill="#ecaa43">
        <use href="#star" transform="translate(42 86) scale(.85)" />
        <use href="#star" transform="translate(176 20) scale(.5)" />
      </g>
    </svg>
  );
}

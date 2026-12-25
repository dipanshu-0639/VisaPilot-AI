import { useId } from "react";
export default function Landscape({ place }: { place: string }) {
  const uid = useId().replaceAll(":", "");
  const j = place === "Japan",
    s = place === "Singapore",
    t = place === "Thailand";
  const [sky, mid, water, dark] = j
    ? ["#9ed5d2", "#ffe6bb", "#32959b", "#103c4a"]
    : s
      ? ["#899fdd", "#ffcbad", "#5a82b2", "#27395f"]
      : t
        ? ["#64ced4", "#fff3b3", "#299e9b", "#00494c"]
        : ["#e69a92", "#ffda99", "#d68859", "#753f45"];
  return (
    <svg
      key={place}
      viewBox="0 0 900 400"
      className="land"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={uid + "s"} x2="0" y2="1">
          <stop stopColor={sky} />
          <stop offset=".73" stopColor={mid} />
        </linearGradient>
        <linearGradient id={uid + "w"} x2="0" y2="1">
          <stop stopColor={water} />
          <stop offset="1" stopColor={dark} />
        </linearGradient>
        <g id={uid + "p"}>
          <path d="M0 0L10 30 6 27 15 49 8 44 22 73H-22L-8 44 -15 49 -6 27 -10 30Z" />
        </g>
      </defs>
      <path fill={"url(#" + uid + "s)"} d="M0 0H900V400H0Z" />
      <circle cx="655" cy="145" r="83" fill={j ? "#ff754e" : "#fff2b4"} />
      <g className="cloud" fill="#fff8df" opacity=".78">
        <path d="M315 108h111q24-26 52-8 17-10 32 5l105 6H325M899 62H784q-24-23-56-2l-72 8h243M798 81l145-9v10M514 160l301 3-110-9-44 1q-28-17-58 0Z" />
      </g>
      <g fill="none" stroke={dark} strokeWidth="2.3">
        <path d="M488 83q9-4 16 3 4-9 13-10m-57 29q7-4 13 2 3-6 9-7m48-42q7-2 11 2 5-5 12-5" />
      </g>
      {j && (
        <>
          <path
            fill="#50849c"
            d="M168 300Q399 240 532 111L586 111Q692 235 884 277V323Z"
          />
          <path
            fill="#82b7c0"
            d="M168 300Q399 240 532 111H556L419 265 486 164 355 265Z"
          />
          <path
            fill="#fff8e9"
            d="M416 203Q493 151 532 111H586Q622 156 685 195L617 166 645 195 589 151 600 185 561 139 530 201 541 142 480 208 505 159Z"
          />
        </>
      )}
      {t && (
        <g fill="#306c6a">
          <path d="M0 301V152L407 208Q456 179 473 118L500 100 527 115 556 211 592 231 615 300ZM702 302L722 217 743 202 760 107 801 96 822 65 854 97 863 169 900 201V301Z" />
          <path
            opacity=".6"
            d="M448 300L580 211 619 225 650 189 679 209 723 288Z"
          />
        </g>
      )}
      <path
        d="M0 214L252 154 359 218 445 197 550 233 650 214 717 218 820 184 900 163V300H0Z"
        fill={water}
        opacity=".7"
      />
      {!t && (
        <path
          fill={dark}
          opacity=".62"
          d="M0 215L331 195 440 247 504 232 554 250 608 235 668 248 794 204 900 217V313H0Z"
        />
      )}
      {!t && !j && (
        <g>
          {Array.from({ length: 38 }, (_, i) => (
            <g
              key={i}
              transform={
                "translate(" + i * 25 + " " + (156 + ((i * 73) % 107)) + ")"
              }
            >
              <path fill={i % 2 ? water : dark} d="M0 0H26V160H0Z" />
              <path
                stroke={mid}
                opacity=".6"
                strokeWidth="5"
                strokeDasharray="2 6"
                d="M6 7V125M16 7V110"
              />
            </g>
          ))}
          {s ? (
            <>
              <g fill="#334471" stroke="#ffe3b8" strokeWidth="5">
                {[490, 562, 634].map((x) => (
                  <path key={x} d={"M" + x + " 126h32l25 160h-58Z"} />
                ))}
              </g>
              <path
                d="M453 112Q563 127 720 103Q697 132 657 133L485 137Z"
                fill="#f7eed6"
              />
              <circle
                cx="784"
                cy="210"
                r="57"
                stroke="#fff1d6"
                strokeWidth="5"
                fill="none"
              />
              <path
                d="M755 289l29-79 27 79"
                fill="none"
                stroke="#fff1d6"
                strokeWidth="6"
              />
            </>
          ) : (
            <g fill={dark}>
              <path d="M536 296V193H552V147H565V100H576V66H582L585 7 590 70H597V119H607V150H620V184H634V290Z" />
              <path d="M585 58V289" stroke={mid} strokeWidth="4" />
              <path
                fill="#ffe4ba"
                d="M726 280Q795 192 759 132Q833 174 818 280Z"
              />
              <path stroke={dark} strokeWidth="5" d="M779 139V271" />
            </g>
          )}
        </g>
      )}
      <path d="M0 265Q300 225 462 267T900 240V310H0Z" fill={dark} />
      <path d="M0 280H900V400H0Z" fill={"url(#" + uid + "w)"} />
      {Array.from({ length: 90 }, (_, i) => (
        <path
          key={i}
          stroke={i % 2 ? mid : sky}
          strokeWidth={1 + (i % 3)}
          opacity=".5"
          d={
            "M" +
            ((i * 137) % 900) +
            " " +
            (285 + ((i * 43) % 114)) +
            "h" +
            (10 + ((i * 13) % 80))
          }
        />
      ))}
      {j && (
        <g transform="translate(765 92)" fill="#133846">
          <path d="M0 -57V22" stroke="#163c4c" strokeWidth="4" />
          {[0, 1, 2, 3, 4].map((i) => (
            <g
              key={i}
              transform={
                "translate(0 " + i * 40 + ") scale(" + (1 + i * 0.12) + ")"
              }
            >
              <path d="M-30 6H30V46H-30Z" fill="#b44130" />
              <path d="M-26 9H26V32H-26Z" fill="#ff9753" />
              {[-21, -10, 0, 10, 21].map((x) => (
                <rect key={x} x={x - 2} y="9" width="5" height="23" />
              ))}
              <path d="M-61 3Q-28 8 0-20Q27 8 61 3L49 13H-49Z" />
              <path stroke="#fb6742" strokeWidth="3" d="M-51 13H51" />
            </g>
          ))}
        </g>
      )}
      {t && (
        <g fill="#622923">
          <path d="M518 304q66 16 153-16l-20 27h-113Z" />
          <path d="M555 273h62l14 10h-88Z" />
          <path
            stroke="#622923"
            strokeWidth="4"
            d="M556 278v32m60-32v32m50-14 12-44"
          />
        </g>
      )}
      <g fill={dark}>
        <path d="M0 315Q251 232 489 400H0M521 400Q725 296 900 287V400Z" />
        {j &&
          Array.from({ length: 20 }, (_, i) => (
            <use
              key={i}
              href={"#" + uid + "p"}
              transform={
                "translate(" +
                (568 + 18 * i) +
                " " +
                (360 - 5 * i - ((43 * i) % 64)) +
                ") scale(1.1)"
              }
            />
          ))}
      </g>
    </svg>
  );
}

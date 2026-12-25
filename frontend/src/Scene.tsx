export default function Scene() {
  return (
    <svg
      viewBox="0 0 640 800"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
      className="absolute inset-0 w-full h-full"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#84c3c3" />
          <stop offset=".5" stopColor="#ffebcb" />
          <stop offset="1" stopColor="#efb387" />
        </linearGradient>
        <linearGradient id="sea" x2="0" y2="1">
          <stop stopColor="#91c4bb" />
          <stop offset=".44" stopColor="#206c78" />
          <stop offset="1" stopColor="#092e42" />
        </linearGradient>
        <filter id="paper">
          <feTurbulence
            baseFrequency=".65"
            numOctaves="3"
            stitchTiles="stitch"
          />
        </filter>
        <g id="pine">
          <path d="M0 0l8 23 -4 -2 10 17 -7 -3 12 19 -11 -4 14 21 -20 -4v12h-4v-12l-20 4 14 -21 -11 4 12 -19 -7 3 10 -17 -4 2Z" />
        </g>
      </defs>
      <path fill="url(#sky)" d="M0 0H640V800H0Z" />
      <circle cx="420" cy="229" r="108" fill="#fd6947" />
      <g fill="#fff4d9" opacity=".77">
        <path d="M0 185h119q13-27 52-11 34-20 57 10l114 6H0M640 218H520q-25-19-58 1l-65 5h243M640 248H490l150-8M0 240l235 10H0" />
      </g>
      <path d="M-20 428Q166 372 278 252l60 -2Q448 362 674 426" fill="#397488" />
      <path
        d="M-20 428Q166 372 278 252l26 2-63 93 15-38-80 79 33-52Z"
        fill="#81afba"
      />
      <path
        d="M191 327q46-32 87-75l60-2 80 71-46-20 16 24-47-40 10 36-31-42 2 28-14-27-35 60 11-50-47 52 17-37Z"
        fill="#fff5df"
      />
      <path
        fill="#568d91"
        d="M0 348l89 34 36-3 105 35 99-32 60-7 80-44 28 5 58-30 85-48v222H0"
      />
      <path
        fill="#296979"
        d="M0 315l61 33 59 5 147 86 55-29 105-19 111-41 102-2v147H0"
      />
      <path
        fill="#135264"
        d="M0 383l77 19 38-7 134 52 159-21 110-54 122-34v180H0"
      />
      <path d="M0 452H640V800H0Z" fill="url(#sea)" />
      {Array.from({ length: 64 }, (_, i) => (
        <path
          key={i}
          stroke={i % 4 ? "#d8e4cc" : "#fff4b4"}
          opacity=".48"
          strokeWidth={1 + (i % 3)}
          d={
            "M" +
            ((i * 139) % 640) +
            " " +
            (456 + ((i * i) % 150)) +
            "h" +
            (8 + ((i * 31) % 86))
          }
        />
      ))}
      <path fill="#0e4452" d="M640 395L430 469l210 5M0 422l257 74-257 4" />
      <g transform="translate(123 295)" fill="#123d49">
        <path d="M0 -54v88" stroke="#123d49" strokeWidth="4" />
        {[0, 1, 2, 3, 4].map((i) => (
          <g
            key={i}
            transform={
              "translate(0 " + i * 44 + ") scale(" + (1 + i * 0.1) + ")"
            }
          >
            <path d="M-30 8H30V52H-30Z" fill="#953e32" />
            <path d="M-28 14H28V35H-28Z" fill="#ec744d" />
            {[-20, -10, 0, 10, 20].map((x) => (
              <rect key={x} x={x - 2} y="13" width="4" height="20" />
            ))}
            <path d="M-64 7Q-37 14 0-19Q36 13 64 7L52 16H-52Z" />
            <path stroke="#ec744d" strokeWidth="3" d="M-53 16H53" />
          </g>
        ))}
      </g>
      <path fill="#0a3645" d="M0 476L144 501 320 595l75-22 245-105v332H0" />
      {Array.from({ length: 45 }, (_, i) => {
        const x = (i * 103) % 660;
        return (
          <use
            key={i}
            href="#pine"
            fill="#0a3645"
            transform={
              "translate(" +
              x +
              " " +
              (550 - Math.abs(x - 320) * 0.35 - ((i * 43) % 90)) +
              ") scale(" +
              (1.2 + (i % 4) * 0.35) +
              ")"
            }
          />
        );
      })}
      <path fill="#092f40" d="M0 562q284 105 640-17v255H0Z" />
      <path filter="url(#paper)" opacity=".13" d="M0 0H640V800H0Z" />
    </svg>
  );
}

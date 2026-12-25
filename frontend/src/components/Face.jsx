import { useId } from "react"

// Twelve portraits drawn from the same skeleton. Features are data, expressions
// are poses, and the mouth opens with the loudness of the voice (--mouth, 0 to 1).

const HEAD = "M61 84 C61 48 78 34 100 34 C122 34 139 48 139 84 C139 120 122 146 100 146 C78 146 61 120 61 84 Z"

const LOOKS = {
  arjun: {
    skin: "#b87a4b", shade: "#985f36", hair: "#1c1620", lip: "#8a4a35",
    back: null,
    front: <path d="M58 82 C50 44 70 18 104 20 C136 18 152 44 143 82 C140 72 137 64 130 58 C116 62 92 62 78 52 C70 60 64 68 58 82 Z" />,
    beard: <path d="M62 92 C62 126 78 149 100 149 C122 149 138 126 138 92 C134 108 128 116 118 117 C108 111 92 111 82 117 C72 116 66 108 62 92 Z" opacity=".34" />,
    clothes: <><path d="M14 224 C16 184 46 172 78 164 L100 178 L122 164 C154 172 184 184 186 224 Z" fill="#2f2a55" /><path d="M76 164 C70 176 74 190 88 198 L100 180 L112 198 C126 190 130 176 124 164 L100 180 Z" fill="#453d7a" /><path d="M86 196 V216 M114 196 V216" stroke="#f4f1fb" strokeWidth="3" strokeLinecap="round" /></>,
  },
  meera: {
    skin: "#c68b5f", shade: "#a66d45", hair: "#3a3238", lip: "#9c3f3f",
    back: <><path d="M54 92 C46 42 70 20 100 20 C130 20 154 42 146 92 C146 112 140 124 132 130 L68 130 C60 124 54 112 54 92 Z" /><circle cx="143" cy="126" r="20" /></>,
    front: <><path d="M58 86 C56 50 74 30 100 30 C126 30 144 50 142 86 C136 62 122 48 100 42 C78 48 64 62 58 86 Z" /><path d="M100 28 C88 30 72 40 64 62 C74 48 88 42 100 42 Z" fill="#b9b2bd" /></>,
    extra: <><circle cx="100" cy="64" r="3.6" fill="#a5202c" /><circle cx="60" cy="108" r="4" fill="#ffd45e" /><circle cx="140" cy="108" r="4" fill="#ffd45e" /></>,
    glasses: "round", glass: "#3a2028",
    clothes: <><path d="M14 224 C16 186 48 174 80 166 L100 184 L120 166 C152 174 184 186 186 224 Z" fill="#7d2146" /><path d="M118 165 C96 182 62 200 44 224 L98 224 C104 204 118 184 136 170 Z" fill="#a6355f" /><path d="M118 165 C96 182 62 200 44 224" stroke="#ffd45e" strokeWidth="5" fill="none" /></>,
  },
  farah: {
    skin: "#d6a077", shade: "#b57d55", hair: "#241a22", lip: "#a34a48",
    back: <path d="M50 150 C42 100 44 24 100 20 C156 24 158 100 150 150 C146 164 132 168 122 160 L78 160 C68 168 54 164 50 150 Z" />,
    front: <path d="M57 98 C52 54 72 28 108 28 C134 30 148 54 143 98 C138 74 130 60 112 48 C100 62 74 66 57 98 Z" />,
    clothes: <><path d="M14 224 C16 186 48 174 80 166 L100 190 L120 166 C152 174 184 186 186 224 Z" fill="#f4f1fb" /><path d="M80 166 L100 190 L120 166 L112 162 L88 162 Z" fill="#1f7a72" /><path d="M66 172 C64 196 72 206 84 208 M134 172 C136 190 134 198 130 204" stroke="#38305a" strokeWidth="4.5" fill="none" strokeLinecap="round" /><circle cx="130" cy="210" r="7" fill="#38305a" /></>,
  },
  vikram: {
    skin: "#a86f48", shade: "#875333", hair: "#e4dfea", lip: "#7d4434", brow: "#d8d2e0",
    back: <path d="M56 92 C50 60 58 44 68 40 L132 40 C142 44 150 60 144 92 C142 100 140 104 138 106 L62 106 C60 104 58 100 56 92 Z" />,
    front: <><path d="M58 80 C54 58 62 42 74 36 C70 48 66 58 64 82 Z" /><path d="M142 80 C146 58 138 42 126 36 C130 48 134 58 136 82 Z" /></>,
    moustache: <path d="M100 112 C92 106 80 108 74 118 C84 120 94 120 100 116 C106 120 116 120 126 118 C120 108 108 106 100 112 Z" />,
    glasses: "half", glass: "#5b4a2c", lines: true,
    clothes: <><path d="M14 224 C16 184 48 172 80 164 L100 186 L120 164 C152 172 184 184 186 224 Z" fill="#23222b" /><path d="M82 163 L100 188 L118 163 L112 160 L88 160 Z" fill="#fff" /><path d="M93 186 L87 218 L98 222 L100 190 L102 222 L113 218 L107 186 Z" fill="#fff" /></>,
  },
  tara: {
    skin: "#8d5a3a", shade: "#6f4228", hair: "#17121b", lip: "#8b3140",
    back: <g><circle cx="58" cy="62" r="27" /><circle cx="142" cy="62" r="27" /><circle cx="78" cy="36" r="25" /><circle cx="122" cy="36" r="25" /><circle cx="100" cy="28" r="24" /><circle cx="48" cy="94" r="24" /><circle cx="152" cy="94" r="24" /><circle cx="54" cy="122" r="19" /><circle cx="146" cy="122" r="19" /></g>,
    front: <g><circle cx="78" cy="47" r="13" /><circle cx="97" cy="42" r="14" /><circle cx="117" cy="45" r="13" /><circle cx="133" cy="56" r="11" /><circle cx="66" cy="60" r="11" /></g>,
    extra: <><circle cx="110" cy="106" r="2" fill="#ffe08a" /><path d="M60 110 v13 M140 110 v13" stroke="#ff7a59" strokeWidth="6" strokeLinecap="round" /></>,
    clothes: <><path d="M18 224 C20 188 50 176 80 168 C90 178 110 178 120 168 C150 176 180 188 182 224 Z" fill="#e2503c" /><path d="M78 168 C88 184 112 184 122 168" stroke="#f4f1fb" strokeWidth="6" fill="none" /><path d="M84 206 h32" stroke="#f4f1fb" strokeWidth="7" strokeLinecap="round" /></>,
  },
  daniel: {
    skin: "#6b412b", shade: "#52301f", hair: "#150f12", lip: "#5c2d25",
    back: null,
    front: <path d="M59 76 C54 40 74 22 100 22 C126 22 146 40 141 76 C138 62 132 52 124 48 L76 48 C68 52 62 62 59 76 Z" />,
    beard: <path d="M84 118 C90 112 110 112 116 118 C122 128 116 147 100 149 C84 147 78 128 84 118 Z" opacity=".75" />,
    clothes: <><path d="M78 160 H122 L112 206 H88 Z" fill="#f4f1fb" /><path d="M12 224 C14 184 46 172 78 164 L100 192 L122 164 C154 172 186 184 188 224 Z" fill="#25614f" /><path d="M80 163 L100 190 L120 163 L114 160 L86 160 Z" fill="#f4f1fb" /><path d="M78 164 L62 184 L82 190 L92 224 L100 192 Z M122 164 L138 184 L118 190 L108 224 L100 192 Z" fill="#2f7a63" /></>,
  },
  nila: {
    skin: "#9c6540", shade: "#7c4b2c", hair: "#201820", lip: "#a8283b",
    back: <path d="M52 104 C44 50 66 20 100 20 C134 20 156 50 148 104 C148 122 140 132 128 132 L72 132 C60 132 52 122 52 104 Z" />,
    front: <path d="M58 78 C54 44 74 26 100 26 C126 26 146 44 142 78 C142 70 138 66 134 64 L66 64 C62 66 58 70 58 78 Z" />,
    extra: <><path d="M58 112 l-5 12 h10 Z M142 112 l-5 12 h10 Z" fill="#6fc8ff" stroke="#1b1430" strokeWidth="1" /></>,
    glasses: "cat", glass: "#c22b3f",
    clothes: <><path d="M14 224 C16 186 48 174 80 166 C90 176 110 176 120 166 C152 174 184 186 186 224 Z" fill="#16423f" /><path d="M76 167 C80 158 120 158 124 167 C124 180 112 186 100 186 C88 186 76 180 76 167 Z" fill="#1f5c57" /></>,
  },
  harpreet: {
    skin: "#bd8457", shade: "#9a653c", hair: "#3b3036", lip: "#8d4b3a",
    back: null,
    front: <g><path d="M54 76 C44 40 66 8 104 8 C142 8 158 40 146 76 C138 62 124 54 100 54 C76 54 62 62 54 76 Z" fill="#1f5fa8" /><path d="M54 76 C60 52 86 40 118 14 M56 62 C70 42 92 30 108 9 M146 76 C142 58 122 44 100 40" stroke="#174a86" strokeWidth="3.5" fill="none" strokeLinecap="round" /><path d="M86 53 L100 40 L114 53 Z" fill="#ffc02e" /></g>,
    beard: <path d="M60 88 C58 134 74 172 100 174 C126 172 142 134 140 88 C136 104 130 112 120 113 C110 106 90 106 80 113 C70 112 64 104 60 88 Z" />,
    moustache: <path d="M100 109 C90 103 76 105 68 115 C80 121 92 121 100 116 C108 121 120 121 132 115 C124 105 110 103 100 109 Z" fill="#4a3d44" />,
    clothes: <><path d="M12 224 C14 184 46 172 78 164 L122 164 C154 172 186 184 188 224 Z" fill="#e9dcc0" /><path d="M100 168 V224" stroke="#c9b88f" strokeWidth="4" /></>,
  },
  rohan: {
    skin: "#f0c6a0", shade: "#d9a077", hair: "#4a2e20", lip: "#b8604e",
    back: null,
    front: <path d="M58 84 C52 66 48 40 66 30 C70 16 92 14 104 20 C124 10 150 28 146 52 C148 64 146 74 142 86 C140 76 138 70 134 64 C128 68 118 64 114 56 C106 66 90 66 84 54 C78 66 66 68 58 84 Z" />,
    extra: <><path d="M56 88 C50 40 72 12 100 12 C128 12 150 40 144 88" stroke="#1b1430" strokeWidth="7" fill="none" strokeLinecap="round" /><rect x="46" y="80" width="17" height="30" rx="8" fill="#e2503c" /><rect x="137" y="80" width="17" height="30" rx="8" fill="#e2503c" /><path d="M54 108 C56 128 66 134 78 133" stroke="#1b1430" strokeWidth="4" fill="none" strokeLinecap="round" /><circle cx="80" cy="133" r="4.5" fill="#1b1430" /></>,
    clothes: <><path d="M14 224 C16 184 46 172 78 164 L100 184 L122 164 C154 172 184 184 186 224 Z" fill="#1c6e74" /><path d="M78 164 C82 184 118 184 122 164 L126 167 C120 194 80 194 74 167 Z" fill="#f4f1fb" /><path d="M44 178 L70 224 H54 L32 186 Z M156 178 L130 224 H146 L168 186 Z" fill="#f4f1fb" /></>,
  },
  ananya: {
    skin: "#f4cfae", shade: "#dda983", hair: "#5b2f22", lip: "#c0524f",
    back: <path d="M46 186 C36 120 38 18 100 18 C162 18 164 120 154 186 C150 206 128 204 124 184 L76 184 C72 204 50 206 46 186 Z" />,
    front: <path d="M57 104 C50 56 68 28 100 26 C132 28 150 56 143 104 C141 78 130 54 100 38 C70 54 59 78 57 104 Z" />,
    extra: <><circle cx="60" cy="110" r="3.4" fill="#f4f1fb" /><circle cx="140" cy="110" r="3.4" fill="#f4f1fb" /><g fill="#dda983"><circle cx="77" cy="105" r="1.4" /><circle cx="83" cy="108" r="1.4" /><circle cx="118" cy="108" r="1.4" /><circle cx="124" cy="105" r="1.4" /></g></>,
    clothes: <><path d="M14 224 C16 186 48 174 80 166 C90 178 110 178 120 166 C152 174 184 186 186 224 Z" fill="#3d4f8f" /><path d="M74 168 C74 154 126 154 126 168 C128 188 72 188 74 168 Z" fill="#e8b04a" /><path d="M108 182 L122 180 L130 220 L112 222 Z" fill="#d69a34" /></>,
  },
  emma: {
    skin: "#f7d6bd", shade: "#e2b192", hair: "#d9a441", lip: "#c9595a", brow: "#a8752a",
    back: <><circle cx="100" cy="16" r="21" /><path d="M54 98 C46 46 68 22 100 22 C132 22 154 46 146 98 C144 112 138 116 132 116 L68 116 C62 116 56 112 54 98 Z" /></>,
    front: <><path d="M58 88 C52 50 72 28 102 28 C130 28 148 50 142 88 C138 66 128 54 116 48 C96 58 70 60 58 88 Z" /><path d="M60 84 C56 100 58 112 62 122 C66 112 66 98 64 84 Z M140 84 C144 100 142 112 138 122 C134 112 134 98 136 84 Z" /></>,
    extra: <><circle cx="60" cy="112" r="4.5" fill="none" stroke="#1b1430" strokeWidth="2.4" /><circle cx="140" cy="112" r="4.5" fill="none" stroke="#1b1430" strokeWidth="2.4" /></>,
    clothes: <><path d="M14 224 C16 186 48 174 80 166 C90 182 110 182 120 166 C152 174 184 186 186 224 Z" fill="#f4f1fb" /><path d="M33 190 H167 M22 206 H178" stroke="#1b1430" strokeWidth="6" /></>,
  },
  leo: {
    skin: "#eebf98", shade: "#d3976c", hair: "#2e1c18", lip: "#a8553f",
    back: null,
    front: <g><circle cx="66" cy="58" r="13" /><circle cx="70" cy="40" r="15" /><circle cx="88" cy="29" r="16" /><circle cx="110" cy="27" r="16" /><circle cx="130" cy="39" r="15" /><circle cx="136" cy="58" r="12" /><circle cx="84" cy="46" r="12" /><circle cx="102" cy="44" r="12" /><circle cx="119" cy="48" r="11" /></g>,
    beard: <path d="M62 92 C62 126 78 149 100 149 C122 149 138 126 138 92 C134 108 128 116 118 117 C108 111 92 111 82 117 C72 116 66 108 62 92 Z" opacity=".3" />,
    clothes: <><path d="M14 224 C16 184 46 172 78 164 L122 164 C154 172 184 184 186 224 Z" fill="#fffdf8" /><path d="M78 163 C86 178 114 178 122 163 L128 170 C118 190 82 190 72 170 Z" fill="#c22b3f" /><path d="M100 184 L92 206 L104 202 L112 212 L108 184 Z" fill="#c22b3f" /><g fill="#1b1430"><circle cx="72" cy="196" r="3.4" /><circle cx="72" cy="212" r="3.4" /><circle cx="128" cy="196" r="3.4" /><circle cx="128" cy="212" r="3.4" /></g></>,
  },
  you: {
    skin: "#b9b0d6", shade: "#9a8fbf", hair: "#443a68", lip: "#6b5f96",
    back: null,
    front: <path d="M58 82 C52 42 72 22 100 22 C128 22 148 42 142 82 C136 62 124 54 100 54 C76 54 64 62 58 82 Z" />,
    clothes: <path d="M14 224 C16 186 48 174 80 166 C90 178 110 178 120 166 C152 174 184 186 186 224 Z" fill="#443a68" />,
  },
}

// brow: [lift, tilt] for left and right. mouth: closed-lip curve.
const POSES = {
  unmoved: { brows: [[0, 0], [0, 0]], mouth: "M83 124 Q100 130 117 124" },
  amused: { brows: [[0, 0], [-6, 7]], mouth: "M83 124 Q102 136 118 120" },
  annoyed: { brows: [[4, 12], [4, -12]], mouth: "M84 127 Q100 122 116 128" },
  impressed: { brows: [[-7, -3], [-7, 3]], mouth: "M87 124 Q100 131 113 124" },
  worried: { brows: [[-3, -13], [-3, 13]], mouth: "M85 129 Q100 120 115 129" },
  happy: { brows: [[-4, -4], [-4, 4]], mouth: "M80 121 Q100 141 120 121" },
  thinking: { brows: [[-5, 4], [-2, 4]], mouth: "M88 126 Q100 124 112 127", up: true },
  sad: { brows: [[-1, -14], [-1, 14]], mouth: "M85 129 Q100 121 115 129", down: true },
}

function Glasses({ kind, color }) {
  const line = { stroke: color, strokeWidth: 3.6, fill: "#ffffff22" }
  if (kind === "round") return <g {...line}><circle cx="82" cy="89" r="14.5" /><circle cx="118" cy="89" r="14.5" /><path d="M96.5 87 Q100 84 103.5 87 M67.5 87 L60 84 M132.5 87 L140 84" fill="none" /></g>
  if (kind === "half") return <g {...line} strokeWidth="3"><path d="M68 92 H96 C96 104 90 108 82 108 C74 108 68 104 68 92 Z M104 92 H132 C132 104 126 108 118 108 C110 108 104 104 104 92 Z" /><path d="M96 93 Q100 90 104 93 M68 92 L60 86 M132 92 L140 86" fill="none" /></g>
  return <g {...line}><path d="M66 80 L95 84 C97 96 92 102 82 102 C72 102 67 96 66 80 Z M134 80 L105 84 C103 96 108 102 118 102 C128 102 133 96 134 80 Z" /><path d="M95 86 Q100 83 105 86" fill="none" /></g>
}

export default function Face({ who, mood = "unmoved", talking = false, flip = false, className = "" }) {
  const id = useId()
  const look = LOOKS[who] ?? LOOKS.you
  const pose = POSES[mood] ?? POSES.unmoved
  const brow = look.brow ?? look.hair
  return (
    <svg className={`face ${talking ? "talking" : ""} ${flip ? "flip" : ""} ${pose.down ? "down" : ""} ${pose.up ? "ponder" : ""} ${className}`} viewBox="0 0 200 224" aria-hidden="true">
      <clipPath id={id}><path d={HEAD} /></clipPath>
      <g className="face-head" fill={look.hair}>{look.back}</g>
      <g className="face-body">{look.clothes && <path d="M82 130 H118 V170 C118 182 82 182 82 170 Z" fill={look.shade} />}{look.clothes}</g>
      <g className="face-head">
        <ellipse cx="60" cy="94" rx="8" ry="12" fill={look.shade} /><ellipse cx="140" cy="94" rx="8" ry="12" fill={look.shade} />
        <path d={HEAD} fill={look.skin} />
        <path d="M104 30 C118 62 122 120 96 150 H146 V30 Z" fill={look.shade} opacity=".32" clipPath={`url(#${id})`} />
        <g fill={look.hair} clipPath={who === "harpreet" ? undefined : `url(#${id})`}>{look.beard}</g>
        {look.lines && <path d="M78 56 Q100 51 122 56 M82 63 Q100 59 118 63" stroke={look.shade} strokeWidth="2.4" fill="none" strokeLinecap="round" />}
        <path d="M101 88 C104 98 108 103 105 107 C102 110 97 109 95 107" stroke={look.shade} strokeWidth="3.6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <g className="face-eyes">
          {[82, 118].map((x) => (
            <g key={x}>
              <ellipse cx={x} cy="90" rx="9" ry="6.6" fill="#fffdf8" />
              <circle className="face-iris" cx={x} cy="90" r="5" fill="#21161c" />
              <path d={`M${x - 10} 88 Q${x} 79 ${x + 10} 88`} stroke="#21161c" strokeWidth="3" fill="none" strokeLinecap="round" />
            </g>
          ))}
        </g>
        {pose.brows.map(([lift, tilt], i) => (
          <path key={i} className="face-brow" d={i ? "M107 75 Q118 69 130 75" : "M70 75 Q82 69 93 75"} stroke={brow} strokeWidth="5.4" fill="none" strokeLinecap="round"
            style={{ transform: `translateY(${lift}px) rotate(${tilt}deg)`, transformOrigin: i ? "118px 73px" : "82px 73px" }} />
        ))}
        <g fill={look.hair}>{look.moustache}</g>
        {talking ? (
          <g className="face-mouth">
            <ellipse cx="100" cy="126" rx="13" ry="10" fill="#4a1420" /><path d="M90 121 Q100 118 110 121 L109 124 Q100 122 91 124 Z" fill="#fffdf8" />
            <ellipse cx="100" cy="126" rx="13" ry="10" fill="none" stroke={look.lip} strokeWidth="3.6" />
          </g>
        ) : <path className="face-lips" d={pose.mouth} stroke={look.lip} strokeWidth="4.4" fill="none" strokeLinecap="round" />}
        <g fill={look.hair}>{look.front}</g>
        {look.extra}
        {look.glasses && <Glasses kind={look.glasses} color={look.glass} />}
      </g>
    </svg>
  )
}

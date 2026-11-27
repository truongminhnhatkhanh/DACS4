"""
Tạo các vector SVG siêu dễ thương cho Avatars và Hình minh họa bài viết.
"""
from pathlib import Path

avatars_dir = Path(__file__).resolve().parent / "static" / "images" / "avatars"
posts_dir = Path(__file__).resolve().parent / "static" / "images" / "posts"

avatars_dir.mkdir(parents=True, exist_ok=True)
posts_dir.mkdir(parents=True, exist_ok=True)

# 1. BỘ AVATAR MỚI SIÊU DỄ THƯƠNG (SVG)
cute_avatars = {
    "avatar_bear.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#fde68a" />
  <!-- Bear Ears -->
  <circle cx="36" cy="38" r="16" fill="#b45309" />
  <circle cx="36" cy="38" r="9" fill="#fcd34d" />
  <circle cx="84" cy="38" r="16" fill="#b45309" />
  <circle cx="84" cy="38" r="9" fill="#fcd34d" />
  <!-- Head -->
  <circle cx="60" cy="68" r="34" fill="#d97706" />
  <!-- Snout -->
  <ellipse cx="60" cy="74" rx="16" ry="12" fill="#fef3c7" />
  <ellipse cx="60" cy="70" rx="7" ry="5" fill="#451a03" />
  <path d="M 60 75 L 60 81" stroke="#451a03" stroke-width="2.5" stroke-linecap="round" />
  <path d="M 55 80 Q 60 84 65 80" fill="none" stroke="#451a03" stroke-width="2.5" stroke-linecap="round" />
  <!-- Eyes -->
  <circle cx="48" cy="62" r="4" fill="#451a03" />
  <circle cx="49" cy="61" r="1.5" fill="#ffffff" />
  <circle cx="72" cy="62" r="4" fill="#451a03" />
  <circle cx="73" cy="61" r="1.5" fill="#ffffff" />
  <!-- Cheeks -->
  <ellipse cx="40" cy="72" rx="5" ry="3.5" fill="#f87171" opacity="0.5" />
  <ellipse cx="80" cy="72" rx="5" ry="3.5" fill="#f87171" opacity="0.5" />
</svg>""",

    "avatar_rabbit.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#fce7f3" />
  <!-- Rabbit Ears -->
  <ellipse cx="44" cy="32" rx="10" ry="24" fill="#ffffff" transform="rotate(-10 44 32)" />
  <ellipse cx="44" cy="32" rx="5" ry="17" fill="#f472b6" transform="rotate(-10 44 32)" opacity="0.6" />
  <ellipse cx="76" cy="32" rx="10" ry="24" fill="#ffffff" transform="rotate(10 76 32)" />
  <ellipse cx="76" cy="32" rx="5" ry="17" fill="#f472b6" transform="rotate(10 76 32)" opacity="0.6" />
  <!-- Head -->
  <circle cx="60" cy="72" r="32" fill="#ffffff" />
  <!-- Eyes -->
  <ellipse cx="48" cy="68" rx="3.5" ry="5" fill="#831843" />
  <circle cx="47" cy="66" r="1.5" fill="#ffffff" />
  <ellipse cx="72" cy="68" rx="3.5" ry="5" fill="#831843" />
  <circle cx="71" cy="66" r="1.5" fill="#ffffff" />
  <!-- Nose & Mouth -->
  <polygon points="58,74 62,74 60,77" fill="#ec4899" />
  <path d="M 56 79 Q 60 83 64 79" fill="none" stroke="#831843" stroke-width="2" stroke-linecap="round" />
  <!-- Cheeks -->
  <circle cx="41" cy="75" r="5" fill="#f472b6" opacity="0.5" />
  <circle cx="79" cy="75" r="5" fill="#f472b6" opacity="0.5" />
</svg>""",

    "avatar_panda.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#d1fae5" />
  <!-- Ears -->
  <circle cx="34" cy="38" r="14" fill="#1f2937" />
  <circle cx="86" cy="38" r="14" fill="#1f2937" />
  <!-- Head -->
  <circle cx="60" cy="68" r="34" fill="#ffffff" />
  <!-- Eye Patches -->
  <ellipse cx="46" cy="64" rx="10" ry="13" fill="#1f2937" transform="rotate(-15 46 64)" />
  <ellipse cx="74" cy="64" rx="10" ry="13" fill="#1f2937" transform="rotate(15 74 64)" />
  <!-- Eyes -->
  <circle cx="46" cy="64" r="3.5" fill="#ffffff" />
  <circle cx="47" cy="63" r="1.5" fill="#1f2937" />
  <circle cx="74" cy="64" r="3.5" fill="#ffffff" />
  <circle cx="73" cy="63" r="1.5" fill="#1f2937" />
  <!-- Nose -->
  <ellipse cx="60" cy="76" rx="6" ry="4" fill="#1f2937" />
  <path d="M 56 81 Q 60 85 64 81" fill="none" stroke="#1f2937" stroke-width="2" stroke-linecap="round" />
  <!-- Cheeks -->
  <circle cx="38" cy="76" r="4" fill="#f472b6" opacity="0.4" />
  <circle cx="82" cy="76" r="4" fill="#f472b6" opacity="0.4" />
</svg>""",

    "avatar_corgi.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#fed7aa" />
  <!-- Ears -->
  <polygon points="26,50 40,16 60,42" fill="#ea580c" />
  <polygon points="32,46 41,24 54,40" fill="#fed7aa" />
  <polygon points="94,50 80,16 60,42" fill="#ea580c" />
  <polygon points="88,46 79,24 66,40" fill="#fed7aa" />
  <!-- Head -->
  <circle cx="60" cy="68" r="33" fill="#f97316" />
  <path d="M 52 50 Q 60 55 68 50 L 68 85 Q 60 92 52 85 Z" fill="#ffffff" />
  <!-- Eyes -->
  <circle cx="46" cy="64" r="4" fill="#431407" />
  <circle cx="47" cy="63" r="1.5" fill="#ffffff" />
  <circle cx="74" cy="64" r="4" fill="#431407" />
  <circle cx="75" cy="63" r="1.5" fill="#ffffff" />
  <!-- Nose & Tongue -->
  <ellipse cx="60" cy="74" rx="6" ry="4.5" fill="#431407" />
  <ellipse cx="60" cy="83" rx="4" ry="6" fill="#f43f5e" />
  <circle cx="38" cy="74" r="4.5" fill="#f87171" opacity="0.5" />
  <circle cx="82" cy="74" r="4.5" fill="#f87171" opacity="0.5" />
</svg>""",

    "avatar_dino.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#dcfce7" />
  <!-- Spikes -->
  <polygon points="32,45 38,32 46,44" fill="#16a34a" />
  <polygon points="46,38 54,24 62,38" fill="#16a34a" />
  <polygon points="62,38 70,26 78,40" fill="#16a34a" />
  <!-- Head -->
  <circle cx="60" cy="66" r="32" fill="#4ade80" />
  <ellipse cx="60" cy="74" rx="20" ry="15" fill="#86efac" />
  <!-- Eyes -->
  <circle cx="48" cy="60" r="4.5" fill="#14532d" />
  <circle cx="49" cy="59" r="1.5" fill="#ffffff" />
  <circle cx="72" cy="60" r="4.5" fill="#14532d" />
  <circle cx="73" cy="59" r="1.5" fill="#ffffff" />
  <!-- Nostrils & Smile -->
  <circle cx="56" cy="71" r="1.5" fill="#14532d" />
  <circle cx="64" cy="71" r="1.5" fill="#14532d" />
  <path d="M 54 78 Q 60 84 66 78" fill="none" stroke="#14532d" stroke-width="2.5" stroke-linecap="round" />
  <circle cx="40" cy="72" r="4" fill="#f43f5e" opacity="0.4" />
  <circle cx="80" cy="72" r="4" fill="#f43f5e" opacity="0.4" />
</svg>""",

    "avatar_penguin.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#e0f2fe" />
  <!-- Body/Head -->
  <circle cx="60" cy="66" r="34" fill="#0f172a" />
  <ellipse cx="60" cy="70" rx="22" ry="26" fill="#ffffff" />
  <!-- Eyes -->
  <circle cx="49" cy="60" r="3.5" fill="#0f172a" />
  <circle cx="50" cy="59" r="1.2" fill="#ffffff" />
  <circle cx="71" cy="60" r="3.5" fill="#0f172a" />
  <circle cx="72" cy="59" r="1.2" fill="#ffffff" />
  <!-- Beak -->
  <polygon points="56,66 64,66 60,73" fill="#f59e0b" />
  <!-- Scarf -->
  <path d="M 36 80 Q 60 92 84 80 L 84 87 Q 60 99 36 87 Z" fill="#ef4444" />
  <rect x="66" y="86" width="10" height="16" rx="3" fill="#dc2626" />
  <circle cx="43" cy="72" r="4" fill="#f43f5e" opacity="0.4" />
  <circle cx="77" cy="72" r="4" fill="#f43f5e" opacity="0.4" />
</svg>""",

    "avatar_hamster.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#fef3c7" />
  <!-- Ears -->
  <circle cx="38" cy="40" r="13" fill="#f59e0b" />
  <circle cx="38" cy="40" r="7" fill="#fbcfe8" />
  <circle cx="82" cy="40" r="13" fill="#f59e0b" />
  <circle cx="82" cy="40" r="7" fill="#fbcfe8" />
  <!-- Big Cheek Head -->
  <ellipse cx="60" cy="70" rx="34" ry="28" fill="#fbbf24" />
  <ellipse cx="42" cy="76" rx="14" ry="12" fill="#ffffff" />
  <ellipse cx="78" cy="76" rx="14" ry="12" fill="#ffffff" />
  <!-- Eyes -->
  <circle cx="48" cy="63" r="4" fill="#451a03" />
  <circle cx="49" cy="62" r="1.5" fill="#ffffff" />
  <circle cx="72" cy="63" r="4" fill="#451a03" />
  <circle cx="73" cy="62" r="1.5" fill="#ffffff" />
  <!-- Nose & Mouth -->
  <polygon points="58,69 62,69 60,72" fill="#f43f5e" />
  <path d="M 56 74 Q 60 78 64 74" fill="none" stroke="#451a03" stroke-width="2" stroke-linecap="round" />
  <circle cx="36" cy="76" r="4.5" fill="#f43f5e" opacity="0.5" />
  <circle cx="84" cy="76" r="4.5" fill="#f43f5e" opacity="0.5" />
</svg>""",

    "avatar_sun.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#fffbeb" />
  <!-- Sun Rays -->
  <g stroke="#f59e0b" stroke-width="4" stroke-linecap="round">
    <line x1="60" y1="16" x2="60" y2="24" />
    <line x1="60" y1="96" x2="60" y2="104" />
    <line x1="16" y1="60" x2="24" y2="60" />
    <line x1="96" y1="60" x2="104" y2="60" />
    <line x1="29" y1="29" x2="35" y2="35" />
    <line x1="85" y1="85" x2="91" y2="91" />
    <line x1="29" y1="91" x2="35" y2="85" />
    <line x1="85" y1="35" x2="91" y2="29" />
  </g>
  <!-- Face -->
  <circle cx="60" cy="60" r="30" fill="#fbbf24" />
  <!-- Happy Eyes -->
  <path d="M 46 56 Q 51 50 56 56" fill="none" stroke="#78350f" stroke-width="3" stroke-linecap="round" />
  <path d="M 64 56 Q 69 50 74 56" fill="none" stroke="#78350f" stroke-width="3" stroke-linecap="round" />
  <path d="M 52 66 Q 60 74 68 66" fill="none" stroke="#78350f" stroke-width="3" stroke-linecap="round" />
  <circle cx="43" cy="64" r="4" fill="#f87171" opacity="0.6" />
  <circle cx="77" cy="64" r="4" fill="#f87171" opacity="0.6" />
</svg>""",

    "avatar_cloud.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#eff6ff" />
  <!-- Cloud Shape -->
  <circle cx="46" cy="60" r="18" fill="#93c5fd" opacity="0.5" />
  <circle cx="72" cy="56" r="22" fill="#bfdbfe" />
  <circle cx="48" cy="64" r="20" fill="#dbeafe" />
  <circle cx="68" cy="68" r="22" fill="#ffffff" />
  <rect x="36" y="66" width="46" height="20" rx="10" fill="#ffffff" />
  <!-- Eyes -->
  <circle cx="52" cy="68" r="3" fill="#1e3a8a" />
  <circle cx="68" cy="68" r="3" fill="#1e3a8a" />
  <!-- Mouth -->
  <path d="M 57 74 Q 60 78 63 74" fill="none" stroke="#1e3a8a" stroke-width="2" stroke-linecap="round" />
  <circle cx="45" cy="74" r="3.5" fill="#f472b6" opacity="0.5" />
  <circle cx="75" cy="74" r="3.5" fill="#f472b6" opacity="0.5" />
</svg>""",

    "avatar_duck.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="60" fill="#cffafe" />
  <!-- Head -->
  <circle cx="60" cy="64" r="32" fill="#fef08a" />
  <!-- Cheeks & Eyes -->
  <circle cx="48" cy="58" r="4" fill="#713f12" />
  <circle cx="49" cy="57" r="1.5" fill="#ffffff" />
  <circle cx="72" cy="58" r="4" fill="#713f12" />
  <circle cx="73" cy="57" r="1.5" fill="#ffffff" />
  <!-- Big Cute Beak -->
  <ellipse cx="60" cy="70" rx="12" ry="7" fill="#fb923c" />
  <!-- Bow -->
  <polygon points="54,36 66,36 60,42" fill="#f43f5e" />
  <circle cx="60" cy="38" r="3" fill="#e11d48" />
  <circle cx="40" cy="68" r="4.5" fill="#f43f5e" opacity="0.4" />
  <circle cx="80" cy="68" r="4.5" fill="#f43f5e" opacity="0.4" />
</svg>"""
}

for name, svg in cute_avatars.items():
    file_path = avatars_dir / name
    file_path.write_text(svg, encoding="utf-8")
    print(f"Created cute avatar: {file_path.name}")

# 2. BỘ ẢNH MINH HỌA BÀI VIẾT MỚI (SVG CỰC ĐẸP)
cute_posts = {
    "coding_night.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 350" width="100%" height="100%">
  <defs>
    <linearGradient id="bg_night" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0f172a" />
      <stop offset="100%" stop-color="#1e293b" />
    </linearGradient>
    <linearGradient id="screen_glow" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#064e3b" />
      <stop offset="100%" stop-color="#022c22" />
    </linearGradient>
  </defs>
  <rect width="600" height="350" fill="url(#bg_night)" />
  <!-- Window with stars -->
  <rect x="50" y="40" width="160" height="140" rx="12" fill="#090d16" stroke="#334155" stroke-width="4" />
  <circle cx="90" cy="80" r="1.5" fill="#ffffff" />
  <circle cx="140" cy="70" r="2" fill="#fef08a" />
  <circle cx="170" cy="110" r="1.5" fill="#ffffff" />
  <circle cx="110" cy="130" r="1" fill="#ffffff" />
  <path d="M 80 60 Q 88 50 96 60 Q 88 70 80 60" fill="#fef08a" />
  <!-- Desk -->
  <rect x="30" y="240" width="540" height="90" rx="8" fill="#334155" />
  <!-- Laptop -->
  <polygon points="210,245 390,245 420,285 180,285" fill="#64748b" />
  <rect x="220" y="140" width="160" height="105" rx="6" fill="#0f172a" stroke="#475569" stroke-width="3" />
  <rect x="226" y="146" width="148" height="93" rx="4" fill="url(#screen_glow)" />
  <!-- Code lines on screen -->
  <line x1="236" y1="160" x2="280" y2="160" stroke="#34d399" stroke-width="3" stroke-linecap="round" />
  <line x1="286" y1="160" x2="310" y2="160" stroke="#a7f3d0" stroke-width="3" stroke-linecap="round" />
  <line x1="246" y1="172" x2="330" y2="172" stroke="#6ee7b7" stroke-width="2.5" stroke-linecap="round" />
  <line x1="256" y1="184" x2="350" y2="184" stroke="#fef08a" stroke-width="2.5" stroke-linecap="round" />
  <line x1="246" y1="196" x2="290" y2="196" stroke="#93c5fd" stroke-width="2.5" stroke-linecap="round" />
  <line x1="236" y1="210" x2="320" y2="210" stroke="#a7f3d0" stroke-width="3" stroke-linecap="round" />
  <!-- Warm coffee cup -->
  <rect x="420" y="220" width="30" height="38" rx="5" fill="#f8fafc" />
  <ellipse cx="435" cy="220" rx="15" ry="4" fill="#d97706" />
  <path d="M 450 230 Q 460 238 450 246" fill="none" stroke="#f8fafc" stroke-width="3.5" stroke-linecap="round" />
  <!-- Steam -->
  <path d="M 432 208 Q 436 200 432 192" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" opacity="0.6" />
  <path d="M 438 206 Q 442 198 438 190" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" opacity="0.6" />
  <!-- Desk Plant -->
  <rect x="130" y="215" width="26" height="30" rx="4" fill="#ea580c" />
  <circle cx="143" cy="205" r="14" fill="#22c55e" />
  <circle cx="137" cy="195" r="9" fill="#16a34a" />
  <circle cx="149" cy="195" r="9" fill="#15803d" />
</svg>""",

    "warm_tea.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 350" width="100%" height="100%">
  <defs>
    <linearGradient id="bg_tea" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#fef3c7" />
      <stop offset="100%" stop-color="#fed7aa" />
    </linearGradient>
  </defs>
  <rect width="600" height="350" fill="url(#bg_tea)" />
  <!-- Table surface -->
  <rect x="40" y="210" width="520" height="110" rx="16" fill="#fde68a" stroke="#d97706" stroke-width="3" />
  <!-- Open Book -->
  <path d="M 120 225 Q 190 220 260 232 L 260 285 Q 190 270 120 280 Z" fill="#ffffff" stroke="#92400e" stroke-width="2" />
  <path d="M 400 225 Q 330 220 260 232 L 260 285 Q 330 270 400 280 Z" fill="#fffbeb" stroke="#92400e" stroke-width="2" />
  <!-- Text lines on book -->
  <line x1="140" y1="240" x2="240" y2="242" stroke="#d97706" stroke-width="2" stroke-linecap="round" />
  <line x1="140" y1="252" x2="230" y2="254" stroke="#d97706" stroke-width="2" stroke-linecap="round" />
  <line x1="140" y1="264" x2="235" y2="266" stroke="#d97706" stroke-width="2" stroke-linecap="round" />
  <line x1="280" y1="242" x2="380" y2="240" stroke="#d97706" stroke-width="2" stroke-linecap="round" />
  <line x1="290" y1="254" x2="380" y2="252" stroke="#d97706" stroke-width="2" stroke-linecap="round" />
  <!-- Tea Pot -->
  <circle cx="450" cy="180" r="35" fill="#f43f5e" />
  <ellipse cx="450" cy="148" rx="16" ry="6" fill="#be123c" />
  <circle cx="450" cy="142" r="5" fill="#9f1239" />
  <path d="M 415 180 Q 390 170 395 190 Q 405 195 420 188" fill="#be123c" />
  <!-- Tea Cup -->
  <ellipse cx="260" cy="155" rx="36" ry="12" fill="#ffffff" stroke="#b45309" stroke-width="2" />
  <path d="M 230 155 Q 235 195 260 195 Q 285 195 290 155 Z" fill="#ffffff" stroke="#b45309" stroke-width="2" />
  <ellipse cx="260" cy="158" rx="28" ry="8" fill="#b45309" />
  <!-- Steam -->
  <path d="M 252 140 Q 260 120 252 100" fill="none" stroke="#f59e0b" stroke-width="3" stroke-linecap="round" opacity="0.7" />
  <path d="M 268 136 Q 276 116 268 96" fill="none" stroke="#f59e0b" stroke-width="3" stroke-linecap="round" opacity="0.7" />
</svg>""",

    "cat_sleeping.svg": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 350" width="100%" height="100%">
  <defs>
    <linearGradient id="bg_cat" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#e0e7ff" />
      <stop offset="100%" stop-color="#c7d2fe" />
    </linearGradient>
  </defs>
  <rect width="600" height="350" fill="url(#bg_cat)" />
  <!-- Round Rug -->
  <ellipse cx="300" cy="240" rx="180" ry="70" fill="#fef08a" stroke="#facc15" stroke-width="4" />
  <ellipse cx="300" cy="240" rx="140" ry="50" fill="#fef9c3" />
  <!-- Sleeping Cat Body -->
  <ellipse cx="300" cy="225" rx="60" ry="45" fill="#f97316" />
  <!-- Cat Head -->
  <circle cx="250" cy="220" r="30" fill="#ea580c" />
  <!-- Ears -->
  <polygon points="230,195 240,175 250,195" fill="#ea580c" />
  <polygon points="255,195 265,175 275,195" fill="#ea580c" />
  <!-- Sleeping Eyes -->
  <path d="M 235 220 Q 242 226 248 220" fill="none" stroke="#431407" stroke-width="3" stroke-linecap="round" />
  <path d="M 252 220 Q 259 226 265 220" fill="none" stroke="#431407" stroke-width="3" stroke-linecap="round" />
  <polygon points="248,225 252,225 250,228" fill="#fda4af" />
  <!-- Tail wrapped around -->
  <path d="M 355 230 Q 375 210 360 195 Q 345 200 345 215" fill="none" stroke="#ea580c" stroke-width="14" stroke-linecap="round" />
  <!-- Zzz floating -->
  <text x="210" y="160" font-family="sans-serif" font-size="20" font-weight="bold" fill="#6366f1">z</text>
  <text x="195" y="135" font-family="sans-serif" font-size="26" font-weight="bold" fill="#6366f1">Z</text>
  <text x="180" y="105" font-family="sans-serif" font-size="34" font-weight="bold" fill="#4f46e5">Z</text>
</svg>"""
}

for name, svg in cute_posts.items():
    file_path = posts_dir / name
    file_path.write_text(svg, encoding="utf-8")
    print(f"Created cute post image: {file_path.name}")

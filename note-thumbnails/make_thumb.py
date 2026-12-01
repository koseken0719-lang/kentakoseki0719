#!/usr/bin/env python3
"""noteマガジン用サムネイル生成（スフェノス）
1280x670 PNG。共通骨格＋テーマ（配色）＋モチーフ1点。
usage: python3 make_thumb.py <config.json>
"""
import json, subprocess, sys, tempfile
from pathlib import Path

CHROMIUM = "/opt/pw-browsers/chromium"
SANS = Path.home() / ".fonts" / "NotoSansJP.ttf"

THEMES = {
    "A": {  # 濃紺×金（既存noteヘッダー準拠）
        "bg": "linear-gradient(135deg,#0C1B36 0%,#13294E 60%,#0D1F3E 100%)",
        "title": "#FFFFFF", "sub": "rgba(255,255,255,.82)",
        "accent": "#C9A45C", "sig": "rgba(255,255,255,.75)", "border": "none",
    },
    "B": {  # スフェノス指定色・薄背景（+濃紺細枠）
        "bg": "#F3F6F8",
        "title": "#16324F", "sub": "rgba(22,50,79,.78)",
        "accent": "#007F86", "sig": "rgba(22,50,79,.70)",
        "border": "9px solid #16324F",
    },
    "Binv": {  # B'案：濃紺反転（レビュー推奨）
        "bg": "#16324F",
        "title": "#F3F6F8", "sub": "rgba(243,246,248,.80)",
        "accent": "#3BABB1", "sig": "rgba(243,246,248,.70)", "border": "none",
    },
}

# モチーフ：線3本以内・右上領域・占有20%以内。stroke=アクセント色で描く
MOTIFS = {
    "genten": """<svg width="360" height="300" viewBox="0 0 360 300" fill="none">
      <path d="M10 212 L150 212 L335 128" stroke="{accent}" stroke-width="5" stroke-linecap="round" opacity=".9"/>
      <circle cx="150" cy="215" r="10" fill="{accent}"/>
    </svg>""",
    "genba": """<svg width="360" height="300" viewBox="0 0 360 300" fill="none">
      <g stroke="{accent}" stroke-width="5" opacity=".9">
        <rect x="14" y="120" width="52" height="52"/><rect x="88" y="120" width="52" height="52"/>
        <rect x="162" y="120" width="52" height="52"/><rect x="236" y="120" width="52" height="52"/>
      </g>
      <rect x="310" y="120" width="52" height="52" fill="{accent}" opacity=".95"/>
    </svg>""",
    "hodokeru": """<svg width="380" height="300" viewBox="0 0 380 300" fill="none">
      <path d="M14 170 H120 a34 34 0 1 1 64 0 H356" stroke="{accent}" stroke-width="5" stroke-linecap="round" opacity=".9"/>
      <circle cx="356" cy="170" r="9" fill="{accent}"/>
    </svg>""",
    "note": """<svg width="330" height="300" viewBox="0 0 330 300" fill="none">
      <g stroke="{accent}" stroke-width="5" stroke-linecap="round" opacity=".9">
        <path d="M20 110 L310 110"/><path d="M20 165 L310 165"/><path d="M20 220 L230 220"/>
      </g>
    </svg>""",
}

HTML = """<!doctype html><html lang="ja"><head><meta charset="utf-8"><style>
@font-face {{ font-family:'NSansJP'; src:url('file://{font}') format('truetype-variations'); font-weight:100 900; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html,body {{ width:1280px; height:670px; overflow:hidden; }}
body {{ font-family:'NSansJP',sans-serif; background:{bg}; position:relative; border:{border}; }}
.stage {{ position:absolute; inset:0; padding:60px 104px; display:flex; flex-direction:column; }}
.label {{ font-size:37px; font-weight:500; letter-spacing:.14em; color:{title}; }}
.label .num {{ color:{accent}; font-weight:700; margin-right:.6em; }}
.titlebox {{ height:312px; display:flex; flex-direction:column; justify-content:flex-end; margin-top:auto; }}
.title {{ font-size:104px; font-weight:700; line-height:1.32; letter-spacing:.015em; color:{title}; }}
.sub {{ font-size:29px; font-weight:400; letter-spacing:.06em; color:{sub}; margin-top:26px; }}
.sig {{ position:absolute; right:104px; bottom:56px; font-size:23px; font-weight:500; letter-spacing:.08em; color:{sig}; }}
.motif {{ position:absolute; top:84px; right:104px; opacity:.85; }}
</style></head><body>
<div class="motif">{motif}</div>
<div class="stage">
  <div class="label"><span class="num">{num}</span>{cat}</div>
  <div class="titlebox"><div class="title">{title_html}</div></div>
  <div class="sub">{sub_text}</div>
</div>
<div class="sig">小関健太｜スフェノス</div>
</body></html>"""


def build(cfg: dict) -> None:
    theme = THEMES[cfg["theme"]]
    motif = MOTIFS[cfg["motif"]].format(accent=theme["accent"])
    html = HTML.format(font=SANS, motif=motif, num=cfg["num"], cat=cfg["cat"],
                       title_html=cfg["title_html"], sub_text=cfg["sub"], **theme)
    out = Path(cfg["out"]).resolve()
    html_path = out.with_suffix(".html")
    html_path.write_text(html, encoding="utf-8")
    subprocess.run([CHROMIUM, "--headless", "--disable-gpu", "--no-sandbox",
                    "--hide-scrollbars", "--window-size=1280,670", "--force-device-scale-factor=1",
                    f"--screenshot={out}", f"file://{html_path}"],
                   check=True, capture_output=True)
    print(out)


if __name__ == "__main__":
    for c in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")):
        build(c)

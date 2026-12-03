#!/usr/bin/env python3
"""LINE公式アカウント「ライフプランと保険のご相談」リッチメニュー用ミニサイトの生成スクリプト。

使い方:  python3 build.py
出力:    index.html / articles/ / faq/ / profile/ / members/ （各ページは単体で表示できるようCSSを埋め込み）

文面を直すときは、このファイルの該当箇所を書き換えてから実行する。
"""
from pathlib import Path

ROOT = Path(__file__).parent

# ---- 設定 -------------------------------------------------------------
LINE_URL = "https://line.me/R/ti/p/@222hitql"   # 公式LINEのトークを開くURL
BOOKING_URL = ""                                # 予約ページ（Googleカレンダー予約スケジュール等）のURL。決まったら入れる
AGENCY = "ファイナンシャルアライアンス株式会社"
SITE_NAME = "ライフプランと保険のご相談"
# -----------------------------------------------------------------------

CSS = """
:root{
  --bg:#FBF8F3; --card:#FFFFFF; --ink:#22303C; --soft:#5B6876; --line:#E7E0D4;
  --main:#1F6F63; --main-pale:#E6F1EE; --accent:#E07B2F; --accent-pale:#FDF1E6;
}
*{margin:0;padding:0;box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{font-family:"Noto Sans JP","Hiragino Kaku Gothic ProN","Hiragino Sans","Yu Gothic",Meiryo,sans-serif;
  background:var(--bg);color:var(--ink);font-size:16px;line-height:1.9;line-break:strict;-webkit-font-smoothing:antialiased}
a{color:var(--main)}
img{max-width:100%;display:block}
h1,h2,h3,.btn,.nav a,summary{word-break:auto-phrase;text-wrap:balance}
li,dd,.role,.cta p,.hero p,.card p,details .a,footer.site p{word-break:auto-phrase}
p,li,dd{overflow-wrap:anywhere}
.wrap{max-width:640px;margin:0 auto;padding:0 20px}
header.site{background:var(--card);border-bottom:1px solid var(--line)}
header.site .wrap{padding-top:14px;padding-bottom:12px}
.brand{display:block;font-weight:700;font-size:15px;color:var(--ink);text-decoration:none;letter-spacing:.04em}
.brand small{display:block;font-weight:500;font-size:12px;color:var(--soft);letter-spacing:0}
.nav{display:flex;gap:6px;margin-top:10px;overflow-x:auto;scrollbar-width:none}
.nav::-webkit-scrollbar{display:none}
.nav a{flex:none;font-size:13px;font-weight:500;text-decoration:none;color:var(--soft);
  padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:var(--bg);white-space:nowrap}
.nav a[aria-current="page"]{background:var(--main);border-color:var(--main);color:#fff}
.hero{padding:34px 0 26px}
.hero .eyebrow{font-size:12px;font-weight:700;letter-spacing:.14em;color:var(--main)}
.hero h1{font-size:26px;line-height:1.5;margin-top:6px;letter-spacing:.02em}
.hero p{margin-top:12px;color:var(--soft);font-size:15px}
main{padding-bottom:40px}
section{margin-top:28px}
h2{font-size:19px;line-height:1.6;padding-left:12px;border-left:4px solid var(--accent);margin-bottom:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 18px}
.card + .card{margin-top:12px}
.card h3{font-size:16px;line-height:1.6}
.card p{font-size:15px;color:var(--soft);margin-top:6px}
.tag{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;padding:2px 10px;border-radius:999px;
  background:var(--accent-pale);color:var(--accent);margin-bottom:8px}
ul.plain{list-style:none}
ul.check li{list-style:none;position:relative;padding-left:26px;font-size:15px}
ul.check li + li{margin-top:6px}
ul.check li::before{content:"";position:absolute;left:4px;top:.62em;width:11px;height:6px;
  border-left:2.5px solid var(--main);border-bottom:2.5px solid var(--main);transform:rotate(-45deg)}
details{background:var(--card);border:1px solid var(--line);border-radius:14px}
details + details{margin-top:10px}
summary{cursor:pointer;list-style:none;padding:16px 46px 16px 18px;font-weight:700;font-size:15.5px;line-height:1.65;position:relative}
summary::-webkit-details-marker{display:none}
summary::before{content:"Q";color:var(--accent);font-weight:700;margin-right:8px}
summary::after{content:"";position:absolute;right:20px;top:22px;width:8px;height:8px;
  border-right:2px solid var(--soft);border-bottom:2px solid var(--soft);transform:rotate(45deg);transition:transform .2s}
details[open] summary::after{transform:rotate(-135deg);top:26px}
details .a{padding:0 18px 18px;font-size:15px;color:var(--soft)}
.profile-head{display:flex;gap:16px;align-items:center}
.profile-head img{width:104px;height:104px;border-radius:50%;object-fit:cover;flex:none;border:3px solid #fff;box-shadow:0 0 0 1px var(--line)}
.profile-head .name{font-size:22px;font-weight:700;line-height:1.4}
.profile-head .kana{font-size:12px;color:var(--soft);letter-spacing:.1em}
.profile-head .role{font-size:13px;color:var(--soft);margin-top:4px;line-height:1.6}
dl.facts{display:grid;grid-template-columns:5.5em 1fr;gap:10px 14px;font-size:15px}
dl.facts dt{color:var(--soft);font-size:13px;padding-top:2px}
ol.timeline{list-style:none;border-left:2px solid var(--line);margin-left:6px}
ol.timeline li{position:relative;padding:0 0 16px 20px;font-size:15px}
ol.timeline li::before{content:"";position:absolute;left:-7px;top:.65em;width:12px;height:12px;border-radius:50%;
  background:var(--card);border:3px solid var(--main)}
ol.timeline li:last-child{padding-bottom:0}
ol.timeline .yr{display:block;font-size:12px;color:var(--soft)}
.cta{margin-top:32px;background:var(--main-pale);border-radius:16px;padding:22px 18px;text-align:center}
.cta p{font-size:14.5px;color:var(--ink)}
.btns{display:flex;flex-direction:column;gap:10px;margin-top:14px}
.btn{display:block;text-decoration:none;font-weight:700;font-size:16px;padding:14px 16px;border-radius:999px;
  background:var(--main);color:#fff}
.btn.sub{background:#fff;color:var(--main);border:1.5px solid var(--main)}
.note{font-size:13px;color:var(--soft);margin-top:10px}
mark.todo{background:#FFF1A8;color:#7A4B00;font-weight:700;padding:1px 4px;border-radius:4px}
footer.site{border-top:1px solid var(--line);background:var(--card);padding:22px 0 30px;font-size:12px;color:var(--soft);line-height:1.8}
footer.site p + p{margin-top:8px}
@media (min-width:560px){.btns{flex-direction:row;justify-content:center}.btn{min-width:220px}.hero h1{font-size:30px}}
"""

NAV = [("articles", "記事"), ("faq", "よくある質問"), ("profile", "プロフィール"), ("members", "ご契約者の方へ")]


def cta(text):
    btns = f'<a class="btn" href="{LINE_URL}">LINEで質問する</a>'
    if BOOKING_URL:
        btns = f'<a class="btn" href="{BOOKING_URL}">相談を予約する</a>' + btns.replace('class="btn"', 'class="btn sub"')
    return f'<div class="cta"><p>{text}</p><div class="btns">{btns}</div></div>'


def page(slug, title, desc, eyebrow, h1, lead, body):
    depth = "" if slug == "" else "../"
    nav = "".join(
        f'<a href="{depth}{s}/"{" aria-current=\"page\"" if s == slug else ""}>{label}</a>' for s, label in NAV
    )
    html = f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}｜小関健太【{SITE_NAME}】</title>
<meta name="description" content="{desc}">
<meta name="robots" content="noindex">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<header class="site"><div class="wrap">
<a class="brand" href="{depth or './'}">小関健太<small>{SITE_NAME}</small></a>
<nav class="nav" aria-label="メニュー">{nav}</nav>
</div></header>
<main><div class="wrap">
<div class="hero"><div class="eyebrow">{eyebrow}</div><h1>{h1}</h1><p>{lead}</p></div>
{body}
</div></main>
<footer class="site"><div class="wrap">
<p>小関健太（{AGENCY} 所属 保険募集人）</p>
<p>このページは一般的な情報提供を目的としたもので、特定の保険商品の勧誘を目的としたものではありません。保険のご検討にあたっては、必ず「契約概要」「注意喚起情報」「ご契約のしおり・約款」などをご確認ください。</p>
<p><mark class="todo">【要確認：募集文書の登録番号・代理店の表示要件】</mark></p>
</div></footer>
</body>
</html>
"""
    out = ROOT / slug / "index.html" if slug else ROOT / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(html, encoding="utf-8")


# ---- トップ ------------------------------------------------------------
page(
    "", "ご案内", "小関健太の公式LINE「ライフプランと保険のご相談」のご案内ページです。",
    "GUIDE", "ライフプランと保険のご相談",
    "公式LINEのメニューからご覧いただけるページの一覧です。",
    """
<section>
<a class="card" href="articles/" style="display:block;text-decoration:none;color:inherit"><h3>記事</h3><p>暮らしとお金、保険の考え方をやさしくまとめています。</p></a>
<a class="card" href="faq/" style="display:block;text-decoration:none;color:inherit"><h3>よくある質問</h3><p>ご相談の前によくいただく質問にお答えします。</p></a>
<a class="card" href="profile/" style="display:block;text-decoration:none;color:inherit"><h3>プロフィール</h3><p>どんな人が担当するのか、自己紹介です。</p></a>
<a class="card" href="members/" style="display:block;text-decoration:none;color:inherit"><h3>ご契約者の方へ</h3><p>住所変更や給付金のご請求など、お手続きのご案内です。</p></a>
</section>
""" + cta("気になることは、LINEでそのままお送りください。"),
)

# ---- 記事 --------------------------------------------------------------
page(
    "articles", "記事", "暮らしとお金、保険の考え方をやさしくまとめた記事の一覧です。",
    "ARTICLES", "暮らしとお金の記事",
    "保険の話の前に知っておきたい、家計とライフプランの考え方をまとめていきます。",
    """
<section>
<h2>記事一覧</h2>
<div class="card"><span class="tag">準備中</span><h3><mark class="todo">【要確認：1本目の記事タイトル】</mark></h3><p>最初の記事を準備しています。公開したらLINEでお知らせします。</p></div>
</section>
<section>
<h2>これから取り上げるテーマ</h2>
<div class="card"><ul class="check">
<li>ライフプラン表は何のために作るのか</li>
<li>保険を見直す前に確認したい3つのこと</li>
<li>教育費・住宅・老後の備えの考え方</li>
<li>給付金を請求するときの流れ</li>
</ul><p class="note"><mark class="todo">【要確認：テーマは仮の案です】</mark></p></div>
</section>
""" + cta("読みたいテーマがあれば、LINEで教えてください。"),
)

# ---- FAQ ---------------------------------------------------------------
FAQ = [
    ("相談にお金はかかりますか？",
     '<mark class="todo">【要確認：相談料（無料／有料）と回数の扱い】</mark>'),
    ("相談したら、保険に入らないといけませんか？",
     "いいえ、その必要はありません。まずは現状とご希望を整理することを大切にしています。必要のない契約をおすすめしたり、その場で決断を迫ったりすることはありません。"),
    ("今入っている保険の内容を確認してもらうだけでも大丈夫ですか？",
     "はい、大丈夫です。保険証券などをもとに、何にどれだけ備えられているかを一緒に整理します。"),
    ("オンラインでも相談できますか？",
     'はい、オンラインでご相談いただけます。ご自宅からスマートフォンやパソコンでご参加ください。<mark class="todo">【要確認：使用ツール（Zoomなど）と対面相談の可否・対応エリア】</mark>'),
    ("1回の相談時間はどのくらいですか？",
     '<mark class="todo">【要確認：1回あたりの目安時間】</mark>'),
    ("相談の前に準備するものはありますか？",
     "お手元にあれば、加入中の保険の証券（または契約内容のお知らせ）、ねんきん定期便、源泉徴収票などをご用意いただくと、より具体的にお話しできます。なくてもご相談いただけます。"),
    ("家族と一緒に相談できますか？",
     "はい、ぜひご一緒にどうぞ。ご家族のお考えも伺いながら進めます。"),
    ("相談した内容や個人情報はどのように扱われますか？",
     f'お預かりした情報は、所属代理店（{AGENCY}）の個人情報保護方針に沿って取り扱います。<mark class="todo">【要確認：個人情報保護方針ページのURL】</mark>'),
    ("契約したあとも相談できますか？",
     "はい。住所変更や給付金のご請求、ライフイベントに合わせた見直しなど、ご契約後もこのLINEからいつでもご連絡ください。"),
    ("LINEで質問するにはどうすればいいですか？",
     "トーク画面のメニューにある「質問があります」を押すか、そのままメッセージをお送りください。内容を確認してお返事します。"),
]
faq_html = "<section>" + "".join(
    f'<details><summary>{q}</summary><div class="a">{a}</div></details>' for q, a in FAQ
) + "</section>"
page(
    "faq", "よくある質問", "ご相談の前によくいただく質問にお答えします。",
    "FAQ", "よくある質問",
    "ご相談の前によくいただく質問をまとめました。ここにない内容は、LINEでお気軽にどうぞ。",
    faq_html + cta("ほかにも気になることがあれば、LINEでお送りください。"),
)

# ---- プロフィール ------------------------------------------------------
page(
    "profile", "プロフィール", "小関健太のプロフィールです。",
    "PROFILE", "プロフィール",
    "ご相談を担当する小関健太の自己紹介です。",
    f"""
<section>
<div class="card">
<div class="profile-head">
<img src="../assets/koseki.jpg" alt="小関健太の写真" width="104" height="104">
<div><div class="kana">こせき けんた</div><div class="name">小関 健太</div>
<div class="role">{AGENCY} 所属<br>2級ファイナンシャル・プランニング技能士</div></div>
</div>
</div>
</section>
<section>
<h2>大切にしていること</h2>
<div class="card"><ul class="check">
<li>知識を押しつけず、お客さまのお考えを先に伺います</li>
<li>必要のない契約はおすすめしません</li>
<li>その場で決断を迫らず、納得できるまで一緒に整理します</li>
<li>ご契約のあとも、長くご相談いただける関係を大切にします</li>
</ul></div>
</section>
<section>
<h2>基本情報</h2>
<div class="card"><dl class="facts">
<dt>出身</dt><dd>福岡県</dd>
<dt>拠点</dt><dd>東京都小金井市（武蔵小金井）</dd>
<dt>経験</dt><dd>保険のご相談に携わって13年</dd>
<dt>資格</dt><dd>2級ファイナンシャル・プランニング技能士</dd>
<dt>家族</dt><dd>2児の父 <mark class="todo">【要確認：掲載可否】</mark></dd>
</dl></div>
</section>
<section>
<h2>経歴</h2>
<div class="card"><ol class="timeline">
<li><span class="yr">2008年〜</span>パナソニック電工で法人営業を担当</li>
<li><span class="yr">2013年〜</span>プルデンシャル生命保険で保険の仕事をはじめる</li>
<li><span class="yr">2015年〜</span>ファイナンシャルジャパンで、相談業務と拠点の立ち上げ・マネジメントを経験</li>
<li><span class="yr">2025年〜</span>ファイナンシャルアライアンスに所属</li>
</ol><p class="note"><mark class="todo">【要確認：前職の社名を掲載してよいか】</mark></p></div>
</section>
""" + cta("どんな小さなことでも、LINEでお気軽にご相談ください。"),
)

# ---- ご契約者の方へ ----------------------------------------------------
page(
    "members", "ご契約者の方へ", "ご契約者さま向けのお手続きのご案内です。",
    "FOR MEMBERS", "ご契約者の方へ",
    "ご契約のあとに「これはどうすれば？」と思ったときのご案内です。迷ったら、まずLINEでご連絡ください。",
    """
<section>
<h2>こんなときはご連絡ください</h2>
<div class="card"><span class="tag">変更のお手続き</span><ul class="check">
<li>引っ越しで住所や電話番号が変わった</li>
<li>結婚などで名字が変わった</li>
<li>受取人を変更したい</li>
<li>保険料の引き落とし口座やカードを変えたい</li>
</ul></div>
<div class="card"><span class="tag">ご請求</span><ul class="check">
<li>入院や手術をした、またはその予定がある</li>
<li>ケガや事故にあった</li>
<li>ご家族に万一のことがあった</li>
</ul><p>請求できるかどうか分からない場合も、まずはご相談ください。</p></div>
<div class="card"><span class="tag">見直しのご相談</span><ul class="check">
<li>結婚・出産・住宅購入・転職など、暮らしに変化があった</li>
<li>保険料の負担を見直したい</li>
<li>いまの保障内容をあらためて確認したい</li>
</ul></div>
</section>
<section>
<h2>ご連絡の方法</h2>
<div class="card"><p style="margin-top:0">トーク画面のメニューにある「質問があります」を押すか、そのままメッセージをお送りください。お名前とご用件を添えていただくとスムーズです。</p>
<p class="note">証券番号や口座番号などの大切な情報は、こちらからご案内するまでLINEに書き込まないでください。</p>
<p class="note">お急ぎの事故のご連絡は、各保険会社の事故受付窓口もご利用ください。<mark class="todo">【要確認：保険会社の連絡先一覧を載せるか】</mark></p></div>
</section>
""" + cta("お手続きの進め方は、LINEでご案内します。"),
)

print("built")

"""フォーム営業：フォーム判定 → 企業別の短文生成 → 承認キュー → 承認済みのみ送信 → 効果測定。

設計の前提（記事「フォーム営業の攻略」の考え方に対応）
  ① リストの精査 … 11_入口提案リスト（どの課題に何を提案するかを公開情報の根拠つきで説明できる企業だけ）
  ② 営業文       … 課題 → 改善の提案 → 根拠 → 話を聞くと分かること、の順で短く。入口提案ごとに出し分け
  ③ 数字で直す   … 送信数・返信数・アポ数・導入数を 文面パターン別／入口提案別 に集計

守ること
  - 営業お断りの表記があるフォーム、CAPTCHA付きフォーム、robots.txt で禁止されたページには送らない（回避しない）
  - 1社1回。営業停止リストの企業には送らない。1日の上限と送信間隔を守る
  - 送信は 13_フォーム営業キュー で人が「承認=済」「承認者」を入れた行だけ。所属代理店の承認が前提
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin, urlparse

from . import plays
from . import schema as S
from .core import ROOT, Budget, Store, get_logger, is_unknown, to_int, today
from .outreach import eligible
from .pipeline import REPLIED, is_suppressed, log_activity

log = get_logger()
UA = "Mozilla/5.0 (compatible; sfs-formcheck; +business inquiry)"
PROHIBIT_RE = re.compile(
    r"(営業|セールス|売り?込み|勧誘|宣伝|広告)[^。\n]{0,25}(お断り|ご遠慮|禁止|固くお断り|対応いたしかね|受け付けて(おり|い)ません|返信(いた)?しません)"
    r"|(お断り|ご遠慮)[^。\n]{0,12}(営業|セールス|売り?込み|勧誘)")
CAPTCHA_RE = re.compile(r"recaptcha|hcaptcha|turnstile|g-recaptcha|captcha", re.I)
SALES_OPTION_RE = re.compile(r"営業|提案|ご紹介|協業|パートナー|その他")
OK, NG, MANUAL, UNKNOWN_ST = "送信可", "営業お断り（送信しない）", "手動対応", "未確認"

# 入力欄の種類 → 見出し・name属性のキーワード（上から順に判定）
FIELD_KEYS = [
    ("company_kana", r"(会社|法人|貴社|企業).*(カナ|かな|フリガナ|ふりがな)"),
    ("company", r"会社|法人|貴社|企業|団体|御社|company|organization|corp"),
    ("dept", r"部署|所属|役職|department|division"),
    ("name_kana", r"フリガナ|ふりがな|カナ|かな|kana|furigana|ruby"),
    ("email_confirm", r"(確認|再入力|confirm).*(メール|mail)|(メール|mail).*(確認|再入力|confirm)"),
    ("email", r"メール|mail"),
    ("tel", r"電話|tel|phone|携帯"),
    ("zip", r"郵便|zip|postal"),
    ("address", r"住所|所在地|address"),
    ("url", r"URL|ホームページ|サイト|website"),
    ("subject", r"件名|題名|タイトル|subject|title"),
    ("body", r"内容|本文|詳細|メッセージ|ご用件|ご質問|お問い?合わせ|message|inquiry|comment|body"),
    ("name", r"氏名|お名前|名前|担当者|name"),
]


def robots_allowed(url: str, session=None) -> bool | None:
    """robots.txt で取得が許可されているか。取得できなければ None。"""
    import requests
    p = urlparse(url)
    try:
        r = (session or requests).get(f"{p.scheme}://{p.netloc}/robots.txt", timeout=15, headers={"User-Agent": UA})
        if r.status_code >= 400:
            return True
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(r.text.splitlines())
        return rp.can_fetch("*", url)
    except Exception:
        return None


def classify_field(label: str, name: str, ftype: str = "") -> str:
    if ftype == "email":
        return "email_confirm" if re.search(r"確認|confirm|再", label + name, re.I) else "email"
    if ftype == "tel":
        return "tel"
    if ftype == "textarea":
        return "body"
    text = f"{label} {name}"
    for key, pat in FIELD_KEYS:
        if re.search(pat, text, re.I):
            return key
    return "unknown"


def parse_form(html: str, url: str = "") -> dict:
    """フォームページのHTMLから、判定に必要な情報を取り出す（送信はしない）。"""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    text = re.sub(r"\s+", " ", soup.get_text(" "))
    m = PROHIBIT_RE.search(text)
    forms = [f for f in soup.find_all("form")
             if f.find("textarea") or len(f.find_all("input", {"type": ["text", "email", "tel"]})) >= 2]
    form = max(forms, key=lambda f: len(f.find_all(["input", "textarea", "select"])), default=None)
    fields, unknown_required, options = [], [], []
    if form is not None:
        for el in form.find_all(["input", "textarea", "select"]):
            t = (el.get("type") or el.name).lower()
            if t in ("hidden", "submit", "button", "image", "reset", "file"):
                continue
            label = ""
            if el.get("id"):
                lb = soup.find("label", {"for": el["id"]})
                label = lb.get_text(" ", strip=True) if lb else ""
            if not label:
                par = el.find_parent(["label", "tr", "dl", "div", "p", "li"])
                label = par.get_text(" ", strip=True)[:60] if par else ""
            label += " " + (el.get("placeholder") or "") + " " + (el.get("aria-label") or "")
            req = el.has_attr("required") or bool(re.search(r"必須|\*|※", label)) or "required" in " ".join(el.get("class") or [])
            kind = "choice" if t in ("select", "radio", "checkbox") else classify_field(label, el.get("name") or "", t)
            if el.name == "select":
                options += [o.get_text(strip=True) for o in el.find_all("option")]
            if t == "radio":
                options.append(label.strip()[:30])
            fields.append({"kind": kind, "name": el.get("name") or "", "type": t, "required": req})
            if kind == "unknown" and req:
                unknown_required.append((el.get("name") or label)[:30])
    captcha = bool(CAPTCHA_RE.search(html))
    kinds = {f["kind"] for f in fields}
    if m:
        status, basis = NG, f"表記あり「{text[max(0, m.start() - 15):m.end() + 15].strip()}」"
    elif form is None:
        status, basis = MANUAL, "入力フォームを検出できず（JavaScript描画・外部フォーム・電話のみ等）"
    elif captcha:
        status, basis = MANUAL, "CAPTCHA（画像認証等）あり。自動送信しない"
    elif "body" not in kinds:
        status, basis = MANUAL, "本文欄を特定できず"
    elif unknown_required:
        status, basis = MANUAL, "用途不明の必須項目あり：" + "、".join(unknown_required[:3])
    else:
        sales_opt = [o for o in options if re.search(r"営業|提案|協業", o)]
        status = OK
        basis = "営業お断りの表記なし・CAPTCHAなし・必須項目を特定" + (f"／専用区分あり「{sales_opt[0]}」" if sales_opt else "")
    return {"status": status, "basis": basis, "fields": sorted(kinds), "captcha": captcha,
            "options": [o for o in options if o][:12]}


def analyze(url: str, session=None, budget: Budget | None = None) -> dict:
    """フォームURLを1回取得して判定する。robots.txt で禁止なら取得しない。"""
    import requests
    if is_unknown(url) or not str(url).startswith("http"):
        return {"status": MANUAL, "basis": "問い合わせフォームのURLが未確認", "fields": [], "options": []}
    allowed = robots_allowed(url, session)
    if allowed is False:
        return {"status": NG, "basis": "robots.txt で取得が禁止されているページ（送信しない）", "fields": [], "options": []}
    if budget:
        budget.charge("websearch")
    try:
        r = (session or requests).get(url, timeout=25, headers={"User-Agent": UA})
        r.encoding = r.apparent_encoding
        if r.status_code >= 400:
            return {"status": UNKNOWN_ST, "basis": f"取得できず（HTTP {r.status_code}）", "fields": [], "options": []}
        res = parse_form(r.text, url)
        if res["status"] == MANUAL and "検出できず" in res["basis"] and session is None:
            html = render(url)                      # JavaScript描画のフォームはブラウザで描画して再判定
            if html:
                res = parse_form(html, url)
                res["basis"] += "（ブラウザ描画後に判定）"
        return res
    except Exception as e:
        return {"status": UNKNOWN_ST, "basis": f"取得できず（{type(e).__name__}）", "fields": [], "options": []}


def render(url: str) -> str:
    """tools/render.js でページを描画してHTMLを得る（読み取りのみ）。失敗時は空文字。"""
    try:
        p = subprocess.run(["node", str(ROOT / "tools" / "render.js"), url], capture_output=True, text=True, timeout=90)
        return p.stdout if p.returncode == 0 else ""
    except Exception:
        return ""


# ---------- 送信先URLの安全確認 ----------
# 外部のフォーム作成サービス（公式サイトと別ドメインでも許容するもの）
FORM_SERVICES = ("formzu.net", "form-mailer.jp", "hsforms.com", "hubspot.com", "google.com", "forms.gle", "form.run",
                 "tayori.com", "kintoneapp.com", "satori.site", "form.k3r.jp", "smp.ne.jp", "msgs.jp", "office.com",
                 "microsoft.com", "typeform.com", "formrun.com")
JP_CORP_TLD = (".co.jp", ".or.jp", ".ne.jp", ".ac.jp", ".go.jp", ".gr.jp", ".ed.jp", ".lg.jp")


def _base(host: str) -> str:
    """登録ドメインの目安（example.co.jp / example.com）。"""
    parts = host.lower().removeprefix("www.").split(".")
    n = 3 if len(parts) >= 3 and "." + ".".join(parts[-2:]) in JP_CORP_TLD else 2
    return ".".join(parts[-n:])


def url_risk(homepage: str, form_url: str) -> list[str]:
    """自動送信を止めるべき兆候。空なら問題なし。なりすまし・誘導先違いを機械的に弾くための最低限の確認。"""
    flags = []
    f, h = urlparse(str(form_url)), urlparse(str(homepage))
    if f.scheme != "https":
        flags.append("フォームが暗号化されていない（httpsでない）")
    if re.fullmatch(r"[\d.]+", f.hostname or "") or "xn--" in (f.hostname or ""):
        flags.append("ドメインが数字のみ／国際化ドメイン（なりすましの確認が必要）")
    if f.hostname and h.hostname and _base(f.hostname) != _base(h.hostname) \
            and not any((f.hostname or "").endswith(x) for x in FORM_SERVICES):
        flags.append(f"フォームが公式サイトと別ドメイン（{f.hostname}）")
    if h.hostname and not h.hostname.lower().endswith(JP_CORP_TLD + (".jp",)):
        flags.append("公式サイトが .jp 以外のドメイン（社名・所在地の一致を目で確認）")
    return flags


# ---------- 文面 ----------
WEEKDAYS = "月火水木金土日"


def candidate_slots(fs: dict, on: str | None = None) -> str:
    """候補日程を3つ。送信日の slot_lead_days 営業日後以降で、指定の曜日・時刻から近い順。"""
    d = dt.date.fromisoformat(on or today())
    lead = fs.get("slot_lead_days", 4)
    while lead > 0:                                   # 営業日（土日除く）で数える
        d += dt.timedelta(days=1)
        lead -= d.weekday() < 5
    pats = {WEEKDAYS.index(p["weekday"]): p["time"] for p in fs["slot_patterns"]}
    out = []
    while len(out) < 3:
        if d.weekday() in pats:
            out.append(f"{d.month}/{d.day}（{WEEKDAYS[d.weekday()]}）{pats[d.weekday()]}")
        d += dt.timedelta(days=1)
    return "、".join(out)


def season_reason(timing: dict, on: str | None = None) -> str:
    m = dt.date.fromisoformat(on or today()).month
    return timing["winter" if m in (11, 12, 1, 2) else "spring" if m in (3, 4, 5) else "summer" if m in (6, 7, 8) else "autumn"]


def render_form_message(row: dict, settings: dict, variant: str, on: str | None = None) -> tuple[str, str]:
    """(件名, 本文)。課題 → 改善の提案 → 根拠 → 話を聞くと分かること、の順。variant は A / B。"""
    msg, s = plays.messages(), settings["sender"]
    key = plays.select(row)[0]["key"]
    v = {"company": row["企業名"], "city": row.get("市区", ""), "me": s["name"], "my_company": s["company"],
         "concept": settings["form_sales"]["concept"]}
    if settings["form_sales"].get("offer") == "komon":
        k, of, fs = msg["komon"], settings["offer"], settings["form_sales"]
        cert_text = str(row.get("認定・健康経営", ""))
        hook = key if key in ("dc", "newhire", "preretire") else "kenko" if "健康経営優良法人" in cert_text else "default"
        cert = "健康経営優良法人" + ("（ブライト500）" if "ブライト500" in cert_text and "ネクスト" not in cert_text
                              else "（ネクストブライト1000）" if "ネクストブライト" in cert_text else "")
        v.update(place=row.get("市区", ""), cert=cert)
        emp = to_int(row.get("従業員数"))
        n = int(emp / 10 + 0.5) * 10 if emp else 0        # 概数（10名単位）で示し、1人あたりもその概数で割る
        per = (f"従業員約{n}名の貴社なら1人あたり月約{int(of['monthly_yen'] / n / 10 + 0.5) * 10:,}円です。"
               if n else "従業員50名なら1人あたり月1,000円です。")
        ind = fs.get("experience", {}).get(row.get("業種", ""))
        subject = k["subject"][hook]
        why = plays._r(k["fact"][hook], **v) + k["lead_" + variant.lower()][hook]
        lead = plays._r(k["proposal"], custom=k["custom"][hook], price_text=of["price_text"], per_head=per)
        offer = plays._r(k["proof"], industry_proof=plays._r(k["industry_proof"], industry=ind) if ind else "")
        learn = season_reason(k["timing"], on) + "\n" + plays._r(k["slots"], slots=candidate_slots(fs, on))
        disclosure = k["disclosure"]
    else:
        f = msg["form"][key]
        subject, why = msg["plays"][key]["subject"], plays._r(f["why_you"], **v)
        lead, offer = plays._r(f["lead_" + variant.lower()], **v), plays._r(f["offer"], **v)
        learn, disclosure = plays._r(f["learn"], **v), msg["form_disclosure"]
    body = "\n".join([
        f"{row['企業名']} ご担当者さま",
        "",
        f"{s['company']}の{s['name']}と申します。{why}",
        "",
        lead,
        offer,
        "",
        learn,
        f"このメッセージへのご返信、または {s['email']} までお知らせください。",
        *([f"概要：{s['lp_url'].rstrip('/')}/"] if str(s.get("lp_url", "")).startswith("http") else []),
        "",
        disclosure,
        "",
        f"{s['company']} {s['title']} {s['name']}／{s['address']}",
        *([f"TEL {s['phone']}"] if "（" not in str(s["phone"]) and s["phone"] else []),
        f"{s['website']}／保険募集は{s['agency']}の登録募集人として行います。",
    ])
    return subject, body


def variant_for(corp: str) -> str:
    """文面パターンを企業ごとに固定で割り当てる（A/Bを半々に。再実行しても変わらない）。"""
    return "AB"[sum(map(ord, str(corp))) % 2]


# ---------- キュー ----------
HUMAN_COLS = ["承認", "承認者", "送信状態", "送信日時", "証跡", "備考", "フォーム判定", "判定根拠", "入力欄"]


def candidates(store: Store, settings: dict) -> list[dict]:
    """フォーム営業の対象：確定対象で営業停止でない企業をスコア順に（form_sales.min_score 以上）。"""
    suppressed = {str(r["法人番号"]) for r in store.read(S.SUPPRESS)}
    lo = settings["form_sales"].get("min_score", 0)
    rows = [r for r in store.read(S.MASTER) if r.get("対象区分") == "確定対象"
            and str(r["法人番号"]) not in suppressed and (to_int(r.get("スコア")) or 0) >= lo]
    return sorted(rows, key=lambda r: (not str(r.get("紹介可能性", "")).startswith("あり"), -(to_int(r["スコア"]) or 0)))


def build_queue(store: Store, settings: dict, check: bool = False, budget: Budget | None = None,
                session=None) -> list[dict]:
    """13_フォーム営業キュー を更新。確定対象の企業が対象（スコア順）。承認・送信状態は引き継ぐ。

    check=True のとき、未判定の企業のフォームを取得して判定する（1社1回・間隔を空ける）。
    """
    prev = {str(r["法人番号"]): r for r in store.read(S.FORMQ)}
    rows = []
    for row in candidates(store, settings):
        corp = str(row["法人番号"])
        old = prev.get(corp, {})
        q = {c: "" for c in S.SHEETS[S.FORMQ]}
        q.update({"法人番号": corp, "企業名": row["企業名"], "ランク": row["ランク"], "スコア": row["スコア"],
                  "フォームURL": row.get("問い合わせフォーム", S.UNKNOWN), "入口提案": row.get("入口提案", ""),
                  "根拠": plays.select(row)[0]["evidence"], "承認": "未", "送信状態": "未送信",
                  "フォーム判定": UNKNOWN_ST, "判定根拠": ""})
        q.update({c: old[c] for c in HUMAN_COLS if old.get(c)})
        if str(row.get("営業お断り表記", "")).startswith("あり"):
            q["フォーム判定"], q["判定根拠"] = NG, "企業調査で営業お断りの表記を確認：" + str(row["営業お断り表記"])[:60]
        elif check and q["フォーム判定"] == UNKNOWN_ST:
            a = analyze(q["フォームURL"], session, budget)
            q["フォーム判定"], q["判定根拠"], q["入力欄"] = a["status"], a["basis"], "・".join(a["fields"])
            if session is None:
                time.sleep(2)
        risk = url_risk(row.get("公式サイト", ""), q["フォームURL"]) if q["フォーム判定"] == OK else []
        if risk:                                   # 兆候があれば自動送信しない（人が確認して手で送る）
            q["フォーム判定"], q["判定根拠"] = MANUAL, "安全確認：" + "／".join(risk)
        if q["送信状態"] == "未送信":             # 送信済みの文面は書き換えない
            q["文面パターン"] = variant_for(corp)
            q["件名"], q["本文"] = render_form_message(row, settings, q["文面パターン"])
            q["文字数"] = len(q["本文"])
        else:
            q.update({c: old.get(c, "") for c in ("文面パターン", "件名", "本文", "文字数")})
        rows.append(q)
    # 優先営業リストから外れたが送信済みの行は履歴として残す
    keep = [r for c, r in prev.items() if c not in {x["法人番号"] for x in rows} and r.get("送信状態") == "送信済"]
    store.write(S.FORMQ, rows + keep)
    return rows + keep


def merge_human(store: Store, values: list[list]) -> int:
    """スプレッドシートの 13_フォーム営業キュー で人が入れた列（承認・承認者・送信状態・送信日時・証跡・備考）を取り込む。

    values は見出し行つきの2次元配列（法人番号の列を含むこと）。再生成で承認や送信記録が消えないようにする。
    """
    head = [str(h) for h in values[0]]
    cols = [c for c in ("承認", "承認者", "送信状態", "送信日時", "証跡", "備考") if c in head]
    sheet = {str(v[head.index("法人番号")]): {c: (v[head.index(c)] if head.index(c) < len(v) else "") for c in cols}
             for v in values[1:] if v and str(v[0]).strip()}
    rows, n = store.read(S.FORMQ), 0
    for r in rows:
        h = sheet.get(str(r["法人番号"]))
        if h:
            changed = {c: v for c, v in h.items() if str(v).strip() and str(v) != str(r.get(c, ""))}
            r.update(changed)
            n += bool(changed)
    store.write(S.FORMQ, rows)
    return n


def sendable(store: Store, settings: dict, on: str | None = None) -> tuple[list[dict], list[str]]:
    """送信してよい行と、止めた理由の一覧。"""
    reasons = []
    if not settings["compliance"]["agency_approved"]:
        return [], ["所属代理店の承認が未登録（compliance.agency_approved）"]
    if any("（" in str(v) for v in settings["sender"].values()):
        return [], ["差出人情報（settings.yaml の sender）に未記入の項目がある"]
    fs, day = settings["form_sales"], on or today()
    sent_today = sum(1 for r in store.read(S.FORMQ) if str(r.get("送信日時", "")).startswith(day))
    done = {str(a["法人番号"]) for a in store.read(S.ACTIVITY) if a["チャネル"] == "フォーム" and a["結果"] != "下書き"}
    out = []
    for r in store.read(S.FORMQ):
        corp = str(r["法人番号"])
        if r.get("承認") != "済" or r.get("送信状態") != "未送信":
            continue
        why = None
        if is_unknown(r.get("承認者")):
            why = "承認者が未記入"
        elif r.get("フォーム判定") != OK:
            why = f"フォーム判定が「{r.get('フォーム判定')}」"
        elif is_suppressed(store, corp):
            why = "営業停止リストに登録済み"
        elif corp in done:
            why = "このフォームには送信済み（1社1回）"
        elif int(r.get("文字数") or 0) > fs["max_chars"]:
            why = f"本文が{fs['max_chars']}字を超過"
        elif sent_today + len(out) >= fs["daily_max"]:
            why = f"1日の上限 {fs['daily_max']} 件に到達"
        if why:
            reasons.append(f"{r['企業名']}：{why}")
        else:
            out.append(r)
    return out, reasons


def send(store: Store, settings: dict, budget: Budget, dry_run: bool = True, runner=None,
         on: str | None = None) -> dict:
    """承認済みの行をブラウザで入力する。dry_run=True は入力と確認画面の撮影まで（送信しない）。"""
    rows, reasons = sendable(store, settings, on)
    s, fs = settings["sender"], settings["form_sales"]
    shots = ROOT / "output" / "form_evidence"
    shots.mkdir(parents=True, exist_ok=True)
    result = {"dry_run": dry_run, "sent": [], "failed": [], "skipped": reasons}
    queue = store.read(S.FORMQ)
    for i, r in enumerate(rows):
        corp = str(r["法人番号"])
        if not dry_run:
            budget.charge("form_send")
        job = {"url": r["フォームURL"], "send": not dry_run,
               "screenshot": str(shots / f"{corp}_{today()}{'' if not dry_run else '_dryrun'}.png"),
               "values": {"company": s["company"], "company_kana": s.get("company_kana", ""), "name": s["name"],
                          "name_kana": s.get("name_kana", ""), "dept": s["title"], "email": s["email"],
                          "email_confirm": s["email"], "tel": s["phone"], "zip": s.get("zip", ""),
                          "address": s["address"], "url": s["website"], "subject": r["件名"], "body": r["本文"]}}
        res = (runner or run_browser)(job)
        ok = res.get("ok") and (dry_run or res.get("submitted"))
        for q in queue:
            if str(q["法人番号"]) == corp:
                if dry_run:
                    q["備考"] = f"試行（未送信）{today()}：{res.get('detail', '')}"[:200]
                elif ok:
                    q.update({"送信状態": "送信済", "送信日時": f"{on or today()} {dt.datetime.now():%H:%M}",
                              "証跡": Path(job["screenshot"]).name})
                else:
                    q.update({"送信状態": "手動対応", "備考": f"自動送信できず：{res.get('detail', '')}"[:200]})
        store.write(S.FORMQ, queue)
        if ok and not dry_run:
            log_activity(store, settings, corp, "フォーム", "未返信", date=on,
                         content=f"フォーム送信｜{r['入口提案'][:20]}｜文面{r['文面パターン']}", approver=r["承認者"])
            result["sent"].append(r["企業名"])
        elif not ok:
            result["failed"].append(f"{r['企業名']}：{res.get('detail', '')}")
        if runner is None and i < len(rows) - 1:
            time.sleep(fs["min_interval_sec"])
    log.info("フォーム送信 dry_run=%s 送信%d 失敗%d 見送り%d", dry_run, len(result["sent"]),
             len(result["failed"]), len(reasons))
    return result


def run_browser(job: dict) -> dict:
    """tools/form_submit.js（Playwright）を1件実行。"""
    try:
        p = subprocess.run(["node", str(ROOT / "tools" / "form_submit.js")], input=json.dumps(job),
                           capture_output=True, text=True, timeout=120)
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e:
        return {"ok": False, "detail": f"ブラウザ実行エラー（{type(e).__name__}）"}


# ---------- 効果測定 ----------
def funnel(store: Store) -> list[dict]:
    """文面パターン別・入口提案別の 送信→返信→アポ→導入。件数が少ないうちは優劣を判定しない。"""
    q = [r for r in store.read(S.FORMQ) if r.get("送信状態") == "送信済"]
    acts = store.read(S.ACTIVITY)
    replied = {str(a["法人番号"]) for a in acts if a["結果"] in REPLIED}
    appo = {str(a["法人番号"]) for a in acts if a["結果"] == "アポ獲得"} | {str(d["法人番号"]) for d in store.read(S.DEALS)}
    adopted = {str(a["法人番号"]) for a in store.read(S.ADOPTED)}
    out = []
    for label, keyfn in (("文面パターン", lambda r: r["文面パターン"]), ("入口提案", lambda r: r["入口提案"])):
        for k in sorted({keyfn(r) for r in q}):
            g = [str(r["法人番号"]) for r in q if keyfn(r) == k]
            n = len(g)
            rep = sum(c in replied for c in g)
            out.append({"区分": label, "値": k, "送信": n, "返信": rep, "アポ": sum(c in appo for c in g),
                        "導入": sum(c in adopted for c in g),
                        "返信率(%)": round(rep / n * 100, 1) if n else None,
                        "判定": "判定不能（送信30件未満）" if n < 30 else "比較可"})
    return out

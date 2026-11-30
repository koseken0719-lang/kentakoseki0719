import datetime as dt
import json

import pytest

from conftest import make_number, rec
from sfs import google_api, onboarding, outreach, pipeline, research, workbook
from sfs import schema as S
from sfs.core import Budget, BudgetExceeded

N = lambda i: make_number(f"{i:012d}")


# ---------- 調査・検証 ----------
def test_corporate_number_check_digit():
    assert research.valid_corporate_number(N(1))
    bad = str((int(N(1)[0]) % 9) + 1) + N(1)[1:]
    assert not research.valid_corporate_number(bad)
    assert not research.valid_corporate_number("123")


def test_validation_rejects_unsourced_or_fabricated():
    assert research.validate_record(rec(1)) == []
    assert research.validate_record(rec(1, sources=[]))
    assert research.validate_record(rec(1, website="未確認"))
    assert research.validate_record(rec(1, employees_url="未確認"))       # 従業員数に出典なし
    assert research.validate_record(rec(1, corporate_number="1234567890123"))  # CD不一致
    assert research.validate_record(rec(1, verified_date=""))


def test_drive_time_and_tiers(settings):
    assert research.drive_minutes("小金井市", settings) == 5
    assert research.drive_minutes("横浜市西区", settings) == research.drive_minutes("横浜市", settings) == 80
    assert research.drive_minutes("札幌市", settings) is None
    assert research.area_tier("国分寺市", settings) == "第一優先" and research.area_tier("千代田区", settings) == "第二優先"
    assert research.area_tier("横浜市", settings) == "第三優先" and research.area_tier("甲府市", settings) == "対象外地域"
    assert research.company_travel({"city": "所沢市"}, settings) == (35, "概算（車・市区町村単位の目安）")


def test_travel_time(settings):
    assert research.travel_minutes("武蔵小金井駅", 5, settings)[0] == 5
    assert research.travel_minutes("JR中央線 国分寺駅", 8, settings)[0] == 11
    assert research.travel_minutes("京王八王子", 2, settings)[0] == 32
    assert research.travel_minutes("ひばりが丘", 3, settings)[0] == 43
    assert research.travel_minutes("国分寺", None, settings)[0] is None
    assert research.travel_minutes("存在しない", 3, settings)[0] is None


def test_import_classification_and_rank(loaded, settings):
    store, _ = loaded
    m = {r["企業名"]: r for r in store.read(S.MASTER)}
    assert m["テスト株式会社1"]["対象区分"] == "確定対象" and m["テスト株式会社1"]["ランク"] == "S"
    assert m["テスト株式会社1"]["スコア"] == 100
    assert m["テスト株式会社2"]["対象区分"] == "追加調査" and "従業員数未確認" in m["テスト株式会社2"]["追加調査理由"]
    assert m["テスト株式会社3"]["対象区分"] == "追加調査" and "移動時間未確認" in m["テスト株式会社3"]["追加調査理由"]
    assert m["テスト株式会社5"]["対象区分"] == "対象外"
    assert m["テスト株式会社6"]["ランク"] == "C"
    pri = [p["企業名"] for p in store.read(S.PRIORITY)]
    assert "テスト株式会社2" not in pri and "テスト株式会社3" not in pri and pri[0] == "テスト株式会社1"


def test_reimport_is_idempotent_and_keeps_human_fields(loaded, settings):
    store, p = loaded
    rows = store.read(S.MASTER)
    rows[0]["営業ステータス"] = "アプローチ中"
    rows[2]["移動時間(分)"], rows[2]["移動時間区分"], rows[2]["市区"], rows[2]["地域区分"] = 20, "地図で確認", "小金井市", "第一優先"
    store.write(S.MASTER, rows)
    res = research.import_files([p], store, settings)
    assert res["insert"] == 0 and len(store.read(S.MASTER)) == 6
    after = store.read(S.MASTER)
    assert after[0]["営業ステータス"] == "アプローチ中"
    assert after[2]["移動時間(分)"] == 20 and after[2]["対象区分"] == "確定対象"  # 人が補完→確定対象へ


def test_unverified_number_gets_provisional_key(store, settings, tmp_path):
    p = tmp_path / "x.json"
    p.write_text(json.dumps([rec(9, corporate_number="未確認")], ensure_ascii=False))
    research.import_files([p], store, settings)
    r = store.read(S.MASTER)[0]
    assert r["法人番号"].startswith("仮-") and "法人番号未確認" in r["追加調査理由"]


def test_referral_gets_priority(loaded, settings):
    store, _ = loaded
    store.write(S.PARTNERS, [{"パートナーID": "P1", "区分": "税理士", "名称": "X",
                              "紹介可能企業(法人番号)": N(4)}])
    research.rescore(store, settings)
    assert store.read(S.PRIORITY)[0]["法人番号"] == N(4)


# ---------- 営業文面 ----------
def test_kit_contains_all_sections_and_disclosures(loaded, settings):
    store, _ = loaded
    kit = outreach.render_kit(store.read(S.MASTER)[0], settings)
    for sec in ("1. なぜこの企業", "2. 福利厚生FP相談の導入メリット", "3. 最も適切な接触方法", "4. 初回メール案",
                "5. 電話スクリプト", "6. SNS・紹介で接点をつくる", "7. 手紙案", "8. 想定される反論", "9. 次回フォローアップ"):
        assert sec in kit
    for must in ("登録募集人", "購入は利用の条件ではありません", "承認が未登録", "以後のご連絡は控えます"):
        assert must in kit


def test_prohibited_form_not_recommended(loaded, settings):
    store, _ = loaded
    r = next(x for x in store.read(S.MASTER) if x["法人番号"] == N(4))
    assert "使用禁止" in r["推奨アプローチ"] and "問い合わせフォーム（営業可否" not in r["推奨アプローチ"]
    with pytest.raises(PermissionError):
        pipeline.log_activity(store, settings, N(4), "フォーム", "未返信")


# ---------- 営業管理 ----------
def test_activity_followup_and_optout(loaded, settings):
    store, _ = loaded
    a = pipeline.log_activity(store, settings, N(1), "メール", "未返信", date="2026-11-02")
    assert a["次回アクション日"] == "2026-11-06" and "電話" in a["次回アクション"]
    pipeline.log_activity(store, settings, N(1), "メール", "未返信", date="2026-11-02", seq=1)  # 再実行
    assert len(store.read(S.ACTIVITY)) == 1
    assert "テスト株式会社1" in pipeline.daily_tasks(store, settings, "2026-11-06")
    pipeline.log_activity(store, settings, N(1), "電話", "受信拒否", date="2026-11-06")
    assert pipeline.is_suppressed(store, N(1))
    assert N(1) not in [p["法人番号"] for p in store.read(S.PRIORITY)]
    with pytest.raises(PermissionError):
        pipeline.log_activity(store, settings, N(1), "メール", "未返信")
    research.rescore(store, settings)  # 再スコア後も復活しない
    assert next(r for r in store.read(S.MASTER) if r["法人番号"] == N(1))["対象区分"] == "営業停止"
    assert all(r["法人番号"] != N(1) for r in outreach.eligible(store))


def test_personal_data_guard(loaded, settings):
    store, _ = loaded
    with pytest.raises(ValueError):
        pipeline.log_activity(store, settings, N(1), "電話", "返信あり", note="担当者の年収と保険証券の話")


def test_metrics_and_reports(loaded, settings):
    store, _ = loaded
    for i in (1, 4):
        pipeline.log_activity(store, settings, N(i), "メール", "未返信", date="2026-11-04", cost=100)
    pipeline.log_activity(store, settings, N(1), "電話", "アポ獲得", date="2026-11-10")
    store.write(S.DEALS, [{"商談ID": "D1", "法人番号": N(1), "企業名": "テスト株式会社1", "商談日": "2026-11-17",
                           "フェーズ": "導入決定", "獲得チャネル": "電話"}])
    onboarding.register(store, settings, N(1), decided="2026-11-20")
    onboarding.record_consult(store, settings, "2026-11", N(1), booked=5, done=4, themes={"住宅": 2, "保険": 2})
    m = pipeline.metrics(store, dt.date(2026, 11, 1), dt.date(2026, 11, 30))
    assert m["法人アプローチ数"] == 2 and m["返信率"] == 50.0 and m["法人商談化率"] == 50.0
    assert m["福利厚生導入率"] == 100.0 and m["利用対象従業員数(累計)"] == 80
    assert m["FP相談実施件数"] == 4 and m["FP相談利用率"] == 5.0
    assert m["実施面談1件あたり獲得原価(円)"] == 50
    rep = pipeline.monthly_report(store, settings, "2026-11")
    assert "翌月の改善案" in rep and "営業チャネル別" in rep
    w1 = pipeline.weekly_report(store, settings, "2026-11-06")
    pipeline.weekly_report(store, settings, "2026-11-06")
    assert w1["週(月曜日)"] == "2026-11-02" and len(store.read(S.WEEKLY)) == 1


def test_empty_metrics_report_no_fake_success(store, settings):
    m = pipeline.metrics(store, dt.date(2026, 11, 1), dt.date(2026, 11, 30))
    assert m["返信率"] is None and m["実施面談1件あたり獲得原価(円)"] is None
    assert "データなし" in pipeline.monthly_report(store, settings, "2026-11")
    assert pipeline.diagnose(m, settings)[0][0] == "アプローチ実績なし"


# ---------- 導入後 ----------
def test_onboarding_assets_and_anonymous_report(loaded, settings, tmp_path):
    store, _ = loaded
    a = onboarding.register(store, settings, N(1), dept="総務部")
    onboarding.register(store, settings, N(1))
    assert len(store.read(S.ADOPTED)) == 1 and N(1) not in a["予約ページURL"]
    paths = onboarding.build(store, settings, N(1), tmp_path / "ob")
    assert {p.suffix for p in paths} >= {".pdf", ".png", ".html", ".txt", ".md"}
    assert all(p.stat().st_size > 0 for p in paths)
    html = next(p for p in paths if p.suffix == ".html").read_text(encoding="utf-8")
    assert "勤務先に開示されず" in html and "承認前ドラフト" in html
    onboarding.record_consult(store, settings, "2026-11", N(1), 6, 5, themes={"住宅": 1, "保険": 4})
    rep = onboarding.usage_report(store, settings, "2026-11", N(1))
    assert "3件未満" in rep and "| 保険 | 4件 |" in rep and "| 住宅 | 1件 |" not in rep
    with pytest.raises(ValueError):
        onboarding.record_consult(store, settings, "2026-11", N(1), 1, 1, themes={"山田さんの相談": 1})


# ---------- Google連携・上限 ----------
class FakeGmail:
    def __init__(self):
        self.created = []

    def users(self): return self
    def drafts(self): return self

    def create(self, userId, body):
        self.created.append(body)
        return self

    def execute(self): return {"id": f"d{len(self.created)}"}

    def __getattr__(self, name):  # send 等が呼ばれたら失敗させる
        raise AssertionError(f"禁止されたGmail API呼び出し: {name}")


def test_gmail_drafts_gated_and_idempotent(loaded, settings, tmp_path):
    store, _ = loaded
    b, g = Budget(settings, tmp_path), FakeGmail()
    with pytest.raises(PermissionError):
        google_api.create_drafts(store, settings, b, g)
    settings["compliance"]["agency_approved"] = True
    with pytest.raises(PermissionError):            # 差出人未記入
        google_api.create_drafts(store, settings, b, g)
    settings["sender"] = {k: "記入済" for k in settings["sender"]}
    made = google_api.create_drafts(store, settings, b, g)
    assert made and N(4) not in [m["法人番号"] for m in made]   # 公開メールなしは対象外
    assert all(a["結果"] == "下書き" and a["送信承認"] == "未" for a in store.read(S.ACTIVITY))
    assert google_api.create_drafts(store, settings, b, g) == []  # 再実行で重複なし
    assert not hasattr(google_api, "send") and "messages().send" not in open(google_api.__file__).read()


def test_budget_cap(settings, tmp_path):
    settings["budget"]["websearch"] = {"max_calls": 2, "yen_per_call": 1}
    b = Budget(settings, tmp_path)
    b.charge("websearch"), b.charge("websearch")
    with pytest.raises(BudgetExceeded):
        b.charge("websearch")
    settings["budget"]["monthly_yen_cap"] = 1
    with pytest.raises(BudgetExceeded):
        Budget(settings, tmp_path).charge("websearch")


class FakeSheets:
    def __init__(self): self.data, self._r = {}, None
    def spreadsheets(self): return self
    def values(self): return self
    def clear(self, spreadsheetId, range, body): self.data.pop(range.split("!")[0], None); return self
    def update(self, spreadsheetId, range, valueInputOption, body): self.data[range.split("!")[0]] = body["values"]; return self
    def get(self, spreadsheetId, range, valueRenderOption): self._r = {"values": self.data.get(range.split("!")[0], [])}; return self
    def execute(self): r, self._r = self._r or {}, None; return r


def test_sheets_roundtrip_and_workbook(loaded, settings, tmp_path, monkeypatch):
    store, _ = loaded
    monkeypatch.setenv("SFS_SPREADSHEET_ID", "dummy")
    fake = FakeSheets()
    before = store.read(S.MASTER)
    google_api.push(store, fake)
    google_api.push(store, fake)
    store.write(S.MASTER, [])
    google_api.pull(store, fake)
    assert [r["法人番号"] for r in store.read(S.MASTER)] == [r["法人番号"] for r in before]
    from openpyxl import load_workbook
    wb = load_workbook(workbook.build(store, settings, tmp_path / "w.xlsx"))
    assert wb.sheetnames == list(S.SHEETS) and wb[S.MASTER].max_row == 7
    assert str(wb[S.DASHBOARD]["B4"].value).startswith("=COUNTIF")


# ---------- 入口提案 ----------
def test_plays_selection_and_list(loaded, settings):
    from sfs import plays
    store, _ = loaded
    m = {r["企業名"]: r for r in store.read(S.MASTER)}
    ps = plays.select(m["テスト株式会社1"])
    assert ps[0]["key"] == "dc" and ps[0]["basis"] == plays.CONFIRMED and "確定拠出" in ps[0]["evidence"]
    assert [p["key"] for p in ps][1] == "newhire"
    con = plays.select(dict(m["テスト株式会社6"], 業種="建設業"))[0]
    assert con["key"] == "safety" and con["basis"] == plays.HYPO
    assert plays.select(dict(m["テスト株式会社6"], 業種="税理士法人"))[0]["key"] == "partner"
    assert "接触しない" in plays.route(m["テスト株式会社4"])            # 営業お断り → 紹介のみ
    lst = store.read(S.PLAYS)
    assert lst[0]["企業名"] == "テスト株式会社1" and lst[0]["優先順"] == 1
    assert all(x["対象区分"] != "対象外" for x in lst)
    assert "0. 入口提案" in outreach.render_kit(m["テスト株式会社1"], settings)


def test_messages_per_play_and_templates_sheet(loaded, settings):
    from sfs import plays
    store, _ = loaded
    row = store.read(S.MASTER)[0]
    for key in plays.PLAYS:
        m = plays.render_messages(row, settings, key)
        for k in ("email", "letter", "phone"):
            assert "{{" not in m[k] and "保険等" in m[k]      # 差し込み漏れなし・提案可能性の明示
        assert "テスト株式会社1" in m["email"]
    subj, body = outreach.render_email(row, settings)
    assert "確定拠出年金" in subj and "配信" not in subj and "以後のご連絡は控えます" in body
    t = store.read(S.TEMPLATES)
    assert len(t) == len(plays.PLAYS) * 3 + len(plays.messages()["common"])
    assert any(x["チャネル"].startswith("SNS") for x in t)


# ---------- フォーム営業 ----------
FIX = __import__("pathlib").Path(__file__).parent / "fixtures"
plays_msgs = lambda: __import__("sfs.plays", fromlist=["messages"]).messages()


def _approved(settings):
    settings["compliance"]["agency_approved"] = True
    settings["sender"] = {k: ("" if k in ("company_kana", "name_kana", "zip") else "記入済") for k in settings["sender"]}
    return settings


def test_form_parse_judgement():
    from sfs import forms
    j = lambda f: forms.parse_form((FIX / f).read_text(encoding="utf-8"))
    ok = j("form_ok.html")
    assert ok["status"] == forms.OK and {"company", "name", "email", "body"} <= set(ok["fields"])
    assert j("form_prohibited.html")["status"] == forms.NG
    assert j("form_captcha.html")["status"] == forms.MANUAL and "CAPTCHA" in j("form_captcha.html")["basis"]
    assert j("form_unknown.html")["status"] == forms.MANUAL
    assert forms.parse_form("<html><body>電話のみ</body></html>")["status"] == forms.MANUAL


def test_form_queue_message_and_gates(loaded, settings, tmp_path):
    from sfs import forms
    store, _ = loaded
    q = forms.build_queue(store, settings)
    by = {r["企業名"]: r for r in q}
    assert by["テスト株式会社4"]["フォーム判定"] == forms.NG            # 調査時に営業お断りを確認済み
    r1 = by["テスト株式会社1"]
    assert r1["文面パターン"] in "AB" and r1["文字数"] <= settings["form_sales"]["max_chars"]
    # 6要素：相手固有の事実／共感／改善提案／実績（事実のみ）／今話を聞く理由／候補日程
    for must in ("企業型確定拠出年金を導入されていると拝見", "貴社の場合", "月額5万円", "従業員約80名の貴社なら1人あたり月約630円",
                 "約13年", "いまご連絡しました", "のいずれかでご都合は", "保険等", "以後ご連絡しません", "登録募集人"):
        assert must in r1["本文"], must
    assert forms.candidate_slots(settings["form_sales"], "2026-11-27") == "12/4（金）13:00、12/8（火）10:00、12/9（水）15:00"
    assert "年末調整" in forms.season_reason(plays_msgs()["komon"]["timing"], "2026-10-05")
    settings["form_sales"]["offer"] = "entry"                       # 無料セミナー案内に切り替えられる
    assert "継続投資教育セミナー" in forms.render_form_message(store.read(S.MASTER)[0], settings, "A")[1]
    settings["form_sales"]["offer"] = "komon"
    calls = []
    runner = lambda job: calls.append(job) or {"ok": True, "submitted": job["send"], "detail": "fake"}
    b = Budget(settings, tmp_path)
    # 代理店未承認 → 何も送らない
    assert forms.send(store, settings, b, dry_run=False, runner=runner)["sent"] == [] and not calls
    _approved(settings)
    rows = store.read(S.FORMQ)
    for r in rows:
        r["フォーム判定"] = forms.OK if r["企業名"] != "テスト株式会社4" else r["フォーム判定"]
        r["承認"] = "済"
    store.write(S.FORMQ, rows)
    res = forms.send(store, settings, b, dry_run=False, runner=runner)   # 承認者なし → 送らない
    assert res["sent"] == [] and not calls and all("承認者が未記入" in s for s in res["skipped"])
    for r in rows:
        r["承認者"] = "承認 太郎"
    store.write(S.FORMQ, rows)
    res = forms.send(store, settings, b, dry_run=True, runner=runner)    # 試行は送信扱いにしない
    assert res["sent"] == [] and calls[-1]["send"] is False and not store.read(S.ACTIVITY)
    res = forms.send(store, settings, b, dry_run=False, runner=runner)
    assert res["sent"] == ["テスト株式会社1"] and calls[-1]["send"] is True
    assert any("営業お断り" in s for s in res["skipped"])                 # お断り表記の会社は承認されても送らない
    act = [a for a in store.read(S.ACTIVITY) if a["チャネル"] == "フォーム"]
    assert len(act) == 1 and act[0]["承認者"] == "承認 太郎" and act[0]["次回アクション日"]
    assert forms.send(store, settings, b, dry_run=False, runner=runner)["sent"] == []   # 1社1回
    sent_body = next(r for r in store.read(S.FORMQ) if r["送信状態"] == "送信済")["本文"]
    forms.build_queue(store, settings)                                    # 再生成しても送信済みは不変
    again = next(r for r in store.read(S.FORMQ) if r["送信状態"] == "送信済")
    assert again["本文"] == sent_body and again["承認者"] == "承認 太郎"
    f = forms.funnel(store)
    assert f and f[0]["送信"] == 1 and f[0]["判定"].startswith("判定不能")


def test_form_browser_dry_run_and_send(tmp_path):
    """架空のローカルフォームで、入力のみ／送信／中止（お断り・CAPTCHA）を確認。"""
    import shutil
    from sfs import forms
    if not shutil.which("node"):
        pytest.skip("node なし")
    vals = {"company": "テスト社", "name": "試験 太郎", "email": "t@example.com", "email_confirm": "t@example.com",
            "tel": "000", "subject": "件名", "body": "本文です"}
    job = lambda f, send: {"url": (FIX / f).as_uri(), "send": send, "screenshot": str(tmp_path / "s.png"), "values": vals}
    r = forms.run_browser(job("form_ok.html", False))
    if "エラー" in r.get("detail", "") and "playwright" in r.get("detail", "").lower():
        pytest.skip("playwright なし")
    assert r["ok"] and r["submitted"] is False and "body" in r["detail"] and (tmp_path / "s.png").exists()
    assert forms.run_browser(job("form_ok.html", True)) == {"ok": True, "submitted": True, "detail": "送信完了を確認"}
    assert not forms.run_browser(job("form_prohibited.html", True))["ok"]
    assert not forms.run_browser(job("form_captcha.html", True))["ok"]
    assert not forms.run_browser(job("form_unknown.html", True))["ok"]


# ---------- 候補収集（公開リスト → gBizINFO） ----------
GBIZ_HTML = """<html><body><main>基本情報 法人番号 1 本店所在地 東京都立川市曙町２丁目 （ 法人番号公表サイト ）
従業員数 {emp} 企業規模詳細 事業概要 ソフトウェア開発 （ 職場情報総合サイト ） {hp}
業種 G.情報通信業 ( 職場情報総合サイト ) 事業所名 事業所所在地 被保険者数 全喪年月日 テスト 東京都 立川市 58人 テスト第二 東京都 12人
財務 ※財務情報は 届出・認定 ユースエール認定</main></body></html>"""


def test_sourcing_parse_and_seed(settings, tmp_path):
    from openpyxl import Workbook
    from sfs import sourcing
    g = sourcing.parse_gbiz(GBIZ_HTML.format(emp="57人 （ 職場情報総合サイト ）", hp="企業ホームページ https://example.com （ 職場 ）"))
    assert g["employees"] == 57 and g["insured"] == 70 and g["homepage"] == "https://example.com" and "ユースエール" in g["certs"]
    g2 = sourcing.parse_gbiz(GBIZ_HTML.format(emp="", hp=""))
    assert g2["employees"] is None and g2["homepage"] is None
    assert sourcing._size(g2) == (70, "厚生年金の被保険者数（gBizINFO掲載。従業員数そのものではない）")
    wb = Workbook()
    ws = wb.active
    ws.append(["No.", "小規模特例認定", "認定法人名", "法人番号", "加入保険者", "都道府県", "市区町村", "業種"])
    rows = [("", "近い会社", N(11), "東京都", "小金井市", "製造業"), ("", "遠い会社", N(12), "北海道", "札幌市", "製造業"),
            ("○", "小規模の会社", N(13), "東京都", "府中市", "建設業"), ("", "保険の会社", N(14), "東京都", "府中市", "保険業"),
            ("", "横浜の会社", N(15), "神奈川県", "横浜市", "情報通信業"), ("", "番号不正", "123", "東京都", "三鷹市", "製造業")]
    for i, (sm, name, num, pref, city, ind) in enumerate(rows, 1):
        ws.append([i, sm, name, num, "協会けんぽ", pref, city, ind])
    p = tmp_path / "seed.xlsx"
    wb.save(p)
    c = sourcing.load_seed(p, settings)
    assert [x["name"] for x in c] == ["近い会社", "横浜の会社"] and c[0]["drive"] == 5 and c[1]["drive"] == 80


def test_form_url_risk():
    from sfs import forms
    ok = forms.url_risk
    assert ok("https://www.example.co.jp/", "https://example.co.jp/contact/") == []
    assert ok("https://example.co.jp/", "https://ws.formzu.net/dist/S1/") == []            # 既知のフォームサービス
    assert any("別ドメイン" in x for x in ok("https://example.co.jp/", "https://examp1e-form.com/contact"))
    assert any("https" in x for x in ok("https://example.co.jp/", "http://example.co.jp/contact"))
    assert any("数字のみ" in x for x in ok("https://example.co.jp/", "https://192.0.2.10/form"))
    assert any(".jp 以外" in x for x in ok("https://example.com/", "https://example.com/contact"))


def test_form_merge_human_keeps_approvals(loaded, settings):
    from sfs import forms
    store, _ = loaded
    forms.build_queue(store, settings)
    corp = store.read(S.FORMQ)[0]["法人番号"]
    n = forms.merge_human(store, [["法人番号", "企業名", "承認", "承認者", "送信状態", "送信日時", "証跡", "備考"],
                                  [corp, "x", "済", "承認 太郎", "送信済", "2026-12-01 10:00", "", "手で送信"]])
    assert n == 1
    forms.build_queue(store, settings)                       # 再生成しても消えない
    r = store.read(S.FORMQ)[0]
    assert (r["承認"], r["承認者"], r["送信状態"], r["備考"]) == ("済", "承認 太郎", "送信済", "手で送信")

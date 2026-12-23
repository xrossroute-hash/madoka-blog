#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""毎朝、blog-drafts の未公開の下書きを1本だけ「出典を照合 → 通れば公開」する（Netlifyのデプロイは使わない）。
公開 = このリポジトリ(GitHub Pages)へ push。Netlify の転送ルール(/blog/*)経由で本番サイトに出る。
照合に通らなかった下書きは公開せず、LINEで理由を知らせる。
使い方: publish.py [--dry]   （--dry は照合も公開もせず、対象だけ表示）"""
import datetime, json, os, pathlib, subprocess, sys, time, urllib.request
sys.path.insert(0, os.path.expanduser("~/Apps"))
from _notify_mac import notify_line
import _claude_token  # noqa: F401  無人実行の認証
R = pathlib.Path(__file__).parent
sys.path.insert(0, str(R))
import build

HP = pathlib.Path(os.path.expanduser("~/Desktop/Claud用/xrossroute-hp"))
DRAFTS = HP / "blog-drafts"
CLAUDE = os.path.expanduser("~/.npm-global/bin/claude")
FARES = HP.parent / "madoka-kyoka/運賃料金表_届出案_2026-07.md"
today = datetime.date.today().isoformat()
dry = "--dry" in sys.argv

def git(*a):
    return subprocess.run(["git", "-c", "user.name=xrossroute", "-c", "user.email=noreply@users.noreply.github.com", *a],
                          cwd=R, capture_output=True, text=True)

posts = json.loads((R / "posts.json").read_text(encoding="utf8"))
done = {p.get("draft") for p in posts}
if any(p["date"] == today for p in posts):
    sys.exit(0)  # 1日1本まで
todo = sorted(f for f in DRAFTS.glob("*.md") if f.name not in done)
if not todo:
    sys.exit(0)
draft = todo[0]
print("対象:", draft.name)
if dry:
    sys.exit(0)

COMMON = f"""対象の下書き: {draft}
読者は家族・ケアマネ・MSW。制度の誤りは信頼に直結する。次をすべて確認する。
- 本文の数字・金額・日付・要件・制度名・条文/通達番号は、「出典URL」に書かれた一次資料を実際に開いて一致するか確かめる（自治体・厚労省・国交省など）。
- 資料に書かれていない因果・経緯・評価・推測（例:「〜への配慮で」「反対を受けて」）は一致しないものとみなす。
- 「努めなければならない」と「しなければならない」など、義務の強さも資料どおりか確かめる。
- まどか福祉タクシー自社の料金は {FARES} および {HP}/ryokin.html と一致するか確かめる。
- 実在の個人・施設が特定できる記述、患者情報が無いこと。
最後の行に必ず `VERDICT: PASS` か `VERDICT: FAIL: <理由1行>` のどちらかだけを書く。"""
FIX = f"""あなたはまどか福祉タクシーのブログの校閲担当。{COMMON}
一致しない箇所は、下書きファイルを直接編集して、資料で言える範囲に直す（言えないなら削除）。「## 要確認」の節は残す。直した後に再点検してから VERDICT を出す。直しても資料で裏づけられない主張が本文の柱に残るなら FAIL。"""
CHECK = f"""あなたは第二の校閲担当。前の担当とは独立に点検する。ファイルは絶対に編集しない。{COMMON}"""

def run(prompt, tools):
    r = subprocess.run([CLAUDE, "-p", prompt, "--allowedTools", tools], cwd=str(HP.parent), capture_output=True, text=True, timeout=1800)
    out = (r.stdout or "").strip().splitlines()
    last = next((l for l in reversed(out) if l.startswith("VERDICT:")), "VERDICT: FAIL: 判定が出なかった")
    return last

try:
    v1 = run(FIX, "Read,Edit,Glob,Grep,WebSearch,WebFetch")
    if not v1.startswith("VERDICT: PASS"):
        notify_line(f"ブログ『{draft.name}』は出典の照合に通らず公開していません（{v1[9:90]}）")
        sys.exit(0)
    v2 = run(CHECK, "Read,Glob,Grep,WebSearch,WebFetch")
    if not v2.startswith("VERDICT: PASS"):
        notify_line(f"ブログ『{draft.name}』は2人目の照合で止まり公開していません（{v2[9:90]}）")
        sys.exit(0)
    slug, title = build.add_post(str(draft), today)
    build.build_all()
    git("add", "-A")
    c = git("commit", "-m", f"ブログ: {title}")
    p = git("push")
    if p.returncode != 0:
        notify_line(f"ブログ『{title}』の公開(push)に失敗しました: {(p.stderr or '')[-80:]}")
        sys.exit(1)
    ok = False
    for _ in range(18):   # Pages の反映待ち（最大3分）
        try:
            ok = urllib.request.urlopen(f"https://xrossroute-hash.github.io/madoka-blog/{slug}.html", timeout=10).status == 200
        except Exception:
            ok = False
        if ok: break
        time.sleep(10)
    live = False
    try:
        live = urllib.request.urlopen(f"https://madoka-fukushi-taxi.netlify.app/blog/{slug}.html", timeout=10).status == 200
    except Exception:
        pass
    notify_line(f"ブログを公開しました（出典の2回照合 済）: {title}\nhttps://madoka-fukushi-taxi.netlify.app/blog/{slug}.html"
                + ("" if live else "\n※本番サイト側の転送がまだ有効になっていません（次のHP公開で有効になります）"))
except Exception as e:
    notify_line(f"ブログ自動公開でエラー: {type(e).__name__}")
    raise

"""Builds index.html, carousel.html, Research_Note.html, charts/*.svg from data/results.json.
Run after reverse_dcf.py:  python3 src/build_assets.py [--render]
--render (needs Google Chrome): AI_Bubble_Carousel.pdf, Research_Note.pdf, charts/slide*.png, charts/*.png
"""
import csv, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res = json.load(open(f"{ROOT}/data/results.json"))
inputs = list(csv.DictReader(open(f"{ROOT}/data/inputs.csv")))
R, A, C, BT, LB = res["results"], res["assumptions"], res["cisco"], res["backtest"], res["lbo"]
by = {r["ticker"]: r for r in R}
top, tsla, nvda, goog, amzn = R[0], by["TSLA"], by["NVDA"], by["GOOGL"], by["AMZN"]
big = res["biggest_fcf"]
tot_cap = res["total_mkt_cap"] / 1000; tot_f0 = res["total_base_fcf"]; tot_f10 = res["total_year10_fcf"]
GH = "https://github.com/ecem-kaplan/ai-bubble-reverse-dcf"; LIVE = "https://ecem-kaplan.github.io/ai-bubble-reverse-dcf/"
pc = lambda x, d=0: f"{x*100:.{d}f}%"
br = lambda s: "~0%" if s < 0.05 else f"{s:.1f}%"


def color(g):
    h = max(0, min(1, g / 0.55)); return f"hsl({round(150-150*h)},80%,55%)"


# ---------------------------------------------------------------- index.html
data = dict(a=A, generated=res["generated"], base_rate_mega=res["base_rate_mega"], base_rate_full=res["base_rate_full"], cisco=C,
            backtest=BT, lbo=LB,
            results=[{k: v for k, v in r.items() if k not in ("mc", "scen", "bubble")} for r in R],
            co=[dict(t=i["ticker"], n=i["company"], price=float(i["price_usd"]), sh=float(i["shares_bn"]), nc=float(i["net_cash_bn"]),
                     f0=float(i["base_fcf_bn"]), w=by[i["ticker"]]["wacc"], capex_ocf=by[i["ticker"]]["capex_ocf"]) for i in inputs])
tpl = open(f"{ROOT}/src/templates/index.html").read()
open(f"{ROOT}/index.html", "w").write(tpl.replace("__DATA__", json.dumps(data, separators=(",", ":"))))


# ---------------------------------------------------------------- SVG charts
def svg_bars(title, sub, items, w=1200, h=675, fmt=lambda v: f"{v*100:.0f}%", note=""):
    mx = max(v for _, v, *_ in items) or 1
    rows = ""
    step = min(58, (h - 270) / max(len(items), 1))
    for i, it in enumerate(items):
        lab, v = it[0], it[1]; col = it[2] if len(it) > 2 else color(v); y = 190 + i * step; wd = max(8, v / mx * 640)
        rows += (f'<text x="60" y="{y+26}" fill="#d7e0ee" font-size="24" font-weight="700">{lab}</text>'
                 f'<rect x="250" y="{y}" width="{wd:.0f}" height="{step-12:.0f}" rx="4" fill="{col}"/>'
                 f'<text x="{250+wd+14:.0f}" y="{y+26}" fill="#ffb000" font-size="24" font-weight="700">{fmt(v)}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Menlo,Consolas,monospace"><rect width="{w}" height="{h}" fill="#070b12"/>'
            f'<text x="60" y="70" fill="#7d8ba1" font-size="18" letter-spacing="3">REVERSE DCF // MAGNIFICENT 7 // PRICES 2026-12-17</text>'
            f'<text x="60" y="122" fill="#fff" font-size="38" font-weight="700" font-family="Helvetica,Arial,sans-serif">{title}</text>'
            f'<text x="60" y="158" fill="#7d8ba1" font-size="20">{sub}</text>{rows}'
            f'<text x="60" y="{h-30}" fill="#7d8ba1" font-size="16">{note} Built by Ecem Kaplan. Not investment advice.</text></svg>')


rank_items = [(r["ticker"], r["implied_g"]) for r in R]
open(f"{ROOT}/charts/ranking.svg", "w").write(svg_bars("FCF growth needed every year for 10 years", "to justify today's price (WACC 9.5-11%, terminal growth 3%)", rank_items,
                                                          note="Amazon on normalised FY2024 FCF."))
vs_items = [("CSCO 2000", C["implied_g"], "#ffb000"), ("CSCO 2000-10 actual", C["actual_cagr"], "#2ee6a6")] + [(r["ticker"], r["implied_g"]) for r in R]
open(f"{ROOT}/charts/vs2000.svg", "w").write(svg_bars("2000 vs 2026: which is more stretched?", "implied 10-year FCF CAGR; Cisco's green bar is what it actually delivered", vs_items,
                                                       h=760, note="Cisco = March 2000 peak."))


def svg_backtest(w=1000, h=420):
    b = [x for x in BT if "implied_g" in x]; mx = max(max(x["implied_g"], x["delivered_g"]) for x in b)
    s = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Menlo,Consolas,monospace" font-size="14"><rect width="{w}" height="{h}" fill="#070b12"/>'
    for i, x in enumerate(b):
        y = 30 + i * 62
        for k, (v, c) in enumerate([(x["implied_g"], "#ff4d5e"), (x["delivered_g"], "#2ee6a6")]):
            wd = max(3, max(v, 0) / mx * 600)
            s += f'<rect x="120" y="{y+k*22}" width="{wd:.0f}" height="18" rx="3" fill="{c}"/><text x="{128+wd:.0f}" y="{y+k*22+14}" fill="{c}">{v*100:.1f}%</text>'
        s += f'<text x="10" y="{y+24}" fill="#d7e0ee" font-weight="700">{x["ticker"]}</text>'
    s += f'<text x="120" y="{h-8}" fill="#ff4d5e">implied by Dec 2015 price</text><text x="360" y="{h-8}" fill="#2ee6a6">FCF CAGR delivered over next 10y</text></svg>'
    return s


open(f"{ROOT}/charts/backtest.svg", "w").write(svg_backtest())

# ---------------------------------------------------------------- carousel.html
def bars_html(items, rate=False):
    out = ""
    for it in items:
        lab, v = it[0], it[1]; col = it[2] if len(it) > 2 else color(v); w = max(3, v / 0.58 * 100)
        out += (f'<div class="b"><span class="bt">{lab}</span><div class="bt2"><div style="width:{w:.0f}%;background:{col}"></div></div><span class="bv">{v*100:.0f}%</span></div>')
    return out


def _conv(r): return "neg" if r["ttm_fcf"] < 0 else f"{r['fcf_conv']*100:.0f}%"
tab_capex = "".join(f"<tr><td>{r['ticker']}{'*' if r['ticker']=='AMZN' else ''}</td><td>{r['capex_rev']*100:.0f}%</td><td>{r['capex_ocf']*100:.0f}%</td>"
                    f"<td>{_conv(r)}</td><td>{r['req_rev_pct']*100:.0f}%</td></tr>" for r in R)
tab_vs = "".join(f'<tr><td>{n}</td><td>{y}</td><td>{g}</td><td>{b}</td></tr>' for n, y, g, b in
                 [("Cisco 2000", pc(C["fcf_yield"], 1), pc(C["implied_g"]), f'{C["bubble"]["index"]:.0f}')] +
                 [(r["ticker"], pc(r["fcf_yield"], 1), pc(r["implied_g"]), f'{r["bubble"]["index"]:.0f}') for r in R])
btg = [x for x in BT if "implied_g" in x]
CSS = """@page{size:1080px 1350px;margin:0}*{box-sizing:border-box}body{margin:0;font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;color:#fff}
.slide{width:1080px;height:1350px;padding:96px 100px;position:relative;page-break-after:always;overflow:hidden;background:#070b12}
.slide::after{content:attr(data-n);position:absolute;bottom:56px;right:100px;font-size:22px;color:#7d8ba1}
.tag{font-size:22px;letter-spacing:.18em;font-weight:700;color:#ffb000;margin-bottom:36px}
h1{font-size:84px;line-height:1.05;margin:0 0 40px;letter-spacing:-.025em}h2{font-size:60px;line-height:1.08;margin:0 0 44px;letter-spacing:-.02em}
.g{color:#ffb000}.r{color:#ff4d5e}.gr{color:#2ee6a6}.lead{font-size:33px;line-height:1.4;color:#b8c4d6;margin:0 0 34px}.note{font-size:23px;line-height:1.45;color:#7d8ba1;margin-top:30px}
.foot{position:absolute;bottom:56px;left:100px;font-size:24px;color:#ffb000;font-weight:700}
.huge{font-size:220px;font-weight:800;letter-spacing:-.05em;color:#ffb000;line-height:1;margin:24px 0 10px}
.kp{display:flex;gap:22px;margin-top:34px}.kp div{flex:1;border:2px solid #1c2738;border-radius:18px;padding:28px 22px;background:#0d1420}
.kp b{display:block;font-size:50px}.kp span{font-size:22px;color:#7d8ba1}
.b{display:flex;align-items:center;gap:20px;margin:16px 0}.bt{width:230px;font-size:30px;font-weight:700;font-family:Menlo,monospace}
.bt2{flex:1;height:50px;background:#0d1420;border-radius:6px}.bt2 div{height:100%;border-radius:6px}.bv{width:100px;text-align:right;font-size:34px;font-weight:700;color:#ffb000;font-family:Menlo,monospace}
table{width:100%;border-collapse:collapse;font-size:30px;font-family:Menlo,monospace}th{color:#7d8ba1;font-size:21px;text-align:left;padding:10px 6px;letter-spacing:.08em}
td{padding:15px 6px;border-bottom:2px solid #1c2738}tr td:first-child{font-weight:700;color:#ffb000}
.q{font-size:38px;font-weight:700;border-left:8px solid #ffb000;padding-left:28px;margin-top:36px;line-height:1.25}
.eq{font-family:Menlo,monospace;font-size:29px;background:#0d1420;border:2px solid #1c2738;border-radius:14px;padding:28px;line-height:1.6;color:#d7e0ee}
ul{font-size:31px;line-height:1.5;padding-left:34px;color:#d7e0ee}li{margin-bottom:14px}
.sig{position:absolute;bottom:120px;left:100px;font-size:38px;font-weight:700}.sig span{display:block;font-size:24px;font-weight:400;color:#7d8ba1}"""
S = [
 f"""<div class='tag'>THE AI BUBBLE TEST</div><h1>Cisco, March 2000: the price needed <span class='g'>{pc(C['implied_g'])}</span> FCF growth for 10 years.<br>It delivered <span class='gr'>{pc(C['actual_cagr'])}</span>.</h1>
 <p class='lead'>I ran the same reverse DCF on today's Magnificent 7, worth ${tot_cap:.1f}tn together.</p><div class='foot'>Swipe →</div>""",
 f"""<div class='tag'>CISCO, 2000</div><h2>The world's most valuable company</h2>
 <div class='kp'><div><b>${C['inputs']['market_cap_bn']:.0f}bn</b><span>market cap, intraday peak 27 Mar 2000</span></div><div><b>{pc(C['fcf_yield'],1)}</b><span>FCF yield</span></div></div>
 <div class='kp'><div><b class='r'>{C['fcf_mult']:.1f}x</b><span>FCF growth the price needed</span></div><div><b class='gr'>{C['actual_mult']:.1f}x</b><span>FCF growth Cisco delivered (FY2000-10)</span></div></div>
 <p class='note'>Cisco's FCF went from ${C['base_fcf']:.1f}bn to ~${C['actual_fy2010_fcf']:.1f}bn. Sales grew {pc(C['rev_cagr'],1)} a year. A good company, a price that needed a different one.</p>""",
 f"""<div class='tag'>METHOD</div><h2>Work the DCF <span class='g'>backwards</span></h2>
 <div class='eq'>EV = market cap - net cash<br>EV = PV(FCF, yrs 1-10) + PV(terminal)<br>FCF(t) = FCF(0) × (1+g)^t<br>Solve for g.</div>
 <ul style='margin-top:36px'><li>Last-12-month FCF from SEC filings</li><li>CAPM discount rate, 9.5-11%</li><li>Terminal growth 3%</li><li>Solved live in Excel and on the site</li></ul><div class='note'>Prices 17 Dec 2026. Every source and (unverified) in the repo.</div>""",
 f"""<div class='tag'>THE RANKING</div><h2>FCF growth needed <span class='g'>every year</span> for 10 years</h2>{bars_html([(r['ticker'], r['implied_g']) for r in R])}
 <div class='note'>Base rate: {br(tsla['base_rate_mega'])} of companies with sales above $25bn have ever sustained 45%+ real growth for 10 years (Credit Suisse, 1950-2015). Sales, not FCF. Amazon on normalised FY2024 FCF.</div>""",
 f"""<div class='tag'>TESLA</div><div class='huge'>{pc(tsla['implied_g'])}</div><h2>a year, for ten years</h2>
 <p class='lead'>FCF from <span class='g'>${tsla['base_fcf']:.1f}bn</span> to <span class='g'>${tsla['fcf_year10']:.0f}bn</span>: {tsla['fcf_mult']:.0f}x.<br>The biggest FCF of the seven today is Nvidia's: ${big['fcf']:.0f}bn.</p>
 <div class='q'>Year-10 Tesla FCF: {tsla['fcf_year10']/big['fcf']:.1f}x Nvidia's today. Base rate for 45%+ real growth over 10 years at this size: {br(tsla['base_rate_mega'])}.</div>""",
 f"""<div class='tag'>2000 vs 2026</div><h2>Which is more <span class='g'>stretched</span>?</h2>
 <table><tr><th></th><th>FCF YIELD</th><th>IMPLIED G</th><th>BUBBLE IDX</th></tr>{tab_vs}</table>
 <div class='note'>Nvidia is not Cisco 2000: it needs {pc(nvda['implied_g'])}, Cisco needed {pc(C['implied_g'])}. Tesla and Alphabet need more. Bubble index (0-100): implied growth vs base rate, FCF yield, capex/OCF, EV/FCF. Method in the repo.</div>""",
 f"""<div class='tag'>THE CAPEX TRAP</div><h2>The cash isn't there <span class='g'>yet</span></h2>
 <table><tr><th>TICKER</th><th>CAPEX/REV</th><th>CAPEX/OCF</th><th>FCF/OCF</th><th>NEW REV*</th></tr>{tab_capex}</table>
 <div class='note'>Alphabet: operating cash flow $179.6bn less capex $159.8bn = $19.8bn of FCF. Q3 FCF was -$9.1bn. *New annual revenue each year's capex must generate to earn its cost of capital (6-year life), as % of revenue today. Amazon: normalised base.</div>""",
 f"""<div class='tag'>SO WHAT?</div><h2>Expectations are not <span class='g'>destiny</span></h2>
 <ul><li>Backtest, Dec 2015 prices: the market priced Apple for {pc(next(x for x in btg if x['ticker']=='AAPL')['implied_g'],0)} a year and Nvidia for {pc(next(x for x in btg if x['ticker']=='NVDA')['implied_g'],0)}. They delivered {pc(next(x for x in btg if x['ticker']=='AAPL')['delivered_g'],1)} and {pc(next(x for x in btg if x['ticker']=='NVDA')['delivered_g'],0)}.</li>
 <li>Priced for perfection is not the same as wrong. It means little room for a miss.</li><li>Tesla take-private at 6x leverage: a ${LB['equity']/1000:.1f}tn equity cheque, interest above its FCF.</li></ul>
 <div class='sig'>Ecem Kaplan<span>Model, Excel, research note: github.com/ecem-kaplan/ai-bubble-reverse-dcf · Educational, not investment advice</span></div>""",
]
html = "<!doctype html><html><head><meta charset='utf-8'><style>" + CSS + "</style></head><body>" + "".join(
    f"<section class='slide' data-n='{i+1}/{len(S)}'>{s}</section>" for i, s in enumerate(S)) + """
<script>const p=new URLSearchParams(location.search).get('s');if(p){document.querySelectorAll('.slide').forEach((e,i)=>{if(i+1!=p)e.remove()})}</script></body></html>"""
open(f"{ROOT}/carousel.html", "w").write(html)

# ---------------------------------------------------------------- Research note (HTML -> PDF)
def trow(cells, th=False):
    t = "th" if th else "td"; return "<tr>" + "".join(f"<{t}>{c}</{t}>" for c in cells) + "</tr>"


rk = "".join(trow([r["rank"], r["company"], f"{r['mkt_cap']:,.0f}", f"{r['base_fcf']:.1f}", pc(r["fcf_yield"], 1), pc(r["wacc"], 1), f"<b>{pc(r['implied_g'],1)}</b>",
                    f"{r['fcf_mult']:.1f}x", f"{r['fcf_year10']:.0f}", br(r["base_rate_mega"]), f"{r['bubble']['index']:.0f}"]) for r in R)


def comp_card(r):
    s = r["scen"]; mcp = r["mc"]["prob"]
    return (f"<div class='card'><h3>{r['company']} ({r['ticker']})</h3><table class='m'>"
            + trow(["Market cap", f"${r['mkt_cap']:,.0f}bn", "Base FCF", f"${r['base_fcf']:.1f}bn" + ("*" if r["ticker"] == "AMZN" else "")])
            + trow(["EV", f"${r['ev']:,.0f}bn", "FCF yield", pc(r["fcf_yield"], 2)])
            + trow(["WACC", pc(r["wacc"], 1), "Implied FCF CAGR", f"<b>{pc(r['implied_g'],1)}</b>"])
            + trow(["Bull / Bear", f"{pc(s['bull'],0)} / {pc(s['bear'],0)}", "FCF multiple, yr 10", f"{r['fcf_mult']:.1f}x (${r['fcf_year10']:.0f}bn)"])
            + trow(["Base rate (&gt;$25bn)", br(r["base_rate_mega"]), "Monte Carlo P(justified)", f"{mcp*100:.1f}%"])
            + trow(["Capex / OCF", pc(r["capex_ocf"], 0), "FCF / OCF", "neg" if r["ttm_fcf"] < 0 else pc(r["fcf_conv"], 0)])
            + trow(["CAP at 15% growth", ">60 yrs" if r["cap15"] >= 59.9 else f"{r['cap15']:.1f} yrs", "Bubble index", f"{r['bubble']['index']:.0f}/100"])
            + "</table></div>")


bt_rows = "".join(trow([x["company"], f"{x['mktcap']:,.0f}", f"{x['base_fcf']:.2f}", f"{x['end_fcf']:.1f}",
                        pc(x["implied_g"], 1) if "implied_g" in x else "n/a", pc(x["delivered_g"], 1) if "implied_g" in x else "n/a"]) for x in BT)
sens_t = lambda t: "<table class='m'>" + trow(["WACC \\ g"] + [pc(g, 1) for g in res["sens_tgs"]], True) + "".join(
    trow([pc(by[t]["wacc"] + dw, 1)] + [pc(v, 1) for v in row]) for dw, row in zip(res["sens_waccs"], res["sens"][t])) + "</table>"
cx_rows = "".join(trow([r["ticker"], f"{r['revenue']:.0f}", f"{r['capex']:.0f}", pc(r["capex_rev"], 0), pc(r["capex_ocf"], 0), "neg" if r["ttm_fcf"] < 0 else pc(r["fcf_conv"], 0),
                        f"${r['req_rev']:.0f}bn", pc(r["req_rev_pct"], 0)]) for r in R)
bi_rows = "".join([trow([r["ticker"], f"{r['bubble']['rarity']:.0f}", f"{r['bubble']['yield_score']:.0f}", f"{r['bubble']['capex_score']:.0f}", f"{r['bubble']['pfcf_score']:.0f}", f"<b>{r['bubble']['index']:.0f}</b>"]) for r in R]
                  + [trow(["CSCO 2000", f"{C['bubble']['rarity']:.0f}", f"{C['bubble']['yield_score']:.0f}", f"{C['bubble']['capex_score']:.0f}", f"{C['bubble']['pfcf_score']:.0f}", f"<b>{C['bubble']['index']:.0f}</b>"])])
mc_rows = "".join(trow([r["ticker"], pc(r["implied_g"], 0), br(r["base_rate_mega"]), f"{r['mc']['prob']*100:.1f}%", f"{r['mc']['p50']:.2f}x"]) for r in R)
lbs = LB["scenarios"]
NOTE_CSS = """@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;font:10.5pt/1.45 Georgia,'Times New Roman',serif;color:#1a1f2b}
.page{width:210mm;height:297mm;padding:16mm 16mm 14mm;position:relative;page-break-after:always;overflow:hidden}
.hdr{display:flex;justify-content:space-between;font:7.5pt Helvetica,Arial,sans-serif;letter-spacing:.12em;color:#6b7280;border-bottom:1.5pt solid #0B1F3A;padding-bottom:4pt;margin-bottom:10pt}
.ftr{position:absolute;bottom:8mm;left:16mm;right:16mm;font:7pt Helvetica,Arial,sans-serif;color:#6b7280;display:flex;justify-content:space-between;border-top:.5pt solid #cbd5e1;padding-top:3pt}
h1{font:700 27pt/1.1 Helvetica,Arial,sans-serif;color:#0B1F3A;margin:0 0 6pt}h2{font:700 15pt Helvetica,Arial,sans-serif;color:#0B1F3A;margin:0 0 6pt;border-left:4pt solid #C9A227;padding-left:7pt}
h3{font:700 10.5pt Helvetica,Arial,sans-serif;color:#0B1F3A;margin:0 0 4pt}p{margin:0 0 6pt}
.cover{background:#0B1F3A;color:#fff;padding:0}.cover .band{padding:28mm 18mm 0}.cover h1{color:#fff;font-size:34pt}.cover .tag{font:8pt Helvetica;letter-spacing:.22em;color:#C9A227}
.cover .sub{font:13pt Georgia;color:#cbd5e1;margin:8pt 0 20pt}.cover .by{position:absolute;bottom:26mm;left:18mm;font:10pt Helvetica;color:#cbd5e1}.cover .by b{color:#fff;font-size:12pt}
.kbox{display:flex;gap:6mm;margin:14mm 0 0}.kbox div{flex:1;border:.8pt solid #3b4f6e;padding:6mm 5mm}.kbox b{display:block;font:700 22pt Helvetica;color:#C9A227}.kbox span{font:8pt Helvetica;color:#cbd5e1}
table{width:100%;border-collapse:collapse;font:8pt Helvetica,Arial,sans-serif;margin:4pt 0 8pt}th{background:#0B1F3A;color:#fff;padding:3pt 4pt;text-align:right;font-weight:600}td{padding:2.5pt 4pt;text-align:right;border-bottom:.5pt solid #d6dbe4}
th:first-child,td:first-child{text-align:left}table.m td:nth-child(odd){text-align:left;color:#475569}table.m td:nth-child(even){text-align:right}
.cols{display:flex;gap:7mm}.cols>div{flex:1}.card{border:.6pt solid #cbd5e1;padding:5pt 7pt;margin-bottom:6pt}.small{font:7.5pt Helvetica;color:#6b7280}
.callout{background:#f4f1e6;border-left:3pt solid #C9A227;padding:6pt 9pt;margin:6pt 0;font-size:10pt}.eq{font:9pt Menlo,monospace;background:#f1f5f9;padding:6pt 8pt;margin:4pt 0 8pt}
img,svg{max-width:100%}.chart{background:#070b12;padding:4pt;margin:4pt 0}ul{margin:2pt 0 6pt 14pt;padding:0}li{margin-bottom:2pt}"""
HD = lambda n: f"<div class='hdr'><span>THE AI BUBBLE TEST · REVERSE DCF OF THE MAGNIFICENT 7</span><span>ECEM KAPLAN · {res['generated']}</span></div>"
FT = lambda n: f"<div class='ftr'><span>Educational research note. Not investment advice. Sources and (unverified) flags in the appendix.</span><span>{n}</span></div>"
pages = [
 f"""<div class='page cover'><div class='band'><div class='tag'>EQUITY STRATEGY · VALUATION · TECHNOLOGY</div><h1>The AI Bubble Test</h1>
 <div class='sub'>What is the market pricing in for the Magnificent 7?</div>
 <div class='kbox'><div><b>{pc(tsla['implied_g'])}</b><span>annual FCF growth Tesla's price needs for 10 years</span></div><div><b>{pc(C['implied_g'])} → {pc(C['actual_cagr'])}</b><span>Cisco 2000: needed vs delivered</span></div><div><b>${tot_cap:.1f}tn</b><span>combined market cap, 17 Dec 2026</span></div></div>
 <p style='margin-top:14mm;color:#cbd5e1;font-size:10.5pt'>A reverse DCF, Monte Carlo against historical base rates, a 2015 backtest and a composite bubble index. Built from SEC filings and public data. All inputs and assumptions are disclosed.</p></div>
 <div class='by'>Prepared by <b>Ecem Kaplan</b><br>BSc Management with Finance, Warwick Business School · {res['generated']}<br>Educational project. No bank affiliation. Not investment advice.</div></div>""",
 f"""<div class='page'>{HD(2)}<h2>Investment summary: priced for perfection, ranked</h2>
 <div class='callout'><b>Headline.</b> Tesla's price needs free cash flow to grow {pc(tsla['implied_g'])} a year for ten years, from ${tsla['base_fcf']:.1f}bn to ${tsla['fcf_year10']:.0f}bn: {tsla['fcf_year10']/big['fcf']:.1f}x the largest FCF in the group today (Nvidia, ${big['fcf']:.0f}bn). Credit Suisse's base-rate study finds {br(tsla['base_rate_mega'])} of companies with sales above $25bn sustained 45%+ real sales growth over any 10-year window (1950-2015).</div>
 <ul><li><b>Cisco precedent.</b> In March 2000 Cisco's price needed {pc(C['implied_g'])} FCF growth a year. It delivered {pc(C['actual_cagr'])} over FY2000-10.</li>
 <li><b>Nvidia is not Cisco 2000.</b> It needs {pc(nvda['implied_g'])}, the least of the seven, with a {pc(nvda['fcf_yield'],1)} FCF yield; Tesla ({pc(tsla['implied_g'])}) and Alphabet ({pc(goog['implied_g'])}) need more than Cisco did.</li>
 <li><b>The AI capex squeeze.</b> Alphabet spent ${goog['capex']:.0f}bn of ${goog['ocf']:.0f}bn operating cash flow on capex, leaving ${goog['ttm_fcf']:.1f}bn of FCF; Amazon's trailing FCF is negative (-$42.4bn).</li>
 <li><b>Combined.</b> ${tot_f0:.0f}bn of base FCF would need to reach ${tot_f10/1000:.1f}tn by year 10 ({tot_f10/tot_f0:.1f}x) to justify ${tot_cap:.1f}tn.</li>
 <li><b>Expectations are not destiny.</b> In 2015 the market priced Apple for a decline and Nvidia for ~4% growth; both beat it. Priced for perfection means little room for a miss, not that a miss will come.</li></ul>
 <table>{trow(['#','Company','Mkt cap $bn','Base FCF $bn','FCF yield','WACC','Implied FCF CAGR','FCF x (10y)','Yr-10 FCF $bn','Base rate','Bubble idx'],True)}{rk}</table>
 <div class='chart'>{open(f'{ROOT}/charts/ranking.svg').read()}</div><p class='small'>Base FCF = trailing 12 months to Sep/Oct 2026 (SEC XBRL), except Amazon (normalised FY2024, TTM negative) (unverified). Base rate = % of observations with ≥ the implied real 10-year sales growth, sales &gt; $25bn.</p>{FT(2)}</div>""",
 f"""<div class='page'>{HD(3)}<h2>Method and data</h2><p>A reverse DCF takes the price as given and solves for the cash-flow path that justifies it. Enterprise value is market capitalisation minus net cash. Free cash flow then grows at a constant rate g for ten years and at terminal growth thereafter; g is found by bisection so that model EV equals market EV.</p>
 <div class='eq'>EV = Σ(t=1..10) F0·(1+g)^t / (1+w)^t  +  F0·(1+g)^10·(1+tg) / (w−tg) / (1+w)^10</div>
 <table>{trow(['Assumption','Value','Source / note'],True)}{trow(['Risk-free rate',pc(A['risk_free'],2),'US 10Y, ~14 Dec 2026 (unverified: 17 Dec close]'])}{trow(['Equity risk premium',pc(A['erp'],1),'Analyst convention'])}{trow(['Beta','Blume-adjusted (0.67 raw + 0.33)','Raw 5Y betas from stockanalysis.com'])}{trow(['WACC','CAPM, clamped to 8-11%','Debt ≤ ~10% of capital for all seven'])}{trow(['Terminal growth',pc(A['terminal_g'],1),'Brief: 2.5-3%; sensitivity 2-4%'])}{trow(['Explicit period','10 years','Constant growth'])}{trow(['Scenarios','Bull/Bear: WACC ∓1pt, g 3.5%/2.5%',''])}</table>
 <h3>Data</h3><ul><li>Prices and shares: stockanalysis.com, 17 Dec 2026 close, cross-checked at companiesmarketcap.com.</li><li>FCF (operating cash flow less capex), trailing 12 months: SEC EDGAR XBRL companyfacts. NVDA $148.72bn, MSFT $59.96bn, AAPL $136.06bn, GOOGL $19.75bn, META $28.65bn, TSLA $3.30bn: aggregator figures match the filings.</li><li>Amazon: company-reported TTM FCF -$42.4bn (Q3 2026 release); model uses a normalised FY2024 base of $38.2bn (unverified).</li><li>Net cash: aggregator basis; its "total debt" includes lease liabilities (e.g. Microsoft $133.9bn vs $35.5bn financial debt in XBRL) (unverified).</li><li>Base rates: Mauboussin &amp; Callahan, <i>The Base Rate Book</i>, Credit Suisse, 26 Sep 2016, Exhibit 4.</li></ul>
 <h3>Robustness</h3><p>With a flat 9% WACC the ranking is unchanged (Tesla 48%, Alphabet 34%, Amazon 23%, Meta 20%, Microsoft 18%, Apple 12%, Nvidia 6%). Across WACC ±2pts and terminal growth 2-4%, Tesla needs between 45% and 61%.</p>{FT(3)}</div>""",
 f"""<div class='page'>{HD(4)}<h2>Base rates and Monte Carlo</h2><p>How often has any large company sustained this kind of growth? Credit Suisse HOLT data on the top 1,000 global companies by market cap, 1950-2015, deflated to 2015 dollars, shows that for companies already above $25bn of sales only 7.3% sustained 10%+ real sales growth for ten years, 1.5% sustained 15%+ and 0.2% sustained 20%+; none sustained 25%+. This is sales growth: margin expansion lets FCF outgrow sales, which is why the model also allows an uplift.</p>
 <p><b>Monte Carlo.</b> We draw a 10-year real growth rate from that distribution (20,000 draws, uniform within each 5-point bin), add 2.5% inflation, value the FCF path with the same DCF and count the draws where value ≥ today's EV.</p>
 <table>{trow(['Company','Implied CAGR','Base rate (&gt;$25bn)','P(value ≥ price)','Median value / EV'],True)}{mc_rows}</table>
 <div class='callout'>Read-across: only Nvidia (16%), and to a lesser extent Apple (6%), clear the bar in more than a handful of draws. The result is a statement about history's distribution for the size and growth class, not a forecast.</div>
 <p class='small'>Limits: sales ≠ FCF; the sample includes survivorship bias for 10-year windows; the distribution is for all sectors; nothing here accounts for the possibility that AI is a genuine discontinuity.</p>{FT(4)}</div>""",
 f"""<div class='page'>{HD(5)}<h2>Company pages (1 of 2)</h2>{comp_card(tsla)}{comp_card(goog)}{comp_card(amzn)}<p class='small'>*Amazon base FCF is normalised (FY2024) because TTM FCF is negative. Bull/Bear = implied CAGR under WACC −/+1pt with terminal growth 3.5%/2.5%. CAP = years of 15% FCF growth, followed by fade to terminal growth, that justify today's EV.</p>{FT(5)}</div>""",
 f"""<div class='page'>{HD(6)}<h2>Company pages (2 of 2)</h2><div class='cols'><div>{comp_card(by['META'])}{comp_card(by['MSFT'])}</div><div>{comp_card(by['AAPL'])}{comp_card(nvda)}</div></div>
 <h3>Sensitivity: implied FCF CAGR, WACC (rows) × terminal growth (columns)</h3><div class='cols'><div><p class='small'>Tesla</p>{sens_t('TSLA')}</div><div><p class='small'>Nvidia</p>{sens_t('NVDA')}</div></div>{FT(6)}</div>""",
 f"""<div class='page'>{HD(7)}<h2>The Cisco case: March 2000</h2><p>On 27 March 2000 Cisco became the world's most valuable company (about ${C['inputs']['market_cap_bn']:.0f}bn). With ${C['base_fcf']:.1f}bn of FY2000 free cash flow and ${C['inputs']['net_cash_bn']:.1f}bn of net cash, the same reverse DCF says the price needed <b>{pc(C['implied_g'],1)}</b> a year for ten years: {C['fcf_mult']:.1f}x, or ~${C['fcf_year10']:.0f}bn of FCF by 2010. Cisco delivered ${C['actual_fy2010_fcf']:.1f}bn ({pc(C['actual_cagr'],1)} a year, {C['actual_mult']:.1f}x), while sales grew {pc(C['rev_cagr'],1)} a year. In FY2010 Cisco repurchased shares at an average of $24.02, {abs(C['price_fell_pct'])*100:.0f}% below the $82 intraday peak.</p>
 <div class='chart'>{open(f'{ROOT}/charts/vs2000.svg').read()}</div>
 <table>{trow(['','FCF yield','Implied FCF CAGR','CAP at 15% (yrs)','Bubble index'],True)}{trow(['Cisco, Mar 2000',pc(C['fcf_yield'],2),pc(C['implied_g'],1),f"{C['cap15']:.1f}",f"{C['bubble']['index']:.0f}"])}{''.join(trow([r['ticker'],pc(r['fcf_yield'],2),pc(r['implied_g'],1),'>60' if r['cap15']>=59.9 else f"{r['cap15']:.1f}",f"{r['bubble']['index']:.0f}"]) for r in R)}</table>
 <div class='callout'>Is today's Nvidia Cisco 2000? On these numbers, no: it needs a third of the growth and pays a five-times-higher FCF yield. Tesla and Alphabet look more stretched than Cisco did. The honest caveat: Alphabet's FCF is depressed by capex, so its required growth starts from a temporarily low base.</div>
 <p class='small'>Cisco inputs: market cap per Cisco heritage (peak value differs by source), cash from the April 2000 10-Q, FY2000 cash flow from the 10-K (not independently verified), FY2010 capex rounded (unverified). WACC capped at 11% as for the Mag 7. A wider dotcom basket (Intel, Oracle, Microsoft, Qualcomm) is not included: 2000 market caps and cash flows could not be sourced reliably (unverified).</p>{FT(7)}</div>""",
 f"""<div class='page'>{HD(8)}<h2>Backtest: did the market get it right in 2015?</h2><p>The same reverse DCF applied to December 2015 market caps (flat 9% WACC, EV ≈ market cap), compared with the FCF growth the companies delivered over the following ten years. It tests how the method reads expectations; it does not prove market efficiency or predict the next decade.</p>
 <div class='chart'>{open(f'{ROOT}/charts/backtest.svg').read()}</div>
 <table>{trow(['Company','Mkt cap Dec 2015 $bn','Base FCF $bn','FCF 10y later $bn','Implied CAGR','Delivered CAGR'],True)}{bt_rows}</table>
 <p>In five of six cases delivered growth beat what the 2015 price implied. Amazon is the exception, because its FY2025 FCF was compressed by capex. Tesla is excluded (negative base FCF). The lesson cuts both ways: low implied growth was not a guarantee of poor returns, and high implied growth is not a verdict.</p>
 <p class='small'>Data: SEC XBRL for FCF; stockanalysis.com for year-end 2015 market caps. Nvidia FY2016 capex (~$0.2bn) is not in XBRL (unverified); Microsoft base is FY2016, a six-month look-ahead (unverified); capex tags exclude finance leases.</p>{FT(8)}</div>""",
 f"""<div class='page'>{HD(9)}<h2>AI capex lens, bubble index and a Tesla take-private</h2>
 <h3>How much of the spend has to come back as revenue?</h3><table>{trow(['Co.','Revenue $bn','Capex $bn','Capex/rev','Capex/OCF','FCF/OCF','New rev needed','% of rev'],True)}{cx_rows}</table>
 <p class='small'>New revenue needed = annual cash a year's capex must earn to return the WACC over a 6-year life (capex ÷ annuity factor) ÷ operating-cash margin. All capex, so an upper bound on AI spend.</p>
 <h3>AI Bubble Index (0-100)</h3><table>{trow(['','Growth rarity (40%)','FCF yield (20%)','Capex/OCF (20%)','EV/FCF (20%)','Index'],True)}{bi_rows}</table>
 <p class='small'>Rarity: log scale between base-rate share of 30% (0) and 0.1% (100). Yield: 5%+ scores 0, 0% scores 100. Capex/OCF: 100%+ scores 100. EV/FCF: 10x scores 0, 500x scores 100. FCF yield and EV/FCF are mirror images, so cash-flow cheapness carries 40% in total.</p>
 <h3>Tesla take-private: {pc(LB['equity_pct_ev'],0)} equity, and interest above FCF</h3><p>At 6x TTM EBITDA (${LB['inputs']['ebitda_ttm_bn']:.1f}bn) a sponsor could raise about ${LB['debt']:.0f}bn of debt against an EV of ${LB['ev']:,.0f}bn. The equity cheque would be ~${LB['equity']/1000:.2f}tn, {LB['x_largest']:.0f}x the largest LBO on record (EA, ~$55bn EV), and the new interest (${LB['interest']:.1f}bn at 8%) would exceed Tesla's TTM FCF (${LB['fcf']:.1f}bn): cover {LB['fcf_cover']:.2f}x. With a constant EV/FCF multiple a 5-year IRR of {pc(lbs[0]['irr'],0)} needs {pc(lbs[0]['fcf_growth'],0)} FCF growth; to reach a 20% hurdle FCF must grow {pc(LB['growth_for_hurdle'],0)} a year.</p>{FT(9)}</div>""",
 f"""<div class='page'>{HD(10)}<h2>Risks, limitations and appendix</h2>
 <ul><li>Constant growth for ten years is a simplification: real FCF is lumpy and growth can fade. The point is the order of magnitude.</li><li>Trailing FCF is a weak base when capex is surging; it penalises Alphabet, Amazon, Meta and Tesla relative to mid-cycle cash flow.</li><li>Base rates are for sales, over 1950-2015, for a survivorship-biased sample, and do not rule out a genuine discontinuity from AI.</li><li>No stock-based compensation adjustment, no buyback or dilution effects, no segment view (AWS, Azure, Waymo, optionality).</li><li>Net cash is on an aggregator basis (leases included in debt).</li><li>The bubble index weights are judgement calls; change them in the workbook.</li></ul>
 <h3>Open items (unverified)</h3><ul><li>Amazon normalised base FCF $38.2bn (FY2024 company-reported, not independently verified; SEC gross-capex basis gives $32.9bn).</li><li>Alphabet share price differs by source (279.92 vs 275.29); Alphabet IR release not opened (page returned HTTP 429) but TTM FCF matches SEC XBRL.</li><li>17 Dec 10Y Treasury close (14 Dec 4.85% used).</li><li>Cisco: peak market cap by source; FY2000 cash flow read from filing snippet; FY2010 capex rounded; 2000 risk-free and beta assumed.</li><li>Dotcom basket other than Cisco not built; Stooq price feed blocked for scripts.</li><li>Nvidia FY2016 capex; Microsoft FY2016 base year in the backtest.</li><li>Tesla EBITDA definition; largest-LBO benchmark (EA ~$55bn, 2025).</li></ul>
 <h3>Files</h3><p class='small'>{GH} · Live model: {LIVE} · Excel workbook with live formulas and in-sheet bisection solver, Python model, tests, and a weekly refresh workflow.</p>
 <div class='callout'>This note is an educational project by a student, built from public information. It is not a recommendation to buy, sell or hold any security. No financial institution is affiliated with it.</div>{FT(10)}</div>""",
]
open(f"{ROOT}/Research_Note.html", "w").write("<!doctype html><html><head><meta charset='utf-8'><title>The AI Bubble Test: research note</title><style>" + NOTE_CSS + "</style></head><body>" + "".join(pages) + "</body></html>")
print("built index.html, carousel.html (%d slides), Research_Note.html (%d pages), charts/*.svg" % (len(S), len(pages)))

if "--render" in sys.argv:
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    base = ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-sandbox"]
    def run(*a):
        try:
            subprocess.run([chrome, *base, *a], check=True, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=45)
        except subprocess.TimeoutExpired:
            print("chrome timed out:", a[-1])
    run(f"--print-to-pdf={ROOT}/AI_Bubble_Carousel.pdf", "--no-pdf-header-footer", f"file://{ROOT}/carousel.html")
    run(f"--print-to-pdf={ROOT}/Research_Note.pdf", "--no-pdf-header-footer", f"file://{ROOT}/Research_Note.html")
    for i in range(1, len(S) + 1):
        run("--window-size=1080,1350", f"--screenshot={ROOT}/charts/slide{i}.png", f"file://{ROOT}/carousel.html?s={i}")
    for name, wd, ht in [("ranking", 1200, 675), ("vs2000", 1200, 760), ("backtest", 1000, 420)]:
        w = f"{ROOT}/charts/_r.html"; open(w, "w").write(f"<body style='margin:0'>{open(f'{ROOT}/charts/{name}.svg').read()}</body>")
        run(f"--window-size={wd},{ht}", f"--screenshot={ROOT}/charts/{name}.png", f"file://{w}"); os.remove(w)
    run("--window-size=1280,1500", "--virtual-time-budget=3000", f"--screenshot={ROOT}/charts/site_screenshot.png", f"file://{ROOT}/index.html")
    run("--window-size=420,900", "--virtual-time-budget=3000", f"--screenshot={ROOT}/charts/site_mobile.png", f"file://{ROOT}/index.html")

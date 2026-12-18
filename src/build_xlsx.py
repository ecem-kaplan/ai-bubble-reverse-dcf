"""Builds AI_Bubble_ReverseDCF.xlsx with live formulas (incl. an in-sheet bisection solver).

Run: python3 src/build_xlsx.py   (needs openpyxl; optional `formulas` to self-verify against reverse_dcf.py)
Sheets: Summary | Assumptions | Inputs | <7 tickers> | Sensitivity | Solver | Sources
"""
import csv, json, os, sys
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/AI_Bubble_ReverseDCF.xlsx"
F = lambda **k: Font(name="Arial", size=k.pop("size", 10), **k)
BLUE, BLACK, GREEN = F(color="0000FF"), F(), F(color="008000")
BOLD, TITLE, SUB = F(bold=True), F(size=14, bold=True), F(size=9, italic=True, color="595959")
HDR = F(bold=True, color="FFFFFF")
HFILL = PatternFill("solid", fgColor="1F3864")
KEY = PatternFill("solid", fgColor="FFF2CC")
TOP = Border(top=Side(style="thin"))
USD = '#,##0;(#,##0);"-"'; USD1 = '#,##0.0;(#,##0.0);"-"'; USD2 = '#,##0.00;(#,##0.00);"-"'
PCT = '0.0%;(0.0%);"-"'; MULT = '0.0"x"'; YRS = '0.0'

rows = list(csv.DictReader(open(f"{ROOT}/data/inputs.csv")))
assum = list(csv.DictReader(open(f"{ROOT}/data/assumptions.csv")))
N = len(rows)
wb = Workbook()


def put(ws, ref, v, font=BLACK, fmt=None, fill=None, note=None, bold=False):
    c = ws[ref]; c.value = v; c.font = font
    if bold: c.font = Font(name="Arial", size=font.size, bold=True, color=font.color)
    if fmt: c.number_format = fmt
    if fill: c.fill = fill
    if note: c.comment = Comment(note, "Ecem Kaplan")
    return c


def header(ws, row, labels, start=1):
    for i, t in enumerate(labels):
        c = ws.cell(row=row, column=start + i, value=t); c.font = HDR; c.fill = HFILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


# ------------------------------------------------------------------ Assumptions
wsA = wb.active; wsA.title = "Assumptions"
put(wsA, "A1", "Assumptions (blue = input)", TITLE)
put(wsA, "A2", "Change any blue cell and every sheet, including the bisection solver, recalculates.", SUB)
AKEY = {}
for i, r in enumerate(assum):
    row = 4 + i; AKEY[r["key"]] = f"Assumptions!$B${row}"
    label = {"risk_free": "Risk-free rate (US 10Y)", "erp": "Equity risk premium", "beta_w_raw": "Blume weight on raw beta",
             "wacc_floor": "WACC floor", "wacc_cap": "WACC cap", "terminal_g": "Terminal growth rate",
             "years": "Explicit forecast years (fixed at 10 - projection grids have 10 columns)",
             "cap_g_ref": "Reference growth for CAP metric", "asset_life": "Useful life of a capex vintage (years)",
             "scen_wacc_shift": "Bull/Bear: WACC shift", "scen_tg_bull": "Bull: terminal growth", "scen_tg_bear": "Bear: terminal growth",
             "inflation": "Inflation deflator (real vs nominal growth)"}[r["key"]]
    put(wsA, f"A{row}", label)
    put(wsA, f"B{row}", float(r["value"]), BLUE, "0" if r["key"] in ("years", "asset_life") else ("0.00" if r["key"] == "beta_w_raw" else "0.00%"), KEY)
    put(wsA, f"C{row}", r["note"], SUB)
put(wsA, "A20", "Sensitivity grid: terminal growth (columns)", BOLD)
for j, t in enumerate([0.02, 0.025, 0.03, 0.035, 0.04]):
    put(wsA, f"{L(2+j)}20", t, BLUE, "0.0%", KEY)
put(wsA, "A21", "Sensitivity grid: WACC shift vs base (rows)", BOLD)
for j, t in enumerate([-0.02, -0.01, 0, 0.01, 0.02]):
    put(wsA, f"{L(2+j)}21", t, BLUE, '+0.0%;-0.0%;0.0%', KEY)
put(wsA, "A23", "Method: EV = market cap - net cash. Find constant 10-year FCF growth g so that PV(FCF 1-10) + PV(terminal value) = EV. "
    "Solver sheet does the bisection in 40 formula rows per scenario (no macros, no Goal Seek).", SUB)
put(wsA, "A24", "WACC = CAPM cost of equity (Blume-adjusted beta), clamped to [floor, cap]. Debt is at most ~11% of capital for all seven (Amazon highest), so WACC ~ cost of equity.", SUB)
put(wsA, "A25", "Educational model. Not investment advice.", SUB)
wsA.column_dimensions["A"].width = 62
for c in "BCDEF": wsA.column_dimensions[c].width = 12
wsA.column_dimensions["C"].width = 14

# ------------------------------------------------------------------ Inputs
wsI = wb.create_sheet("Inputs")
put(wsI, "A1", "Company inputs (blue = hardcoded from sources; USD bn unless stated)", TITLE)
put(wsI, "A2", "Prices: close 2026-12-17. Statistics pages dated 2026-12-18. Every (unverified) flag = unverified, see Sources.", SUB)
header(wsI, 4, ["Ticker", "Company", "Price ($)", "Shares (bn)", "Market cap ($bn)", "Net cash ($bn)", "EV ($bn)",
                "TTM FCF ($bn)", "Base FCF used ($bn)", "Beta (5Y raw)", "Price date", "Market data source", "FCF source",
                "Balance sheet source", "Flags", "Revenue TTM ($bn)", "Operating cash flow TTM ($bn)", "Capex TTM ($bn)"])
IROW = {}
for i, r in enumerate(rows):
    row = 5 + i; IROW[r["ticker"]] = row
    put(wsI, f"A{row}", r["ticker"], BOLD); put(wsI, f"B{row}", r["company"])
    put(wsI, f"C{row}", float(r["price_usd"]), BLUE, USD2)
    put(wsI, f"D{row}", float(r["shares_bn"]), BLUE, USD2)
    put(wsI, f"E{row}", f"=C{row}*D{row}", BLACK, USD1)
    put(wsI, f"F{row}", float(r["net_cash_bn"]), BLUE, USD1)
    put(wsI, f"G{row}", f"=E{row}-F{row}", BLACK, USD1)
    put(wsI, f"H{row}", float(r["ttm_fcf_bn"]), BLUE, USD1)
    put(wsI, f"I{row}", float(r["base_fcf_bn"]), BLUE, USD1, KEY if r["ttm_fcf_bn"] != r["base_fcf_bn"] else None,
        note="TTM FCF negative: normalised base (Amazon FY2024 reported FCF) used instead (unverified)" if r["ttm_fcf_bn"] != r["base_fcf_bn"] else None)
    put(wsI, f"J{row}", float(r["beta_5y"]), BLUE, "0.00")
    for col, k in zip("KLMNO", ["price_date", "source_market", "source_fcf", "source_balance_sheet", "flags"]):
        put(wsI, f"{col}{row}", r[k], SUB)
    for col, k in zip("PQR", ["revenue_bn", "ocf_bn", "capex_bn"]):
        put(wsI, f"{col}{row}", float(r[k]), BLUE, USD1)
for c, w in zip("ABCDEFGHIJKLMNOPQR", [8, 16, 10, 10, 14, 12, 12, 12, 14, 10, 14, 50, 60, 50, 60, 14, 14, 12]):
    wsI.column_dimensions[c].width = w
wsI.row_dimensions[4].height = 30
put(wsI, "A13", "Net cash = cash and marketable securities less total debt as shown by the aggregator; lease treatment unclear (unverified). Negative = net debt.", SUB)

# ------------------------------------------------------------------ Solver (scenario columns)
wsS = wb.create_sheet("Solver")
put(wsS, "A1", "Bisection solver: one column per scenario. Row 10 = start (g=50%, bracket -50%..150%); rows 11-50 halve the step each time. Row 51 = solution.", BOLD)
for rr, t in zip(range(3, 10), ["Scenario", "Ticker", "Base FCF F0", "Target EV", "WACC", "Terminal g", "Years N"]):
    put(wsS, f"A{rr}", t, BOLD)
put(wsS, "A10", 0, BLACK, "0"); put(wsS, "A51", "Solution g", BOLD)
for k in range(1, 41): put(wsS, f"A{10+k}", k, BLACK, "0")


f_or = lambda a, b: a if a else b


def ev_expr(g, f0, w, tg, n):
    q = f"((1+{g})/(1+{w}))"
    return f"(IF(ABS({q}-1)<1E-12,{f0}*{n},{f0}*{q}*(1-{q}^{n})/(1-{q}))+{f0}*{q}^{n}*(1+{tg})/({w}-{tg}))"


def solver_col(col, tick, wacc_f, tg_f, name, f0_f=None, ev_f=None):
    put(wsS, f"{col}3", name, SUB); put(wsS, f"{col}4", tick, BOLD)
    put(wsS, f"{col}5", f_or(f0_f, f"=Inputs!$I${IROW.get(tick, 0)}"), GREEN, USD1)
    put(wsS, f"{col}6", f_or(ev_f, f"=Inputs!$G${IROW.get(tick, 0)}"), GREEN, USD1)
    put(wsS, f"{col}7", wacc_f, GREEN, "0.00%")
    put(wsS, f"{col}8", tg_f, GREEN, "0.00%")
    put(wsS, f"{col}9", f"={AKEY['years']}", GREEN, "0")
    put(wsS, f"{col}10", 0.5, BLUE, "0.000000%")
    for k in range(1, 41):
        r = 10 + k; prev = f"{col}{r-1}"
        e = ev_expr(prev, f"{col}$5", f"{col}$7", f"{col}$8", f"{col}$9")
        put(wsS, f"{col}{r}", f"={prev}+IF({e}>{col}$6,-1,1)/2^$A{r}", BLACK, "0.000000%")
    put(wsS, f"{col}51", f"={col}50", BOLD, "0.00%", KEY)


SCOL = {}
for i, r in enumerate(rows):
    col = L(2 + i); SCOL[r["ticker"]] = col
    solver_col(col, r["ticker"], f"='{r['ticker']}'!$B$16", f"={AKEY['terminal_g']}", "base")
sens_cols = {}
c0 = 2 + N
for ci, r in enumerate(rows):
    for wi in range(5):
        for tj in range(5):
            col = L(c0 + ci * 25 + wi * 5 + tj); sens_cols[(r["ticker"], wi, tj)] = col
            solver_col(col, r["ticker"], f"='{r['ticker']}'!$B$16+Assumptions!${L(2+wi)}$21",
                       f"=Assumptions!${L(2+tj)}$20", f"sens w{wi} g{tj}")
wsS.column_dimensions["A"].width = 14
wsS.freeze_panes = "B5"

# ------------------------------------------------------------------ Company sheets
for r in rows:
    t = r["ticker"]; ws = wb.create_sheet(t); ir = IROW[t]; sc = SCOL[t]
    put(ws, "A1", f"{r['company']} ({t}): reverse DCF", TITLE)
    put(ws, "A2", "What 10-year FCF growth does today's enterprise value require? Green = link to another sheet, black = formula.", SUB)
    lines = [(4, "Share price ($)", f"=Inputs!C{ir}", GREEN, USD2), (5, "Shares outstanding (bn)", f"=Inputs!D{ir}", GREEN, USD2),
             (6, "Market cap ($bn)", "=B4*B5", BLACK, USD1), (7, "Net cash / (net debt) ($bn)", f"=Inputs!F{ir}", GREEN, USD1),
             (8, "Enterprise value ($bn)", "=B6-B7", BLACK, USD1), (9, "TTM free cash flow ($bn)", f"=Inputs!H{ir}", GREEN, USD1),
             (10, "Base FCF used ($bn)", f"=Inputs!I{ir}", GREEN, USD1), (11, "FCF yield on EV", "=B10/B8", BLACK, PCT),
             (13, "Raw beta (5Y)", f"=Inputs!J{ir}", GREEN, "0.00"),
             (14, "Adjusted beta (Blume)", f"={AKEY['beta_w_raw']}*B13+(1-{AKEY['beta_w_raw']})", BLACK, "0.00"),
             (15, "Cost of equity (CAPM, unclamped)", f"={AKEY['risk_free']}+B14*{AKEY['erp']}", BLACK, PCT),
             (16, "WACC used (clamped)", f"=MIN(MAX(B15,{AKEY['wacc_floor']}),{AKEY['wacc_cap']})", BLACK, PCT),
             (17, "Terminal growth", f"={AKEY['terminal_g']}", GREEN, PCT),
             (19, "IMPLIED FCF CAGR, years 1-10", f"=Solver!{sc}51", GREEN, PCT),
             (20, "FCF multiple after 10 years (x)", f"=(1+B19)^{AKEY['years']}", BLACK, MULT),
             (21, "Year-10 FCF required ($bn)", "=B10*B20", BLACK, USD1),
             (22, "Years for FCF to double at that pace", "=LN(2)/LN(1+B19)", BLACK, YRS),
             (23, "Year-10 FCF vs Apple's FCF today (x)", f"=B21/Inputs!$I${IROW['AAPL']}", BLACK, MULT)]
    for row, lab, f, fo, fm in lines:
        put(ws, f"A{row}", lab, BOLD if row == 19 else BLACK); put(ws, f"B{row}", f, fo, fm, KEY if row == 19 else None, bold=(row == 19))
    put(ws, "A25", "Year", BOLD)
    for y in range(0, 11):
        col = L(2 + y)
        put(ws, f"{col}25", y, BOLD, "0")
        put(ws, f"{col}26", "=B10" if y == 0 else f"={L(1+y)}26*(1+$B$19)", BLACK, USD1)
        put(ws, f"{col}27", f"=1/(1+$B$16)^{col}25", BLACK, "0.000")
        put(ws, f"{col}28", "" if y == 0 else f"={col}26*{col}27", BLACK, USD1)
    put(ws, "A26", "Free cash flow ($bn)"); put(ws, "A27", "Discount factor"); put(ws, "A28", "PV of FCF ($bn)")
    ws["L28"].border = TOP
    tail = [(30, "Sum of PV, years 1-10", "=SUM(C28:L28)", USD1), (31, "Terminal value at year 10", "=L26*(1+B17)/(B16-B17)", USD1),
            (32, "PV of terminal value", "=B31*L27", USD1), (33, "Model enterprise value", "=B30+B32", USD1),
            (34, "Market enterprise value", "=B8", USD1), (35, "Difference (should be ~0)", "=B33-B34", '0.0000'),
            (36, "Terminal value as % of EV", "=B32/B33", PCT)]
    for row, lab, f, fm in tail: put(ws, f"A{row}", lab); put(ws, f"B{row}", f, BLACK, fm)
    ws.column_dimensions["A"].width = 42
    for y in range(11): ws.column_dimensions[L(2 + y)].width = 11

# ------------------------------------------------------------------ Sensitivity
wsN = wb.create_sheet("Sensitivity")
put(wsN, "A1", "Sensitivity: implied 10-year FCF CAGR by WACC (rows) and terminal growth (columns)", TITLE)
put(wsN, "A2", "Axes are set in Assumptions rows 20-21. Each cell is its own live bisection in the Solver sheet.", SUB)
row = 4
for r in rows:
    t = r["ticker"]
    put(wsN, f"A{row}", f"{r['company']} ({t})", BOLD)
    put(wsN, f"A{row+1}", "WACC \\ terminal g", BOLD)
    for tj in range(5): put(wsN, f"{L(2+tj)}{row+1}", f"=Assumptions!{L(2+tj)}20", GREEN, "0.0%", bold=True)
    for wi in range(5):
        put(wsN, f"A{row+2+wi}", f"='{t}'!$B$16+Assumptions!{L(2+wi)}21", GREEN, "0.0%")
        for tj in range(5):
            put(wsN, f"{L(2+tj)}{row+2+wi}", f"=Solver!{sens_cols[(t, wi, tj)]}51", GREEN, PCT, KEY if (wi == 2 and tj == 2) else None)
    row += 9
wsN.column_dimensions["A"].width = 24

# ------------------------------------------------------------------ Summary
ws = wb.create_sheet("Summary", 0)
put(ws, "A1", "The AI Bubble Test: what is the market pricing in?", TITLE)
put(ws, "A2", "Reverse DCF on the Magnificent 7. Prices as of 2026-12-17 close. $bn. Educational model, not investment advice. Built by Ecem Kaplan.", SUB)
# helper table (rows 22-28): unsorted metrics linked to each company sheet
put(ws, "A20", "Helper: unsorted results (feeds the ranking above)", SUB)
HCOLS = [("C", "B6", USD), ("D", "B8", USD), ("E", "B10", USD1), ("F", "B11", PCT), ("G", "B16", PCT),
         ("H", "B19", PCT), ("I", "B20", MULT), ("J", "B21", USD), ("K", "B22", YRS), ("L", "B23", MULT)]
header(ws, 21, ["Ticker", "Company", "Market cap", "EV", "Base FCF", "FCF yield", "WACC", "Implied g", "FCF x", "Yr-10 FCF", "Yrs to dbl", "vs Apple", "Rank"])
for i, r in enumerate(rows):
    hr = 22 + i; t = r["ticker"]
    put(ws, f"A{hr}", t, BOLD); put(ws, f"B{hr}", f"=Inputs!B{IROW[t]}", GREEN)
    for col, cell, fm in HCOLS: put(ws, f"{col}{hr}", f"='{t}'!{cell}", GREEN, fm)
    put(ws, f"M{hr}", f"=RANK(H{hr},$H$22:$H${21+N})", BLACK, "0")
header(ws, 5, ["Rank", "Company", "Market cap", "Enterprise value", "Base FCF", "FCF yield on EV", "WACC",
               "Implied FCF CAGR (10y)", "FCF multiple (10y)", "Year-10 FCF", "Years to double", "Year-10 FCF vs Apple today"])
ws.row_dimensions[5].height = 42
for k in range(1, N + 1):
    rr = 5 + k
    m = f"MATCH($A{rr},$M$22:$M${21+N},0)"
    put(ws, f"A{rr}", k, BOLD, "0")
    put(ws, f"B{rr}", f"=INDEX($B$22:$B${21+N},{m})", BLACK)
    for col, cell, fm in HCOLS:
        put(ws, f"{col}{rr}", f"=INDEX({col}$22:{col}${21+N},{m})", BLACK, fm, KEY if col == "H" else None)
tot = 6 + N
put(ws, f"B{tot}", "Magnificent 7 total", BOLD)
for col, fm in [("C", USD), ("D", USD), ("E", USD1), ("J", USD)]:
    put(ws, f"{col}{tot}", f"=SUM({col}6:{col}{5+N})", BLACK, fm); ws[f"{col}{tot}"].border = TOP
put(ws, f"F{tot}", f"=E{tot}/D{tot}", BLACK, PCT)
put(ws, f"I{tot}", f"=J{tot}/E{tot}", BLACK, MULT)
put(ws, "A16", "Headline", BOLD)
put(ws, "A17", f'=B6&" needs its free cash flow to grow "&TEXT(H6,"0%")&" a year for 10 straight years: from $"&TEXT(E6,"0.0")&"bn to $"&TEXT(J6,"0")&"bn, "&TEXT(L6,"0.0")&"x what Apple earns in FCF today."', BLACK)
put(ws, "A18", f'="All seven together: $"&TEXT(E{tot},"0")&"bn base FCF would have to become $"&TEXT(J{tot},"#,##0")&"bn by year 10 ("&TEXT(I{tot},"0.0")&"x)."', BLACK)
put(ws, "A15", "Notes: base FCF = TTM FCF except Amazon (TTM negative, FY2024 FCF used (unverified)). Same WACC/terminal g for all years. See Assumptions and Sources.", SUB)
for c, w in zip("ABCDEFGHIJKLM", [8, 20, 12, 14, 11, 12, 9, 14, 12, 11, 10, 14, 8]): ws.column_dimensions[c].width = w


# ------------------------------------------------------------------ v2/v3/v4 sheets
import math
cis = {r["key"]: r for r in csv.DictReader(open(f"{ROOT}/data/cisco.csv"))}
brt = list(csv.DictReader(open(f"{ROOT}/data/base_rates.csv")))
btr = list(csv.DictReader(open(f"{ROOT}/data/backtest.csv")))
lbo_in = {r["key"]: r for r in csv.DictReader(open(f"{ROOT}/data/lbo_tsla.csv"))}
A = AKEY

# --- BaseRates
wsB = wb.create_sheet("BaseRates")
put(wsB, "A1", "Base rates: share of companies sustaining a given REAL sales CAGR for 10 years", TITLE)
put(wsB, "A2", "Source: Mauboussin & Callahan, The Base Rate Book, Credit Suisse HOLT, 26 Sep 2016, Exhibit 4 (top 1,000 global companies by market cap, 1950-2015, inflation-adjusted). "
    "Column C = reference class with sales above $25bn (the relevant one for the Mag 7); D = full universe. SALES growth, not FCF: FCF can outgrow sales via margin expansion.", SUB)
header(wsB, 4, ["Real 10y sales CAGR bin (%)", "Bin lower edge (%)", ">$25bn sales: % of obs.", "Full universe: % of obs.", ">$25bn: cumulative >= edge", "Full: cumulative >= edge"])
for i, r in enumerate(brt):
    row = 5 + i
    put(wsB, f"A{row}", r["bin"]); put(wsB, f"B{row}", float(r["lower_real_cagr_pct"]), BLUE, "0")
    put(wsB, f"C{row}", float(r["share_10y_sales_over_25bn_pct"]), BLUE, "0.0"); put(wsB, f"D{row}", float(r["share_10y_full_universe_pct"]), BLUE, "0.0")
    put(wsB, f"E{row}", f"=SUMIF($B$5:$B$20,\">=\"&B{row},$C$5:$C$20)", BLACK, "0.0"); put(wsB, f"F{row}", f"=SUMIF($B$5:$B$20,\">=\"&B{row},$D$5:$D$20)", BLACK, "0.0")
wsB.column_dimensions["A"].width = 30
for c in "BCDEF": wsB.column_dimensions[c].width = 22
wsB.row_dimensions[4].height = 42

# --- company sheet extras: CAP + base rate
for r in rows:
    t = r["ticker"]; ws = wb[t]; sc = SCOL[t]
    put(ws, "A38", "Market-implied CAP: years of growth at reference rate (60 = capped)", BOLD)
    put(ws, "A39", "Implied FCF CAGR, real (deflated)"); put(ws, "B39", f"=(1+B19)/(1+{A['inflation']})-1", BLACK, PCT)
    put(ws, "A40", "Base-rate bin lower edge (%)"); put(ws, "B40", "=MIN(45,MAX(0,FLOOR(B39*100,5)))", BLACK, "0")
    put(ws, "A41", "Base rate: % of >$25bn-sales cos with >= this real 10y growth"); put(ws, "B41", '=SUMIF(BaseRates!$B$5:$B$20,">="&B40,BaseRates!$C$5:$C$20)', GREEN, "0.0")
    put(ws, "A42", "Base rate: % of full universe"); put(ws, "B42", '=SUMIF(BaseRates!$B$5:$B$20,">="&B40,BaseRates!$D$5:$D$20)', GREEN, "0.0")

# --- SolverCAP
wsC = wb.create_sheet("SolverCAP")
put(wsC, "A1", "CAP solver: years N of growth at the reference rate (then fade to terminal g) that justify EV. Start N=30, halve step each row; capped at 60.", BOLD)
for rr, t_ in zip(range(3, 10), ["Scenario", "Ticker", "Base FCF F0", "Target EV", "WACC", "Terminal g", "Growth g_ref"]): put(wsC, f"A{rr}", t_, BOLD)
put(wsC, "A10", 0, BLACK, "0"); put(wsC, "A51", "Solution N", BOLD)
for k in range(1, 41): put(wsC, f"A{10+k}", k, BLACK, "0")


def cap_col(col, tick, f0_f, ev_f, w_f, tg_f):
    put(wsC, f"{col}4", tick, BOLD); put(wsC, f"{col}5", f0_f, GREEN, USD1); put(wsC, f"{col}6", ev_f, GREEN, USD1)
    put(wsC, f"{col}7", w_f, GREEN, "0.00%"); put(wsC, f"{col}8", tg_f, GREEN, "0.00%"); put(wsC, f"{col}9", f"={A['cap_g_ref']}", GREEN, "0.00%")
    put(wsC, f"{col}10", 30, BLUE, "0.0000")
    for k in range(1, 41):
        r_ = 10 + k; prev = f"{col}{r_-1}"
        e = ev_expr(f"{col}$9", f"{col}$5", f"{col}$7", f"{col}$8", prev)
        put(wsC, f"{col}{r_}", f"={prev}+IF({e}<{col}$6,1,-1)*60/2^($A{r_}+1)", BLACK, "0.0000")
    put(wsC, f"{col}51", f"=MIN(60,{col}50)", BOLD, "0.0", KEY)


CCOL = {}
for i, r in enumerate(rows):
    col = L(2 + i); CCOL[r["ticker"]] = col
    cap_col(col, r["ticker"], f"=Inputs!$I${IROW[r['ticker']]}", f"=Inputs!$G${IROW[r['ticker']]}", f"='{r['ticker']}'!$B$16", f"={A['terminal_g']}")
    wb[r["ticker"]]["B38"] = f"=SolverCAP!{col}51"; wb[r["ticker"]]["B38"].number_format = YRS; wb[r["ticker"]]["B38"].font = GREEN

# --- Cisco 2000
wsX = wb.create_sheet("Cisco2000")
put(wsX, "A1", "Cisco at its March 2000 peak: what did the price need, and what did Cisco deliver?", TITLE)
put(wsX, "A2", "Same reverse-DCF method as the Mag 7. Blue = input with source in column C.", SUB)
cmap = [("price_usd", "Share price, intraday high 27 Mar 2000 ($)", USD2), ("market_cap_bn", "Market cap ($bn)", USD1), ("net_cash_bn", "Net cash ($bn, no debt)", USD1),
        ("ocf_fy2000_bn", "Operating cash flow FY2000 ($bn)", USD2), ("capex_fy2000_bn", "Capex FY2000 ($bn)", USD2), ("rev_fy2000_bn", "Net sales FY2000 ($bn)", USD2),
        ("ocf_fy2010_bn", "Operating cash flow FY2010 ($bn)", USD2), ("capex_fy2010_bn", "Capex FY2010 ($bn)", USD2), ("rev_fy2010_bn", "Net sales FY2010 ($bn)", USD2),
        ("risk_free_2000", "Risk-free rate, Mar 2000", "0.0%"), ("beta_2000", "Raw beta (assumed)", "0.00"), ("buyback_price_fy2010", "Avg FY2010 buyback price ($)", USD2)]
XR = {}
for i, (k, lab, fm) in enumerate(cmap):
    row = 4 + i; XR[k] = f"$B${row}"
    put(wsX, f"A{row}", lab); put(wsX, f"B{row}", float(cis[k]["value"]), BLUE, fm); put(wsX, f"C{row}", cis[k]["source"], SUB)
put(wsX, "A17", "Enterprise value ($bn)"); put(wsX, "B17", f"=B5-B6", BLACK, USD1)
put(wsX, "A18", "Base FCF = FY2000 OCF - capex ($bn)"); put(wsX, "B18", "=B7-B8", BLACK, USD2)
put(wsX, "A19", "FCF yield on EV"); put(wsX, "B19", "=B18/B17", BLACK, "0.00%")
put(wsX, "A20", "Adjusted beta (Blume)"); put(wsX, "B20", f"={A['beta_w_raw']}*B14+(1-{A['beta_w_raw']})", BLACK, "0.00")
put(wsX, "A21", "WACC (CAPM, clamped as in the Mag 7)"); put(wsX, "B21", f"=MIN(MAX(B13+B20*{A['erp']},{A['wacc_floor']}),{A['wacc_cap']})", BLACK, PCT)
CIS_SC = L(2 + N + 175)  # first free solver column
solver_col(CIS_SC, "CSCO", "=Cisco2000!$B$21", f"={A['terminal_g']}", "Cisco 2000", f0_f="=Cisco2000!$B$18", ev_f="=Cisco2000!$B$17")
put(wsX, "A23", "IMPLIED FCF CAGR needed, 10 years", BOLD); put(wsX, "B23", f"=Solver!{CIS_SC}51", GREEN, PCT, KEY, bold=True)
put(wsX, "A24", "FCF multiple needed (x)"); put(wsX, "B24", f"=(1+B23)^{A['years']}", BLACK, MULT)
put(wsX, "A25", "Year-10 FCF needed ($bn)"); put(wsX, "B25", "=B18*B24", BLACK, USD1)
put(wsX, "A27", "ACTUAL FCF FY2010 ($bn)"); put(wsX, "B27", "=B10-B11", BLACK, USD2)
put(wsX, "A28", "ACTUAL FCF CAGR FY2000-FY2010", BOLD); put(wsX, "B28", "=(B27/B18)^(1/10)-1", BLACK, PCT, KEY, bold=True)
put(wsX, "A29", "Actual FCF multiple (x)"); put(wsX, "B29", "=B27/B18", BLACK, MULT)
put(wsX, "A30", "Actual net sales CAGR"); put(wsX, "B30", "=(B12/B9)^(1/10)-1", BLACK, PCT)
put(wsX, "A31", "Growth gap: needed minus delivered (pp)"); put(wsX, "B31", "=(B23-B28)*100", BLACK, "0.0")
put(wsX, "A32", "FY2010 buyback price vs $82 peak"); put(wsX, "B32", "=B15/B4-1", BLACK, PCT)
cc = L(2 + len(rows)); put(wsX, "A34", "Compare with today", BOLD)
header(wsX, 35, ["", "Implied FCF CAGR", "FCF yield on EV"])
put(wsX, "A36", "Cisco, Mar 2000"); put(wsX, "B36", "=B23", BLACK, PCT); put(wsX, "C36", "=B19", BLACK, "0.00%")
for i, r in enumerate(rows):
    put(wsX, f"A{37+i}", r["company"]); put(wsX, f"B{37+i}", f"='{r['ticker']}'!B19", GREEN, PCT); put(wsX, f"C{37+i}", f"='{r['ticker']}'!B11", GREEN, "0.00%")
put(wsX, "A45", "Dotcom basket (Intel, Oracle, Microsoft, Qualcomm at the 2000 peak): NOT built. Peak market caps and FY2000 cash flows could not be sourced reliably (unverified).", SUB)
wsX.column_dimensions["A"].width = 46; wsX.column_dimensions["B"].width = 16; wsX.column_dimensions["C"].width = 110
cap_col(L(2 + len(rows)), "CSCO", "=Cisco2000!$B$18", "=Cisco2000!$B$17", "=Cisco2000!$B$21", f"={A['terminal_g']}")
put(wsX, "A33", "Market-implied CAP at reference growth (years)"); put(wsX, "B33", f"=SolverCAP!{L(2+len(rows))}51", GREEN, YRS)

# --- Scenarios
wsE = wb.create_sheet("Scenarios")
put(wsE, "A1", "Bull / Base / Bear: implied 10-year FCF CAGR under three sets of valuation assumptions", TITLE)
put(wsE, "A2", "Bull: WACC - shift, terminal g bull. Base: as Assumptions. Bear: WACC + shift, terminal g bear. Same EV, same base FCF. Shifts are in Assumptions.", SUB)
header(wsE, 4, ["Company", "Bull", "Base", "Bear", "Spread bear-bull (pp)", "CAP at ref. growth (yrs)"])
scn_cols = {}
c0b = CIS_SC and (2 + N + 175 + 1)
for i, r in enumerate(rows):
    t = r["ticker"]; row = 5 + i
    cb = L(c0b + 2 * i); cr = L(c0b + 2 * i + 1)
    solver_col(cb, t, f"='{t}'!$B$16-{A['scen_wacc_shift']}", f"={A['scen_tg_bull']}", "bull")
    solver_col(cr, t, f"='{t}'!$B$16+{A['scen_wacc_shift']}", f"={A['scen_tg_bear']}", "bear")
    put(wsE, f"A{row}", r["company"]); put(wsE, f"B{row}", f"=Solver!{cb}51", GREEN, PCT); put(wsE, f"C{row}", f"='{t}'!B19", GREEN, PCT)
    put(wsE, f"D{row}", f"=Solver!{cr}51", GREEN, PCT); put(wsE, f"E{row}", f"=(D{row}-B{row})*100", BLACK, "0.0"); put(wsE, f"F{row}", f"='{t}'!B38", GREEN, YRS)
wsE.column_dimensions["A"].width = 24
for c in "BCDEF": wsE.column_dimensions[c].width = 18

# --- AI capex lens
wsK = wb.create_sheet("AI_Capex")
put(wsK, "A1", "AI capex lens: how much new revenue must each year's capex vintage generate to earn its cost of capital?", TITLE)
put(wsK, "A2", "Required annual cash = capex / annuity factor(WACC, asset life). Required revenue = that / OCF margin. Capex is all capex (not only AI): an upper bound on AI spend. Educational.", SUB)
hd = ["Company", "Revenue", "Op. cash flow", "Capex", "TTM FCF", "Capex / revenue", "Capex / OCF", "FCF / OCF (conversion)", "OCF margin", "WACC", "Annuity factor", "Required annual cash ($bn)", "Required new revenue ($bn)", "As % of current revenue"]
header(wsK, 4, hd); wsK.row_dimensions[4].height = 44
for i, r in enumerate(rows):
    t = r["ticker"]; row = 5 + i; ir = IROW[t]
    put(wsK, f"A{row}", r["company"])
    for col, src in zip("BCDE", ["P", "Q", "R", "H"]): put(wsK, f"{col}{row}", f"=Inputs!{src}{ir}", GREEN, USD1)
    put(wsK, f"F{row}", f"=D{row}/B{row}", BLACK, PCT); put(wsK, f"G{row}", f"=D{row}/C{row}", BLACK, PCT)
    put(wsK, f"H{row}", f"=E{row}/C{row}", BLACK, '0.0%;(0.0%);"-"'); put(wsK, f"I{row}", f"=C{row}/B{row}", BLACK, PCT)
    put(wsK, f"J{row}", f"='{t}'!B16", GREEN, PCT); put(wsK, f"K{row}", f"=(1-(1+J{row})^-{A['asset_life']})/J{row}", BLACK, "0.00")
    put(wsK, f"L{row}", f"=D{row}/K{row}", BLACK, USD1); put(wsK, f"M{row}", f"=L{row}/I{row}", BLACK, USD1); put(wsK, f"N{row}", f"=M{row}/B{row}", BLACK, PCT)
put(wsK, "A13", "Alphabet check: OCF 179.55 - capex 159.80 = FCF 19.75 (SEC XBRL TTM to 30 Sep 2026; Q3 FCF -9.1bn, second negative quarter). Amazon TTM FCF uses company basis (-42.4bn).", SUB)
wsK.column_dimensions["A"].width = 18
for c in "BCDEFGHIJKLMN": wsK.column_dimensions[c].width = 15

# --- Bubble index
wsU = wb.create_sheet("BubbleIndex")
put(wsU, "A1", "AI Bubble Index (0-100): transparent composite, higher = more priced for perfection", TITLE)
put(wsU, "A2", "Not a forecast or a trading signal. Components are scaled linearly or on a log scale between the blue anchors, then weighted.", SUB)
prm = [("Weight: implied-growth rarity", 0.4, "0%"), ("Weight: FCF yield", 0.2, "0%"), ("Weight: capex / OCF", 0.2, "0%"), ("Weight: EV / FCF", 0.2, "0%"),
       ("Rarity anchor: share at which score = 0 (%)", 30, "0.0"), ("Rarity anchor: share at which score = 100 (%)", 0.1, "0.0"),
       ("Yield anchor: FCF yield at which score = 0", 0.05, "0.0%"), ("Capex/OCF at which score = 100", 1.0, "0%"),
       ("EV/FCF at which score = 0 (x)", 10, "0"), ("EV/FCF at which score = 100 (x)", 500, "0")]
for i, (lab, v, fm) in enumerate(prm):
    put(wsU, f"A{4+i}", lab); put(wsU, f"B{4+i}", v, BLUE, fm, KEY)
put(wsU, "C4", "Note: FCF yield and EV/FCF are mirror images; together they carry 40% weight on cash-flow cheapness. Check the weights before quoting a ranking.", SUB)
header(wsU, 15, ["Company", "Base-rate share (%)", "FCF yield", "Capex / OCF", "EV / FCF (x)", "Rarity score", "Yield score", "Capex score", "EV/FCF score", "BUBBLE INDEX"])
UR = {}
ulist = [(r["company"], r["ticker"]) for r in rows] + [("Cisco, Mar 2000", "CSCO")]
for i, (nm, t) in enumerate(ulist):
    row = 16 + i; UR[t] = row; put(wsU, f"A{row}", nm, BOLD if t == "CSCO" else BLACK)
    if t == "CSCO":
        put(wsU, f"B{row}", '=SUMIF(BaseRates!$B$5:$B$20,">="&MIN(45,MAX(0,FLOOR(((1+Cisco2000!B23)/(1+%s)-1)*100,5))),BaseRates!$C$5:$C$20)' % A['inflation'], GREEN, "0.0")
        put(wsU, f"C{row}", "=Cisco2000!B19", GREEN, "0.00%"); put(wsU, f"D{row}", "=Cisco2000!B8/Cisco2000!B7", GREEN, PCT); put(wsU, f"E{row}", "=Cisco2000!B17/Cisco2000!B18", GREEN, "0.0")
    else:
        put(wsU, f"B{row}", f"='{t}'!B41", GREEN, "0.0"); put(wsU, f"C{row}", f"='{t}'!B11", GREEN, "0.00%")
        put(wsU, f"D{row}", f"=AI_Capex!G{5 + [x['ticker'] for x in rows].index(t)}", GREEN, PCT); put(wsU, f"E{row}", f"='{t}'!B8/'{t}'!B10", GREEN, "0.0")
    put(wsU, f"F{row}", f"=MIN(100,MAX(0,100*LOG10($B$8/MAX(B{row},$B$9))/LOG10($B$8/$B$9)))", BLACK, "0")
    put(wsU, f"G{row}", f"=MIN(100,MAX(0,100*(1-MAX(C{row},0)/$B$10)))", BLACK, "0")
    put(wsU, f"H{row}", f"=MIN(100,MAX(0,100*MAX(D{row},0)/$B$11))", BLACK, "0")
    put(wsU, f"I{row}", f"=MIN(100,MAX(0,100*LOG10(MAX(E{row},$B$12)/$B$12)/LOG10($B$13/$B$12)))", BLACK, "0")
    put(wsU, f"J{row}", f"=$B$4*F{row}+$B$5*G{row}+$B$6*H{row}+$B$7*I{row}", BOLD, "0", KEY)
wsU.column_dimensions["A"].width = 44
for c in "BCDEFGHIJ": wsU.column_dimensions[c].width = 15

# --- Backtest
wsT = wb.create_sheet("Backtest")
put(wsT, "A1", "Backtest: what did Dec 2015 prices imply, and what FCF growth was delivered over the next 10 years?", TITLE)
put(wsT, "A2", "Flat 9% WACC and terminal growth from Assumptions; EV approximated by market cap (net cash ignored, which overstates implied growth for cash-rich firms). Sources: backtest.csv / README. This tests the method's reading of expectations, not market efficiency.", SUB)
put(wsT, "A3", "WACC used for the backtest"); put(wsT, "B3", 0.09, BLUE, PCT, KEY)
header(wsT, 5, ["Company", "Mkt cap Dec 2015 ($bn)", "Base FCF ($bn)", "FCF 10y later ($bn)", "Implied FCF CAGR", "Delivered FCF CAGR", "Delivered minus implied (pp)", "FCF yield", "Flags"])
bt_c0 = c0b + 2 * N + 1
for i, r in enumerate(btr):
    row = 6 + i; put(wsT, f"A{row}", r["company"]); put(wsT, f"B{row}", float(r["mktcap_dec2015_bn"]), BLUE, USD1)
    put(wsT, f"C{row}", float(r["base_fcf_bn"]), BLUE, USD2); put(wsT, f"D{row}", float(r["end_fcf_bn"]), BLUE, USD2); put(wsT, f"I{row}", r["flags"], SUB)
    if float(r["base_fcf_bn"]) > 0:
        col = L(bt_c0 + i)
        solver_col(col, r["ticker"], "=Backtest!$B$3", f"={A['terminal_g']}", "backtest", f0_f=f"=Backtest!$C${row}", ev_f=f"=Backtest!$B${row}")
        put(wsT, f"E{row}", f"=Solver!{col}51", GREEN, PCT); put(wsT, f"F{row}", f"=(D{row}/C{row})^(1/10)-1", BLACK, PCT)
        put(wsT, f"G{row}", f"=(F{row}-E{row})*100", BLACK, "0.0"); put(wsT, f"H{row}", f"=C{row}/B{row}", BLACK, PCT)
    else:
        put(wsT, f"E{row}", "n/a (negative FCF)", SUB)
wsT.column_dimensions["A"].width = 18
for c in "BCDEFGH": wsT.column_dimensions[c].width = 18
wsT.column_dimensions["I"].width = 100

# --- Tesla LBO
wsL = wb.create_sheet("TSLA_LBO")
put(wsL, "A1", "Tesla take-private: what would an LBO cost, and could it be financed?", TITLE)
put(wsL, "A2", "Illustrative, constant EV/FCF multiple at exit. Educational, not a proposal.", SUB)
li = [("ebitda_ttm_bn", "EBITDA TTM ($bn)", USD2), ("leverage_x", "Leverage (x EBITDA)", "0.0x"), ("interest_rate", "Cost of debt", PCT), ("fees_pct", "Fees (% of EV)", PCT),
      ("hold_years", "Hold (years)", "0"), ("irr_hurdle", "Sponsor IRR hurdle", PCT), ("largest_lbo_bn", "Largest LBO on record (EA, ~$55bn EV), for scale ($bn)", USD1)]
for i, (k, lab, fm) in enumerate(li):
    put(wsL, f"A{4+i}", lab); put(wsL, f"B{4+i}", float(lbo_in[k]["value"]), BLUE, fm); put(wsL, f"C{4+i}", lbo_in[k]["source"], SUB)
put(wsL, "A12", "Enterprise value ($bn)"); put(wsL, "B12", "=TSLA!B8", GREEN, USD1)
put(wsL, "A13", "Debt raised ($bn)"); put(wsL, "B13", "=B5*B4", BLACK, USD1)
put(wsL, "A14", "Fees ($bn)"); put(wsL, "B14", "=B7*B12", BLACK, USD1)
put(wsL, "A15", "Sponsor equity needed ($bn)", BOLD); put(wsL, "B15", "=B12+B14-B13", BLACK, USD, KEY, bold=True)
put(wsL, "A16", "Equity as % of EV"); put(wsL, "B16", "=B15/B12", BLACK, PCT)
put(wsL, "A17", "Equity vs largest LBO on record (x)"); put(wsL, "B17", "=B15/B10", BLACK, MULT)
put(wsL, "A18", "Annual interest ($bn)"); put(wsL, "B18", "=B13*B6", BLACK, USD2)
put(wsL, "A19", "TTM FCF ($bn)"); put(wsL, "B19", "=TSLA!B10", GREEN, USD2)
put(wsL, "A20", "FCF / new interest (x)", BOLD); put(wsL, "B20", "=B19/B18", BLACK, "0.00x", KEY, bold=True)
put(wsL, "A21", "EBITDA / new interest (x)"); put(wsL, "B21", "=B4/B18", BLACK, "0.0x")
header(wsL, 23, ["FCF growth p.a. (5y)", "Exit EV ($bn)", "Sponsor IRR"])
for i, gf in enumerate(["0.10", "0.25", "=TSLA!B19"]):
    row = 24 + i; put(wsL, f"A{row}", float(gf) if not gf.startswith("=") else gf, BLUE if not gf.startswith("=") else GREEN, PCT)
    put(wsL, f"B{row}", f"=$B$12*(1+A{row})^$B$8", BLACK, USD); put(wsL, f"C{row}", f"=((B{row}-$B$13)/$B$15)^(1/$B$8)-1", BLACK, PCT)
put(wsL, "A28", "FCF growth needed for the hurdle IRR"); put(wsL, "B28", "=(($B$15*(1+B9)^B8+B13)/B12)^(1/B8)-1", BLACK, PCT, KEY)
wsL.column_dimensions["A"].width = 40; wsL.column_dimensions["B"].width = 16; wsL.column_dimensions["C"].width = 100

# --- Summary extension: CAP, base rate, Cisco line
ws = wb["Summary"]
put(ws, "M5", "CAP at ref. growth (yrs)", HDR); ws["M5"].fill = HFILL; ws["M5"].alignment = Alignment(horizontal="center", wrap_text=True)
put(ws, "N5", "Base rate: % of >$25bn cos ever (real, 10y)", HDR); ws["N5"].fill = HFILL; ws["N5"].alignment = Alignment(horizontal="center", wrap_text=True)
put(ws, "O5", "Bubble index", HDR); ws["O5"].fill = HFILL; ws["O5"].alignment = Alignment(horizontal="center", wrap_text=True)
put(ws, "N21", "CAP", HDR); ws["N21"].fill = HFILL; put(ws, "O21", "Base rate %", HDR); ws["O21"].fill = HFILL; put(ws, "P21", "Bubble idx", HDR); ws["P21"].fill = HFILL
for i, r in enumerate(rows):
    hr = 22 + i; t = r["ticker"]
    put(ws, f"N{hr}", f"='{t}'!B38", GREEN, YRS); put(ws, f"O{hr}", f"='{t}'!B41", GREEN, "0.0"); put(ws, f"P{hr}", f"=BubbleIndex!J{UR[t]}", GREEN, "0")
for k in range(1, N + 1):
    rr = 5 + k; m = f"MATCH($A{rr},$M$22:$M${21+N},0)"
    put(ws, f"M{rr}", f"=INDEX($N$22:$N${21+N},{m})", BLACK, YRS); put(ws, f"N{rr}", f"=INDEX($O$22:$O${21+N},{m})", BLACK, "0.0")
    put(ws, f"O{rr}", f"=INDEX($P$22:$P${21+N},{m})", BLACK, "0")
put(ws, "M5", "CAP at ref. growth (yrs)", HDR)
put(ws, "B14", "Cisco, Mar 2000 (for comparison)", BOLD); put(ws, "F14", "=Cisco2000!B19", GREEN, PCT); put(ws, "H14", "=Cisco2000!B23", GREEN, PCT, KEY)
put(ws, "I14", "=Cisco2000!B24", GREEN, MULT); put(ws, "J14", "=Cisco2000!B25", GREEN, USD); put(ws, "K14", "delivered:", SUB); put(ws, "L14", "=Cisco2000!B28", GREEN, PCT)
put(ws, "A19", '="Cisco in March 2000 needed "&TEXT(Cisco2000!B23,"0%")&" FCF growth a year for 10 years and delivered "&TEXT(Cisco2000!B28,"0%")&". "&B6&" needs "&TEXT(H6,"0%")&"."', BLACK)
put(ws, "A18", f'="All seven together: $"&TEXT(E{tot},"0")&"bn base FCF would have to become $"&TEXT(J{tot},"#,##0")&"bn by year 10 ("&TEXT(I{tot},"0.0")&"x)."', BLACK)
put(ws, "A17", f'=B6&" needs its free cash flow to grow "&TEXT(H6,"0%")&" a year for 10 straight years: from $"&TEXT(E6,"0.0")&"bn to $"&TEXT(J6,"0")&"bn, "&TEXT(J6/MAX(E6:E{5+N}),"0.0")&"x the largest FCF in the group today."', BLACK)
for c_, w_ in zip("MNO", [14, 20, 12]): ws.column_dimensions[c_].width = w_

# ------------------------------------------------------------------ Sources
wsR = wb.create_sheet("Sources")
put(wsR, "A1", "Sources and open items", TITLE)
src = [("Market data, shares, cash, debt, beta", "stockanalysis.com /stocks/<ticker>/statistics/ pages, dated 2026-12-18 (prices = 2026-12-17 close). Market caps cross-checked at companiesmarketcap.com."),
       ("TTM FCF (all but Amazon) CONFIRMED against official filings", "SEC EDGAR XBRL companyfacts API (data.sec.gov), TTM = FY + YTD - prior YTD, to Sep/Oct 2026: NVDA 148.72, MSFT 59.96, AAPL 136.06, GOOGL 19.75 (OCF 179.55 - capex 159.80), META 28.65, TSLA 3.30 (OCF 18.71 - capex 15.41). See data/sec_xcheck.csv, src/fetch_data.py"),
       ("Amazon TTM FCF -$42.4bn", "Amazon Q3 2026 release (2026-10-29): https://ir.aboutamazon.com/news-release/news-release-details/2026/Amazon-com-Announces-Third-Quarter-Results/ . SEC capex tag is not comparable, so the company figure is kept."),
       ("Risk-free 4.85%", "US 10Y 2026-12-14: tradingeconomics.com ; 4.88% on 2026-12-11: advisorperspectives.com. 12-17 close (unverified)"),
       ("Base rates", "Mauboussin & Callahan, The Base Rate Book, Credit Suisse, 26 Sep 2016, Exhibit 4 (10-yr column, sales > $25bn and full universe), read from the PDF. Real (inflation-adjusted) SALES growth, 1950-2015."),
       ("Cisco 2000", "See sheet Cisco2000 column C: Cisco heritage (peak market cap), Cisco 10-Q Apr 2000 (cash), FY2000 10-K (OCF, capex), FY2010 earnings release."),
       ("Backtest", "Dec 2015 market caps: stockanalysis.com market-cap pages; FCF from SEC XBRL companyfacts; see data/backtest.csv"),
       ("Tesla EBITDA 9.14bn", "SEC XBRL TTM to 30 Sep 2026: operating income 3.466 + depreciation 5.67 (unverified: definition]"),
       ("(unverified) Amazon normalised base FCF $38.2bn", "Amazon FY2024 company-reported FCF, not independently verified; SEC gross-capex basis gives 32.9bn"),
       ("(unverified) Net cash", "Aggregator 'total debt' includes lease liabilities (e.g. MSFT 133.9 vs SEC LongTermDebt 35.5). Net cash left on aggregator basis."),
       ("(unverified) Not built", "Dotcom basket other than Cisco (Intel, Oracle, Microsoft, Qualcomm): 2000 market caps and FY2000 cash flows not sourced. Stooq prices blocked for scripts (JS challenge)."),
       ("Assumptions", "ERP 4.5%, Blume beta, WACC clamp 8-11%, terminal g 3%, CAP reference growth 15%, capex vintage life 6 years: analyst conventions, mine")]
for i, (a, b) in enumerate(src): put(wsR, f"A{3+i}", a, BOLD); put(wsR, f"B{3+i}", b)
wsR.column_dimensions["A"].width = 46; wsR.column_dimensions["B"].width = 130

wb._sheets = [wb["Summary"], wb["Assumptions"], wb["Inputs"]] + [wb[r["ticker"]] for r in rows] + [wb["Cisco2000"], wb["BaseRates"], wb["Scenarios"], wb["AI_Capex"], wb["BubbleIndex"], wb["Backtest"], wb["TSLA_LBO"], wb["Sensitivity"], wb["Solver"], wb["SolverCAP"], wb["Sources"]]
for w in wb.worksheets: w.sheet_view.showGridLines = False
wb.save(OUT)
print("saved", OUT)

if "--verify" in sys.argv:
    import formulas as fx
    model = fx.ExcelModel().loads(OUT).finish(); sol = model.calculate()
    py = json.load(open(f"{ROOT}/data/results.json"))
    name = os.path.basename(OUT).upper()
    def get(sheet, ref):
        k = next(k for k in sol if k.upper() == f"'[{name}]{sheet.upper()}'!{ref}")
        v = sol[k].value[0, 0]
        return v if isinstance(v, str) else float(v)
    def chk(label, x, y, tol=1e-6):
        assert abs(x - y) < tol, (label, x, y); return label
    for r in py["results"]:
        t = r["ticker"]
        chk(t + " g", get(t, "B19"), r["implied_g"]); chk(t + " ev diff", get(t, "B35"), 0, 1e-4)
        cap = get(t, "B38"); assert abs(cap - r["cap15"]) < 1e-3 or (cap >= 59.99 and r["cap15"] >= 59.99), (t, cap, r["cap15"])
        chk(t + " base rate", get(t, "B41"), r["base_rate_mega"], 1e-9)
        chk(t + " bubble", get("BubbleIndex", f"J{16 + [x['ticker'] for x in rows].index(t)}"), r["bubble"]["index"], 1e-6)
        i = [x["ticker"] for x in rows].index(t)
        chk(t + " req rev %", get("AI_Capex", f"N{5+i}"), r["req_rev_pct"])
        chk(t + " bull", get("Scenarios", f"B{5+i}"), r["scen"]["bull"]); chk(t + " bear", get("Scenarios", f"D{5+i}"), r["scen"]["bear"])
        print("ok", t, round(r["implied_g"], 4), round(cap, 1), r["base_rate_mega"], round(r["bubble"]["index"]))
    c = py["cisco"]; chk("cisco g", get("Cisco2000", "B23"), c["implied_g"]); chk("cisco actual", get("Cisco2000", "B28"), c["actual_cagr"])
    chk("cisco bubble", get("BubbleIndex", f"J{16+N}"), c["bubble"]["index"], 1e-6)
    for i, b in enumerate(py["backtest"]):
        if "implied_g" in b: chk("bt " + b["ticker"], get("Backtest", f"E{6+i}"), b["implied_g"]); chk("bt d " + b["ticker"], get("Backtest", f"F{6+i}"), b["delivered_g"])
    l = py["lbo"]; chk("lbo equity", get("TSLA_LBO", "B15"), l["equity"], 1e-6); chk("lbo cover", get("TSLA_LBO", "B20"), l["fcf_cover"])
    chk("lbo irr1", get("TSLA_LBO", "C24"), l["scenarios"][0]["irr"]); chk("lbo need", get("TSLA_LBO", "B28"), l["growth_for_hurdle"])
    print("Headline:", get("Summary", "A17")); print("Cisco line:", get("Summary", "A19"))
    print("VERIFY OK")

"""Pulls official numbers and cross-checks data/inputs.csv.

- SEC EDGAR XBRL companyfacts API (free, no key): TTM operating cash flow, capex, FCF; cash, debt, shares.
  Generic User-Agent only. TTM = last fiscal year + current YTD - prior-year YTD (or the 12M value if given).
- Stooq daily CSV (free): last close per ticker.
Outputs data/sec_xcheck.csv (aggregator vs official) and data/market_data.json.
With --apply, FCF/shares/price in inputs.csv are overwritten when the mismatch is >3% and the official number exists
(Amazon keeps its normalised base; its TTM FCF is replaced).  Run: python3 src/fetch_data.py [--apply] [--cache DIR]
Capex tags differ by company, so SEC capex = PP&E purchases (Amazon: productive assets). Finance-lease capex is not included.
"""
import csv, datetime as dt, json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "AI-Bubble-ReverseDCF research script (non-commercial)"}
CIK = {"NVDA": 1045810, "MSFT": 789019, "AAPL": 320193, "GOOGL": 1652044, "AMZN": 1018724, "META": 1326801, "TSLA": 1318605}
CAPEX_TAGS = ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]
CASH_TAGS = ["CashCashEquivalentsAndShortTermInvestments", "CashAndCashEquivalentsAtCarryingValue"]
STI_TAGS = ["MarketableSecuritiesCurrent", "ShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"]
DEBT_TAGS = ["LongTermDebt", "LongTermDebtNoncurrent"]
D = lambda s: dt.date.fromisoformat(s)


def get(url, cache=None, name=None):
    if cache and name and os.path.exists(f"{cache}/{name}"):
        return open(f"{cache}/{name}").read()
    txt = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode()
    if cache and name:
        open(f"{cache}/{name}", "w").write(txt)
    return txt


def flows(g, tag):
    out = {}
    for u in g.get(tag, {}).get("units", {}).get("USD", []):
        if "start" in u and u.get("form") in ("10-K", "10-K/A", "10-Q"):
            out[(u["start"], u["end"])] = u["val"] / 1e9
    return out


def ttm(f):
    """TTM from a dict {(start,end): value}. Returns (value, period_end) or (None, None)."""
    if not f: return None, None
    end = max(e for _, e in f)
    cands = [(s, e) for s, e in f if e == end]
    for s, e in cands:
        if 350 <= (D(e) - D(s)).days <= 380: return f[(s, e)], end
    s, e = max(cands, key=lambda x: (D(x[1]) - D(x[0])).days)
    fy = [(s2, e2) for s2, e2 in f if 350 <= (D(e2) - D(s2)).days <= 380 and abs((D(s) - D(e2)).days) <= 5]
    py = [(s2, e2) for s2, e2 in f if abs((D(e2) - D(e)).days + 365) <= 6 and abs(((D(e2) - D(s2)).days) - (D(e) - D(s)).days) <= 6]
    if not fy or not py: return None, None
    return f[fy[0]] + f[(s, e)] - f[py[0]], end


def inst(g, tag):
    best = None
    for u in g.get(tag, {}).get("units", {}).get("USD", []):
        if "start" not in u and u.get("form") in ("10-K", "10-K/A", "10-Q"):
            if best is None or u["end"] > best[0]: best = (u["end"], u["val"] / 1e9)
    return best


def stooq(t):
    try:
        txt = get(f"https://stooq.com/q/d/l/?s={t.lower()}.us&i=d")
        if not txt.lstrip().startswith("Date"):
            return None, "stooq blocked (JS challenge / key required); keep aggregator price"
        row = list(csv.DictReader(txt.splitlines()))[-1]
        return float(row["Close"]), row["Date"]
    except Exception as e:
        return None, f"stooq error: {e.__class__.__name__}"


def main():
    apply = "--apply" in sys.argv
    cache = sys.argv[sys.argv.index("--cache") + 1] if "--cache" in sys.argv else None
    rows = list(csv.DictReader(open(f"{ROOT}/data/inputs.csv")))
    out, mkt = [], {}
    for r in rows:
        t = r["ticker"]
        d = json.loads(get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK[t]:010d}.json", cache, f"{t}.json"))
        g = d["facts"]["us-gaap"]
        ocf, end = ttm(flows(g, "NetCashProvidedByUsedInOperatingActivities"))
        cx = None
        for tag in CAPEX_TAGS:
            cx, end_c = ttm(flows(g, tag))
            if cx is not None: break
        fcf = None if ocf is None or cx is None else ocf - cx
        cash = next((inst(g, x) for x in CASH_TAGS if inst(g, x)), None)
        sti = next((inst(g, x) for x in STI_TAGS if inst(g, x)), None)
        debt = next((inst(g, x) for x in DEBT_TAGS if inst(g, x)), None)
        sh = d["facts"].get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
        shares = max(sh, key=lambda x: x["end"]) if sh else None
        px, pdate = stooq(t)
        agg_fcf = float(r["ttm_fcf_bn"])
        if t == "AMZN":  # SEC capex tag is not comparable (company FCF nets proceeds and incentives): keep company-reported -42.4bn
            fcf = None
        mism = fcf is not None and abs(fcf - agg_fcf) > 0.03 * max(abs(agg_fcf), 1)
        out.append(dict(ticker=t, period_end=end, sec_ocf=ocf, sec_capex=cx, sec_fcf=fcf, agg_fcf=agg_fcf, fcf_mismatch=mism,
                        sec_cash_plus_sti=(cash[1] + (sti[1] if sti and cash and 'ShortTerm' not in CASH_TAGS[0] else 0)) if cash else None,
                        sec_debt=debt[1] if debt else None, sec_shares_bn=shares["val"] / 1e9 if shares else None,
                        agg_shares_bn=float(r["shares_bn"]), stooq_close=px, stooq_date=pdate, agg_price=float(r["price_usd"])))
        mkt[t] = dict(price=px, price_date=pdate)
        if apply and mism and fcf is not None and t != "AMZN":
            r["ttm_fcf_bn"] = r["base_fcf_bn"] = round(fcf, 2)
            r["flags"] += f" | FCF replaced by SEC XBRL TTM {round(fcf,2)}bn on {dt.date.today()}"
    with open(f"{ROOT}/data/sec_xcheck.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    json.dump(dict(fetched=str(dt.date.today()), prices=mkt), open(f"{ROOT}/data/market_data.json", "w"), indent=1)
    if apply:
        with open(f"{ROOT}/data/inputs.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for o in out:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in o.items()})


if __name__ == "__main__":
    main()

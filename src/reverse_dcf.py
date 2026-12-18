"""Reverse DCF for the Magnificent 7 (+ Cisco 2000, backtest, base rates, Monte Carlo, bubble index, Tesla LBO).

Stdlib only. Run: python3 src/reverse_dcf.py   -> data/results.json, data/results.csv

Core: EV = sum_{t=1..N} F0(1+g)^t/(1+w)^t + F0(1+g)^N (1+tg)/(w-tg)/(1+w)^N ; solve g by bisection so model EV = market EV.
"""
import csv, datetime as dt, json, math, os, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _csv(name):
    with open(f"{ROOT}/data/{name}", newline="") as f:
        return list(csv.DictReader(f))


def load():
    rows = _csv("inputs.csv")
    a = {r["key"]: float(r["value"]) for r in _csv("assumptions.csv")}
    return rows, a


def ev_model(f0, g, w, tg, n):
    q = (1 + g) / (1 + w)
    pv = f0 * n if abs(q - 1) < 1e-12 else f0 * q * (1 - q ** n) / (1 - q)
    return pv + f0 * q ** n * (1 + tg) / (w - tg)


def solve_g(f0, ev, w, tg, n, lo=-0.5, hi=1.5, iters=60):
    for _ in range(iters):
        mid = (lo + hi) / 2
        if ev_model(f0, mid, w, tg, n) > ev: hi = mid
        else: lo = mid
    return (lo + hi) / 2


def solve_cap(f0, ev, w, tg, g_ref, hi=60.0, iters=60):
    """Years N of growth at g_ref (then fade to tg) that justify ev. Returns hi if even `hi` years is not enough."""
    if ev_model(f0, g_ref, w, tg, hi) < ev: return hi
    lo = 0.0
    for _ in range(iters):
        mid = (lo + hi) / 2
        if ev_model(f0, g_ref, w, tg, mid) < ev: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def wacc_capm(beta, a, rf=None):
    adj = a["beta_w_raw"] * beta + (1 - a["beta_w_raw"])
    ke = (a["risk_free"] if rf is None else rf) + adj * a["erp"]
    return min(max(ke, a["wacc_floor"]), a["wacc_cap"]), ke, adj


# ---- base rates (Mauboussin & Callahan, The Base Rate Book, Credit Suisse, 26 Sep 2016, Exhibit 4, 10-yr column)
def base_rate_tables():
    rows = _csv("base_rates.csv")
    mega = [(float(r["lower_real_cagr_pct"]), float(r["share_10y_sales_over_25bn_pct"])) for r in rows]
    full = [(float(r["lower_real_cagr_pct"]), float(r["share_10y_full_universe_pct"])) for r in rows]
    return mega, full


def share_at_least(table, real_g_pct):
    """Share (%) of observations with real 10y CAGR >= the lower edge of the 5-point bin containing real_g_pct."""
    floor = max(-100, min(45, math.floor(real_g_pct / 5) * 5))
    return sum(s for lo, s in table if lo >= floor and lo > -100 or (lo == -100 and floor == -100))


def real(g, infl): return (1 + g) / (1 + infl) - 1


def clip(x, lo=0.0, hi=100.0): return max(lo, min(hi, x))


def bubble_index(g_real, share_mega, yld, capex_ocf, pfcf, rf):
    """0-100. Weights 40/20/20/20. Components documented in README."""
    rarity = clip(100 * math.log10(30 / max(share_mega, 0.1)) / math.log10(30 / 0.1))
    ysc = clip(100 * (1 - max(yld, 0) / 0.05))          # FCF yield on EV: 5%+ -> 0, 0% -> 100
    cx = clip(100 * max(capex_ocf, 0) / 1.0)            # capex / operating cash flow: 0 -> 0, 100%+ -> 100
    pf = clip(100 * math.log10(max(pfcf, 10) / 10) / math.log10(50))  # EV/FCF: 10x -> 0, 500x -> 100
    idx = 0.4 * rarity + 0.2 * ysc + 0.2 * cx + 0.2 * pf
    return dict(rarity=rarity, yield_score=ysc, capex_score=cx, pfcf_score=pf, index=idx)


def mc_prob(f0, ev, w, tg, a, mega, n_draws=20000, seed=7, uplift=0.0):
    """Monte Carlo: draw a 10y real CAGR from the empirical mega-cap distribution (uniform within each 5pt bin), add
    inflation and an optional uplift (FCF growth above sales growth), value the FCF path, return P(model EV >= market EV)."""
    rnd = random.Random(seed)
    bins = []
    for i, (lo, s) in enumerate(mega):
        hi = mega[i + 1][0] if i + 1 < len(mega) else 55.0
        if lo == -100: lo = -30.0
        bins.append((lo, hi, s))
    tot = sum(s for _, _, s in bins); wins = 0; ratios = []
    for _ in range(n_draws):
        x = rnd.random() * tot; acc = 0
        for lo, hi, s in bins:
            acc += s
            if x <= acc:
                gr = (lo + rnd.random() * (hi - lo)) / 100; break
        g = (1 + gr) * (1 + a["inflation"]) - 1 + uplift
        v = ev_model(f0, g, w, tg, 10) / ev
        ratios.append(v); wins += v >= 1
    ratios.sort()
    return wins / n_draws, ratios[int(0.1 * n_draws)], ratios[n_draws // 2], ratios[int(0.9 * n_draws)]


def histogram(vals, lo, hi, nb):
    h = [0] * nb
    for v in vals:
        h[min(nb - 1, max(0, int((v - lo) / (hi - lo) * nb)))] += 1
    return h


def run(rows, a, wacc_override=None, tg=None, rf=None):
    tg = a["terminal_g"] if tg is None else tg
    n = int(a["years"]); out = []
    for r in rows:
        p, sh = float(r["price_usd"]), float(r["shares_bn"])
        mc = p * sh; ev = mc - float(r["net_cash_bn"]); f0 = float(r["base_fcf_bn"])
        w, ke, adj = wacc_capm(float(r["beta_5y"]), a, rf)
        if wacc_override is not None: w = wacc_override
        g = solve_g(f0, ev, w, tg, n); mult = (1 + g) ** n
        out.append(dict(ticker=r["ticker"], company=r["company"], mkt_cap=mc, ev=ev, base_fcf=f0, ttm_fcf=float(r["ttm_fcf_bn"]),
                        fcf_yield=f0 / ev, wacc=w, ke_raw=ke, beta_adj=adj, implied_g=g, fcf_mult=mult, fcf_year10=f0 * mult,
                        ev_check=ev_model(f0, g, w, tg, n) - ev,
                        years_to_double=(math.log(2) / math.log(1 + g)) if g > 0 else None))
    return out


def cisco(a, mega):
    c = {r["key"]: float(r["value"]) for r in _csv("cisco.csv")}
    f0 = c["ocf_fy2000_bn"] - c["capex_fy2000_bn"]; ev = c["market_cap_bn"] - c["net_cash_bn"]
    w, ke, adj = wacc_capm(c["beta_2000"], a, c["risk_free_2000"])
    g = solve_g(f0, ev, w, a["terminal_g"], 10)
    f10 = c["ocf_fy2010_bn"] - c["capex_fy2010_bn"]; act = (f10 / f0) ** 0.1 - 1
    gr = real(g, a["inflation"])
    bi = bubble_index(gr * 100, share_at_least(mega, gr * 100), f0 / ev, c["capex_fy2000_bn"] / c["ocf_fy2000_bn"], ev / f0, 0)
    return dict(inputs=c, base_fcf=f0, ev=ev, wacc=w, implied_g=g, fcf_mult=(1 + g) ** 10, fcf_year10=f0 * (1 + g) ** 10,
                fcf_yield=f0 / ev, actual_fy2010_fcf=f10, actual_cagr=act, actual_mult=f10 / f0,
                rev_cagr=(c["rev_fy2010_bn"] / c["rev_fy2000_bn"]) ** 0.1 - 1,
                cap15=solve_cap(f0, ev, w, a["terminal_g"], a["cap_g_ref"]), bubble=bi,
                price_fell_pct=(c["buyback_price_fy2010"] / c["price_usd"] - 1))


def backtest(a):
    out = []
    for r in _csv("backtest.csv"):
        f0 = float(r["base_fcf_bn"]); mc = float(r["mktcap_dec2015_bn"]); f1 = float(r["end_fcf_bn"])
        row = dict(ticker=r["ticker"], company=r["company"], mktcap=mc, base_fcf=f0, end_fcf=f1, flags=r["flags"])
        if f0 > 0:
            g = solve_g(f0, mc, 0.09, a["terminal_g"], 10)
            row.update(implied_g=g, delivered_g=(f1 / f0) ** 0.1 - 1, yield_=f0 / mc)
            row["gap_pp"] = (row["delivered_g"] - g) * 100
        out.append(row)
    return out


def lbo(res, a):
    c = {r["key"]: float(r["value"]) for r in _csv("lbo_tsla.csv")}
    t = next(r for r in res if r["ticker"] == "TSLA")
    ev = t["ev"]; debt = c["leverage_x"] * c["ebitda_ttm_bn"]; fees = c["fees_pct"] * ev
    eq = ev + fees - debt; interest = debt * c["interest_rate"]; n = int(c["hold_years"])
    sc = []
    for g in (0.10, 0.25, t["implied_g"]):
        ev_exit = ev * (1 + g) ** n  # constant EV/FCF multiple
        irr = ((ev_exit - debt) / eq) ** (1 / n) - 1
        sc.append(dict(fcf_growth=g, exit_ev=ev_exit, irr=irr))
    # FCF growth needed (constant multiple) for the hurdle
    need = ((eq * (1 + c["irr_hurdle"]) ** n + debt) / ev) ** (1 / n) - 1
    return dict(inputs=c, ev=ev, debt=debt, fees=fees, equity=eq, equity_pct_ev=eq / ev, interest=interest,
                fcf=t["base_fcf"], fcf_cover=t["base_fcf"] / interest, ebitda_cover=c["ebitda_ttm_bn"] / interest,
                x_largest=eq / c["largest_lbo_bn"], scenarios=sc, growth_for_hurdle=need)


def main():
    rows, a = load(); mega, full = base_rate_tables()
    base = sorted(run(rows, a), key=lambda x: -x["implied_g"])
    inp = {r["ticker"]: r for r in rows}
    nonamz = [r for r in rows]
    for i, r in enumerate(base, 1):
        t = r["ticker"]; x = inp[t]; r["rank"] = i
        rev, ocf, cx = float(x["revenue_bn"]), float(x["ocf_bn"]), float(x["capex_bn"])
        r.update(revenue=rev, ocf=ocf, capex=cx, capex_rev=cx / rev, capex_ocf=cx / ocf, ocf_margin=ocf / rev,
                 fcf_conv=r["ttm_fcf"] / ocf)
        ann = (1 - (1 + r["wacc"]) ** -a["asset_life"]) / r["wacc"]
        r["req_cash"] = cx / ann; r["req_rev"] = r["req_cash"] / r["ocf_margin"]; r["req_rev_pct"] = r["req_rev"] / rev
        gr = real(r["implied_g"], a["inflation"]) * 100
        r["implied_g_real"] = gr / 100
        r["base_rate_mega"] = share_at_least(mega, gr); r["base_rate_all"] = share_at_least(full, gr)
        r["cap15"] = solve_cap(r["base_fcf"], r["ev"], r["wacc"], a["terminal_g"], a["cap_g_ref"])
        r["pfcf"] = r["ev"] / r["base_fcf"]
        r["bubble"] = bubble_index(gr, r["base_rate_mega"], r["fcf_yield"], r["capex_ocf"], r["pfcf"], a["risk_free"])
        # scenarios
        sh = a["scen_wacc_shift"]
        r["scen"] = dict(
            bull=solve_g(r["base_fcf"], r["ev"], r["wacc"] - sh, a["scen_tg_bull"], 10),
            base=r["implied_g"],
            bear=solve_g(r["base_fcf"], r["ev"], r["wacc"] + sh, a["scen_tg_bear"], 10))
        p, p10, p50, p90 = mc_prob(r["base_fcf"], r["ev"], r["wacc"], a["terminal_g"], a, mega)
        r["mc"] = dict(prob=p, p10=p10, p50=p50, p90=p90)
    # monte carlo histogram of value/EV (log10 bins) per company
    rnd_ratios = {}
    for r in base:
        rr = random.Random(11); vals = []
        bins = [(lo if lo != -100 else -30.0, (mega[i + 1][0] if i + 1 < len(mega) else 55.0), s) for i, (lo, s) in enumerate(mega)]
        tot = sum(s for *_, s in bins)
        for _ in range(4000):
            x = rr.random() * tot; acc = 0
            for lo, hi, s in bins:
                acc += s
                if x <= acc: gr = (lo + rr.random() * (hi - lo)) / 100; break
            g = (1 + gr) * (1 + a["inflation"]) - 1
            vals.append(math.log10(max(ev_model(r["base_fcf"], g, r["wacc"], a["terminal_g"], 10) / r["ev"], 1e-3)))
        r["mc"]["hist"] = histogram(vals, -1.5, 1.0, 25)
    cis = cisco(a, mega)
    flat9 = {r["ticker"]: r["implied_g"] for r in run(rows, a, wacc_override=0.09)}
    waccs = [-0.02, -0.01, 0, 0.01, 0.02]; tgs = [0.02, 0.025, 0.03, 0.035, 0.04]; sens = {}
    for r in rows:
        w0 = wacc_capm(float(r["beta_5y"]), a)[0]
        sens[r["ticker"]] = [[run([r], a, wacc_override=w0 + dw, tg=t)[0]["implied_g"] for t in tgs] for dw in waccs]
    for r in base: assert abs(r["ev_check"]) < 1e-6 and -0.5 < r["implied_g"] < 1.5
    bt = backtest(a); lb = lbo(base, a)
    biggest = max(base, key=lambda x: x["base_fcf"])
    res = dict(generated=str(dt.date.today()), assumptions=a, results=base, flat_wacc_9pct=flat9, sens_waccs=waccs, sens_tgs=tgs,
               sens=sens, cisco=cis, backtest=bt, lbo=lb, base_rate_mega=mega, base_rate_full=full,
               total_mkt_cap=sum(r["mkt_cap"] for r in base), total_base_fcf=sum(r["base_fcf"] for r in base),
               total_year10_fcf=sum(r["fcf_year10"] for r in base), biggest_fcf=dict(ticker=biggest["ticker"], fcf=biggest["base_fcf"]))
    json.dump(res, open(f"{ROOT}/data/results.json", "w"), indent=1)
    with open(f"{ROOT}/data/results.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rank", "ticker", "mkt_cap_bn", "ev_bn", "base_fcf_bn", "fcf_yield", "wacc", "implied_fcf_cagr_10y", "fcf_multiple_10y",
                    "fcf_year10_bn", "years_to_double", "base_rate_mega_pct", "cap_years_at_15pct", "bubble_index", "mc_prob"])
        for r in base:
            w.writerow([r["rank"], r["ticker"], round(r["mkt_cap"], 1), round(r["ev"], 1), r["base_fcf"], round(r["fcf_yield"], 4),
                        round(r["wacc"], 4), round(r["implied_g"], 4), round(r["fcf_mult"], 1), round(r["fcf_year10"], 1),
                        round(r["years_to_double"], 1) if r["years_to_double"] else "", r["base_rate_mega"], round(r["cap15"], 1),
                        round(r["bubble"]["index"], 0), round(r["mc"]["prob"], 4)])
    print(f"{'#':<3}{'Tkr':<6}{'MktCap':>8}{'FCF0':>7}{'Yld':>6}{'WACC':>6}{'g*':>7}{'x10':>6}{'FCF10':>7}{'BR%':>6}{'CAP':>6}{'BI':>5}{'MC%':>6}")
    for r in base:
        print(f"{r['rank']:<3}{r['ticker']:<6}{r['mkt_cap']:>8.0f}{r['base_fcf']:>7.1f}{r['fcf_yield']:>6.1%}{r['wacc']:>6.1%}{r['implied_g']:>7.1%}"
              f"{r['fcf_mult']:>6.1f}{r['fcf_year10']:>7.0f}{r['base_rate_mega']:>6.1f}{r['cap15']:>6.1f}{r['bubble']['index']:>5.0f}{r['mc']['prob']*100:>6.1f}")
    print("Cisco 2000: implied %.1f%% x%.1f yield %.2f%% | actual FCF CAGR %.1f%% (x%.2f) rev CAGR %.1f%% | CAP15 %.1f BI %.0f" % (
        cis["implied_g"] * 100, cis["fcf_mult"], cis["fcf_yield"] * 100, cis["actual_cagr"] * 100, cis["actual_mult"], cis["rev_cagr"] * 100, cis["cap15"], cis["bubble"]["index"]))
    for b in bt: print("backtest", b["ticker"], {k: round(v, 3) for k, v in b.items() if isinstance(v, float)})
    print("LBO", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in lb.items() if k not in ("inputs", "scenarios")}, [(round(s["fcf_growth"], 3), round(s["irr"], 3)) for s in lb["scenarios"]])


if __name__ == "__main__":
    main()

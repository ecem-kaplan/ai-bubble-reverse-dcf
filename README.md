**In March 2000, Cisco's share price needed 33% annual free-cash-flow growth for ten years. It delivered 6%.**
**Today Tesla's needs 54%, a pace that 0.0% of companies with $25bn+ of sales sustained over ten years in Credit Suisse's 1950-2015 data (sales growth).**
**This repo works the DCF backwards for the Magnificent 7, backtests it on 2015, and ranks who is priced for perfection.**

# The AI Bubble Test: what is the market pricing in?

[![Live demo](https://img.shields.io/badge/live%20demo-open-ffb000?style=for-the-badge)](https://ecem-kaplan.github.io/ai-bubble-reverse-dcf/)
![Python](https://img.shields.io/badge/python-3.9%2B%20stdlib-3776ab) ![Tests](https://img.shields.io/badge/tests-13%20passing-2ee6a6) ![Excel](https://img.shields.io/badge/excel-live%20formulas-217346) ![Data](https://img.shields.io/badge/data-SEC%20EDGAR%20XBRL-0B1F3A) ![Not advice](https://img.shields.io/badge/not%20investment%20advice-ff4d5e)

**[Live demo](https://ecem-kaplan.github.io/ai-bubble-reverse-dcf/)** | [Research note (PDF)](Research_Note.pdf) | [Excel model](AI_Bubble_ReverseDCF.xlsx) | [LinkedIn carousel (PDF)](AI_Bubble_Carousel.pdf)

![Site screenshot](charts/site_screenshot.png)

## Key findings

1. **Tesla needs 54% FCF growth a year for 10 years**: from $3.3bn to about $254bn, 77x. That is 1.7x the largest FCF in the group today (Nvidia, $149bn).
2. **Cisco 2000 is the precedent.** Its intraday peak on 27 Mar 2000 (~$569bn per Cisco) needed 33% a year (17x). Delivered FY2000-10: 6.2% a year (1.8x), with sales up 7.8% a year.
3. **Nvidia is not Cisco 2000.** It needs 10.5%, the least of the seven, with a 4.5% FCF yield (Cisco: 0.9%). **Tesla (54%) and Alphabet (37%) need more than Cisco did.**
4. **Base rates are harsh.** Among companies with $25bn+ of sales (Credit Suisse, 1950-2015, real sales growth): 7.3% sustained 10%+ for ten years, 1.5% sustained 15%+, 0.2% sustained 20%+, none 25%+. Monte Carlo probability that the price is justified: Nvidia 16%, Apple 6%, Microsoft 1%, Meta 0.2%, Amazon, Alphabet and Tesla about 0%.
5. **AI capex is eating the cash.** Alphabet: operating cash flow $179.6bn less capex $159.8bn leaves $19.8bn of FCF (Q3 2026: -$9.1bn, the second negative quarter in a row). Amazon's trailing FCF is -$42.4bn.
6. **The 2015 backtest is humbling.** Dec 2015 prices implied -7% a year for Apple and 4% for Nvidia; they delivered 3.5% and 58%. In five of six cases growth beat what the price implied. Expectations are not destiny: priced for perfection means no room for a miss, not that a miss is coming.
7. **A Tesla take-private does not work on paper.** 6x leverage raises ~$55bn against a $1.46tn EV, so equity would be ~$1.4tn (~26x the largest LBO on record, EA at ~$55bn EV), and the new interest ($4.4bn) exceeds Tesla's FCF ($3.3bn).

## Results (base case: CAPM WACC clamped to 8-11%, terminal growth 3%)

| Rank | Company | Mkt cap ($bn) | Base FCF ($bn) | FCF yield on EV | Implied FCF CAGR (10y) | FCF multiple | Base rate (>$25bn cos) | CAP at 15% (yrs) | Bubble index |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Tesla | 1,485 | 3.3 | 0.2% | **54.4%** | 76.9x | ~0% | >60 | 95 |
| 2 | Alphabet | 3,440 | 19.8 | 0.6% | **36.5%** | 22.5x | ~0% | 36.2 | 90 |
| 3 | Amazon* | 2,804 | 38.2* | 1.3% | **27.6%** | 11.4x | 0.2% | 25.5 | 81 |
| 4 | Meta | 1,802 | 28.6 | 1.6% | **23.2%** | 8.1x | 0.2% | 19.3 | 74 |
| 5 | Microsoft | 3,263 | 60.0 | 1.8% | **19.8%** | 6.1x | 1.5% | 15.0 | 56 |
| 6 | Apple | 4,776 | 136.1 | 2.9% | **13.6%** | 3.6x | 7.3% | 8.6 | 26 |
| 7 | Nvidia | 3,315 | 148.7 | 4.5% | **10.5%** | 2.7x | 27.5% | 5.6 | 8 |
| | *Cisco, Mar 2000* | *569* | *5.1* | *0.9%* | *33.0%* | *17.4x* | *~0%* | *33.9* | *72* |

\*Amazon's trailing FCF is negative, so a normalised FY2024 base of $38.2bn is used (unverified). If the capex is permanent, its number is worse.
**Base rate** = share of 10-year windows with at least the implied real growth (deflated at 2.5%), sales above $25bn, rounded down to the 5-point bin (generous to the company). **CAP** = market-implied years of 15% FCF growth, then fade to terminal growth, that justify the EV. **Bubble index** = 40% implied-growth rarity + 20% FCF yield + 20% capex/OCF + 20% EV/FCF (anchors in the workbook sheet `BubbleIndex`; FCF yield and EV/FCF are mirror images, so check the weights before quoting a ranking).

## Method

1. EV = market cap (price x shares) minus net cash.
2. FCF grows at a constant `g` for 10 years, then at terminal growth `tg`:
   `EV = sum(t=1..10) F0(1+g)^t/(1+w)^t + F0(1+g)^10 (1+tg)/(w-tg)/(1+w)^10`. Solve `g` by bisection.
3. Discount rate: CAPM cost of equity, Blume-adjusted beta, risk-free 4.85%, ERP 4.5%, clamped to 8-11%. Debt is at most about 10% of capital for all seven (Amazon highest), so WACC is close to the cost of equity. Raw CAPM for Nvidia (13.3%) and Tesla (11.5%) is above the cap, which flatters them.
4. Robustness: with a flat 9% WACC the ranking is unchanged. Across WACC +/-2 points and terminal growth 2-4%, Tesla needs 45-61% and Nvidia 4.7-15% (grid only; outside it the numbers move). Bull/Bear scenarios (WACC -/+1pt, terminal g 3.5%/2.5%) are in the workbook and the site.
5. Monte Carlo: 20,000 draws of 10-year real growth from the Credit Suisse >$25bn distribution (uniform inside each 5-point bin) + inflation (+ optional FCF-over-sales uplift), valued with the same DCF.
6. Backtest: the same method on Dec 2015 market caps (flat 9% WACC, EV = market cap) vs FCF CAGR actually delivered 10 years later.
7. AI capex lens: capex/revenue, FCF conversion, and the new revenue each year's capex must generate to earn the WACC over a 6-year life.

## Data and verification

Every input, source and date is in [`data/inputs.csv`](data/inputs.csv), `data/cisco.csv`, `data/backtest.csv` and the workbook `Sources` sheet.

- **FCF, trailing 12 months (to Sep/Oct 2026): confirmed against the SEC EDGAR XBRL API** by `src/fetch_data.py` (output `data/sec_xcheck.csv`): NVDA 148.72, MSFT 59.96, AAPL 136.06, GOOGL 19.75, META 28.65, TSLA 3.30 ($bn), all matching the aggregator.
- Prices, shares, net cash, beta: stockanalysis.com (17 Dec 2026 close; page dated 18 Dec), market caps cross-checked at companiesmarketcap.com.
- Amazon TTM FCF -$42.4bn: company Q3 2026 release. Base rates: Mauboussin & Callahan, *The Base Rate Book* (Credit Suisse, 26 Sep 2016), Exhibit 4. Cisco: Cisco heritage site, 10-Q (Apr 2000), FY2000 10-K, FY2010 earnings release.
- A weekly GitHub Action (`.github/workflows/refresh.yml`) re-pulls FCF from SEC, re-runs the model and tests, and updates the site's "model built" stamp. Prices are not auto-refreshed (the free Stooq feed now blocks scripts).

**Open items (unverified):** Amazon's $38.2bn normalised base; Alphabet's price differs by source (279.92 vs 275.29) and Alphabet's own release was not opened (IR page returned HTTP 429), though its FCF matches SEC XBRL; "total debt" on the aggregator includes leases (e.g. Microsoft $133.9bn vs $35.5bn financial debt in XBRL); 17 Dec 10Y Treasury close (14 Dec 4.85% used); Cisco peak market cap (differs by source), FY2000 cash flow read from a filing snippet, FY2010 capex rounded, 2000 risk-free and beta assumed; Nvidia's FY2016 capex and Microsoft's FY2016 base year in the backtest; Tesla EBITDA definition and the largest-LBO benchmark; **dotcom basket (Intel, Oracle, Microsoft, Qualcomm) not built** because 2000 market caps and cash flows could not be sourced.

## Files

| File | What it is |
|---|---|
| `index.html` | Interactive page (one file, no dependencies, works on mobile): Reverse DCF with custom ticker, Cisco 2000, base rates, Monte Carlo, backtest, AI capex, Tesla take-private, bubble-index gauge, "Share result" button |
| `AI_Bubble_ReverseDCF.xlsx` | Live formulas, blue inputs: Summary, Assumptions, Inputs, 7 company sheets, Cisco2000, BaseRates, Scenarios, AI_Capex, BubbleIndex, Backtest, TSLA_LBO, Sensitivity, Solver (bisection in formulas), Sources |
| `Research_Note.pdf` | 10-page equity-research-style note |
| `AI_Bubble_Carousel.pdf`, `carousel.html`, `charts/` | 8-slide LinkedIn carousel (1080x1350), slide PNGs, charts |
| `src/reverse_dcf.py` | Python model (stdlib only) |
| `src/fetch_data.py` | SEC XBRL cross-check (stdlib) |
| `src/build_xlsx.py`, `src/build_assets.py` | Workbook (with Excel-vs-Python check), site, carousel, note |
| `tests/` | Solver and model unit tests |

## Run it

```bash
python3 src/reverse_dcf.py                  # ranking + data/results.json
python3 -m unittest discover -s tests -v    # 13 tests
python3 src/fetch_data.py                   # SEC cross-check (add --apply to take SEC FCF)
pip install -r requirements.txt
python3 src/build_xlsx.py --verify          # workbook + Excel-vs-Python check
python3 src/build_assets.py --render        # site, carousel, note, PNG/PDF (needs Google Chrome)
```

Open `index.html` in a browser, or enable GitHub Pages on the repo root.

## Limitations

- Constant 10-year growth is a simplification; real FCF is lumpy and can fade. The point is the order of magnitude.
- Trailing FCF is a poor base when capex surges (the AI story), which penalises Alphabet, Amazon, Meta and Tesla versus mid-cycle cash flow.
- Base rates cover **sales**, 1950-2015, with some survivorship bias; they do not rule out that AI is a genuine discontinuity. The Monte Carlo is a statement about history's distribution, not a forecast.
- No stock-based-compensation adjustment, buybacks, dilution or segment optionality (AWS, Azure, Waymo).
- The bubble index weights are judgement calls.
- A reverse DCF says what is priced in, not whether it will happen.

## Not investment advice

An educational project built from public information by a student. It is not a recommendation to buy, sell or hold any security. The assumptions are mine; change them in the workbook or on the site and see what moves.

Built by Ecem Kaplan.

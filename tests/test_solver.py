"""Unit tests for the reverse-DCF solver. Run: python3 -m unittest discover -s tests -v"""
import math, os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import reverse_dcf as m


def brute_ev(f0, g, w, tg, n):
    pv = sum(f0 * (1 + g) ** t / (1 + w) ** t for t in range(1, n + 1))
    return pv + f0 * (1 + g) ** n * (1 + tg) / (w - tg) / (1 + w) ** n


class TestEV(unittest.TestCase):
    def test_closed_form_matches_explicit_sum(self):
        for g in (-0.2, 0.0, 0.05, 0.09, 0.3, 0.8):
            self.assertAlmostEqual(m.ev_model(10, g, 0.09, 0.03, 10), brute_ev(10, g, 0.09, 0.03, 10), places=9)

    def test_growth_equals_discount_rate(self):  # q == 1 branch
        self.assertAlmostEqual(m.ev_model(10, 0.09, 0.09, 0.03, 10), brute_ev(10, 0.09, 0.09, 0.03, 10), places=9)

    def test_zero_growth_is_gordon_like(self):
        self.assertAlmostEqual(m.ev_model(1, 0.0, 0.10, 0.0, 10), 1 / 0.10, places=9)  # perpetuity at 10%


class TestSolver(unittest.TestCase):
    def test_roundtrip(self):
        for g in (-0.1, 0.02, 0.15, 0.54):
            ev = m.ev_model(5, g, 0.1, 0.03, 10)
            self.assertAlmostEqual(m.solve_g(5, ev, 0.1, 0.03, 10), g, places=7)

    def test_monotonic_in_ev(self):
        a = m.solve_g(10, 500, 0.09, 0.03, 10); b = m.solve_g(10, 900, 0.09, 0.03, 10)
        self.assertLess(a, b)

    def test_higher_wacc_needs_more_growth(self):
        self.assertLess(m.solve_g(10, 800, 0.08, 0.03, 10), m.solve_g(10, 800, 0.11, 0.03, 10))

    def test_cap_roundtrip_and_cap_limit(self):
        ev = m.ev_model(10, 0.15, 0.09, 0.03, 12.5)
        self.assertAlmostEqual(m.solve_cap(10, ev, 0.09, 0.03, 0.15), 12.5, places=5)
        self.assertEqual(m.solve_cap(0.1, 1e9, 0.09, 0.03, 0.15), 60.0)


class TestModelOutputs(unittest.TestCase):
    def test_all_companies_reprice_exactly(self):
        rows, a = m.load()
        for r in m.run(rows, a):
            self.assertLess(abs(r["ev_check"]), 1e-6)
            self.assertTrue(-0.5 < r["implied_g"] < 1.5)

    def test_wacc_clamp(self):
        _, a = m.load()
        w, _, _ = m.wacc_capm(2.32, a); self.assertEqual(w, a["wacc_cap"])
        w, _, _ = m.wacc_capm(0.1, a); self.assertEqual(w, a["wacc_floor"])

    def test_base_rate_lookup(self):
        mega, _ = m.base_rate_tables()
        self.assertAlmostEqual(m.share_at_least(mega, 50.6), 0.0, places=6)   # >45 bin
        self.assertAlmostEqual(m.share_at_least(mega, 20.2), 0.2, places=6)   # >=20
        self.assertAlmostEqual(m.share_at_least(mega, 7.8), 27.5, places=6)   # >=5

    def test_bubble_index_bounds(self):
        hi = m.bubble_index(50, 0.0, 0.0, 1.5, 1000, 0.05)["index"]; lo = m.bubble_index(0, 30, 0.08, 0.0, 5, 0.05)["index"]
        self.assertAlmostEqual(hi, 100.0, places=6); self.assertAlmostEqual(lo, 0.0, places=6)

    def test_cisco_delivered_below_implied(self):
        _, a = m.load(); mega, _ = m.base_rate_tables(); c = m.cisco(a, mega)
        self.assertGreater(c["implied_g"], c["actual_cagr"] * 3)

    def test_monte_carlo_is_deterministic_and_bounded(self):
        _, a = m.load(); mega, _ = m.base_rate_tables()
        p1 = m.mc_prob(100, 3000, 0.09, 0.03, a, mega, n_draws=3000, seed=1)[0]; p2 = m.mc_prob(100, 3000, 0.09, 0.03, a, mega, n_draws=3000, seed=1)[0]
        self.assertEqual(p1, p2); self.assertTrue(0 <= p1 <= 1)


if __name__ == "__main__":
    unittest.main()

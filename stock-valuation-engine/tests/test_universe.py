import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import yaml
from engine import run, sync_grid

CFG = pathlib.Path(__file__).resolve().parents[1] / "config" / "tickers.yaml"


def _cfg():
    return yaml.safe_load(CFG.read_text())


def test_yaml_is_in_sync_with_grid():
    assert CFG.read_text() == sync_grid.build_yaml(), "run `python -m engine.sync_grid`"


def test_section_targets_sum_to_100pct():
    assert abs(sum(s["target_pct"] for s in _cfg()["sections"]) - 1.0) < 1e-9


def test_layer_weights_sum_to_one():
    for s in _cfg()["sections"]:
        for l in s["layers"]:
            if l["tickers"]:
                assert abs(sum(t["weight"] for t in l["tickers"]) - 1.0) < 1e-4, l["name"]


def test_no_non_equity_placeholders_fetched():
    syms = {r["symbol"] for r in run.flatten_watchlist(_cfg())}
    assert not syms & {"BTC", "GOLD", "CASH"}


def test_one_row_per_symbol_and_weights_conserved():
    rows = run.flatten_watchlist(_cfg())
    syms = [r["symbol"] for r in rows]
    assert len(syms) == len(set(syms))
    fanuy = next(r for r in rows if r["symbol"] == "FANUY")
    assert fanuy["portfolio_weight"] > 0
    equity_total = sum(r["portfolio_weight"] for r in rows)
    btc_gold_cash = 0.24 * 0.90 + 0.10 + 0.10
    assert abs(equity_total + btc_gold_cash - 1.0) < 1e-3

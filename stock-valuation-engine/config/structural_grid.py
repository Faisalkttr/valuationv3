"""
[repo note] NVDA kept in AI/SEMIS Layer 1 (core); Abu Dhabi-listed tickers (ADPORTS.AD,
ADNOCGAS.AB) removed by request.
5801.T in the upstream grid is Furukawa Electric (already held as FUWAY); the
Fujikura named in the protocol text is 5803.T, so 5803.T is used here.

Structural Allocation Grid — WATCHLIST-MAXIMAL BUILD (v4.4 with ROBOTICS & INFRA EXPANSION)
Pure data encoding (sections -> layers -> target weights -> tickers ->
protocol/thesis). No Streamlit, no network calls; safe to import anywhere.
Core portfolio (sums to 100%):
INFRA 13% + ENERGY & COMMODITY 17% + AI/SEMIS 9% + EM 7%
Biz & Futuristic Overlay 5% + ROBOTICS 5%
BTC 24% + GOLD 10% + CASH 10% = 100%
"""

SECTIONS = {
    "INFRA": {
        "target_pct": 0.13,
        "layers": {
            "Layer 1: Hard Assets & Global Freight": {
                "weight": 0.35,
                "tickers": ["TPL", "ICTEF", "CNI", "CP", "UNP", "MATX", "DSV.CO", "RYN"],
                "protocol": "Landowners, royalty engines, maritime ports, and Class I transcontinental freight rail networks; Jones Act maritime shipping (MATX) and global freight forwarding / contract logistics integration (DSV).",
            },
            "Layer 2: Electrification, Grid & AI-Power": {
                "weight": 0.40,
                "tickers": [
                    "LIN", "ABBN.SW", "SU.PA", "GEV", "ETN", "NVT", "CEG", "PWR",
                    "PRY.MI", "5803.T", "VRT", "AGX", "PH", "BE", "AI.PA",
                    "FUWAY", "ZBRA", "TER", "HUBB", "ERII", "GRID.TO", "POWL"
                ],
                "satellites": ["PH", "BE", "FUWAY", "ZBRA", "TER", "HUBB", "ERII", "GRID.TO", "POWL"],
                "protocol": "Industrial gases, power electrification, grid equipment, clean nuclear for data centers, HV/subsea cabling (PRY.MI), AI-DC optical/power cabling (Fujikura), DC power & liquid cooling (VRT), power EPC (PWR, AGX), motion control & power products (PH, NVT), gases (LIN). Additions: AI-factory networking/sensing (ZBRA, TER, HUBB), grid modernization (ERII, GRID/TANTALUS), power components (POWL, FUWAY).",
            },
            "Layer 3: Water & Environmental": {
                "weight": 0.10,
                "tickers": ["XYL", "ECL", "WM", "RSG", "CWCO", "BMI", "LNN"],
                "satellites": ["CWCO", "BMI", "LNN"],
                "protocol": "Water scarcity & waste oligopolies: smart metering (BMI), treatment (XYL), process chemistry (ECL), waste duopoly (WM/RSG), niche desalination (CWCO).",
            },
            "Layer 4: Cyber, Networking & Edge": {
                "weight": 0.15,
                "tickers": [
                    "ANET", "FTNT", "CHKP", "CRWD", "ZS", "PANW", "OKTA",
                    "ADTN", "CALX", "HLIT", "ALAB", "CRDO"
                ],
                "satellites": ["ADTN", "CALX", "HLIT", "ALAB", "CRDO"],
                "core_eligible": ["PANW"],
                "protocol": "Zero-trust perimeter and AI-factory networking: switching (ANET), platform security (PANW/CRWD/FTNT), identity (OKTA); broadband-access satellites (ADTN/CALX/HLIT/ALAB/CRDO). FTNT/CHKP and CRWD/ZS were either/or pairs -- BOTH members kept; layer weight is a shared ceiling.",
            },
        },
    },
    "ENERGY & COMMODITY": {
        "target_pct": 0.17,
        "layers": {
            "Layer 1: Monetary Royalties": {
                "weight": 0.30,
                "tickers": ["FNV", "WPM", "BSM", "DMLP", "AEM"],
                "satellites": ["BSM", "DMLP", "AEM"],
                "protocol": "Precious metals streaming and asset-light gold/silver royalty engines; BSM/DMLP add an energy/mineral royalty tail.",
            },
            "Layer 2: Baseload & Nuclear Fuel": {
                "weight": 0.40,
                "tickers": ["CCJ", "UUUU", "CNQ", "XOM", "SU", "EQT", "CVX", "CNR.TO", "IMO", "DINO", "DTM", "NTOIY"],
                "satellites": ["CVX", "CNR.TO", "IMO", "DINO", "DTM", "NTOIY"],
                "light_only": ["XOM"],
                "protocol": "Uranium pure-plays for nuclear baseload (CCJ, UUUU), oil sands, natural gas, and integrated supermajors. XOM = Light weighting only, per grid. CVX kept on the watchlist as alternate supermajor expression.",
            },
            "Layer 3: Industrial & Critical Materials": {
                "weight": 0.30,
                "tickers": [
                    "FCX", "SCCO", "BHP", "NEM", "STLD", "CAT", "3750.HK",
                    "COP", "NUE", "HBM", "AA", "ALB", "ALM", "LYL.AX",
                    "ADM", "CTVA", "LYSCF"
                ],
                "satellites": ["COP", "NUE", "HBM", "AA", "ALB", "ALM", "LYL.AX", "ADM", "CTVA", "LYSCF"],
                "protocol": "Copper/iron mining for global electrification, efficient steel, heavy machinery, batteries/storage (CATL 3750.HK), aluminum, lithium, tungsten, and mining engineering services. COP/NUE retained on the watchlist.",
            },
        },
    },
    "AI/SEMIS": {
        "target_pct": 0.09,
        "layers": {
            "Layer 1: Physical Monopolies, Foundry & Materials": {
                "weight": 0.45,
                "tickers": ["TSM", "ASML", "SHECY", "ENTG", "GFS", "NVDA", "6920.T", "AXTI", "ALMU", "AMKR"],
                "satellites": ["6920.T", "AXTI", "ALMU", "AMKR"],
                "protocol": "Structural monopolies in advanced foundries, EUV lithography systems, silicon wafers, and EUV mask inspection; materials/filtration (ENTG) and differentiated foundry (GFS); photonics/substrate satellites (AXTI, ALMU -- verify).",
            },
            "Layer 2: Architecture, Robotics, Edge & Memory": {
                "weight": 0.30,
                "tickers": ["AVGO", "CDNS", "QCOM", "FANUY", "8035.T", "SNPS", "MRAM", "AMBA", "PENG", "LSCC"],
                "satellites": ["MRAM", "AMBA", "PENG", "LSCC"],
                "protocol": "Custom AI ASICs, EDA software, edge AI silicon, industrial factory robotics; memory IP/security (MRAM), edge vision (AMBA), AI memory modules (PENG).",
            },
            "Layer 3: Velocity Applications": {
                "weight": 0.15,
                "tickers": ["NOW", "STX"],
                "protocol": "Enterprise generative AI workflow automation and high-capacity mass cloud storage. (PANW moved to INFRA Layer 4 when cyber was consolidated; still in universe and still core-eligible.)",
            },
            "Layer 4: Vertical Software & Data Monopolies": {
                "weight": 0.10,
                "tickers": ["VRSN", "MANH", "WTC.AX", "DSGX", "FDS", "KXS.TO", "TRMB", "IKTSY"],
                "satellites": ["KXS.TO", "TRMB", "IKTSY"],
                "protocol": "Toll-booth data monopolies: .com/.net registry (VRSN), supply-chain and logistics software (Manhattan, Kinaxis, Descartes), financial data (FactSet), geospatial (Trimble), and quality-certification infrastructure (Intertek).",
            },
        },
    },
    "EM": {
        "target_pct": 0.07,
        "layers": {
            "Layer 1: INDIA": {
                "weight": 0.50,
                "tickers": [
                    "ABB.NS", "SIEMENS.NS", "POWERINDIA.NS", "CGPOWER.NS", "DIXON.NS", "KAYNES.NS",
                    "HFCL.NS", "CONCOR.NS", "SUNPHARMA.NS", "HCLTECH.NS", "PIIND.NS", "STLTECH.NS",
                    "PRECWIRE.NS", "MTARTECH.NS", "HINDCOPPER.NS", "DIACABS.NS"
                ],
                "satellites": ["PIIND.NS", "STLTECH.NS", "PRECWIRE.NS", "MTARTECH.NS", "HINDCOPPER.NS", "DIACABS.NS"],
                "protocol": "Indian capex/EMS super-cycle: grid & electrification (CG Power, Hitachi, HFCL, Sterlite, Precision Wires), electronics manufacturing (Dixon, Kaynes, MTAR), resources/logistics (Hindustan Copper, Concor), quality consumption (Sun Pharma, HCLTech, PI Industries).",
            },
            "Layer 2: GCC": {
                "weight": 0.20,
                "tickers": ["2222.SR", "2082.SR", "7010.SR"],
                "protocol": "Cash-generative regional energy, natural gas processing, water desalination, and telecom/digital infrastructure recycling petrodollars into growth.",
            },
            "Layer 3: Other Jurisdictions": {
                "weight": 0.30,
                "tickers": [
                    "TLK", "VALE", "0883.HK", "CSUAY", "0941.HK", "BABAF", "YPF",
                    "INDO", "ISDE.L", "HIJP", "KAP.IL"
                ],
                # CEO / CHL removed: delisted from the NYSE in 2021; the live lines are
                # 0883.HK (CNOOC) and 0941.HK (China Mobile), already listed above.
                "satellites": ["INDO", "ISDE.L", "HIJP", "KAP.IL"],
                "protocol": "Resource-rich EM + China value: iron ore (Vale), Indonesian telecom (TLK/INDO), Chinese cash traps (Alibaba/BABAF, China Mobile/0941.HK, Shenhua/CSUAY, CNOOC/0883.HK), LatAm energy (YPF), diversified EM infra (ISDE, HIJP, KAP).",
            },
        },
    },
    # --- SECTION: ROBOTICS (5%) ---
    "ROBOTICS": {
        "target_pct": 0.05,
        "layers": {
            "Layer 1: Motion, Actuation & Factory Logistics": {
                "weight": 0.35,
                "tickers": ["FANUY", "6268.T", "6594.T", "6273.T", "6383.T"],
                "protocol": "Embodied-AI picks & shovels: precision reducers, servos & motion control (Fanuc, Nabtesco 6268.T, Nidec 6594.T), pneumatics/automation (SMC 6273.T), and automated logistics/warehousing (Daifuku 6383.T).",
            },
            "Layer 2: Sense, Control & Digital Twin": {
                "weight": 0.20,
                "tickers": ["OMRNY", "CGNX", "AME", "DSY.PA"],
                "core_eligible": ["AME", "CGNX"],
                "protocol": "Machine vision (Cognex), industrial automation/sensors (Omron), precision measurement/testing (AMETEK), and 3D design/digital twin software (Dassault).",
            },
            "Layer 3: Edge & Power Silicon": {
                "weight": 0.30,
                # ASX = ASE Technology Holding (Global OSAT/Advanced Packaging Monopoly)
                "tickers": ["IFX.DE", "NXPI", "MCHP", "TXN", "RNECY", "ARM", "ASX"],
                "protocol": "Power management & MCUs for industrial edge (Infineon, NXP, Microchip, TI, Renesas), CPU architecture (ARM), and advanced semiconductor packaging/testing (ASE Technology).",
            },
            "Layer 4: EMS & Integration": {
                "weight": 0.15,
                "tickers": ["FLEX", "JBL", "TEL"],
                "protocol": "Electronics Manufacturing Services (Flex, Jabil) and industrial connectivity/interconnects (TE Connectivity). The 'hands' that build and wire the factory — pays off on reshoring/sovereignty capex regardless of which model wins.",
            },
        },
    },
    # ----------------------------------
    "Business & Futuristic Overlay": {
        "target_pct": 0.05,
        "layers": {
            "NVO": {
                "weight": 0.30,
                "tickers": ["NVO"],
                "protocol": "Global metabolic healthcare leader dominating GLP-1/obesity/diabetes secular growth engines.",
                "core_eligible": ["NVO"],
            },
            "AZN": {
                "weight": 0.20,
                "tickers": ["AZN"],
                "protocol": "Advanced oncology, complex rare disease therapeutics, and deep biopharmaceutical pipeline depth.",
            },
            "ISRG": {
                "weight": 0.20,
                "tickers": ["ISRG"],
                "protocol": "Structural monopoly in da Vinci robotic-assisted minimally invasive surgery ecosystems.",
            },
            "TMO": {
                "weight": 0.15,
                "tickers": ["TMO"],
                "protocol": "The universal foundational provider of life sciences tools, reagents, and laboratory equipment.",
            },
            "RHHBY": {
                "weight": 0.15,
                "tickers": ["RHHBY"],
                "protocol": "Roche ADR -- oncology and diversified pharma depth.",
            },
        },
    },
    "BTC": {
        "target_pct": 0.24,
        "layers": {
            "Core: Cold Wallet": {
                "weight": 0.90,
                "tickers": ["BTC"],
                "protocol": "Cold wallet. Self-custodied monetary position, no counterparty.",
            },
            "Equity Satellites (capped)": {
                "weight": 0.10,
                "tickers": ["MSTR", "RIOT", "3350.T"],
                "satellites": ["MSTR", "RIOT", "3350.T"],
                "protocol": "High-volatility BTC expressions (treasury vehicle, miner). Capped satellite sleeve; trim into NAV-premium strength.",
            },
        },
    },
    "GOLD": {"target_pct": 0.10, "tickers": ["GOLD"], "protocol": "Physical. Monetary hedge, no counterparty."},
    "CASH": {"target_pct": 0.10, "tickers": ["CASH"], "protocol": "Tactical Parking / Dry Powder. Drawdowns only."},
}

# No separate satellite tier -- everything lives inside SECTIONS above.
SATELLITE = {}


# Relative sizing inside a layer. A layer's weight is a CEILING shared by every
# ticker in it, so each ticker gets: ceiling x (its relative weight / sum of
# relative weights in the layer). Core names count 1.0, satellites and
# "light_only" names count SATELLITE_FACTOR. A layer may also carry an explicit
# "ticker_weights": {ticker: relative_weight} dict to override this.
SATELLITE_FACTOR = 0.5


def _relative_weights(layer: dict) -> dict:
    tickers = layer["tickers"]
    explicit = layer.get("ticker_weights") or {}
    satellites = set(layer.get("satellites", []))
    light = set(layer.get("light_only", []))
    rel = {}
    for t in tickers:
        if t in explicit:
            rel[t] = float(explicit[t])
        elif t in satellites or t in light:
            rel[t] = SATELLITE_FACTOR
        else:
            rel[t] = 1.0
    total = sum(rel.values())
    if total <= 0:
        rel = {t: 1.0 for t in tickers}
        total = float(len(tickers))
    return {t: w / total for t, w in rel.items()}


def flatten_universe() -> list[dict]:
    """
    Flattens SECTIONS (+ SATELLITE, empty) into one row-per-ticker list.

    effective_weight = section target x layer weight (the layer CEILING, shared by
    every ticker in the layer; kept for backward compatibility).
    target_weight    = that ceiling split across the layer's tickers (see
    _relative_weights). Summed over all rows it equals 100% of the portfolio, so
    it is the number to use for sizing dollars and per-position limits.
    """
    rows = []
    for section_name, section in SECTIONS.items():
        target_pct = section.get("target_pct")
        if "layers" in section:
            for layer_name, layer in section["layers"].items():
                satellites = set(layer.get("satellites", []))
                split = _relative_weights(layer)
                ceiling = (target_pct or 0) * layer["weight"]
                for ticker in layer["tickers"]:
                    rows.append({
                        "ticker": ticker,
                        "section": section_name,
                        "layer": layer_name,
                        "layer_weight": layer["weight"],
                        "section_target_pct": target_pct,
                        "effective_weight": ceiling,
                        "target_weight": ceiling * split[ticker],
                        "protocol": layer.get("protocol", ""),
                        "group": "core",
                        "role": "satellite" if ticker in satellites else "core",
                    })
        else:
            for ticker in section["tickers"]:
                rows.append({
                    "ticker": ticker,
                    "section": section_name,
                    "layer": section_name,
                    "layer_weight": 1.0,
                    "section_target_pct": target_pct,
                    "effective_weight": target_pct or 0,
                    "target_weight": (target_pct or 0) / len(section["tickers"]),
                    "protocol": section.get("protocol", ""),
                    "group": "core",
                    "role": "core",
                })
    return rows


def aggregate_by_ticker(rows: list[dict] | None = None) -> dict:
    """
    One entry per unique ticker, summing target_weight across every layer it
    appears in (e.g. FANUY sits in both AI/SEMIS and ROBOTICS). Returns
    {ticker: {"target_weight", "section", "layer", "role", "placements"}} where
    section/layer name the largest placement.
    """
    rows = rows if rows is not None else flatten_universe()
    out = {}
    for r in rows:
        e = out.setdefault(r["ticker"], {"target_weight": 0.0, "placements": [], "_best": -1.0})
        e["target_weight"] += r["target_weight"]
        e["placements"].append(f"{r['section']} / {r['layer']}")
        if r["target_weight"] > e["_best"]:
            e["_best"] = r["target_weight"]
            e.update(section=r["section"], layer=r["layer"], role=r["role"])
    for e in out.values():
        e.pop("_best", None)
    return out


NON_EQUITY_TICKERS = {"BTC", "GOLD", "CASH"}

# Updated Core Eligible to include Robotics monopolies (ASE is a global OSAT monopoly)
# and key Infra/Cyber names from latest grid
CORE_ELIGIBLE_TICKERS = {
    "TPL", "ICTEF", "CNI", "CP", "FNV", "WPM", "TSM", "ASML", "PANW",
    "NVO", "XYL", "WM", "RSG", "AME", "CGNX", "ASX",
}

# Backward compat
CORE_SECTIONS = SECTIONS
GRID = SECTIONS
SAT = SATELLITE
NON_EQUITY = NON_EQUITY_TICKERS
CORE_ELIGIBLE = CORE_ELIGIBLE_TICKERS
UNIVERSE = flatten_universe()
SECTION_TARGETS = {n: s.get("target_pct") for n, s in SECTIONS.items()}

__all__ = [
    "SECTIONS", "CORE_SECTIONS", "GRID", "SATELLITE", "SAT",
    "flatten_universe", "aggregate_by_ticker", "SATELLITE_FACTOR", "UNIVERSE", "NON_EQUITY_TICKERS", "NON_EQUITY",
    "CORE_ELIGIBLE_TICKERS", "CORE_ELIGIBLE", "SECTION_TARGETS",
]


def __getattr__(name):
    if name.startswith("__") and name.endswith("__"):
        raise AttributeError(name)
    raise AttributeError(f"module 'structural_grid' has no attribute {name!r}.")

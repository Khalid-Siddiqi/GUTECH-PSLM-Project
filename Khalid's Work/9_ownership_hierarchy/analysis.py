"""
Experiment 9: analysis behind the paper
"The hierarchy of durable goods ownership in Pakistan: a Mokken scale analysis of HIES 2024-25".

Run from this folder:  python analysis.py   (about 5-10 minutes)

Inputs  : ../0_household_master/outputs/household_master.csv, ../../HIES 2024_2025/Stata data/sec_05m1_housingchar.dta
Outputs : figures/*.pdf (+ .png), tables/*.csv, paper/numbers.tex and paper/tab_*.tex (read by paper/main.tex)

Unit of analysis: the household. Every share and every scaling coefficient is weighted by the household weight.
Items: every Section 7 durable owned by 1.5%-90% of households, plus a smartphone (any member) and a laptop or desktop
computer (Section 5M1). Segments: the World Bank lines in 2023 PPP dollars, as in Experiment 7.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import norm, spearmanr

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
DATA = WORK.parent / "HIES 2024_2025" / "Stata data"
FIG, TAB, TEX = HERE / "figures", HERE / "tables", HERE / "paper"
for p_ in (FIG, TAB, TEX):
    p_.mkdir(exist_ok=True)

PPP_2023, CPI_2023 = 59.2849, 343.42108
RS = PPP_2023 * (386.80386 + 400.51819) / 2 / CPI_2023
DAYS = 365 / 12
LINES = np.array([3.00, 4.20, 8.30, 28.0]) * 304.702 / 270.970
NAMES = ["Extreme poor", "Poor", "Vulnerable", "Middle class", "Affluent"]
K = range(1, 6)

d = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False)
h5 = (pd.read_stata(DATA / "sec_05m1_housingchar.dta", convert_categoricals=False,
                    columns=["hhcode", "s5m1q10", "s5m1q115a", "s5m1q116a"]).set_index("hhcode").reindex(d.hhcode))
W = d.weight.to_numpy()
PSU, STRATUM = d.prcode.to_numpy(), d.stratum.to_numpy()
pp = (d.exp_per_person / DAYS / RS).to_numpy()
CLS = np.searchsorted(LINES, pp, side="right") + 1
URB = (d.region == "urban").to_numpy()
num = {}


def put(name, value, fmt="{:.1f}"):
    num[name] = value if isinstance(value, str) else fmt.format(value)


def lc(name):
    """Lower-case a good's name for running text, keeping acronyms (CRT, LCD/LED, UPS)."""
    return " ".join(w if w.strip("()").isupper() else w.lower() for w in name.split())


def share(mask, within=None):
    within = np.ones(len(d), bool) if within is None else np.asarray(within)
    return W[np.asarray(mask) & within].sum() / W[within].sum() * 100


put("nsample", len(d), "{:,}"); put("hhM", W.sum() / 1e6)

# ------------------------------------------------------------------ the item pool
LABEL = {"own_iron": "Iron", "own_washing_machine": "Washing machine", "own_chair": "Chair", "own_table": "Table",
         "own_refrigerator": "Refrigerator", "own_sewing_machine": "Sewing machine", "own_stove": "Stove",
         "own_watch": "Watch", "own_donkey_pump": "Donkey pump", "own_lcd_led": "LCD/LED television",
         "own_television": "Television (CRT)", "own_solar_panel": "Solar panel", "own_air_cooler": "Air cooler",
         "own_dryer": "Dryer", "own_heater": "Heater", "own_microwave": "Microwave", "own_turbine": "Turbine",
         "own_ups": "UPS", "own_air_conditioner": "Air conditioner", "own_geyser": "Geyser", "own_car": "Car",
         "own_bicycle": "Bicycle", "own_freezer": "Freezer", "own_cooking_range": "Cooking range",
         "own_animal_cart": "Animal cart", "own_radio": "Radio", "own_water_filter": "Water filter",
         "own_tractor_trolley": "Tractor/trolley", "own_knitting_machine": "Knitting machine",
         "own_motorcycle": "Motorcycle", "own_fan": "Fan", "own_generator": "Generator",
         "own_van_truck_bus": "Van/truck/bus", "own_scooter": "Scooter", "own_motor_boat": "Motor boat"}
ITEM = {}
for c, nm in LABEL.items():
    v = d[c].fillna(0).to_numpy() > 0
    if c == "own_motorcycle":
        v = v | (d.own_scooter.fillna(0).to_numpy() > 0)
    if c == "own_scooter":
        continue
    ITEM[nm] = v
ITEM["Smartphone"] = d.n_own_smartphone.fillna(0).to_numpy() > 0
ITEM["Laptop or computer"] = ((h5.s5m1q115a == 1) | (h5.s5m1q116a == 1)).to_numpy()
prev_all = pd.Series({k: share(v) for k, v in ITEM.items()}).sort_values(ascending=False)
POOL = [k for k, v in prev_all.items() if 1.5 <= v <= 90]
EXCL = [k for k in prev_all.index if k not in POOL]
put("nPool", str(len(POOL))); put("nSectionSeven", "35")
put("excluded", ", ".join(f"{lc(k)} ({prev_all[k]:.1f}\\%)" for k in EXCL))
O = np.column_stack([ITEM[k] for k in POOL]).astype(float)
prev_all.to_csv(TAB / "item_prevalence.csv", header=["pct_households"])


# ------------------------------------------------------------------ weighted Mokken scale analysis
def scal(O, w):
    """Weighted Loevinger coefficients from the joint-ownership matrix: H, H_i (vector) and H_ij (matrix)."""
    w = w / w.sum()
    p = w @ O
    P = (O * w[:, None]).T @ O
    cov = P - np.outer(p, p)
    cmax = np.minimum.outer(p, p) - np.outer(p, p)
    np.fill_diagonal(cov, 0); np.fill_diagonal(cmax, 0)
    Hij = np.divide(cov, cmax, out=np.zeros_like(cov), where=cmax > 0)
    Hi = cov.sum(1) / cmax.sum(1)
    H = cov[np.triu_indices_from(cov, 1)].sum() / cmax[np.triu_indices_from(cmax, 1)].sum()
    return H, Hi, Hij


def aisp(O, w, names, c=0.3):
    """Mokken's automated item selection procedure (bottom-up), repeated on the items left over."""
    left, scales = list(range(O.shape[1])), []
    _, _, Hij_all = scal(O, w)
    while len(left) >= 2:
        sub = Hij_all[np.ix_(left, left)]
        a, b = np.unravel_index(np.argmax(np.triu(sub, 1)), sub.shape)
        if sub[a, b] < c:
            break
        sc = [left[a], left[b]]
        while True:
            best = None
            for j in left:
                if j in sc or (Hij_all[j, sc] <= 0).any():
                    continue
                H_, Hi_, _ = scal(O[:, sc + [j]], w)
                if Hi_.min() >= c and (best is None or H_ > best[0]):
                    best = (H_, j)
            if best is None:
                break
            sc.append(best[1])
        H_, Hi_, _ = scal(O[:, sc], w)
        scales.append(dict(items=[names[i] for i in sc], idx=sc, H=H_))
        left = [i for i in left if i not in sc]
    return scales, [names[i] for i in left]


SCALES, UNSC = aisp(O, W, POOL, 0.3)
print("AISP c=0.3:", [(s["items"], round(s["H"], 3)) for s in SCALES], "unscalable:", UNSC, flush=True)
SC40, UN40 = aisp(O, W, POOL, 0.4)
print("AISP c=0.4:", [(s["items"], round(s["H"], 3)) for s in SC40], flush=True)
put("nScales", str(len(SCALES))); put("nUnscalable", str(len(UNSC)))
put("unscalable", ", ".join(lc(u) for u in UNSC))
put("nScalesFour", str(len(SC40)))
put("mainFourN", str(len(SC40[0]["items"])))
put("dropFour", ", ".join(lc(i) for i in SCALES[0]["items"] if i not in SC40[0]["items"])); put("mainFourH", SC40[0]["H"], "{:.2f}")
MAIN = sorted(SCALES[0]["items"], key=lambda k: -prev_all[k])          # main scale, most owned first
OM = np.column_stack([ITEM[k] for k in MAIN]).astype(float)
H, Hi, Hij = scal(OM, W)
J = len(MAIN)
put("mainN", str(J)); put("mainH", H, "{:.2f}"); put("mainHiMin", Hi.min(), "{:.2f}"); put("mainHiMax", Hi.max(), "{:.2f}")
put("mainHijMin", Hij[np.triu_indices(J, 1)].min(), "{:.2f}")
put("mainItems", ", ".join(lc(m) for m in MAIN))
put("mainHiMinItem", MAIN[int(np.argmin(Hi))].lower()); put("mainHiMaxItem", MAIN[int(np.argmax(Hi))].lower())
put("HiMoto", Hi[MAIN.index("Motorcycle")], "{:.2f}")
put("rs", RS, "{:.2f}")
for i_, l_ in enumerate(LINES, start=1):
    put(f"line{i_}", l_, "{:.2f}")
for k_ in K:
    put(f"seg{k_}", share(CLS == k_))
for si, s in enumerate(SCALES[1:], start=2):
    put(f"scale{si}Items", ", ".join(lc(i) for i in sorted(s["items"], key=lambda k: -prev_all[k])))
    put(f"scale{si}H", s["H"], "{:.2f}"); put(f"scale{si}N", str(len(s["items"])))
# the nine-item scale of the conference paper, for reference
NINE = ["Smartphone", "Washing machine", "Refrigerator", "Motorcycle", "LCD/LED television", "Microwave",
        "Laptop or computer", "Air conditioner", "Car"]
put("nineInMain", str(sum(i in MAIN for i in NINE)))

# standard errors: bootstrap of PSUs within strata (200 replicates)
rng = np.random.default_rng(3)
psu_rows = pd.Series(np.arange(len(d))).groupby([STRATUM, PSU]).apply(np.array)
strata = psu_rows.index.get_level_values(0).to_numpy()
arr = psu_rows.to_numpy()
by_s = {s: np.flatnonzero(strata == s) for s in np.unique(strata)}
Hb, Hib = [], []
for _ in range(200):
    pick = np.concatenate([rng.choice(ix, len(ix)) for ix in by_s.values()])
    rows = np.concatenate(arr[pick])
    h_, hi_, _ = scal(OM[rows], W[rows])
    Hb.append(h_); Hib.append(hi_)
Hse, Hise = np.std(Hb, ddof=1), np.std(Hib, axis=0, ddof=1)
put("mainHse", Hse, "{:.3f}"); put("mainHiseMax", Hise.max(), "{:.3f}")


# ------------------------------------------------------------------ monotonicity and invariant item ordering
def restgroups(R, w, minsize):
    """Merge adjacent rest-score values until each group holds at least `minsize` sample households."""
    vals, groups, cur, n = np.sort(np.unique(R)), [], [], 0
    for v in vals:
        cur.append(v); n += (R == v).sum()
        if n >= minsize:
            groups.append(cur); cur, n = [], 0
    if cur:
        if groups:
            groups[-1] += cur
        else:
            groups.append(cur)
    return [np.isin(R, g) for g in groups]


MINSIZE = int(len(d) / 20)
MINVI = 0.03
tot = OM.sum(1)
mono_viol, mono_checks, mono_maxdrop = 0, 0, 0.0
for i in range(J):
    R = tot - OM[:, i]
    gs = restgroups(R, W, MINSIZE)
    pr = [np.average(OM[g, i], weights=W[g]) for g in gs]
    for a in range(len(gs) - 1):
        mono_checks += 1
        drop = pr[a] - pr[a + 1]
        if drop > MINVI:
            n1, n2 = gs[a].sum(), gs[a + 1].sum()
            z = drop / np.sqrt(pr[a] * (1 - pr[a]) / n1 + pr[a + 1] * (1 - pr[a + 1]) / n2)
            mono_viol += z > norm.ppf(0.95)
        mono_maxdrop = max(mono_maxdrop, drop)
put("monoChecks", str(mono_checks)); put("monoViol", str(int(mono_viol))); put("monoMaxDrop", mono_maxdrop * 100)
iio_rows = []
for i in range(J):
    for j in range(i + 1, J):                      # item i is more common than item j
        R = tot - OM[:, i] - OM[:, j]
        for g in restgroups(R, W, MINSIZE):
            pi_, pj_ = np.average(OM[g, i], weights=W[g]), np.average(OM[g, j], weights=W[g])
            diff = OM[g, j] - OM[g, i]
            se = np.sqrt(np.average((diff - (pj_ - pi_)) ** 2, weights=W[g]) / g.sum())
            viol = (pj_ - pi_ > MINVI) and ((pj_ - pi_) / max(se, 1e-9) > norm.ppf(0.95))
            iio_rows.append(dict(easier=MAIN[i], harder=MAIN[j], diff=pj_ - pi_, viol=viol))
iio = pd.DataFrame(iio_rows)
iio.to_csv(TAB / "iio_checks.csv", index=False)
viol_pairs = iio[iio.viol].groupby(["easier", "harder"]).size()
put("iioChecks", f"{len(iio):,}"); put("iioViol", str(int(iio.viol.sum())))
put("iioViolPairs", str(len(viol_pairs)))
put("iioViolList", "; ".join(f"{lc(a)} and {lc(b)}" for a, b in viol_pairs.index[:4]) if len(viol_pairs) else "none")
viol_items = pd.concat([iio[iio.viol].easier, iio[iio.viol].harder]).value_counts()
put("iioWorst", viol_items.index[0].lower() if len(viol_items) else "none")
vv = iio[iio.viol].copy()
gap = (vv.easier.map(prev_all) - vv.harder.map(prev_all)).abs()
CLIM = {"Air cooler", "Heater", "Air conditioner", "Geyser"}
put("iioNear", (gap < 5).mean() * 100, "{:.0f}")
put("iioClimate", (vv.easier.isin(CLIM) | vv.harder.isin(CLIM)).mean() * 100, "{:.0f}")
put("iioMoto", (vv.easier.eq("Motorcycle") | vv.harder.eq("Motorcycle")).mean() * 100, "{:.0f}")
put("iioNearOrClimate", ((gap < 5) | vv.easier.isin(CLIM) | vv.harder.isin(CLIM)).mean() * 100, "{:.0f}")
put("iioCheckPct", iio.viol.mean() * 100)


def h_transposed(O, w):
    """Weighted H^T (Sijtsma and Meijer): Loevinger's H with households as items, computed over the distinct ownership
    patterns. Households owning none or all of the items are left out."""
    pat, inv = np.unique(O, axis=0, return_inverse=True)
    wp = np.bincount(inv.ravel(), weights=w)
    sc = pat.sum(1)
    keep = (sc > 0) & (sc < O.shape[1])
    pat, wp, sc = pat[keep], wp[keep], sc[keep]
    pr = sc / O.shape[1]                                  # "popularity" of each pattern
    c10 = pat @ (1 - pat).T / O.shape[1]                  # share of items owned by a but not b
    F = np.where(pr[:, None] > pr[None, :], c10.T, 0.0)  # a has the higher score: error = b owns, a does not
    E = np.where(pr[:, None] > pr[None, :], np.outer(1 - pr, pr), 0.0)
    ww = np.outer(wp, wp)
    return 1 - (ww * F).sum() / (ww * E).sum()


HT = h_transposed(OM, W)
put("HT", HT, "{:.2f}")
print(f"main scale H={H:.3f} (SE {Hse:.3f}), HT={HT:.3f}, mono viol {mono_viol}/{mono_checks}, IIO viol "
      f"{int(iio.viol.sum())}/{len(iio)}", flush=True)

# ------------------------------------------------------------------ Table: the main scale
cond = [np.nan] + [W[(OM[:, j] == 1) & (OM[:, j - 1] == 1)].sum() / W[OM[:, j - 1] == 1].sum() * 100 for j in range(1, J)]
tab = pd.DataFrame({"item": MAIN, "own": [prev_all[m] for m in MAIN], "Hi": Hi, "Hise": Hise, "cond": cond,
                    "own_rural": [share(ITEM[m], ~URB) for m in MAIN], "own_urban": [share(ITEM[m], URB) for m in MAIN]})
tab.to_csv(TAB / "main_scale.csv", index=False)
tex = [r"\begin{tabular}{@{}rlrrrrrr@{}}", r"\toprule",
       r"& & \multicolumn{3}{c}{\% of households owning} & & & \\", r"\cmidrule(lr){3-5}",
       r"Rank & Item & All & Urban & Rural & $H_i$ & SE & \% if previous \\", r"\midrule"]
for i, r in tab.iterrows():
    tex.append(f"{i + 1} & {r['item']} & {r.own:.1f} & {r.own_urban:.1f} & {r.own_rural:.1f} & {r.Hi:.2f} & "
               f"{r.Hise:.3f} & {'--' if np.isnan(r.cond) else f'{r.cond:.1f}'} \\\\")
tex += [r"\midrule", f"\\multicolumn{{8}}{{@{{}}l}}{{Scale: $H$ = {H:.2f} (SE {Hse:.3f}); $H^T$ = {HT:.2f}}} \\\\",
        r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_main_scale.tex").write_text("\n".join(tex), encoding="utf-8")

# ------------------------------------------------------------------ Table: all scales found and unscalable items
tex = [r"\begin{tabular}{@{}llrr@{}}", r"\toprule", r"Scale & Items (most owned first) & Items & $H$ \\", r"\midrule"]
for si, s in enumerate(SCALES, start=1):
    items = sorted(s["items"], key=lambda k: -prev_all[k])
    tex.append(f"{si} & \\parbox[t]{{0.62\\linewidth}}{{\\raggedright {', '.join(items)}}} & {len(items)} & {s['H']:.2f} \\\\[2pt]")
if UNSC:
    tex.append(f"-- & \\parbox[t]{{0.62\\linewidth}}{{\\raggedright Not scalable: {', '.join(UNSC)}}} & {len(UNSC)} & -- \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_aisp.tex").write_text("\n".join(tex), encoding="utf-8")

# ------------------------------------------------------------------ subgroups: is the hierarchy the same everywhere?
PROVN = {"punjab": "Punjab", "sindh": "Sindh", "kp": "Khyber Pakhtunkhwa", "balochistan": "Balochistan",
         "islamabad": "Islamabad"}
nat_order = np.array([prev_all[m] for m in MAIN])
sub = []
for lab, msk in ([("Urban", URB), ("Rural", ~URB)] + [(PROVN[p_], (d.province == p_).to_numpy()) for p_ in PROVN]
                 + [(NAMES[k - 1], CLS == k) for k in K]):
    h_, hi_, _ = scal(OM[msk], W[msk])
    pg = (W[msk, None] * OM[msk]).sum(0) / W[msk].sum() * 100
    sub.append(dict(group=lab, n=int(msk.sum()), H=h_, HiMin=hi_.min(), rho=spearmanr(pg, nat_order)[0],
                    moves=int((np.argsort(np.argsort(-pg)) != np.arange(J)).sum())))
sub = pd.DataFrame(sub)
sub.to_csv(TAB / "subgroups.csv", index=False)
tex = [r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule", r"Group & $n$ & $H$ & Min.\ $H_i$ & Rank corr. \\", r"\midrule"]
for i, r in sub.iterrows():
    tex.append(f"{r.group} & {r.n:,} & {r.H:.2f} & {r.HiMin:.2f} & {r.rho:.2f} \\\\")
    if r.group in ("Rural", "Islamabad"):
        tex.append(r"\midrule")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_subgroups.tex").write_text("\n".join(tex), encoding="utf-8")
sg = sub.set_index("group")
put("HUrban", sg.H["Urban"], "{:.2f}"); put("HRural", sg.H["Rural"], "{:.2f}")
put("rhoUrban", sg.rho["Urban"], "{:.2f}"); put("rhoRural", sg.rho["Rural"], "{:.2f}")
prov = sg.loc[list(PROVN.values())]
put("HProvMin", prov.H.min(), "{:.2f}"); put("HProvMax", prov.H.max(), "{:.2f}")
put("rhoProvMin", prov.rho.min(), "{:.2f}")
segs = sg.loc[NAMES]
put("HSegMin", segs.H.min(), "{:.2f}"); put("HSegMax", segs.H.max(), "{:.2f}")
put("rhoSegMin", segs.rho.min(), "{:.2f}")

# ------------------------------------------------------------------ the ownership score as a wealth index
def wrank(x, w):
    o = np.argsort(x, kind="mergesort"); cw = np.cumsum(w[o]); r = np.empty_like(cw); r[o] = cw / cw[-1]
    # ties share the mean rank
    s = pd.Series(r).groupby(x).transform("mean").to_numpy()
    return s


def wcorr(a, b, w):
    a, b = a - np.average(a, weights=w), b - np.average(b, weights=w)
    return np.average(a * b, weights=w) / np.sqrt(np.average(a * a, weights=w) * np.average(b * b, weights=w))


def wquint(x, w):
    return np.clip((wrank(x, w) * 5).astype(int) + 1, 1, 5)


SCORE = OM.sum(1)                                     # the Mokken (main-scale) count
COUNT = O.sum(1)                                      # count of every pool item
Z = (O - np.average(O, axis=0, weights=W)) / np.sqrt(np.average((O - np.average(O, axis=0, weights=W)) ** 2, axis=0, weights=W))
C = (Z * W[:, None]).T @ Z / W.sum()
evals, evecs = np.linalg.eigh(C)
v1 = evecs[:, -1] * np.sign(evecs[:, -1].sum())
PCA = Z @ v1                                           # Filmer-Pritchett first principal component
put("pcaVar", evals[-1] / evals.sum() * 100)
neg_load = [POOL[i] for i in np.flatnonzero(v1 < 0)]
put("pcaNeg", ", ".join(lc(n) for n in neg_load) if neg_load else "none")
LOGC = np.log(pp)
idx_rows = []
QC = wquint(LOGC, W)
for nm, x in [("Main-scale count", SCORE), ("Count of all pool items", COUNT), ("First principal component", PCA)]:
    row = dict(index=nm, rho=wcorr(wrank(x, W), wrank(LOGC, W), W),
               rho_u=wcorr(wrank(x[URB], W[URB]), wrank(LOGC[URB], W[URB]), W[URB]),
               rho_r=wcorr(wrank(x[~URB], W[~URB]), wrank(LOGC[~URB], W[~URB]), W[~URB]))
    from sklearn.metrics import cohen_kappa_score
    q = wquint(x + 1e-9 * LOGC, W)                     # tiny tie-break so that quintiles have equal size
    row["kappa"] = cohen_kappa_score(QC, q, sample_weight=W, weights="quadratic")
    row["same_q"] = W[QC == q].sum() / W.sum() * 100
    idx_rows.append(row)
idx = pd.DataFrame(idx_rows)
idx.to_csv(TAB / "index_comparison.csv", index=False)
print(idx.round(3).to_string(), flush=True)
tex = [r"\begin{tabular}{@{}lrrrrr@{}}", r"\toprule",
       r"& \multicolumn{3}{c}{Rank correlation with consumption} & \multicolumn{2}{c}{Quintiles} \\",
       r"\cmidrule(lr){2-4}\cmidrule(l){5-6}", r"Index & All & Urban & Rural & QWK & \% same \\", r"\midrule"]
for _, r in idx.iterrows():
    tex.append(f"{r['index']} & {r.rho:.2f} & {r.rho_u:.2f} & {r.rho_r:.2f} & {r.kappa:.2f} & {r.same_q:.1f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_index.tex").write_text("\n".join(tex), encoding="utf-8")
ix = idx.set_index("index")
for nm, kk in [("Main-scale count", "Score"), ("Count of all pool items", "Count"), ("First principal component", "Pca")]:
    put(f"rho{kk}", ix.rho[nm], "{:.2f}"); put(f"rho{kk}U", ix.rho_u[nm], "{:.2f}"); put(f"rho{kk}R", ix.rho_r[nm], "{:.2f}")
    put(f"qwk{kk}", ix.kappa[nm], "{:.2f}"); put(f"same{kk}", ix.same_q[nm])
# consumption at each score: median $/day
med = []
for s_ in range(J + 1):
    m_ = SCORE == s_
    if m_.sum() == 0:
        continue
    o = np.argsort(pp[m_]); cw = np.cumsum(W[m_][o])
    med.append(dict(score=s_, pct=share(m_), median=pp[m_][o][np.searchsorted(cw, cw[-1] / 2)],
                    guttman=share(m_ & np.all(OM == (np.arange(J) < s_), axis=1), m_),
                    mcp=share(CLS >= 4, m_)))
med = pd.DataFrame(med)
med.to_csv(TAB / "score_profile.csv", index=False)
tex = [r"\begin{tabular}{@{}rrrrr@{}}", r"\toprule",
       r"Score & \% HH & Median \$/day & \% Guttman pattern & \% middle class+ \\", r"\midrule"]
for _, r in med.iterrows():
    tex.append(f"{int(r.score)} & {r.pct:.1f} & {r['median']:.2f} & {r.guttman:.1f} & {r.mcp:.1f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_score.tex").write_text("\n".join(tex), encoding="utf-8")
put("guttAll", share(np.all(OM == (np.arange(J) < SCORE[:, None]), axis=1)))
put("medScoreLow", med["median"].iloc[0], "{:.2f}"); put("medScoreHigh", med["median"].iloc[-1], "{:.2f}")
put("scoreMedianPct", med.pct.max())

# ------------------------------------------------------------------ items outside the main scale
# ownership by segment and the share of the gap explained by consumption (rank correlation with consumption)
others = [k for k in POOL if k not in MAIN]
rows = []
for k in MAIN + others:
    rows.append(dict(item=k, in_main=k in MAIN, all=prev_all[k], **{NAMES[s - 1]: share(ITEM[k], CLS == s) for s in K},
                     urban=share(ITEM[k], URB), rural=share(ITEM[k], ~URB),
                     rho=wcorr(ITEM[k].astype(float), wrank(LOGC, W), W)))
seg_own = pd.DataFrame(rows)
seg_own.to_csv(TAB / "ownership_by_segment.csv", index=False)
tex = [r"\begin{tabular}{@{}lrrrrrrrr@{}}", r"\toprule",
       r"Item & All & Ext.\ poor & Poor & Vuln. & Middle & Affl. & Urban & Rural \\", r"\midrule"]
for _, r in seg_own[~seg_own.in_main].sort_values("all", ascending=False).iterrows():
    tex.append(f"{r['item']} & {r['all']:.1f} & " + " & ".join(f"{r[n]:.1f}" for n in NAMES) +
               f" & {r.urban:.1f} & {r.rural:.1f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_others.tex").write_text("\n".join(tex), encoding="utf-8")
falling = seg_own[(~seg_own.in_main) & (seg_own["Affluent"] < seg_own["Extreme poor"])].item.tolist()
put("falling", ", ".join(lc(f) for f in falling) if falling else "none"); put("nFalling", str(len(falling)))

# solar panels and electricity
LIGHT = h5.s5m1q10.to_numpy()
lg = {"Grid only": LIGHT == 1, "Grid and solar": LIGHT == 2, "Solar only": LIGHT == 3,
      "No grid or solar": ~np.isin(LIGHT, [1, 2, 3])}
for nm, m in lg.items():
    key = nm.replace(" ", "").replace("and", "And")
    put(f"light{key}", share(m)); put(f"solar{key}", share(ITEM["Solar panel"], m))
SOL = ITEM["Solar panel"]
NOGRID = ~np.isin(LIGHT, [1, 2])
for k in K:
    put(f"solarNoGrid{k}", share(NOGRID, CLS == k))
put("solarGridSeg", share(SOL, (CLS == 3) & ~NOGRID)); put("solarNoGridSeg", share(SOL, (CLS == 3) & NOGRID))
for p_, nm in PROVN.items():
    put(f"solar{nm.replace(' ', '')}", share(SOL, d.province == p_))
    put(f"noGrid{nm.replace(' ', '')}", share(NOGRID, d.province == p_))
put("solarRural", share(SOL, ~URB)); put("solarUrban", share(SOL, URB))
# motorcycle: rural vs urban within segments; sewing machine and women
for k in K:
    put(f"motoU{k}", share(ITEM["Motorcycle"], (CLS == k) & URB)); put(f"motoR{k}", share(ITEM["Motorcycle"], (CLS == k) & ~URB))
WOMEN = d.n_women_15_49.fillna(0).to_numpy() > 0
for p_, nm in PROVN.items():
    for it in ["Chair", "Table", "Heater", "Microwave", "Motorcycle"]:
        put(f"own{it}{nm.replace(' ', '')}", share(ITEM[it], d.province == p_))
for it in ["Chair", "Table", "Heater", "Microwave", "Motorcycle"]:
    put(f"own{it}", prev_all[it])
put("freezerAffl", share(ITEM["Freezer"], CLS == 5)); put("freezerMid", share(ITEM["Freezer"], CLS == 4))
put("scoreHalf", str(int(med.score[med.mcp >= 50].min())))
put("sewWomen", share(ITEM["Sewing machine"], WOMEN)); put("sewNoWomen", share(ITEM["Sewing machine"], ~WOMEN))

# ------------------------------------------------------------------ figures
INK, INK2, MUTED, GRIDC = "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 9,
                     "axes.edgecolor": INK2, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
                     "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42})


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf"); fig.savefig(FIG / f"{name}.png", dpi=200); plt.close(fig)


# Fig 1: item response curves, P(own item | rest score)
ncol = 5
nrow = int(np.ceil(J / ncol))
fig, axes = plt.subplots(nrow, ncol, figsize=(6.4, 1.25 * nrow + 0.5), sharex=True, sharey=True)
for i, m in enumerate(MAIN):
    ax = axes.flat[i]
    R = tot - OM[:, i]
    xs = np.arange(J)
    ys = np.array([np.average(OM[R == r, i], weights=W[R == r]) * 100 if (R == r).sum() >= 50 else np.nan for r in xs])
    ax.plot(xs, ys, "-", color="#1c5cab", lw=1.6)
    ax.set_title(f"{i + 1}. {m}", fontsize=7.5, color=INK, pad=2, loc="left")
    ax.yaxis.grid(True, color=GRIDC, lw=0.5); ax.set_axisbelow(True)
    ax.set_ylim(0, 102); ax.set_xlim(0, J - 1)
    ax.set_yticks([0, 50, 100]); ax.set_xticks([0, 5, 10, 15])
    ax.tick_params(labelsize=7, length=2)
for ax in axes.flat[J:]:
    ax.set_visible(False)
fig.supxlabel("Number of the other main-scale goods owned (rest score)", fontsize=8.5, y=0.0)
fig.supylabel("% of households owning the good", fontsize=8.5, x=0.0)
fig.tight_layout(h_pad=0.6, w_pad=0.4)
save(fig, "fig1_item_curves")

# Fig 2: ownership by segment for items outside the main scale (rising vs flat vs falling)
show = seg_own[~seg_own.in_main].sort_values("all", ascending=False)
fig, ax = plt.subplots(figsize=(5.4, 0.28 * len(show) + 0.8))
yy = np.arange(len(show))[::-1]
for k, c in zip(K, ["#c24a1b", "#f0925e", "#8a8983", "#6da7ec", "#1c5cab"]):
    ax.plot(show[NAMES[k - 1]], yy, "o", ms=4.5, color=c, mec="white", mew=0.6, label=NAMES[k - 1], zorder=3)
for y_, (_, r) in zip(yy, show.iterrows()):
    v = [r[n] for n in NAMES]
    ax.hlines(y_, min(v), max(v), color=GRIDC, lw=2, zorder=1)
ax.set_yticks(yy, show["item"], fontsize=8)
ax.set_xlabel("% of households owning"); ax.tick_params(axis="y", length=0); ax.spines["left"].set_visible(False)
ax.xaxis.grid(True, color=GRIDC, lw=0.5); ax.set_axisbelow(True)
ax.legend(ncol=5, fontsize=7, frameon=False, loc="lower center", bbox_to_anchor=(0.45, 1.0), handletextpad=0.2,
          columnspacing=0.8)
save(fig, "fig2_other_items")

lines = ["% Generated by ../analysis.py -- do not edit by hand. Use as \\V{name}."]
lines += [f"\\expandafter\\def\\csname n@{k}\\endcsname{{{v}}}" for k, v in num.items()]
(TEX / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
pd.Series(num).to_csv(TAB / "numbers.csv", header=["value"])
print(f"\nwrote {len(num)} numbers")

"""
Experiment 8: analysis behind the methods paper
"Identifying consumption-based household segments without consumption data" (HIES 2024-25).

Run from this folder:  python analysis.py   (about 20 minutes)

Inputs  : ../0_household_master/outputs/household_master.csv, ../../HIES 2024_2025/Stata data/sec_05m1_housingchar.dta
Outputs : figures/*.pdf (+ .png), tables/*.csv, paper/numbers.tex and paper/tab_*.tex (read by paper/main.tex)

Unit of analysis: the household. Every share and every metric is weighted by the household weight.
Segments: the World Bank lines ($3.00 / $4.20 / $8.30 / $28, 2021 PPP) in 2023 PPP dollars, as in Experiment 7.
Validation: every prediction is out-of-fold, with folds formed by primary sampling unit (PSU).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm, pearsonr
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor, RandomForestClassifier
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import KNeighborsClassifier

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
DATA = WORK.parent / "HIES 2024_2025" / "Stata data"
FIG, TAB, TEX = HERE / "figures", HERE / "tables", HERE / "paper"
for p_ in (FIG, TAB, TEX):
    p_.mkdir(exist_ok=True)

# ------------------------------------------------------------------ money and segments (as in ../7_gcmib_paper)
PPP_2023, CPI_2023 = 59.2849, 343.42108
CPI_HIES = (386.80386 + 400.51819) / 2
RS = PPP_2023 * CPI_HIES / CPI_2023          # Rs per 2023 PPP $ (about 67.96)
DAYS = 365 / 12
LINES = np.array([3.00, 4.20, 8.30, 28.0]) * 304.702 / 270.970    # 2021 PPP lines in 2023 PPP $
NAMES = ["Extreme poor", "Poor", "Vulnerable", "Middle class", "Affluent"]
SHORT = ["Ext.\\ poor", "Poor", "Vuln.", "Middle", "Affl."]
K = range(1, 6)

d = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False)
h5 = (pd.read_stata(DATA / "sec_05m1_housingchar.dta", convert_categoricals=False,
                    columns=["hhcode", "s5m1q10", "s5m1q115a", "s5m1q116a"]).set_index("hhcode").reindex(d.hhcode))
W = d.weight.to_numpy()
PSU = d.prcode.to_numpy()
AREA = d.stratum.to_numpy()                  # 158 strata: 127 rural districts and 31 urban divisions
pp = (d.exp_per_person / DAYS / RS).to_numpy()
CLS = np.searchsorted(LINES, pp, side="right") + 1
YLOG = np.log(pp)
URB = (d.region == "urban").to_numpy()
MCP = CLS >= 4
num = {}


def put(name, value, fmt="{:.1f}"):
    num[name] = value if isinstance(value, str) else fmt.format(value)


def share(mask, within=None):
    within = np.ones(len(d), bool) if within is None else np.asarray(within)
    return W[np.asarray(mask) & within].sum() / W[within].sum() * 100


put("nsample", len(d), "{:,}"); put("hhM", W.sum() / 1e6); put("nPsu", f"{len(np.unique(PSU)):,}")
put("nArea", str(len(np.unique(AREA)))); put("nAreaRural", str(len(np.unique(AREA[~URB]))))
put("nAreaUrban", str(len(np.unique(AREA[URB])))); put("rate", RS, "{:.2f}")
for i, kk in enumerate("ABCD"):
    put(f"line{kk}", LINES[i], "{:.2f}")
for k in K:
    put(f"hh{k}", share(CLS == k))
put("mcpHH", share(MCP)); put("belowHH", share(CLS <= 2))

# ------------------------------------------------------------------ the questions a screening survey can ask
has = lambda *c: (d[list(c)].fillna(0).sum(axis=1) > 0).to_numpy().astype(int)
EDU = {"none": 0, "primary (1-5)": 1, "middle (6-8)": 2, "matric (9-10)": 3, "intermediate (11-12)": 4,
       "graduate or higher": 5}
X = pd.DataFrame({
    "hhsize": d.hhsize, "n_age_0_4": d.n_age_0_4, "n_earners": d.n_earners, "urban": URB.astype(int),
    "head_edu": d.head_education.map(EDU), "head_age": d.head_age, "head_female": (d.head_sex == "female").astype(int),
    "max_school": d.max_years_schooling, "share_literate": d.share_literate_10plus,
    "remit_abroad": (d.tr_remit_abroad.fillna(0) > 0).astype(int),
    "business": (d.n_nonfarm_businesses.fillna(0) > 0).astype(int),
    "owns_home": (d.owns_residential_property == "yes").astype(int),
    "owns_land": (d.owns_agri_land == "yes").astype(int),
    "bank_account": (d.n_bank_or_digital_account.fillna(0) > 0).astype(int),
    "internet": (d.n_used_internet.fillna(0) > 0).astype(int),
    "smartphone": (d.n_own_smartphone.fillna(0) > 0).astype(int),
    "grid": h5.s5m1q10.isin([1, 2]).to_numpy().astype(int),
    "own_washing_machine": has("own_washing_machine"), "own_refrigerator": has("own_refrigerator", "own_freezer"),
    "own_motorcycle": has("own_motorcycle", "own_scooter"), "own_television": has("own_television", "own_lcd_led"),
    "own_air_cooler": has("own_air_cooler"), "own_solar_panel": has("own_solar_panel"),
    "own_microwave": has("own_microwave"), "own_geyser": has("own_geyser"),
    "own_laptop": ((h5.s5m1q115a == 1) | (h5.s5m1q116a == 1)).to_numpy().astype(int),
    "own_air_conditioner": has("own_air_conditioner"), "own_car": has("own_car")})
for pv in ["punjab", "sindh", "kp", "balochistan"]:
    X[f"prov_{pv}"] = (d.province == pv).astype(int)
# one survey question can produce several columns (province); a "question" is the unit for the question budget
QUESTIONS = {c: [c] for c in X.columns if not c.startswith("prov_")}
QUESTIONS["province"] = [c for c in X.columns if c.startswith("prov_")]
QLABEL = {"hhsize": "Household size", "n_age_0_4": "Children under five", "n_earners": "Number of earners",
          "urban": "Urban or rural", "head_edu": "Head's education", "head_age": "Head's age", "head_female": "Female head",
          "max_school": "Highest schooling", "share_literate": "Share literate", "remit_abroad": "Remittances from abroad",
          "business": "Non-farm business", "owns_home": "Owns home", "owns_land": "Owns farm land",
          "bank_account": "Bank or mobile account", "internet": "Internet use", "smartphone": "Smartphone",
          "grid": "Grid electricity", "own_washing_machine": "Washing machine", "own_refrigerator": "Refrigerator",
          "own_motorcycle": "Motorcycle", "own_television": "Television", "own_air_cooler": "Air cooler",
          "own_solar_panel": "Solar panel", "own_microwave": "Microwave", "own_geyser": "Geyser",
          "own_laptop": "Laptop or computer", "own_air_conditioner": "Air conditioner", "own_car": "Car",
          "province": "Province"}
put("nQuestions", str(len(QUESTIONS))); put("nCols", str(X.shape[1]))
Xf = X.fillna(X.median())                                   # for the linear models
Xs = (Xf - np.average(Xf, axis=0, weights=W)) / np.sqrt(np.average((Xf - np.average(Xf, axis=0, weights=W)) ** 2,
                                                                     axis=0, weights=W))
FOLDS = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=7).split(X, CLS, groups=PSU))
HGB = dict(max_iter=400, learning_rate=0.05, max_leaf_nodes=31, l2_regularization=1.0, random_state=0)
LOGCUT = np.log(LINES)


# ------------------------------------------------------------------ models; each returns class probabilities (n x 5)
def probs_from_reg(mu, sigma):
    """Class probabilities from a predicted log consumption and a normal residual (the PMT logic)."""
    edges = np.concatenate([[-np.inf], LOGCUT, [np.inf]])
    return np.column_stack([norm.cdf((edges[k + 1] - mu) / sigma) - norm.cdf((edges[k] - mu) / sigma) for k in range(5)])


def fit_ologit(Xtr, ytr, wtr):
    """Weighted cumulative-logit (ordered logit) model, fitted by maximum likelihood."""
    p = Xtr.shape[1]

    def unpack(th):
        b, a0, da = th[:p], th[p], th[p + 1:]
        return b, np.concatenate([[a0], a0 + np.cumsum(np.exp(da))])

    def nll(th):
        b, a = unpack(th)
        eta = Xtr @ b
        cum = expit(a[None, :] - eta[:, None])                # P(y <= k), k = 1..4
        cum = np.column_stack([np.zeros(len(eta)), cum, np.ones(len(eta))])
        pr = np.clip(cum[np.arange(len(eta)), ytr] - cum[np.arange(len(eta)), ytr - 1], 1e-12, 1)
        return -(wtr * np.log(pr)).sum() / wtr.sum()

    th0 = np.concatenate([np.zeros(p), [-1.0], np.log([1.0, 1.0, 1.0])])
    return unpack(minimize(nll, th0, method="L-BFGS-B").x)


def predict_ologit(model, Xte):
    b, a = model
    cum = expit(a[None, :] - (Xte @ b)[:, None])
    cum = np.column_stack([np.zeros(len(Xte)), cum, np.ones(len(Xte))])
    return np.diff(cum, axis=1)


def oof(method, cols=None, fl=FOLDS):
    """Out-of-fold class probabilities for one method."""
    Xa = X if cols is None else X[cols]
    Xl = Xs if cols is None else Xs[cols]
    out = np.zeros((len(d), 5))
    for tr, te in fl:
        if method == "logit":
            m = LogisticRegression(max_iter=3000, C=1.0).fit(Xl.iloc[tr], CLS[tr], sample_weight=W[tr])
            out[te] = m.predict_proba(Xl.iloc[te])
        elif method == "ologit":
            out[te] = predict_ologit(fit_ologit(Xl.iloc[tr].to_numpy(), CLS[tr], W[tr]), Xl.iloc[te].to_numpy())
        elif method == "ols":
            m = LinearRegression().fit(Xl.iloc[tr], YLOG[tr], sample_weight=W[tr])
            res = YLOG[tr] - m.predict(Xl.iloc[tr])
            out[te] = probs_from_reg(m.predict(Xl.iloc[te]), np.sqrt(np.average(res ** 2, weights=W[tr])))
        elif method == "rf":
            m = RandomForestClassifier(n_estimators=300, min_samples_leaf=10, max_features="sqrt", n_jobs=-1,
                                       random_state=0).fit(Xa.fillna(-1).iloc[tr], CLS[tr], sample_weight=W[tr])
            out[te] = m.predict_proba(Xa.fillna(-1).iloc[te])
        elif method == "gbc":
            m = HistGradientBoostingClassifier(**HGB).fit(Xa.iloc[tr], CLS[tr], sample_weight=W[tr])
            out[te] = m.predict_proba(Xa.iloc[te])
        elif method == "gbr":
            m = HistGradientBoostingRegressor(**HGB).fit(Xa.iloc[tr], YLOG[tr], sample_weight=W[tr])
            res = YLOG[tr] - m.predict(Xa.iloc[tr])
            out[te] = probs_from_reg(m.predict(Xa.iloc[te]), np.sqrt(np.average(res ** 2, weights=W[tr])))
        elif method == "knn":
            m = KNeighborsClassifier(n_neighbors=51).fit(Xl.iloc[tr], CLS[tr])
            out[te] = m.predict_proba(Xl.iloc[te])
    return out


def metrics(pred, P=None, w=W, y=CLS):
    r = dict(acc=accuracy_score(y, pred, sample_weight=w) * 100,
             kappa=cohen_kappa_score(y, pred, sample_weight=w),
             qwk=cohen_kappa_score(y, pred, sample_weight=w, weights="quadratic"),
             mae=np.average(np.abs(pred - y), weights=w),
             within1=w[np.abs(pred - y) <= 1].sum() / w.sum() * 100,
             f1=f1_score(y, pred, average="macro", sample_weight=w))
    for k in K:
        r[f"rec{k}"] = w[(y == k) & (pred == k)].sum() / w[y == k].sum() * 100
    pm, tm = pred >= 4, y >= 4
    r["mcp_incl"] = w[pm & ~tm].sum() / w[pm].sum() * 100        # inclusion error: predicted MC+ but not
    r["mcp_excl"] = w[tm & ~pm].sum() / w[tm].sum() * 100        # exclusion error: MC+ but missed
    pb, tb = pred <= 2, y <= 2
    r["pov_incl"] = w[pb & ~tb].sum() / w[pb].sum() * 100
    r["pov_excl"] = w[tb & ~pb].sum() / w[tb].sum() * 100
    return r


# ================================================================== 1. methods compared
METHODS = [("const", "Constant (largest segment)"), ("knn", "KNN ($k$ = 51)"), ("logit", "Multinomial logit"),
           ("ologit", "Ordered logit"), ("ols", "OLS proxy means test"), ("rf", "Random forest"),
           ("gbr", "Gradient boosting regression"), ("gbc", "Gradient boosting classifier")]
PROB, PRED, RES = {}, {}, {}
for key, nm in METHODS:
    if key == "const":
        P = np.tile([(W * (CLS == k)).sum() / W.sum() for k in K], (len(d), 1))
        pred = np.full(len(d), 3)
    else:
        P = oof(key)
        pred = P.argmax(1) + 1          # regression models are re-cut below
    PROB[key] = P
    PRED[key] = pred
    print("done", key, flush=True)
# regression models: point prediction = predicted log consumption cut at the lines (re-fit to keep the mean)
for key in ("ols", "gbr"):
    mu = np.zeros(len(d))
    for tr, te in FOLDS:
        m = (LinearRegression().fit(Xs.iloc[tr], YLOG[tr], sample_weight=W[tr]) if key == "ols" else
             HistGradientBoostingRegressor(**HGB).fit(X.iloc[tr], YLOG[tr], sample_weight=W[tr]))
        mu[te] = m.predict((Xs if key == "ols" else X).iloc[te])
    PRED[key] = np.searchsorted(LOGCUT, mu, side="right") + 1
    if key == "ols":
        MU_OLS = mu
    else:
        MU_GBR = mu
for key, nm in METHODS:
    RES[key] = metrics(PRED[key])
res = pd.DataFrame(RES).T
res.to_csv(TAB / "methods.csv")
print(res.round(3).to_string())
put("rTwoOls", pearsonr(MU_OLS, YLOG)[0] ** 2, "{:.2f}"); put("rTwoGbr", pearsonr(MU_GBR, YLOG)[0] ** 2, "{:.2f}")
tex = [r"\begin{tabular}{@{}lrrrrrrrrr@{}}", r"\toprule",
       r"& & & & & & \multicolumn{4}{c}{Recall (\%)} \\", r"\cmidrule(l){7-10}",
       r"Method & Acc.\ (\%) & $\kappa$ & QWK & MAE & Within 1 (\%) & Ext.\ poor & Poor & Middle & Affl. \\",
       r"\midrule"]
for key, nm in METHODS:
    r = RES[key]
    tex.append(f"{nm} & {r['acc']:.1f} & {r['kappa']:.2f} & {r['qwk']:.2f} & {r['mae']:.2f} & {r['within1']:.1f} & "
               f"{r['rec1']:.1f} & {r['rec2']:.1f} & {r['rec4']:.1f} & {r['rec5']:.1f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_methods.tex").write_text("\n".join(tex), encoding="utf-8")
for key in [m for m, _ in METHODS]:
    for mt in ["acc", "kappa", "qwk", "mae", "within1", "f1", "rec1", "rec2", "rec3", "rec4", "rec5",
               "mcp_incl", "mcp_excl", "pov_incl", "pov_excl"]:
        put(f"{key}{mt.replace('_', '').replace('1', 'One').replace('2', 'Two').replace('3', 'Three').replace('4', 'Four').replace('5', 'Five')}",
            RES[key][mt], "{:.2f}" if mt in ("kappa", "qwk", "mae", "f1") else "{:.1f}")
# targeting table: inclusion and exclusion errors for two target groups
tex = [r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
       r"& \multicolumn{2}{c}{Middle class and above} & \multicolumn{2}{c}{Below LMIC line} \\",
       r"\cmidrule(lr){2-3}\cmidrule(l){4-5}", r"Method & Inclusion & Exclusion & Inclusion & Exclusion \\", r"\midrule"]
for key, nm in METHODS[1:]:
    r = RES[key]
    tex.append(f"{nm} & {r['mcp_incl']:.1f} & {r['mcp_excl']:.1f} & {r['pov_incl']:.1f} & {r['pov_excl']:.1f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_targeting.tex").write_text("\n".join(tex), encoding="utf-8")

# stability: the gradient boosting classifier with three other fold seeds
accs, kaps = [RES["gbc"]["acc"]], [RES["gbc"]["kappa"]]
for sd in (11, 23, 37):
    fl = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=sd).split(X, CLS, groups=PSU))
    r = metrics(oof("gbc", fl=fl).argmax(1) + 1)
    accs.append(r["acc"]); kaps.append(r["kappa"])
put("gbcAccSd", np.std(accs, ddof=1), "{:.2f}"); put("gbcKappaSd", np.std(kaps, ddof=1), "{:.3f}")

# ================================================================== 2. market sizing: shares, not labels
# national shares: classify-and-count (CC) against probability averaging (PA)
tex = [r"\begin{tabular}{@{}lrrrrr@{}}", r"\toprule",
       r"& & \multicolumn{2}{c}{Gradient boosting} & \multicolumn{2}{c}{OLS proxy means test} \\",
       r"\cmidrule(lr){3-4}\cmidrule(l){5-6}", r"Segment & Survey & CC & PA & CC & PA \\", r"\midrule"]
for k in K:
    true = share(CLS == k)
    vals = [share(PRED["gbc"] == k), np.average(PROB["gbc"][:, k - 1], weights=W) * 100,
            share(PRED["ols"] == k), np.average(PROB["ols"][:, k - 1], weights=W) * 100]
    tex.append(f"{NAMES[k - 1]} & {true:.1f} & " + " & ".join(f"{v:.1f}" for v in vals) + r" \\")
    put(f"ccGbc{k}", vals[0]); put(f"paGbc{k}", vals[1]); put(f"ccOls{k}", vals[2]); put(f"paOls{k}", vals[3])
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_national.tex").write_text("\n".join(tex), encoding="utf-8")
TRUE = np.array([share(CLS == k) for k in K])
for tag, key in [("Gbc", "gbc"), ("Ols", "ols")]:
    put(f"cc{tag}MaxErr", np.abs([share(PRED[key] == k) for k in K] - TRUE).max())
    put(f"pa{tag}MaxErr", np.abs(np.average(PROB[key], axis=0, weights=W) * 100 - TRUE).max())
put("ccVulnOver", share(PRED["gbc"] == 3) - TRUE[2])
put("ccMcpGbc", share(PRED["gbc"] >= 4)); put("paMcpGbc", np.average(PROB["gbc"][:, 3:].sum(1), weights=W) * 100)

# area level: share of middle class and above in each of the 158 strata
ar = pd.DataFrame({"area": AREA, "w": W, "y": MCP.astype(float), "urban": URB,
                   "cc_gbc": (PRED["gbc"] >= 4).astype(float), "pa_gbc": PROB["gbc"][:, 3:].sum(1),
                   "cc_ols": (PRED["ols"] >= 4).astype(float), "pa_ols": PROB["ols"][:, 3:].sum(1),
                   "prov": d.province.to_numpy()})
ar["y_above"] = (CLS >= 3).astype(float); ar["pa_gbc_above"] = PROB["gbc"][:, 2:].sum(1)
ar["cc_gbc_above"] = (PRED["gbc"] >= 3).astype(float)
wm = lambda g, c: np.average(g[c], weights=g.w) * 100
A = ar.groupby("area").apply(lambda g: pd.Series({c: wm(g, c) for c in
                                                ["y", "cc_gbc", "pa_gbc", "cc_ols", "pa_ols", "y_above", "pa_gbc_above",
                                                 "cc_gbc_above"]} | {"n": len(g), "urban": g.urban.iloc[0],
                                                                     "prov": g.prov.iloc[0]}), include_groups=False)
# naive benchmarks: the national share everywhere, and the province-by-area share everywhere in that cell
A["nat"] = share(MCP)
cellshare = ar.groupby(["prov", "urban"]).apply(lambda g: wm(g, "y"), include_groups=False)
A["cell"] = [cellshare[(p_, u_)] for p_, u_ in zip(A.prov, A.urban)]
A.to_csv(TAB / "area_shares.csv")
mae = lambda c, t="y": np.average(np.abs(A[c] - A[t]), weights=A.n)
tex = [r"\begin{tabular}{@{}lrrr@{}}", r"\toprule", r"Estimate of the area share & MAE (pts) & Mean error (pts) & $r$ \\",
       r"\midrule"]
for c, nm in [("nat", "National share in every area"), ("cell", "Province $\\times$ urban/rural share"),
              ("cc_ols", "OLS proxy means test, CC"), ("pa_ols", "OLS proxy means test, PA"),
              ("cc_gbc", "Gradient boosting, CC"), ("pa_gbc", "Gradient boosting, PA")]:
    r_ = pearsonr(A[c], A.y)[0] if A[c].std() > 0 else np.nan
    tex.append(f"{nm} & {mae(c):.1f} & {np.average(A[c] - A.y, weights=A.n):+.1f} & "
               f"{'--' if np.isnan(r_) else f'{r_:.2f}'} \\\\")
    put(f"areaMae{c.replace('_', '')}", mae(c)); put(f"areaBias{c.replace('_', '')}", np.average(A[c] - A.y, weights=A.n), "{:+.1f}")
    put(f"areaR{c.replace('_', '')}", 0 if np.isnan(r_) else r_, "{:.2f}")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_area.tex").write_text("\n".join(tex), encoding="utf-8")
put("areaMaeAbove", mae("pa_gbc_above", "y_above")); put("areaRAbove", pearsonr(A.pa_gbc_above, A.y_above)[0], "{:.2f}")
put("areaNMed", A.n.median(), "{:.0f}"); put("areaMcpMin", A.y.min()); put("areaMcpMax", A.y.max())
# part of the area error is sampling error of the direct estimate itself: compare with the binomial SE at n
se_direct = np.sqrt(A.y / 100 * (1 - A.y / 100) / A.n) * 100
put("areaSeDirect", np.average(se_direct, weights=A.n))
for u_, nm in [(True, "Urb"), (False, "Rur")]:
    s_ = A[A.urban == u_]
    put(f"areaMae{nm}", np.average(np.abs(s_.pa_gbc - s_.y), weights=s_.n))

# ================================================================== 3. the question budget (nested selection)
# In each outer fold: fit the full model on the training PSUs, rank questions by the drop in accuracy when each
# question is permuted on an inner validation split of the training PSUs, then refit with the top-q questions and
# score the held-out fold. The test fold is never used to choose questions.
BUDGET = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, len(QUESTIONS)]
rng = np.random.default_rng(0)
curve = {q: np.zeros(len(d), int) for q in BUDGET}
rank_count = pd.Series(0, index=list(QUESTIONS))
for fi, (tr, te) in enumerate(FOLDS):
    inner = list(StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=fi).split(tr, CLS[tr], groups=PSU[tr]))[0]
    itr, iva = tr[inner[0]], tr[inner[1]]
    m = HistGradientBoostingClassifier(**HGB).fit(X.iloc[itr], CLS[itr], sample_weight=W[itr])
    base_acc = accuracy_score(CLS[iva], m.predict(X.iloc[iva]), sample_weight=W[iva])
    drop = {}
    for qn, cols_ in QUESTIONS.items():
        Xp = X.iloc[iva].copy()
        perm = rng.permutation(len(iva))
        Xp[cols_] = Xp[cols_].to_numpy()[perm]
        drop[qn] = base_acc - accuracy_score(CLS[iva], m.predict(Xp), sample_weight=W[iva])
    order = pd.Series(drop).sort_values(ascending=False).index.tolist()
    rank_count[order[:8]] += 1
    for q in BUDGET:
        cols_ = [c for qn in order[:q] for c in QUESTIONS[qn]]
        mq = HistGradientBoostingClassifier(**HGB).fit(X.iloc[tr][cols_], CLS[tr], sample_weight=W[tr])
        curve[q][te] = mq.predict(X.iloc[te][cols_])
    print("budget fold", fi, order[:8], flush=True)
cv = pd.DataFrame({q: metrics(curve[q]) for q in BUDGET}).T
cv.index.name = "questions"
cv.to_csv(TAB / "question_budget.csv")
print(cv[["acc", "kappa", "within1"]].round(3).to_string())
for q in BUDGET:
    put(f"budAcc{q}", cv.acc[q]); put(f"budKappa{q}", cv.kappa[q], "{:.2f}"); put(f"budWithin{q}", cv.within1[q])
put("budAll", str(len(QUESTIONS)))
q95 = next(q for q in BUDGET if cv.kappa[q] >= 0.95 * cv.kappa[len(QUESTIONS)])
put("budNinetyFive", str(q95))
for q, nm in [(5, "Five"), (8, "Eight")]:
    put(f"budShare{nm}", cv.kappa[q] / cv.kappa[len(QUESTIONS)] * 100, "{:.0f}")
top = rank_count.sort_values(ascending=False)
top.to_csv(TAB / "question_rank_count.csv")
always = [QLABEL[q] for q, v in top.items() if v == len(FOLDS)]
put("topAlways", ", ".join(s_.lower() for s_ in always[:-1]) + (" and " if len(always) > 1 else "") + always[-1].lower())
put("nTopAlways", str(len(always)))
four = [QLABEL[q].lower() for q, v in top.items() if v == len(FOLDS) - 1]
put("topFour", ", ".join(four[:-1]) + (" and " if len(four) > 1 else "") + four[-1])
# an a priori eight-question screener (chosen without the data)
APRIORI = ["hhsize", "urban", "province", "head_edu", "own_refrigerator", "own_washing_machine",
           "own_air_conditioner", "own_car"]
ap_cols = [c for qn in APRIORI for c in QUESTIONS[qn]]
ap = metrics(oof("gbc", ap_cols).argmax(1) + 1)
put("apAcc", ap["acc"]); put("apKappa", ap["kappa"], "{:.2f}"); put("apWithin", ap["within1"])

# ================================================================== 4. transfer to a province the model has not seen
# Province columns are dropped, and Islamabad is grouped with Punjab.
PG = np.where(d.province.isin(["punjab", "islamabad"]), "Punjab and Islamabad", d.province.map(
    {"sindh": "Sindh", "kp": "Khyber Pakhtunkhwa", "balochistan": "Balochistan"}))
cols_np = [c for c in X.columns if not c.startswith("prov_")]
rows = []
for g in ["Punjab and Islamabad", "Sindh", "Khyber Pakhtunkhwa", "Balochistan"]:
    te = np.flatnonzero(PG == g); tr = np.flatnonzero(PG != g)
    m = HistGradientBoostingClassifier(**HGB).fit(X.iloc[tr][cols_np], CLS[tr], sample_weight=W[tr])
    P_ = m.predict_proba(X.iloc[te][cols_np])
    r_out = metrics(P_.argmax(1) + 1, w=W[te], y=CLS[te])
    r_in = metrics(PRED["gbc"][te], w=W[te], y=CLS[te])          # within-province CV (seen provinces)
    true = share(MCP, PG == g)
    rows.append(dict(group=g, n=len(te), acc_in=r_in["acc"], acc_out=r_out["acc"], k_in=r_in["kappa"],
                     k_out=r_out["kappa"], mcp_true=true, mcp_pa=np.average(P_[:, 3:].sum(1), weights=W[te]) * 100,
                     mcp_pa_in=np.average(PROB["gbc"][te, 3:].sum(1), weights=W[te]) * 100))
tr_ = pd.DataFrame(rows)
tr_.to_csv(TAB / "province_transfer.csv", index=False)
print(tr_.round(2).to_string())
tex = [r"\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
       r"& & \multicolumn{2}{c}{Accuracy (\%)} & \multicolumn{2}{c}{$\kappa$} & \multicolumn{2}{c}{\% MC+} \\",
       r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(l){7-8}",
       r"Held-out province & $n$ & Seen & Unseen & Seen & Unseen & Survey & Unseen PA \\", r"\midrule"]
for _, r in tr_.iterrows():
    tex.append(f"{r.group} & {r.n:,} & {r.acc_in:.1f} & {r.acc_out:.1f} & {r.k_in:.2f} & {r.k_out:.2f} & "
               f"{r.mcp_true:.1f} & {r.mcp_pa:.1f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_transfer.tex").write_text("\n".join(tex), encoding="utf-8")
put("trDropMin", (tr_.acc_in - tr_.acc_out).min()); put("trDropMax", (tr_.acc_in - tr_.acc_out).max())
put("trBiasMax", (tr_.mcp_pa - tr_.mcp_true).abs().max())
wi = tr_.set_index("group")
put("trBalBias", wi.mcp_pa["Balochistan"] - wi.mcp_true["Balochistan"], "{:+.1f}")
put("trSindhBias", wi.mcp_pa["Sindh"] - wi.mcp_true["Sindh"], "{:+.1f}")

# ================================================================== figures
INK, INK2, MUTED, GRIDC = "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
BLUE, ORANGE = "#1c5cab", "#c24a1b"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 9,
                     "axes.edgecolor": INK2, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
                     "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42})


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf"); fig.savefig(FIG / f"{name}.png", dpi=200); plt.close(fig)


# Fig 1: the question budget
fig, ax = plt.subplots(figsize=(5.0, 2.6))
ax.plot(cv.index, cv.kappa, "-o", color=BLUE, ms=4, lw=1.6)
ax.plot([8], [ap["kappa"]], "s", color=ORANGE, ms=5)
ax.annotate("Eight questions chosen in advance", (8, ap["kappa"]), xytext=(10, -12), textcoords="offset points",
            fontsize=8, color=INK)
ax.annotate(f"All {len(QUESTIONS)} questions", (cv.index[-1], cv.kappa.iloc[-1]), xytext=(-60, 8),
            textcoords="offset points", fontsize=8, color=INK)
ax.set_xlabel("Number of survey questions (chosen inside the training folds)")
ax.set_ylabel("Cohen's $\\kappa$ (out-of-fold)")
ax.set_ylim(0, max(cv.kappa) * 1.15); ax.set_xlim(0, len(QUESTIONS) + 1)
ax.yaxis.grid(True, color=GRIDC, lw=0.5); ax.set_axisbelow(True)
save(fig, "fig1_question_budget")

# Fig 2: area shares, survey against probability averaging
fig, ax = plt.subplots(figsize=(3.4, 3.2))
for u, c, lab in [(False, ORANGE, "Rural district"), (True, BLUE, "Urban division")]:
    s_ = A[A.urban == u]
    ax.scatter(s_.y, s_.pa_gbc, s=np.clip(s_.n / 12, 6, 60), color=c, alpha=0.6, edgecolor="white", lw=0.4, label=lab)
mx = max(A.y.max(), A.pa_gbc.max()) * 1.05
ax.plot([0, mx], [0, mx], color=MUTED, lw=0.8, ls="--")
ax.set_xlim(0, mx); ax.set_ylim(0, mx)
ax.set_xlabel("Survey estimate (% middle class and above)"); ax.set_ylabel("Model estimate (PA)")
ax.legend(frameon=False, fontsize=8, loc="upper left")
save(fig, "fig2_area_shares")

lines = ["% Generated by ../analysis.py -- do not edit by hand. Use as \\V{name}."]
lines += [f"\\expandafter\\def\\csname n@{k}\\endcsname{{{v}}}" for k, v in num.items()]
(TEX / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
pd.Series(num).to_csv(TAB / "numbers.csv", header=["value"])
print(f"\nwrote {len(num)} numbers")

import json, os
MAX_ROWS = int(os.getenv('MAX_ROWS', 100000))
import numpy as np, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.impute import KNNImputer, SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

def preview(df):
    return json.loads(df.head(8).to_json(orient="split", date_format="iso"))

def knn(df, col):
    num = df.select_dtypes("number").dropna(axis=1, how="all")
    mean, std = num.mean(), num.std().replace(0, 1).fillna(1)
    filled = KNNImputer().fit_transform((num - mean) / std)
    i = num.columns.get_loc(col)
    return pd.Series(filled[:, i] * std[col] + mean[col], index=df.index)

def anomalies(df):
    num = df.select_dtypes("number").dropna(axis=1, how="all")
    return (IsolationForest(random_state=0).fit_predict(num.fillna(num.median())) == -1).astype(int)

def pipeline(df):
    """Fit on the training split only, so test data does not leak into the fit."""
    for c in df: df[c] = converted(df[c])[1]
    num = list(df.select_dtypes("number"))
    cat = [c for c in df if is_text(df[c]) and df[c].nunique() <= 50]
    if len(df) < 5 or not num + cat: return None
    train, _ = train_test_split(df, test_size=.2, random_state=42)
    pre = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), num),
        ("cat", make_pipeline(SimpleImputer(strategy="most_frequent"), OneHotEncoder(handle_unknown="ignore")), cat)])
    return pre.fit(train)

def load(path):
    ext = path.rsplit(".", 1)[-1]
    if ext == "csv": df = pd.read_csv(path)
    elif ext == "json": df = pd.read_json(path)
    else: df = pd.read_excel(path)
    if df.empty or len(df) > MAX_ROWS or df.shape[1] > 200:
        raise ValueError(f"Need 1 to {MAX_ROWS:,} rows and at most 200 columns.")
    df.columns = df.columns.astype(str)
    for c in df:
        if df[c].map(lambda v: isinstance(v, (dict, list))).any():
            df[c] = df[c].astype(str)
    return df.replace(r"^\s*$", np.nan, regex=True)

def is_text(s):
    return s.dtype == object or isinstance(s.dtype, pd.StringDtype)

def converted(s):
    """Return (kind, series) only if every value converts without loss."""
    v = s.dropna().astype(str).str.strip()
    if not is_text(s) or v.empty or v.str.match(r"[+-]?0\d").any() and not v.str.match(r"\d{4}-").all():
        return None, s
    if pd.to_numeric(v, errors="coerce").notna().all():
        return "to_number", pd.to_numeric(s.str.strip(), errors="coerce")
    if v.str.match(r"\d{4}-\d{1,2}-\d{1,2}").all():
        d = pd.to_datetime(s, errors="coerce", format="mixed")
        if d.notna().sum() == len(v): return "to_date", d
    return None, s

def outliers(s):
    q1, q3 = s.quantile([.25, .75]); r = 1.5 * (q3 - q1)
    return (s < q1 - r) | (s > q3 + r), q1 - r, q3 + r

def profile(df):
    cells = df.size; missing = int(df.isna().sum().sum()); dup = int(df.duplicated().sum())
    cols = []
    for c in df:
        s = df[c]; info = {"name": c, "type": str(s.dtype), "missing": int(s.isna().sum()), "unique": int(s.nunique())}
        if pd.api.types.is_numeric_dtype(s) and s.notna().any():
            info["summary"] = f"mean {s.mean():.4g}, median {s.median():.4g}, range {s.min():.4g} to {s.max():.4g}, {int(outliers(s)[0].sum())} outliers"
        else:
            info["summary"] = ", ".join(f"{k} ({n})" for k, n in s.value_counts().head(3).items())
        cols.append(info)
    score = 100 * (1 - missing / cells) * (1 - dup / len(df))
    return {"rows": len(df), "columns": cols, "missing": missing, "duplicates": dup, "score": round(score, 1)}

def recommend(df):
    out = []
    def add(i, op, why, risk, on=True):
        out.append({"id": f"{i}:{op}", "column": "All rows" if i < 0 else df.columns[i], "op": op, "why": why, "risk": risk, "default": bool(on)})
    if df.duplicated().any():
        add(-1, "drop_duplicates", f"{int(df.duplicated().sum())} rows are exact repeats.", "Repeats may be real events.")
    numeric = df.select_dtypes("number").shape[1]
    if numeric >= 2 and len(df) >= 20:
        add(-1, "flag_anomalies", "Isolation Forest can mark unusual rows in an is_anomaly column.", "Flags only; review before acting.", False)
    for i, c in enumerate(df):
        raw = df[c]; kind, s = converted(raw)
        if is_text(raw) and (raw.dropna().astype(str) != raw.dropna().astype(str).str.strip()).any():
            add(i, "trim", "Values have leading or trailing spaces.", "Removes intentional padding.")
        if kind: add(i, kind, "Every value in this text column converts cleanly.", "Changes how the column sorts and exports.")
        number = pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)
        miss = s.isna().mean()
        if 0 < miss < 1 and not pd.api.types.is_datetime64_any_dtype(s):
            op = ("median" if abs(s.skew()) > 1 else "mean") if number else "mode"
            add(i, op, f"{miss:.0%} missing" + (f", skew {s.skew():.2f}." if number else "."), "Imputed values are estimates and reduce variance.", miss < .4)
        if number and 0 < miss < 1 and numeric >= 2 and len(df) <= 20000:
            add(i, "knn", "Alternative: estimate from the 5 most similar rows.", "Slower; weak if columns are unrelated.", False)
        if number and s.notna().sum() > 3:
            n = int(outliers(s)[0].sum())
            if n: add(i, "cap_outliers", f"{n} values fall outside 1.5 × IQR.", "Extreme values may be valid.", False)
        if number: add(i, "standard_scale", "Optional: rescale to mean 0, deviation 1.", "Fits on all rows; split first for ML.", False)
        elif not kind and 1 < s.nunique() <= 10:
            add(i, "one_hot", f"Optional: encode {s.nunique()} categories.", "Adds columns.", False)
    return out

ORDER = ["trim", "to_number", "to_date", "drop_duplicates", "knn", "median", "mean", "mode", "cap_outliers", "flag_anomalies", "standard_scale", "one_hot"]

def clean(df, ids, step=lambda label: None):
    chosen = [r for r in recommend(df) if r["id"] in ids]
    out, log, encode = df.copy(), [], []
    for r in sorted(chosen, key=lambda r: ORDER.index(r["op"])):
        op, c = r["op"], r["column"]
        step(f"{op} on {c}")
        try:
            if op == "drop_duplicates": out = out.drop_duplicates()
            elif op == "trim": out[c] = out[c].map(lambda v: v.strip() if isinstance(v, str) else v)
            elif op in ("to_number", "to_date"): out[c] = converted(out[c])[1]
            elif op in ("median", "mean"): out[c] = out[c].fillna(getattr(out[c], op)())
            elif op == "knn":
                if c not in out.select_dtypes("number"): raise ValueError("column is not numeric")
                out[c] = knn(out, c)
            elif op == "flag_anomalies": out["is_anomaly"] = anomalies(out)
            elif op == "mode": out[c] = out[c].fillna(out[c].mode().iloc[0])
            elif op == "cap_outliers": out[c] = out[c].clip(*outliers(out[c])[1:])
            elif op == "standard_scale": out[c] = (out[c] - out[c].mean()) / (out[c].std(ddof=0) or 1)
            else: encode.append(c)
            log.append(f"{op} on {c}: done")
        except (TypeError, ValueError) as e:
            log.append(f"{op} on {c}: skipped ({e}). Approve the type conversion too.")
    if encode: out = pd.get_dummies(out, columns=encode, dtype=int)
    return out, log

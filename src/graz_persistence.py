"""Apply the existing eight-bin persistent-loss rule to an independently labeled intervention."""
from pathlib import Path

import pandas as pd

from src.graz import load
from src.persistent import calibration_limits, flags


def prepare():
    """Return the frozen holdout ratios, cutoff and observed bin labels."""
    target = load("test")
    twin = load("train")
    assert twin.anomaly_class.eq(0).all()
    data = target.join(twin.watts.rename("twin"))
    cutoff = data.index.normalize().unique()[7]
    bins = data[["watts", "twin", "SolRad"]].resample("15min")
    means = bins.mean().where(bins.count() >= 27)
    daylight = means.index.hour.isin(range(8, 16)) & means.SolRad.gt(20) & means.twin.gt(0)
    raw = (means.watts / means.twin).where(daylight)
    labels = data.anomaly_class.resample("15min")
    homogeneous = labels.min().where(labels.min().eq(labels.max()))
    normal = homogeneous.eq(0)
    reference = raw.where(normal & (raw.index < cutoff))
    ratio = (raw / reference.median()).to_frame("target")
    calibration = ratio.where(reference.notna(), axis=0)
    limit = calibration_limits(calibration).original_limit
    test = ratio.loc[cutoff:]
    return test, limit, homogeneous


def run():
    test, limit, homogeneous = prepare()
    output = flags(test, limit)
    # A complete confirmation window has only one label. Mixed windows are separate.
    summary = []
    for method, n, active in [
        ("severe", 3, output["severe"].target),
        ("persistent", 8, test.target.rolling(8).mean().lt(limit.target)),
    ]:
        eligible = test.target.rolling(n).count().eq(n)
        classes = homogeneous.loc[test.index]
        groups = {}
        for code in sorted(classes.dropna().unique()):
            kind = {0: "normal", 2: "A5 shading"}.get(code, f"other label {int(code)}")
            groups[kind] = classes.eq(code).rolling(n).sum().eq(n)
        groups["mixed or unknown"] = ~pd.DataFrame(groups).any(axis=1)
        groups["all"] = pd.Series(True, index=test.index)
        for kind, pure in groups.items():
            hit = active & pure
            ends = hit.index[hit] + pd.Timedelta(minutes=15)
            summary.append(dict(method=method, label=kind, threshold=.70 if n == 3 else limit.target,
                                eligible_windows=int((eligible & pure).sum()), flagged_windows=int(hit.sum()),
                                runs=int((hit & ~hit.shift(fill_value=False)).sum()),
                                first_confirmation=ends.min() if len(ends) else ""))
    result = pd.DataFrame(summary)
    path = Path("results/graz/persistence.csv")
    result.to_csv(path, index=False, float_format="%.6f")

    print(result.to_string(index=False))
    print("All held-out persistent warnings (including mixed windows):",
          int(test.target.rolling(8).mean().lt(limit.target).sum()))


if __name__ == "__main__":
    run()

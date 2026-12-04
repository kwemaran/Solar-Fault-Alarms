"""Prepare a blinded review of two weekly queues and score operator dispositions."""
import argparse
from pathlib import Path

import pandas as pd

SOURCE = Path("results/calibration-repair/weeks.csv")
OUT = Path("results/queue-review")
LABELS = {"actionable", "no_action", "unknown"}


def prepare():
    """Export every device selected by either policy once per site-week."""
    rows = []
    for week in pd.read_csv(SOURCE, keep_default_na=False).itertuples():
        original = week.selected_original.split()
        repair = week.selected_repair.split()
        for device in sorted(set(original) | set(repair)):
            rows.append(dict(week=week.week, inverter=device,
                             original_rank=original.index(device)+1 if device in original else 0,
                             repaired_rank=repair.index(device)+1 if device in repair else 0))
    key = pd.DataFrame(rows).sample(frac=1, random_state=20261204).reset_index(drop=True)
    key.insert(0, "review_id", [f"CA-{i:04d}" for i in range(1,len(key)+1)])
    form = key[["review_id","week","inverter"]].copy()
    form["disposition"] = ""
    form["evidence_ref"] = ""
    form["notes"] = ""
    OUT.mkdir(exist_ok=True)
    key.sort_values(["week","inverter"]).to_csv(OUT/"key.csv", index=False)
    form.to_csv(OUT/"operator-sheet.csv", index=False)
    changed = key.original_rank.eq(0) | key.repaired_rank.eq(0)
    form.loc[changed].to_csv(OUT/"changed-only.csv", index=False)
    changes = key.assign(added=key.original_rank.eq(0), removed=key.repaired_rank.eq(0),
                         shared=key.original_rank.gt(0) & key.repaired_rank.gt(0))
    print(changes.groupby(changes.week.str[:4])[["added","removed","shared"]].sum())


def score(form_path, key_path=OUT/"key.csv"):
    """Bound the change in actionable entries while unresolved reviews remain unknown."""
    key = pd.read_csv(key_path, keep_default_na=False)
    form = pd.read_csv(form_path, keep_default_na=False)
    identity = ["review_id","week","inverter"]
    if form.review_id.duplicated().any() or key.review_id.duplicated().any():
        raise ValueError("Each review ID must occur once")
    changed = key[key.original_rank.eq(0) | key.repaired_rank.eq(0)]
    if set(form.review_id) == set(changed.review_id):
        key = changed
    labeled = key.merge(form[identity+["disposition"]],on=identity,how="outer",
                        indicator=True,validate="one_to_one")
    if (labeled._merge != "both").any():
        raise ValueError("Use either complete review sheet with its original IDs, weeks and device names")
    labels = labeled.disposition.str.strip().str.lower().replace({"":"unknown"})
    if not set(labels).issubset(LABELS):
        raise ValueError("Use actionable, no_action, unknown or blank")
    labeled["label"] = labels
    rows = []
    for year, group in labeled.groupby(labeled.week.str[:4]):
        added = group[group.original_rank.eq(0)].label
        removed = group[group.repaired_rank.eq(0)].label
        net = added.eq("actionable").sum() - removed.eq("actionable").sum()
        rows.append(dict(year=year, added=len(added), removed=len(removed),
                         added_actionable=added.eq("actionable").sum(),
                         removed_actionable=removed.eq("actionable").sum(),
                         added_unknown=added.eq("unknown").sum(),removed_unknown=removed.eq("unknown").sum(),
                         net_lower=net-removed.eq("unknown").sum(),net_upper=net+added.eq("unknown").sum()))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score",type=Path,help="Score a privately completed copy of the sheet")
    args = parser.parse_args()
    if args.score:
        print(score(args.score).to_string(index=False))
    else:
        prepare()

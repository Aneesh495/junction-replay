"""Calculate per-episode metrics, including abstentions and interval coverage."""
from collections import defaultdict
from statistics import mean

LABELS = ("red", "amber", "transition", "halt", "rolling_stop", "missed_halt", "occlusion", "unusual_lane")
TRUTH = {"red":"red", "amber":"amber", "transition":"transition", "halt":"halt",
         "roll":"rolling_stop", "miss":"missed_halt", "occluded":"occlusion", "wrong_lane":"unusual_lane"}


def predictions(events):
    found = set()
    for event in events:
        kind = event["kind"]
        if kind == "entry" and event["color"] in ("red","amber"):
            found.add(event["color"])
        if kind == "stop_dwell" and event["status"] != "unresolved":
            found.add(event["status"])
        if kind == "lane" and event["unusual"]:
            found.add("unusual_lane")
        if kind in ("occlusion","transition"):
            found.add(kind)
    return sorted(found)


def summarize(rows):
    counts = {}
    for label in LABELS:
        tp = sum(label in r["found"] and TRUTH.get(r["kind"]) == label for r in rows)
        fp = sum(label in r["found"] and TRUTH.get(r["kind"]) != label for r in rows)
        fn = sum(label not in r["found"] and TRUTH.get(r["kind"]) == label for r in rows)
        tn = len(rows)-tp-fp-fn
        counts[label] = dict(tp=tp, fp=fp, fn=fn, tn=tn, f1=2*tp/(2*tp+fp+fn),
                             false_alarm=fp/(fp+tn))
    total = {key: sum(d[key] for d in counts.values()) for key in ("tp","fp","fn","tn")}
    tp, fp, fn, tn = total.values()
    total.update(f1=2*tp/(2*tp+fp+fn), false_alarm=fp/(fp+tn))
    measures = {}
    for key in ("front","speed","entry"):
        samples = [sample for row in rows for sample in row[key]]
        errors = [abs((lo+hi)/2-truth) for lo,hi,truth in samples]
        measures[key] = dict(n=len(samples), covered=sum(lo<=truth<=hi for lo,hi,truth in samples),
                             mae=mean(errors) if errors else None,
                             max_abs=max(errors, default=None),
                             mean_width=mean(hi-lo for lo,hi,truth in samples) if samples else None)
    forecast = [item for row in rows for item in row["forecast"]]
    return dict(episodes=len(rows), events=counts, micro=total, calibration=measures,
                unresolved=sum(r["unresolved"] for r in rows),
                mae_linear_m=mean(f[0] for f in forecast), mae_hold_m=mean(f[1] for f in forecast),
                forecast_count=len(forecast))


def stratify(rows):
    groups = defaultdict(list)
    for row in rows:
        groups["all"].append(row)
        groups[row["setup"]+"/"+row["light"]].append(row)
    return {group:summarize(items) for group,items in groups.items()}

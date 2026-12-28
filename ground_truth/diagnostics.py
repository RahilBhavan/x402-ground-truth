"""Address-free diagnostics alongside the registered waterfall. Never change W5."""
from collections import Counter, defaultdict
from bisect import bisect_left, bisect_right
from . import rules


def totals(rows):
    return {"count":len(rows), "atomic":sum(p["atomic"] for p in rows)}


def analyze(pays, rets, steps):
    known = Counter()
    unknown = []
    for p in pays:
        if any(p[k].startswith("unknown") for k in ("payer","payee")):
            unknown.append(p)
        else:
            known[p["payer"],p["payee"]] += p["atomic"]
    whole = sum(p["atomic"] for p in pays)
    # W2 is per row and W3 consumes reverse transfers for one directed pair
    # only. Holding observed return events fixed, removing that pair cannot
    # change other pairs' W2/W3. Recompute both downstream rules.
    early = {rules.key(p) for _,_,rows in steps[:2] for p in rows}
    eligible = [p for p in pays if rules.key(p) not in early]
    top = []
    for pair, amount in known.most_common(5):
        subset = [p for p in eligible if (p["payer"],p["payee"]) != pair]
        for remove in (rules.w4, rules.w5):
            excluded = {rules.key(p) for p in remove(subset)}
            subset = [p for p in subset if rules.key(p) not in excluded]
        top.append({"pair_atomic":amount, "w1_without_atomic":whole-amount,
                    "w1_without_count":sum((p["payer"],p["payee"]) != pair for p in pays),
                    "kept_without":totals(subset)})
    # Independent flags on W1, deliberately distinct from sequential removals.
    flags = [set(map(rules.key,rows)) for rows in
             (rules.w2(pays), rules.w3(pays,rets), rules.w4(pays), rules.w5(pays))]
    overlap = {f"W{i+2}_W{j+2}":len(a & b) for i,a in enumerate(flags)
               for j,b in enumerate(flags) if j>i}
    unresolved_keys = {rules.key(p) for p in unknown}
    eligibility = {}
    remaining = list(unknown)
    for rule, _, removed in steps:
        eligibility[rule] = totals([] if rule == "W3" else remaining)
        gone = {rules.key(p) for p in removed if rules.key(p) in unresolved_keys}
        remaining = [p for p in remaining if rules.key(p) not in gone]
    return dict(unresolved=totals(unknown), unresolved_eligible=eligibility, unresolved_kept=totals(remaining), top_known_pairs=top,
                top_five_atomic=sum(r["pair_atomic"] for r in top), independent_overlap_counts=overlap,
                w1=totals(pays), split_returns=split_test(pays,rets))


def split_test(pays, rets):
    """Exploratory FIFO pooling. Consume full transfers only after the threshold is met."""
    back = defaultdict(list)
    order = lambda r:(r["block"],r["log_index"],r["tx"])
    for r in sorted(rets,key=order):
        back[r["payee"],r["payer"]].append(r)
    index = {}
    for pair, rows in back.items():
        cumulative = [0]
        for r in rows:
            cumulative.append(cumulative[-1]+r["atomic"])
        index[pair] = ([order(r)[:2] for r in rows], cumulative)
    cursors = Counter()
    kept = []
    for p in sorted(pays,key=order):
        pair = p["payer"],p["payee"]
        if pair[0] == pair[1]:
            continue
        if pair in index:
            times, totals_by_index = index[pair]
            start = max(cursors[pair], bisect_right(times,order(p)[:2]))
            end = bisect_right(times,(p["block"]+rules.DAY_BLOCKS,float("inf")))
            target = totals_by_index[start]+(9*p["atomic"]+9)//10
            stop = bisect_left(totals_by_index,target,lo=start+1)
            if stop <= end:
                cursors[pair] = stop
                continue
        kept.append(p)
    for remove in (rules.w4,rules.w5):
        gone = set(map(rules.key,remove(kept)))
        kept = [p for p in kept if rules.key(p) not in gone]
    return totals(kept)

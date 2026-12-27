"""Offline grading. Gold labels never enter extraction, grouping or ranking."""
from collections import Counter, defaultdict
from functools import lru_cache


def measures(tp, proposed, reference):
    def ratio(n, d):
        return round(n/d,6) if d else None
    return dict(tp=tp, fp=proposed-tp, fn=reference-tp,
                precision=ratio(tp,proposed), recall=ratio(tp,reference),
                f1=ratio(2*tp,proposed+reference))


def pair_count(keys, owner):
    """Count unordered record pairs from different accounts only."""
    def pairs(n):
        return n*(n-1)//2
    return pairs(len(keys))-sum(pairs(n) for n in Counter(owner[k] for k in keys).values())


def align(groups, topics, owner):
    """Maximum-weight one-to-one assignment. Optimize credited accounts, then records."""
    names = sorted(topics)
    options = []
    for group in groups:
        edges = []
        for j,name in enumerate(names):
            common = group & topics[name]
            if common:
                edges.append((j,len({owner[k] for k in common}),len(common)))
        options.append(edges)

    @lru_cache(None)
    def best(i, used):
        if i==len(options):
            return 0,0,()
        a,b,rest = best(i+1,used)
        result = (a,b,(-1,)+rest)
        for j,accounts,records in options[i]:
            if not used & (1<<j):
                a,b,rest = best(i+1,used|(1<<j))
                candidate = (a+accounts,b+records,(j,)+rest)
                if candidate[:2]>result[:2]:
                    result = candidate
        return result

    return [names[j] if j>=0 else None for j in best(0,0)[2]]


def grade(data, predictions, labels, rubric):
    records = {f["id"]:f for f in data["feedback"]}
    owner = {k:v["account_id"] for k,v in records.items()}
    if (len(records)!=len(data["feedback"]) or set(records)!=set(labels)
            or set(labels.values())-rubric["topics"].keys()):
        raise ValueError("Every record requires exactly one known reference")
    topics = defaultdict(set)
    for k,name in labels.items():
        if name!="none":
            topics[name].add(k)
    groups = [set(g["ids"]) for g in predictions]
    grouped = set().union(*groups)
    if not grouped<=records.keys() or len(grouped)!=sum(len(g["ids"]) for g in predictions):
        raise ValueError("Overlapping or unknown predicted record")
    matched = align(groups,topics,owner)
    def accounts(keys):
        return {owner[k] for k in keys}
    def pairs(keys):
        return pair_count(keys,owner)
    def linked(keys):
        ids = {records[k]["opportunity_id"] for k in keys}
        dollars = [o["cents"] for o in data["deals"] if o["id"] in ids and o["stage"]=="open"]
        return dict(deals=len(dollars),cents=sum(dollars))
    def together(keys):
        return sum(pairs(keys & g) for g in groups)
    expected = set().union(*topics.values())
    possible = sum(map(pairs,topics.values()))
    found = sum(map(together,topics.values()))
    connected = sum(pairs(keys & grouped) for keys in topics.values())
    pairs_result = measures(found,sum(map(pairs,groups)),possible)
    pairs_result.update(split=connected-found, omitted=possible-connected)
    candidates = []
    for i,(group,topic) in enumerate(zip(groups,matched)):
        forecast = predictions[i]
        money = linked(group)
        if (forecast["open_deals"],forecast["open_cents"])!=(money["deals"],money["cents"]):
            raise ValueError("Discovery failed the independent CRM reconciliation")
        correct = group & topics[topic] if topic else set()
        labels_here = Counter(labels[k] for k in group)
        good = sum(pairs(group & keys) for keys in topics.values())
        candidates.append(dict(title=forecast["title"],members=sorted(group),matched=topic,
                               mix=dict(labels_here),accounts=len(accounts(group)),
                               credited=len(accounts(correct)),correct=len(correct),
                               wrong_pairs=pairs(group)-good,**money))
    by_topic = []
    for name,keys in sorted(topics.items()):
        idx = matched.index(name) if name in matched else None
        group = groups[idx] if idx is not None else set()
        by_topic.append(dict(topic=name,candidate=idx,records=len(keys),accounts=len(accounts(keys)),
                             credited=len(accounts(keys & group)),recovered=together(keys),pairs=pairs(keys),
                             fragments=sum(bool(g & keys) for g in groups),unassigned=len(keys-grouped),
                             **linked(keys)))
    account_score = measures(sum(g["credited"] for g in candidates),sum(g["accounts"] for g in candidates),
                             sum(t["accounts"] for t in by_topic))
    return dict(candidates=candidates,topics=by_topic,pairs=pairs_result,accounts=account_score,
                intake=measures(len(grouped & expected),len(grouped),len(expected)),
                grouped=len(grouped),outside=len(records)-len(grouped),
                misroute=sum(labels[k] not in rubric["investigate"] for k in grouped),
                pipeline=linked(grouped), reference_pipeline=linked(expected))

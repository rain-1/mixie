"""Summarize within-round ratios against the mean of the stock duplicates."""
import json
from pathlib import Path
from statistics import median
import sys

data = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("observations.jsonl")
rows = [json.loads(line) for line in data.read_text().splitlines()]
for length in (24, 96):
    for kernel in ("new", "proved"):
        trials = [r["samples"] for r in rows if r.get("length") == length and r.get("kernel") == kernel]
        assert len(trials) == 6
        print(length, kernel)
        for field in ("cpu_ns", "wall_ns", "rss_kib"):
            values = [(r["a"][field], r["batch"][field], r["aa"][field]) for r in trials]
            ratios = [2*b/(a+c) for a,b,c in values]
            print(field, "stock", median((a+c)/2 for a,_,c in values),
                  "batch", median(b for _,b,_ in values),
                  "change", round(100*(median(ratios)-1), 2),
                  "stock gap", round(100*median(2*abs(a-c)/(a+c) for a,_,c in values), 2),
                  "wins", sum(r < 1 for r in ratios))

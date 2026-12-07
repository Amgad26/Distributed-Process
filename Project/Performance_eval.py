from Engines.ResultsEngine import ResultsEngine
from Engines.PerformanceMetrics import evaluate, print_table, missing_repeats

results = ResultsEngine()
rows = evaluate(results.load_history(), results.workers_data)

print_table(rows)
print()
print("run fewer than 3 times:", [(r["mode"], r["points"], r["workers"], r["chunk_size"]) for r in missing_repeats(rows)])

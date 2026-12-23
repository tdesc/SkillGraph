from benchmarks.v5.collect import submit
from benchmarks.v5.prepare import ledger
from skillgraph.stream_v8 import prepare, repairs

if __name__ == "__main__":
    submit(list(prepare()))
    submit(list(repairs(ledger())))

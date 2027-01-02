# Measuring connector file transfers

Run from the repository root with the test interpreter and a disposable Eva home.

```sh
python evals/connector_transfer/bench.py
```

The benchmark calls the connector download code with synthetic HTTP responses and a temporary destination. It compares the bytes of each saved file with the original and checks the total in the receipt. It needs no account or network.

| Workload | What to compare |
| --- | --- |
| 64 files with distinct URLs | Control for any slowdown when every file needs its own request |
| 64 paths sharing eight URLs | Count GETs and response body bytes with the same 16 MiB of saved output |
| 5,000 distinct small files | Compare peak Python allocations for a large directory |

The first two workloads use 256 KiB objects, a 10 ms wait per GET and the median of five runs. The last uses 32-byte objects and traces Python allocations only during the pull, after constructing the manifest. Timings depend on CPU, filesystem and scheduling. The byte counts exclude headers and transport overhead. Run on the same machine and filesystem for comparisons.

For interruption, checksum and cancellation checks, run the focused tests.

```sh
scripts/run_tests.sh tests/tools/test_connector_transfers.py tests/tools/test_connector_files.py
```

Recovery follows [HTTP If-Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.5). The initial response must provide a strong ETag, the expected length, byte ranges and an unencoded body. The transfer can request the missing tail once, including any bytes buffered but not yet saved. It verifies the complete file before publishing it. Each transfer starts with a fresh staging directory.

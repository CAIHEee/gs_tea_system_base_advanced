# Load Testing

`load_test_runner.py` is the entrypoint for concurrency and pressure testing of the RAG service.

## Quick Start

Run a sync ladder test:

```bash
python advanced_rag/src/evaluation/load_test_runner.py --mode sync --levels 1,2,4,8,12,16
```

Run a stream ladder test:

```bash
python advanced_rag/src/evaluation/load_test_runner.py --mode stream --levels 1,2,4,8
```

Measure backend capacity while bypassing local rate limiting:

```bash
python advanced_rag/src/evaluation/load_test_runner.py --mode sync --rotate-forwarded-for --rotate-user-id
```

## Notes

- `--profile faq` focuses on FAQ-style short queries.
- `--profile retrieval` focuses on full retrieval and generation queries.
- `--profile mixed` combines both and is the default.
- `--single-concurrency` can be used for a fixed-level test.
- `--report-json` writes the full result to a chosen file.

## Important

The service currently applies rate limiting in middleware. If you benchmark from one local client without header rotation, the reported limit can reflect `429` throttling rather than backend saturation.

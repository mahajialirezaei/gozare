# Quickstart Validation Guide

## 1. Run Test Suite & Quality Gates
```bash
ruff check .
ruff format --check .
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py spectacular --validate --file /tmp/openapi.yaml
pytest --cov
```

## 2. Run Design System & SVG Linters
```bash
python scripts/build_design_system.py --check
python scripts/lint_tokens.py
python scripts/lint_svgs.py
```

## 3. Run Retrieval Evaluation & Synthetic Benchmark
```bash
python manage.py seed_sample_data
python manage.py eval_retrieval --dataset tests/fixtures/golden_queries.json --fail-under-recall 0.85
python manage.py benchmark_retrieval --num-chunks 5000 --queries 25 --synthetic
```

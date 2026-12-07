# tests

Run all tests with `uv run --group dev pytest tests/`. They need no network.

| File | Covers |
| --- | --- |
| `test_seeds.py` | Seed selection rules: quotas, order-independent sampling, date rules |
| `test_neighbour_probe.py`, `test_neighbour_select.py` | Neighbour counting and the heritage-class rule |
| `test_wikipedia_collector.py` | Wikipedia text cleaning and the record schema |
| `test_met_collector.py`, `test_collectors.py` | Matching rules for museums and libraries, dynasty names, Internet Archive language and licence, repeat scans |
| `test_link_objects.py` | Gazetteer short forms, qualifiers and longest-match linking |
| `test_smoke.py` | The project's packaging: `pyproject.toml` parses, dev tools are declared, no `requirements.txt` |

`conftest.py` keeps two old scripts out of collection until they are repaired (reasons inside).

On macOS, run the LightGBM tests in their own process: LightGBM (Homebrew libomp) and PyTorch (its own libomp) each
load an OpenMP runtime, and a process that trains with both segfaults. Linux, and so CI, shares one runtime.

```bash
uv run pytest tests/ --deselect tests/test_ltr.py && uv run pytest tests/test_ltr.py
```

Generated 2026-12-09 by `scripts/image_report.py` for `heritagerec:runtime` (commit `3b3fe5b8b968`, x86_64, Docker 29.4.2); do not edit by hand.

| Measure | Value |
| --- | --- |
| Image size, `docker image ls` (on disk, unpacked) | 3.73GB |
| Content size, `docker image inspect` (layers as stored and pushed) | 0.90 GB (898,094,849 bytes) |
| Cold start to first 200 on /api/health (median of 5) | 1.62 s |
| Cold start to first search answer (median of 5) | 1.62 s |
| First search status | 503 (no private data mounted) |

Storage driver: overlayfs. The first start of 5 includes reading the image from disk; the median is reported and every run is in the JSON file.

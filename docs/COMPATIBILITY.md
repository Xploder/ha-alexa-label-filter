# Compatibility and evidence

| Core | Evidence |
| --- | --- |
| 2025.12.0, 2026.6.0 | Source comparison only. Older schema and setup have not been qualified. |
| 2026.12.3 | Minimum tested. 59 tests passed, 94% statement coverage, exposure.py 100% statement coverage. |
| 2026.12.4 | Stable at inspection. 59 tests passed. |
| dev | Source reviewed. No runtime qualification. |
| Beta | CI follows the latest prerelease when newer than stable. No local beta run. |

CPython 3.14.10 on Linux. Native Home Assistant registries and smart_home.async_setup with local HTTP server, simulated user and switch service, mocked report transport. Native proactivity tested with a mocked change-report sender. Chromium smoke tests used simulated panel data on desktop and mobile layouts. No real Amazon account, physical device, container restart, full Home Assistant browser walkthrough or HACS install. Local hassfest accepted one integration with zero invalid. CI includes HACS validation and rolling Core checks. Repository metadata, release and branding checks may need maintainer action. Check CI before upgrading. No upper version gate.

## Local lookup measurements

Microseconds per lookup, median of seven passes without coverage. Registry populated with switches, one labelled. Mixed iterates all IDs. Allowed repeats the labelled ID. Set tests membership only, omitting maintenance and adapter validation.

| Registry size | Mixed live | Allowed live | Set |
| ---: | ---: | ---: | ---: |
| 100 | 0.839 | 1.707 | 0.015 |
| 1,000 | 1.043 | 1.746 | 0.014 |
| 5,000 | 1.659 | 1.760 | 0.015 |
| 10,000 | 1.674 | 1.771 | 0.016 |

Reproduce with `pytest -qs tests/test_performance.py`. These are policy costs in one environment. No claim about end-to-end voice latency. Set membership was faster but a delayed invalidation can leave a stale grant. The direct path uses indexed lookups plus native adapter work. Discovery, diagnostic counts and sync can scan the registry.

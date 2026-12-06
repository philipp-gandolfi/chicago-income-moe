# chicago-income-moe

[![tests](https://github.com/philipp-gandolfi/chicago-income-moe/actions/workflows/tests.yml/badge.svg)](https://github.com/philipp-gandolfi/chicago-income-moe/actions/workflows/tests.yml)

**Chicago's 77 community areas are not Census geographies, and medians cannot be added up across tracts. chicago-income-moe rebuilds each area's household income distribution from ACS table B19001, interpolates the median, approximates its margin of error the way the Census Bureau describes, and shows how far the result lies from CMAP's published figure.**

Independent open-source project. Not affiliated with or endorsed by the City of Chicago, CMAP or the U.S. Census Bureau.

Status: `alpha` · Apache 2.0 · Python 3.11–3.13 · standard library at runtime · ACS table B19001

## Try it in two minutes

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/philipp-gandolfi/chicago-income-moe?quickstart=1)

**No install:** open a codespace, wait until the terminal is ready (about two minutes), then run `chicago-income-moe demo`. A codespace runs on the free monthly hours of your own GitHub account.

With pip:

```sh
git clone https://github.com/philipp-gandolfi/chicago-income-moe
cd chicago-income-moe
python3 -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
chicago-income-moe demo
```

## What you will see

```text
MODEL data: two invented areas built from invented tracts; design factor 1.5.
Area                          Households      Median   90% MOE  Note
MODEL area A                       2,612      65,192    28,572  
MODEL area B                       2,262     101,553    44,845
```

## The problem

Neighborhood comparisons often take a median for a community area as exact, or average the medians of its tracts. Both are wrong: the ACS is a survey, so every estimate has a margin of error, and a median of medians is not a median. Community areas also do not appear in Census tables at all.

## What it does

1. `chicago-income-moe fetch --year 2024 --destination data` downloads table B19001 (16 income brackets, each with its margin of error) from the table-based ACS Summary File on www2.census.gov and keeps the 1,332 Cook County tracts. No API key is needed. `--source api` uses the Census API instead, with the key read only from `CENSUS_API_KEY`.
2. `chicago-income-moe crosswalk --year 2024 --destination data` puts each tract into the community area that contains the tract's internal point (Census Gazetteer) in the city's community-area boundaries.
3. `chicago-income-moe compute ... --design-factor 1.5` sums the brackets per area (MOE of a sum: square root of the summed squared MOEs), interpolates the median linearly within its bracket, and approximates the median's 90 percent margin of error: SE(50%) = DF × √(99/B × 50²), incomes at 50 ± SE, MOE = 1.645 × half the distance.
4. `chicago-income-moe cmap` and `compare` fetch CMAP's 2026 Community Data Snapshots layer for the 77 areas and set its `MEDINC` beside each computed median.

The workflow **snapshot public data** runs steps 1 to 4 in GitHub Actions and pushes the files to a review branch; the reviewed files are in `data/` and `results/`, each with its source and retrieval date. A test recomputes the results from `data/` on every run.

Sources: U.S. Census Bureau, *Understanding and Using American Community Survey Data* (2018), chapter 8; California State Data Center, *How to Recalculate a Median*; City of Chicago, Boundaries - Community Areas (`igwz-8jzy`); CMAP, Community Data Snapshots (2026).

## Results: ACS 2020-2024

All 77 areas, with households, median and approximate MOE, are in [`results/community_areas_2024.csv`](results/community_areas_2024.csv); the comparison is in [`results/cmap_comparison_2024.csv`](results/cmap_comparison_2024.csv). Data retrieved 6 December 2026. `chicago-income-moe compare` prints:

```text
77 of 77 community areas have a median here and at CMAP.
CMAP's median lies within this repository's approximate 90% MOE in 77 of 77.
Absolute difference: median $0, largest $1,643.
Households: 1,159,889 here (whole tracts) against 1,160,160 at CMAP (apportioned).
Largest differences:
  Woodlawn                 here $41,445 (MOE $13,930), CMAP $39,802, difference $+1,643
  Logan Square             here $109,043 (MOE $15,127), CMAP $107,916, difference $+1,127
  West Town                here $140,304 (MOE $18,953), CMAP $141,208, difference $-904
  South Shore              here $43,241 (MOE $10,731), CMAP $44,028, difference $-787
  O'Hare                   here $83,663 (MOE $31,763), CMAP $83,116, difference $+547
```

The close agreement says the two calculations do the same arithmetic on nearly the same tracts. It does not confirm the margin of error, which neither figure states exactly.

## Run the checks

```sh
pip install -e ".[test]" ruff==0.16.9 mypy==2.4.1
ruff check . && ruff format --check .
mypy
pytest -q
```

## Status: alpha

The margin of error is an approximation and is labeled `moe90_approx`. The design factor 1.5 is the value in the California State Data Center's worked example, not a factor published for Chicago; the Census Bureau warns that this method can give a margin that is too high or too low and will not reproduce its own published medians. Whole tracts go to one area by their internal point, while CMAP apportions tracts that cross a boundary; that is why the household totals differ by a few hundred. A median in the open top bracket ($200,000 or more) would be reported without a value; none of the 77 is. The demo under "What you will see" runs on invented MODEL tracts to show the method in a few lines.

## How this was built

Requirements, decision rules and acceptance criteria by Philipp Gandolfi. Implemented with AI coding assistants (Claude, ChatGPT); the model that builds a change never reviews it. Acceptance is based on the tests in this repository.

The review fields this project reports (problem, change, what to check, cost, comparison, review date) follow [progress-test](https://github.com/philipp-gandolfi/progress-test).

## Releases and security

Every release carries the wheel, the source archive, an SBOM and signed build provenance. Verify a download with `gh attestation verify <file> --repo philipp-gandolfi/chicago-income-moe`. Report a security problem privately, see [SECURITY.md](SECURITY.md).

## License

Apache 2.0, see [LICENSE](LICENSE).

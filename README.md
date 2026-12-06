# chicago-income-moe

[![tests](https://github.com/philipp-gandolfi/chicago-income-moe/actions/workflows/tests.yml/badge.svg)](https://github.com/philipp-gandolfi/chicago-income-moe/actions/workflows/tests.yml)

**Chicago's 77 community areas are not Census geographies, and medians cannot be added up across tracts. chicago-income-moe rebuilds each area's household income distribution from ACS table B19001, interpolates the median and approximates its margin of error the way the Census Bureau describes.**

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

1. `chicago-income-moe fetch --year 2024` downloads B19001 (16 income brackets with their margins of error) for every Cook County tract from the Census API.
2. You supply a crosswalk CSV (`geoid,area,weight`) that assigns tracts to community areas; the weight is the share of a split tract that falls in the area.
3. `chicago-income-moe compute --tracts ... --crosswalk ... --design-factor DF` sums the brackets (MOE of a sum: square root of the summed squared MOEs), interpolates the median within its bracket, and approximates the median's 90 percent MOE with the design-factor method: SE(50%) = DF × √(99/B × 50²), interpolate the incomes at 50 ± SE, MOE = 1.645 × half the distance.

The design factor for household income comes from the ACS PUMS *Accuracy of the Data* statement for your release; the tool does not guess it. The California State Data Center's worked example uses 1.5, and the demo uses that value.

Sources: U.S. Census Bureau, *Understanding and Using American Community Survey Data* (2018), chapter 8; California State Data Center, *How to Recalculate a Median*.

## Run the checks

```sh
pip install -e ".[test]" ruff==0.16.9 mypy==2.4.1
ruff check . && ruff format --check .
mypy
pytest -q
```

## Status: alpha

No Chicago results are published here yet: the demo runs on invented MODEL tracts, and real numbers appear only after you run `fetch` and `compute` with a crosswalk. The Census Bureau warns that this method will not reproduce its own published medians, which use finer distributions, and that the approximated MOE can be too high or too low. A median in the open top bracket ($200,000 or more) is reported as such, without a value.

## How this was built

Requirements, decision rules and acceptance criteria by Philipp Gandolfi. Implemented with AI coding assistants (Claude, ChatGPT); the model that builds a change never reviews it. Acceptance is based on the tests in this repository.

The review fields this project reports (problem, change, what to check, cost, comparison, review date) follow [progress-test](https://github.com/philipp-gandolfi/progress-test).

## Releases and security

Every release carries the wheel, the source archive, an SBOM and signed build provenance. Verify a download with `gh attestation verify <file> --repo philipp-gandolfi/chicago-income-moe`. Report a security problem privately, see [SECURITY.md](SECURITY.md).

## License

Apache 2.0, see [LICENSE](LICENSE).

PY := .venv/bin/python
RAW := data/raw/Excavator_2015_Raw_ForPDL.csv
URL := https://raw.githubusercontent.com/nlp-tlp/pdl_excavator/main/data/Excavator_2015_Raw_ForPDL.csv

.PHONY: setup data test pilot main analyse no-preview compare combined-pilot combined score-combined
setup:
	python3.11 -m venv .venv && $(PY) -m pip install -q -e ".[dev]"
data: $(RAW)
$(RAW):
	mkdir -p data/raw && curl -fsSL -o $@ $(URL)
test:
	$(PY) -m pytest --cov=partialdata --cov-report=term-missing
	$(PY) -m ruff check src tests
pilot: data
	$(PY) -m partialdata.experiment --pilot
main: data
	bash scripts/run_main.sh
analyse:
	$(PY) -m partialdata.analyse
	$(PY) -m partialdata.exploratory
	$(PY) -m partialdata.report
no-preview: data
	$(PY) -m partialdata.experiment --study repeat
	$(PY) -m partialdata.experiment --study no-preview
compare:
	$(PY) -m partialdata.compare
	$(PY) -m partialdata.exploratory --results results/no-preview
	$(PY) -m partialdata.report --results results/no-preview --out docs/explorer-no-preview.html
combined-pilot: data
	$(PY) -m partialdata.experiment --study combined --pilot
combined: data
	$(PY) -m partialdata.experiment --study combined
score-combined:
	$(PY) -m partialdata.combine

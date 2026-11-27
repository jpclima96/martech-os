# Martech OS — one entry point for every task.
# `make setup && make demo` reproduces the whole stack locally at zero cost.

PYTHON ?= python3
VENV   := .venv
BIN    := $(VENV)/bin
DBT    := $(BIN)/dbt --no-use-colors
DBT_DIRS := --project-dir warehouse/dbt --profiles-dir warehouse/dbt

.PHONY: help setup setup-app demo dbt contracts test lint format app clean

help:  ## List available targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

setup:  ## Create .venv and install the project with dev tools
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install --quiet --upgrade pip
	$(BIN)/pip install --quiet -e ".[dev]"

setup-app: setup  ## Also install the dashboard dependencies (Streamlit)
	$(BIN)/pip install --quiet -e ".[dev,app]"

demo:  ## Run the full pipeline (MOS_SCALE=full|small|tiny, default full)
	$(BIN)/mos demo

contracts:  ## Regenerate data contracts + docs/tracking-plan.md from tracking/tracking_plan.yaml
	$(BIN)/mos contracts generate

dbt:  ## Build the dbt project (warehouse layer) on its own
	mkdir -p data
	DO_NOT_TRACK=1 $(DBT) build $(DBT_DIRS)

test:  ## Run the test suite
	$(BIN)/pytest

lint:  ## Lint Python and SQL, check formatting
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .
	$(BIN)/sqlfluff lint warehouse/dbt/models warehouse/dbt/tests
	$(BIN)/mos contracts check

format:  ## Auto-format Python
	$(BIN)/ruff check --fix .
	$(BIN)/ruff format .

app:  ## Launch the dashboard (needs `make setup-app`)
	$(BIN)/streamlit run app/streamlit_app.py

clean:  ## Remove generated data and build artefacts (all regenerable)
	rm -rf data warehouse/dbt/target warehouse/dbt/logs warehouse/dbt/dbt_packages .pytest_cache .ruff_cache

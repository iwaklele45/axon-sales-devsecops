.PHONY: baseline venv test scan verify-deploy up-staging up-monitoring down operate-check

PYTHON := $(shell command -v python3.12 || command -v python3)
VENV_BIN := .venv/bin

baseline:
	./scripts/record_baseline.sh

venv:
	$(PYTHON) -m venv .venv
	$(VENV_BIN)/pip install --upgrade pip
	$(VENV_BIN)/pip install -r requirements.txt -r requirements-dev.txt

test:
	mkdir -p reports/test
	$(VENV_BIN)/pytest --junitxml=reports/test/junit.xml

scan:
	mkdir -p reports/sast reports/sca sbom
	$(VENV_BIN)/ruff check app tests scripts
	$(VENV_BIN)/bandit -c pyproject.toml -r app -f json -o reports/sast/bandit.json
	$(VENV_BIN)/pip-audit -r requirements.txt --format json --output reports/sca/pip-audit.json || true
	$(VENV_BIN)/cyclonedx-py requirements requirements.txt --of JSON -o sbom/sbom.cdx.json
	$(VENV_BIN)/python scripts/evaluate_gate.py --env staging

verify-deploy:
	$(VENV_BIN)/python scripts/verify_deploy_policy.py

up-staging:
	APP_ENV=staging docker-compose up -d --build

up-monitoring:
	APP_ENV=staging docker-compose --profile monitoring up -d --build

down:
	docker-compose --profile monitoring down

operate-check:
	./scripts/operate_check.sh

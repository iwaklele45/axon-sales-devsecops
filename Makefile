.PHONY: env baseline venv test scan gate gate-dev verify-deploy verify-deploy-runtime verify-release up-staging up-monitoring down operate-check evidence

PYTHON := $(shell command -v python3.12 || command -v python3)
VENV_BIN := .venv/bin
ENV ?= staging

baseline:
	./scripts/record_baseline.sh

env:
	./scripts/bootstrap_env.sh

venv:
	$(PYTHON) -m venv .venv
	$(VENV_BIN)/pip install --upgrade pip
	$(VENV_BIN)/pip install -r requirements.txt -r requirements-dev.txt

test:
	mkdir -p reports/test reports/coverage
	$(VENV_BIN)/pytest --junitxml=reports/test/junit.xml \
		--cov=app --cov=scripts \
		--cov-report=xml:reports/coverage/coverage.xml \
		--cov-report=term-missing

scan:
	mkdir -p reports/sast reports/sca reports/lint sbom
	$(VENV_BIN)/ruff check app tests scripts
	printf '{"tool":"ruff","status":"PASS"}\n' > reports/lint/ruff.json
	$(VENV_BIN)/bandit -c pyproject.toml -r app -f json -o reports/sast/bandit.json || true
	$(VENV_BIN)/pip-audit -r requirements.txt --format json --output reports/sca/pip-audit.json || true
	$(VENV_BIN)/cyclonedx-py requirements requirements.txt --of JSON -o sbom/sbom.cdx.json
	$(VENV_BIN)/python scripts/evaluate_gate.py --env $(ENV) --allow-missing

# Strict gate: every declared control must have evidence. Use this locally
# after `make test scan` and in CI; missing evidence fails the gate.
gate:
	$(VENV_BIN)/python scripts/evaluate_gate.py --env $(ENV)

gate-dev:
	$(VENV_BIN)/python scripts/evaluate_gate.py --env $(ENV) --allow-missing

verify-deploy:
	$(VENV_BIN)/python scripts/verify_deploy_policy.py

verify-deploy-runtime:
	CID="$$(docker ps -q --filter label=com.docker.compose.service=api | head -1)"; \
	$(VENV_BIN)/python scripts/verify_deploy_policy.py --container-id "$$CID"

verify-release:
	$(VENV_BIN)/python scripts/verify_release.py --env $(ENV)

up-staging:
	APP_ENV=staging docker compose up -d --build

up-monitoring:
	APP_ENV=staging docker compose --profile monitoring up -d --build

down:
	docker compose --profile monitoring down

operate-check:
	./scripts/operate_check.sh

evidence:
	./scripts/collect_evidence.sh

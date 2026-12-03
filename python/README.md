# Python worker

Job workers for the order-process example, built on `camunda-orchestration-sdk`. **Officially supported, production-ready.**

See the [parent README](../README.md) for the full walkthrough (starting the local cluster, deploying and starting the process instance from Camunda Modeler). This README only covers the Python-specific setup.

Full step-by-step guide: [docs.camunda.io/docs/guides/getting-started-example](https://docs.camunda.io/docs/guides/getting-started-example/) (Python/C# additions pending merge in [camunda/camunda-docs#9403](https://github.com/camunda/camunda-docs/pull/9403); the URL is stable).

## Prerequisites

- Python 3.10+
- pip

## Run

```bash
cd python
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Stop with Ctrl+C.

## Test

```bash
cd python
source .venv/bin/activate
pip install -r requirements-test.txt
pytest
```

`camunda-orchestration-sdk` has no ephemeral-engine test harness yet (unlike java/nodejs's `camunda-process-test`), so `test_workers.py` drives the real REST API — it requires a running local cluster (`c8ctl cluster start`) before you run `pytest`.

## Load the SaaS credentials and run the worker

```bash
# Load the credentials from the file beside main.py.
# Substitute your actual filename if it differs from the class demo filename.
source ./DESD-GP6-env.sh
# Set the REST endpoint used by the Python SDK.
# The SDK adds the /v2 suffix if the endpoint does not already include it.
export CAMUNDA_REST_ADDRESS="${ZEEBE_REST_ADDRESS:?REST address missing}"
# Use the SDK's credential names, taking the values from the ZEEBE_ variables
# if the downloaded file uses those names.
export CAMUNDA_CLIENT_ID="${CAMUNDA_CLIENT_ID:-${ZEEBE_CLIENT_ID:?Client ID missing}}"
export CAMUNDA_CLIENT_SECRET="${CAMUNDA_CLIENT_SECRET:-${ZEEBE_CLIENT_SECRET:?Client secret
missing}}"
# Use OAuth 2.0 to authenticate to the SaaS cluster.
export CAMUNDA_AUTH_STRATEGY=OAUTH
# Start the worker in the terminal where the credentials were loaded.
python main.py
```
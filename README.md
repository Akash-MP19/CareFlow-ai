# CareFlow AI — synthetic-only release

**v0.4.2-synthetic** lets you compare staffing allocations, generate demand forecasts from synthetic examples, and practise anonymous queue workflows. The simulator fits its models from generated data at startup. Use hypothetical inputs only.

## Run locally

Extract the release archive. From its project directory, run:

```sh
docker compose up --build
```

Open http://127.0.0.1:8000 when the health endpoint responds. On Windows with 64-bit Python 3.12, you can instead run `setup_windows.cmd` and then `start_windows.cmd`. For private mode and deployment settings, see [DEPLOYMENT.md](DEPLOYMENT.md).

## Try the staffing comparison

Open **Plan staffing** and click **Compare staffing plans** with the defaults: 25 arrivals per hour for four hours, three registration counters, six doctors, one pharmacy counter, and zero extra staff. The simulated mean wait goes from **70.97 to 12.93 minutes** when one administrative counter moves from registration to pharmacy. Doctors stay fixed. This example uses 24 paired evaluation runs. The measured values describe this synthetic scenario only.

## Release contents

Includes the synthetic simulator, synthetic forecast and metrics APIs, anonymous practice queues, and their tests. Historical forecasting, historical experiment outputs, serialized model weights, and CSV files are omitted. Historical prediction requests return HTTP 503. The historical edition is preserved in earlier repository history.

Run `python -m pytest -q` with the project dependencies installed. To report a problem, include the release version, hypothetical inputs, and expected and observed results.

## License

The [MIT License](LICENSE) covers original CareFlow code. Copyright (c) 2026 Akash MP. CSV files and trained model artifacts are outside its scope.

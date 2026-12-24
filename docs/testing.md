# Automated tests

GitHub Actions runs the test suite on pushes to `main` and pull requests targeting `main`.

The workflow uses Python 3.12, installs the project with `pip install -e .` plus `pytest`, and runs `python -m pytest -v`.

To run the same checks locally on Windows, activate `.venv` and run `python -m pytest -v`.

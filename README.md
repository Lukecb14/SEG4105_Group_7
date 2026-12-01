# SEG4105 Group 7 API

A blank N-Tier Layered REST API built with Python 3.12, FastAPI, and SQLite. It exposes `GET /health` and an example `items` resource (`GET /items`, `POST /items`) to show every layer working.

## Documentation
- [Software Components](docs/COMPONENTS.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Development Methodology](docs/METHODOLOGY.md)

## Running locally
Requires Python 3.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                           # run the tests
uvicorn src.app.main:app --reload
```

The API is then available at http://localhost:8000 (interactive docs at http://localhost:8000/docs).

## Running with Docker
```bash
docker build -t my-application:1.0 .
docker run --rm -p 8080:8000 my-application:1.0
```

Then open http://localhost:8080/health. On Apple Silicon, add `--platform linux/amd64` to `docker build` if the image will be shared with x86 machines.

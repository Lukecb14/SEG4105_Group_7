# Development Methodology
## 1. Software Development Lifecycle (SDLC)
- Framework: Agile Scrum with 2-week sprints. Each sprint starts with sprint planning, where the team selects issues from the backlog, and ends with a review of the merged work and a short retrospective.
- Planning & Tracking: Work items are logged as GitHub Issues and prioritized in Project Boards. Every branch and Pull Request is linked to an issue, and Pull Requests use keywords such as `Closes #3` so the issue closes automatically when the work is merged.
## 2. Version Control & Branching Strategy
- Workflow: GitHub Flow.
- main: Always contains production-ready, tested code. Nobody commits to main directly, and its history is never rewritten or force-pushed.
- feature/* | fix/* | docs/*: Short-lived branches created from main for isolated changes (for example `feature/project-skeleton`, `docs/architecture-and-methodology`, `feature/dockerize`). They are merged into main through a Pull Request and then deleted.
- Commit Convention: Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`). Each commit holds one logical change and uses a short, imperative description.
## 3. Code Review & Definition of Done (DoD)
1. Code compiles/runs locally without errors or regressions.
2. Unit and integration tests pass.
3. Relevant documentation (README and /docs) is updated.
4. Changes are submitted via Pull Request and reviewed prior to merging into main.
## 4. Testing & Quality Assurance Strategy
- Unit Testing: pytest is the testing framework. Service layer tests in `tests/test_item_service.py` check the business rules against a temporary SQLite database. The coverage target is at least 80% line coverage of `src/`, measured with `pytest --cov=src`.
- Integration / System Testing: `tests/test_api.py` uses FastAPI's `TestClient` to send real HTTP requests through every layer (controller, service, repository, SQLite) and checks status codes and response bodies. As a system test, the team builds the Docker image, runs the container with `docker run -p 8080:8000`, and confirms that `http://localhost:8080/health` returns `{"status": "ok"}` before a release is pushed to Docker Hub.

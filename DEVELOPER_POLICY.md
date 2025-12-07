# Developer Policy & Guidelines

This document outlines the standards, workflows, and best practices for contributing to the Telcom AI Server project. All developers are expected to follow these guidelines to ensure code quality, maintainability, and system stability.

## 1. Code Style & Standards

### Python (Backend)

- **Formatting**: Use [Black](https://github.com/psf/black) for code formatting.
- **Linting**: Follow [PEP 8](https://peps.python.org/pep-0008/) guidelines. Use `flake8` or `ruff` to catch errors.
- **Type Hinting**: All function signatures must be type-hinted (Python 3.10+ style).

  ```python
  def get_user(user_id: int) -> User | None:
      ...
  ```

- **Docstrings**: All modules, classes, and public functions must have docstrings (Google style preferred).

### JavaScript/HTML/CSS (Frontend)

- **Modern JS**: Use ES6+ features (const/let, arrow functions, async/await). Avoid jQuery unless modifying legacy code.
- **CSS**: Use external CSS files or utility classes. Avoid inline styles (`style="..."`) except for dynamic values (e.g., progress bars).
- **Formatting**: Use [Prettier](https://prettier.io/) for consistent formatting.

## 2. Git Workflow

- **Branching**:
  - `main`: Production-ready code.
  - `dev` or `develop`: Staging/Integration branch.
  - Feature branches: `feature/your-feature-name`
  - Fix branches: `fix/bug-description`
- **Commits**:
  - Use conventional commits format: `type(scope): description`
    - `feat(auth): add login rate limiting`
    - `fix(ui): resolve chart rendering issue`
  - keep commits atomic (one logical change per commit).
- **Pull Requests**:
  - All changes must go through a PR.
  - PRs require at least one code review approval.
  - CI checks (tests, linting) must pass before merging.

## 3. Testing & Verification

- **Unit Tests**: New feature logic must include unit tests (`pytest`).
- **UI Verification**:
  - Verify UI changes across different screen sizes.
  - Check for console errors in the browser developer tools.
- **Integration Tests**: Critical flows (e.g., login, AI chat) should have integration tests.

## 4. Documentation

- **Code Comments**: Explain *why* complex logic exists, not just *what* it does.
- **README**: Update the `README.md` if you add new environment variables or setup steps.
- **API Docs**: FastAPI generates docs/redoc automatically. Ensure Pydantic models have `description` fields to populate these docs.

## 5. UI/UX Guidelines

- **Aesthetics**: Maintain the "Premium/Modern" look (dark mode, glassmorphism, vibrant colors).
- **Responsiveness**: Ensure layouts work on desktop and mobile. Use Flexbox/Grid.
- **Feedback**: key actions (clicks, submissions) must provide user feedback (e.g., loading spinners, toasts, success messages).
- **Accessibility**: Use semantic HTML tags and `aria` attributes where appropriate.

## 6. AI & Agent Development

- **Prompts**: Store long prompts in dedicated files/modules (`services/server/agent/`), not inline in logic code.
- **Safety**: Always validate AI-generated output before acting on it (especially for write operations).
- **Logging**: diverse LLM interaction logs for debugging and future training data.

---

*Policy last updated: December 2025*

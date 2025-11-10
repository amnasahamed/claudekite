# Contributing to ClaudeKite

Thank you for your interest in contributing to ClaudeKite! This document provides guidelines and instructions for contributing.

## Code of Conduct

Be respectful, inclusive, and professional in all interactions.

## How to Contribute

### Reporting Bugs

1. Check if the bug has already been reported in [Issues](https://github.com/yourusername/claudekite/issues)
2. If not, create a new issue with:
   - Clear title and description
   - Steps to reproduce
   - Expected vs actual behavior
   - System information (OS, Python version, etc.)
   - Relevant logs or screenshots

### Suggesting Features

1. Check existing feature requests in Issues
2. Create a new issue with:
   - Clear description of the feature
   - Use case and benefits
   - Possible implementation approach

### Pull Requests

1. **Fork the repository**
   ```bash
   git clone https://github.com/yourusername/claudekite.git
   cd claudekite
   ```

2. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

3. **Set up development environment**
   ```bash
   poetry install
   ```

4. **Make your changes**
   - Write clean, readable code
   - Follow PEP 8 style guidelines
   - Add type hints
   - Write docstrings
   - Add tests for new functionality

5. **Run tests and linting**
   ```bash
   # Format code
   poetry run black .
   poetry run isort .

   # Lint
   poetry run ruff check .
   poetry run mypy claudekite

   # Test
   poetry run pytest
   ```

6. **Commit your changes**
   ```bash
   git add .
   git commit -m "feat: Add your feature description"
   ```

   Use conventional commit messages:
   - `feat:` - New feature
   - `fix:` - Bug fix
   - `docs:` - Documentation changes
   - `test:` - Test changes
   - `refactor:` - Code refactoring
   - `chore:` - Maintenance tasks

7. **Push and create PR**
   ```bash
   git push origin feature/your-feature-name
   ```

   Then create a Pull Request on GitHub.

## Development Guidelines

### Code Style

- Follow PEP 8
- Use Black for formatting (line length: 100)
- Use type hints
- Write comprehensive docstrings
- Keep functions focused and small

### Testing

- Write tests for all new functionality
- Maintain test coverage > 90%
- Use pytest fixtures for common test data
- Mock external services (Zerodha API)

### Documentation

- Update README.md for user-facing changes
- Add docstrings to all public functions
- Update API documentation for endpoint changes
- Add examples for new features

### Commit Messages

Use conventional commits:
```
type(scope): subject

body

footer
```

Example:
```
feat(agents): Add trailing stop loss to Risk Agent

Implement trailing stop loss functionality that automatically
adjusts stop loss levels as price moves favorably.

Closes #123
```

## Project Structure

```
claudekite/
├── claudekite/          # Main package
│   ├── agents/         # 4 specialized agents
│   ├── api/            # FastAPI server
│   ├── core/           # Core utilities
│   ├── models/         # Database models
│   ├── services/       # Services (scheduler, kite client)
│   └── ui/             # User interfaces
├── config/             # Configuration files
├── tests/              # Test suite
├── docs/               # Documentation
└── scripts/            # Utility scripts
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=claudekite --cov-report=html

# Run specific test file
pytest tests/test_trading_execution.py

# Run with verbose output
pytest -v
```

## Questions?

Feel free to:
- Open an issue for questions
- Start a discussion in GitHub Discussions
- Reach out to maintainers

Thank you for contributing to ClaudeKite! 🚀

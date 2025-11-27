# Contributing

Thank you for your interest in contributing to this project!

## How to Contribute

1. Fork this repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Development Setup

```bash
# Clone your fork
git clone https://github.com/YOUR_USERNAME/di-autoscale-test.git
cd di-autoscale-test

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
# Edit .env with your Azure credentials
```

## Code Style

- Follow PEP 8 guidelines
- Use type hints where appropriate
- Add docstrings to functions and classes
- Keep comments in English

## Testing

Before submitting a PR, ensure:

1. The code runs without errors
2. Any new features are documented
3. Existing functionality is not broken

## Reporting Issues

When reporting issues, please include:

- Python version
- OS information
- Steps to reproduce
- Expected vs actual behavior
- Relevant error messages

## Questions?

Feel free to open an issue for any questions or suggestions.

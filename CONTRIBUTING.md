# Contributing to Whisper Song Translation Workflow

Thank you for your interest in contributing to this project! We welcome contributions from the community.

## How to Contribute

### Reporting Issues

1. Check if the issue already exists in the [Issues](https://github.com/yourusername/whisper_song_translation_workflow/issues) section
2. If not, create a new issue with:
   - Clear description of the problem
   - Steps to reproduce
   - Expected behavior
   - Actual behavior
   - System information (OS, Python version, ffmpeg version)

### Suggesting Features

1. Open a new issue with the "enhancement" label
2. Describe the feature and its use case
3. Explain why this would be valuable to users

### Submitting Code

1. Fork the repository
2. Create a new branch for your feature/fix:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. Make your changes following our coding standards
4. Test your changes thoroughly
5. Commit with descriptive messages:
   ```bash
   git commit -m "feat(module): add new feature description"
   ```
6. Push to your fork and submit a pull request

## Development Setup

1. Clone your fork:
   ```bash
   git clone https://github.com/yourusername/whisper_song_translation_workflow.git
   cd whisper_song_translation_workflow
   ```

2. Create virtual environment:
   ```bash
   python3.11 -m venv venv
   source venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt  # If available
   ```

4. Install ffmpeg:
   ```bash
   brew install ffmpeg  # macOS
   ```

## Coding Standards

- Follow PEP 8 for Python code
- Use type hints where appropriate
- Add docstrings to functions and classes
- Keep functions focused and small
- Write clear, self-documenting code

## Testing

Before submitting:
1. Test with different audio formats
2. Verify macOS AVFoundation capture works
3. Check all output formats are generated correctly
4. Ensure metadata JSON is valid

## Pull Request Guidelines

Your PR should:
- Have a clear title and description
- Reference any related issues
- Pass all existing tests
- Include new tests for new features
- Update documentation if needed
- Be based on the latest main branch

## Code of Conduct

- Be respectful and inclusive
- Welcome newcomers and help them get started
- Focus on constructive criticism
- Respect differing opinions and experiences

## Questions?

Feel free to open an issue for any questions about contributing.

## Legal

By contributing, you agree that your contributions will be licensed under the MIT License.
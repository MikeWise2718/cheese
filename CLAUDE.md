# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Python image processing utility that extracts text from PNG images using OCR (Optical Character Recognition). The application specifically looks for images containing "Cheesecake #[number]" followed by a name/phrase, then copies the images to organized output directories with standardized filenames.

## Architecture

- **main.py**: Single-file application containing the core logic
- **source_images/**: Directory containing input PNG files with random names
- **output_images/**: Directory where processed images are copied with organized filenames
  - Creates timestamped subdirectories (YYYY-MM-DD_HH-MM-SS format)
  - Files are renamed to format: `{number}_{name-phrase}.png`

## Dependencies

The project uses uv for dependency management with these key libraries:
- **Pillow (PIL)**: Image processing and loading
- **pytesseract**: OCR text extraction from images
- **Python 3.13+**: Required minimum version

## Common Commands

```bash
# Install dependencies
uv sync

# Run the image processing script
python main.py
# or
uv run python main.py

# Check Python version
python --version
```

## Text Processing Logic

The application uses regex pattern matching to extract:
1. **Number**: From "Cheesecake #123" format
2. **Name phrase**: Text following the number (cleaned for filename safety)

Pattern: `r"Cheesecake\s*#\s*(\d+)\s*[\r\n]+([^\r\n]+)"`

## File Organization

- Input files can have any name but must be PNG format
- Output files follow naming convention: `{number}_{sanitized_name}.png`
- Each run creates a new timestamped output directory
- Failed OCR extractions are skipped with console logging
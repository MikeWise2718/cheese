# Cheesecake Image OCR Processor

A Python utility that extracts text from stylized PNG images containing "Cheesecake #[number]" followed by a character name, then organizes the images with standardized filenames.

## Original Specification

This tool processes images that contain:
- The text "Cheesecake" (with various spelling variations)
- A number symbol (#) followed by a 3-digit number
- A character name on the following line

The images are copied to organized output directories with filenames in the format: `{number}_{name}.png`

## Features

- **Multi-Engine OCR**: Supports both Tesseract and EasyOCR engines
- **Flexible Pattern Recognition**: Handles common OCR misreadings of the # symbol (8, €, ;, :, S, 5, B, &)
- **Fuzzy Name Matching**: Intelligent matching against a database of common character names
- **Image Preprocessing**: Automatic grayscale conversion and scaling for better OCR accuracy
- **Comprehensive Logging**: Detailed OCR analysis logs for troubleshooting
- **Colored Console Output**: Easy-to-read status messages with color coding
- **Statistics Reporting**: Processing time, success rates, and file counts
- **Configurable Parameters**: Extensive command-line options for fine-tuning

## Requirements

- Python 3.13+
- UV package manager (recommended) or pip

## Installation

### Using UV (Recommended)

```bash
# Clone or download the project
cd cheese

# Install dependencies
uv sync

# Run the application
uv run python main.py
```

### Using pip

```bash
# Install dependencies manually
pip install pillow pytesseract colorama easyocr opencv-python numpy

# Run the application
python main.py
```

## Dependencies

- **Pillow (PIL)**: Image processing and loading
- **pytesseract**: Tesseract OCR integration
- **colorama**: Colored console output
- **easyocr**: Alternative OCR engine with deep learning
- **opencv-python**: Image preprocessing for EasyOCR
- **numpy**: Array operations for image processing

## Usage

### Basic Usage

```bash
# Process images in the default source_images_sample directory
python main.py

# or with UV
uv run python main.py
```

### Advanced Usage

```bash
# Custom source directory
python main.py --source my_images

# Use EasyOCR engine for better stylized text recognition
python main.py --ocr-engine easyocr

# Try both OCR engines for maximum accuracy
python main.py --ocr-engine both

# Scale images 3x for better OCR (useful for small text)
python main.py --scale 3

# Custom output directory
python main.py --output my_output

# Quiet mode (suppress verbose output)
python main.py --quiet

# Disable fuzzy name matching
python main.py --no-fuzzy
```

### EasyOCR Tuning

```bash
# Fine-tune EasyOCR parameters for better accuracy
python main.py --ocr-engine easyocr --easy-confidence 0.2 --easy-paragraph

# Use GPU acceleration (if available)
python main.py --ocr-engine easyocr --easy-gpu
```

## Command-Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--source`, `-s` | Source directory containing PNG files | `source_images_sample` |
| `--output`, `-o` | Output directory | `output_images/YYYY-MM-DD_HH-MM-SS` |
| `--ocr-engine` | OCR engine: `tesseract`, `easyocr`, or `both` | `tesseract` |
| `--scale` | Image scaling factor (1-5) | `2` |
| `--psm` | Tesseract PSM mode (3,4,6,8,11,13) | Try multiple |
| `--pattern`, `-p` | Custom regex pattern | Default permissive |
| `--quiet`, `-q` | Suppress verbose output | Verbose enabled |
| `--no-preprocess` | Skip image preprocessing | Preprocessing enabled |
| `--fuzzy-threshold` | Name fuzzy matching threshold (0.0-1.0) | `0.6` |
| `--no-fuzzy` | Disable fuzzy name matching | Fuzzy enabled |
| `--easy-confidence` | EasyOCR minimum confidence | `0.1` |
| `--easy-paragraph` | EasyOCR paragraph mode | Single line |
| `--easy-gpu` | Force EasyOCR GPU mode | CPU mode |

## Directory Structure

```
cheese/
├── main.py                    # Main application
├── pyproject.toml            # Project dependencies (UV)
├── CLAUDE.md                 # Development instructions
├── README.md                 # This file
├── source_images_sample/     # Input PNG files (create this directory)
└── output_images/            # Generated output directories
    └── 2024-01-15_14-30-45/  # Timestamped output folder
        ├── 001_Alice.png     # Processed images
        ├── 123_Morgan.png
        ├── ocr_analysis.log  # Detailed OCR log
        └── ...
```

## Name Database

The application includes fuzzy matching against a curated database of common character names:

- **Core Names**: Anne, Jane, Angie, Morgan, Vic, Victoria, Irina, Momo, Invisible, Tanned, Angela, Jill, Sayo-angie, Tanned-Angie
- **Extended Database**: Alice, Anna, Aria, Aoi, Akira, Amy, Bell, Bronya, Chloe, Diana, Emma, Eva, and many more
- **Special Mappings**: Handles common OCR errors (e.g., "Mono" → "Momo")

## OCR Engines

### Tesseract
- Default engine, good for clean text
- Multiple PSM (Page Segmentation Mode) attempts
- Highly configurable via command-line options

### EasyOCR
- Better for stylized or artistic text
- Deep learning-based recognition
- GPU acceleration support
- Tunable confidence and text detection parameters

## Pattern Recognition

The application uses flexible regex patterns to handle common OCR errors:

- **Cheesecake variations**: Handles various spellings and partial recognition
- **Symbol flexibility**: Recognizes # as 8, €, ;, :, S, 5, B, & and other common misreadings
- **Two-pass strategy**: First extracts the number, then attempts to find the associated name

## Troubleshooting

### Common Issues

1. **"EasyOCR not available"**
   - Run `uv sync` to install all dependencies
   - Or use `--ocr-engine tesseract` to use Tesseract only

2. **Poor OCR accuracy**
   - Try `--ocr-engine both` to use multiple engines
   - Increase scaling with `--scale 3` or `--scale 4`
   - Use EasyOCR with `--easy-paragraph` for multi-line text

3. **GPU errors with EasyOCR**
   - Remove `--easy-gpu` flag to use CPU mode (more stable)
   - Ensure CUDA is properly installed if using GPU

4. **Names not being matched correctly**
   - Check the OCR analysis log in the output directory
   - Adjust `--fuzzy-threshold` (lower = more permissive)
   - Use `--no-fuzzy` to see raw OCR results

### Log Analysis

Each run generates an `ocr_analysis.log` file containing:
- Raw OCR text for each engine and configuration
- Pattern matching attempts and results
- Fuzzy matching decisions
- Processing success/failure reasons

## Examples

### Process a custom directory with EasyOCR
```bash
python main.py --source my_cheesecake_images --ocr-engine easyocr --scale 3
```

### Maximum accuracy mode (try everything)
```bash
python main.py --ocr-engine both --scale 4 --easy-paragraph --easy-confidence 0.05
```

### Debug mode (see all OCR attempts)
```bash
python main.py --scale 2
# Then check output_images/[timestamp]/ocr_analysis.log
```

## Development

This project uses UV for dependency management. The `CLAUDE.md` file contains additional development instructions for AI assistants.

### Running Tests

Currently no automated tests are included. Test by running on sample images and verifying output.

### Adding New Names

Names can be added to the `COMMON_NAMES` list in `main.py` or through the `NAME_MAPPINGS` dictionary for special cases.
import argparse
import os
import re
import shutil
import time
from datetime import datetime
from pathlib import Path

from PIL import Image
import pytesseract
from colorama import Fore, Back, Style, init
import numpy as np
from difflib import get_close_matches

# Try to import EasyOCR, gracefully handle if not available
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

# Common character names for fuzzy matching
COMMON_NAMES = [
    # User-provided examples
    'Anne', 'Jane', 'Angie', 'Morgan', 'Vic', 'Victoria', 'Irina', 'Momo',
    # Additional user-requested names
    'Invisible', 'Tanned', 'Angela', 'Jill', 'Sayo-angie', 'Tanned-Angie', 'Sasha', 'Zelda', 'April', 'Charlie', 'Goombella', 'Power',
    # Additional common gaming/anime character names
    'Alice', 'Anna', 'Aria', 'Aoi', 'Akira', 'Amy', 'Bell', 'Bronya', 'Chloe',
    'Diana', 'Emma', 'Eva', 'Faye', 'Grace', 'Hana', 'Iris', 'Jade', 'Kira',
    'Lana', 'Lisa', 'Luna', 'Maya', 'Nina', 'Nora', 'Olga', 'Penny', 'Quinn',
    'Rosa', 'Ruby', 'Sara', 'Tina', 'Uma', 'Vera', 'Zoe', 'Eliza', 'Mika',
    'Yuki', 'Rei', 'Saki', 'Rin', 'Kai', 'Leo', 'Max', 'Rex', 'Sam', 'Tom'
]

# Special mappings for common OCR errors
NAME_MAPPINGS = {
    'mono': 'Momo',
    'momo': 'Momo', 
    'MONO': 'Momo',
    'MOMO': 'Momo',
    'MOno': 'Momo',
    'MoMo': 'Momo',
    'moMo': 'Momo',
    'mOmo': 'Momo',
}

# Hardcoded file mappings for files that OCR cannot handle
FILE_MAPPINGS = {
    'P-Yt1-xm.png': '375_power.png',
    'wyesUll-.png': '430_zoe.png',
    # Add more mappings here as needed
}

def fuzzy_match_name(detected_name, similarity_threshold=0.6):
    """Find the best matching common name using fuzzy matching"""
    if not detected_name or len(detected_name) < 2:
        return detected_name
    
    # Clean up the detected name first
    cleaned_name = re.sub(r'[^a-zA-Z0-9\s]', '', detected_name).strip()
    
    # Check special mappings first
    if cleaned_name in NAME_MAPPINGS:
        return NAME_MAPPINGS[cleaned_name]
    
    # Try exact match first (case insensitive) - whole string
    for name in COMMON_NAMES:
        if cleaned_name.lower() == name.lower():
            return name
    
    # Try fuzzy matching on whole string first
    matches = get_close_matches(
        cleaned_name, 
        COMMON_NAMES, 
        n=1, 
        cutoff=similarity_threshold
    )
    
    if matches:
        return matches[0]
    
    # If no whole-string match, try word-by-word fuzzy matching
    words = cleaned_name.split()
    matched_words = []
    
    for word in words:
        if len(word) >= 2:  # Only process words with 2+ characters
            # Check special mappings for this word first
            word_match = NAME_MAPPINGS.get(word)
            
            if not word_match:
                # Try exact match for this word
                for name in COMMON_NAMES:
                    if word.lower() == name.lower():
                        word_match = name
                        break
            
            # If no exact match, try fuzzy
            if not word_match:
                word_matches = get_close_matches(
                    word, 
                    COMMON_NAMES, 
                    n=1, 
                    cutoff=similarity_threshold
                )
                if word_matches:
                    word_match = word_matches[0]
            
            matched_words.append(word_match if word_match else word)
        else:
            matched_words.append(word)  # Keep short words as-is
    
    result = ' '.join(matched_words)
    return result if result != cleaned_name else detected_name

def run_tesseract_ocr(img, config):
    """Run Tesseract OCR on image"""
    return pytesseract.image_to_string(img, config=config)

def run_easyocr_ocr(img, reader=None, width_ths=0.7, height_ths=0.7, paragraph=False, min_confidence=0.1):
    """Run EasyOCR on image with tunable parameters"""
    try:
        if reader is None:
            reader = easyocr.Reader(['en'], verbose=False)
        
        # Convert PIL image to numpy array
        img_array = np.array(img)
        
        # Run OCR with tunable parameters
        results = reader.readtext(
            img_array,
            width_ths=width_ths,      # Text box width threshold
            height_ths=height_ths,    # Text box height threshold  
            paragraph=paragraph       # Group text into paragraphs
        )
        
        # Combine all detected text above confidence threshold
        text_parts = []
        for result in results:
            # Handle different result formats
            if len(result) >= 3:
                bbox, text, confidence = result[0], result[1], result[2]
                if confidence > min_confidence:
                    text_parts.append(text)
            elif len(result) == 2:
                # Sometimes EasyOCR returns only (bbox, text)
                bbox, text = result[0], result[1]
                text_parts.append(text)
            else:
                # Unknown format, skip
                continue
        
        return '\n'.join(text_parts)
    
    except Exception as e:
        # EasyOCR failed - return error message so processing can continue
        return f"EasyOCR Error: {str(e)}"

def clean_ocr_digits(text):
    """Clean common OCR misreadings of digits"""
    # Common digit misreadings:
    # 9 → g, q, y
    # 6 → @, b, G
    # 0 → O, o, Q
    # 1 → l, I, i, |
    # 8 → B, S
    # 5 → S
    digit_replacements = {
        'g': '9', 'q': '9', 'y': '9',
        '@': '6', 'b': '6', 'G': '6',
        'O': '0', 'o': '0', 'Q': '0',
        'l': '1', 'I': '1', 'i': '1', '|': '1',
        'B': '8', 'S': '5'  # or could be 8
    }
    
    cleaned = text
    for wrong, right in digit_replacements.items():
        cleaned = cleaned.replace(wrong, right)
    return cleaned

def try_ocr_engines(img, args, log, filename, pattern, easyocr_reader=None):
    """Try OCR engines based on configuration and return best result"""
    try:
        # Flexible pattern that accounts for # symbol misreadings
        # Common misreadings: # → 8, €, ;, :, S, 5, B, &, etc.
        # Also handles cases where # is entirely missing (like 829@ for #296)
        # Now supports 3-4 digit numbers
        number_pattern = re.compile(r"[#8€;:S5B&]?\s*(\d{3,4})", re.IGNORECASE)
        found_number = None
        found_name = None
        best_ocr_text = ""
        
        # Define engines to try
        engines_to_try = []
        if args.ocr_engine == 'tesseract':
            engines_to_try = ['tesseract']
        elif args.ocr_engine == 'easyocr':
            engines_to_try = ['easyocr']
        elif args.ocr_engine == 'both':
            engines_to_try = ['tesseract', 'easyocr']
        
        for engine in engines_to_try:
            log.write(f"--- Trying {engine.upper()} OCR ---\n")
            
            if engine == 'tesseract':
                # Try different PSM modes for Tesseract
                psm_modes = [args.psm] if args.psm else [11, 3, 6, 4, 8, 13]
                
                for psm in psm_modes:
                    config = f'--oem {args.oem} --psm {psm}'
                    ocr_text = run_tesseract_ocr(img, config)
                    log.write(f"Tesseract (psm {psm}): {repr(ocr_text)}\n")
                
                    # Clean OCR text for better digit recognition
                    cleaned_text = clean_ocr_digits(ocr_text)
                    log.write(f"Cleaned text: {repr(cleaned_text)}\n")
                    
                    # Check for full pattern match (on both original and cleaned text)
                    for text_to_check in [ocr_text, cleaned_text]:
                        match = pattern.search(text_to_check)
                        if match:
                            matched_number = clean_ocr_digits(match.group(1))
                            # Extract only the first line of the name part (if it exists)
                            name_part = match.group(2)
                            if name_part:
                                name_part = name_part.strip()
                                if '\n' in name_part:
                                    name_part = name_part.split('\n')[0].strip()
                            else:
                                name_part = ""
                            log.write(f"SUCCESS: Full pattern matched with Tesseract psm {psm}!\n")
                            return matched_number, name_part, ocr_text
                    
                    # Check for number only (in both original and cleaned text)
                    for text_to_check in [ocr_text, cleaned_text]:
                        number_match = number_pattern.search(text_to_check)
                        if number_match and not found_number:
                            potential_number = number_match.group(1)
                            # Clean the number itself in case it has misread digits
                            potential_number = clean_ocr_digits(potential_number)
                            # Validate it's actually 3-4 digits
                            if re.match(r'^\d{3,4}$', potential_number):
                                found_number = potential_number
                                best_ocr_text = ocr_text
                                log.write(f"Found number #{found_number} with Tesseract psm {psm}\n")
                                break
                    
                    # Try to extract name if we found a number
                    if found_number:
                        found_name = extract_name_after_number(ocr_text, found_number, log, args)
                    
                        if found_name:
                            log.write(f"SUCCESS: Number + name found with Tesseract!\n")
                            return found_number, found_name, ocr_text
                    
                    # Keep track of OCR attempts even if no number found
                    if not found_number and not best_ocr_text:
                        best_ocr_text = ocr_text
        
            elif engine == 'easyocr' and easyocr_reader:
                ocr_text = run_easyocr_ocr(
                    img, easyocr_reader, 
                    width_ths=args.easy_width_ths,
                    height_ths=args.easy_height_ths,
                    paragraph=args.easy_paragraph,
                    min_confidence=args.easy_confidence
                )
                log.write(f"EasyOCR (w:{args.easy_width_ths}, h:{args.easy_height_ths}, para:{args.easy_paragraph}, conf:{args.easy_confidence}): {repr(ocr_text)}\n")
            
                # Clean OCR text for better digit recognition
                cleaned_text = clean_ocr_digits(ocr_text)
                log.write(f"Cleaned text: {repr(cleaned_text)}\n")
                
                # Check for full pattern match (on both original and cleaned text)
                for text_to_check in [ocr_text, cleaned_text]:
                    match = pattern.search(text_to_check)
                    if match:
                        matched_number = clean_ocr_digits(match.group(1))
                        # Extract only the first line of the name part (if it exists)
                        name_part = match.group(2)
                        if name_part:
                            name_part = name_part.strip()
                            if '\n' in name_part:
                                name_part = name_part.split('\n')[0].strip()
                        else:
                            name_part = ""
                        log.write(f"SUCCESS: Full pattern matched with EasyOCR!\n")
                        return matched_number, name_part, ocr_text
                
                # Check for number only (in both original and cleaned text)
                for text_to_check in [ocr_text, cleaned_text]:
                    number_match = number_pattern.search(text_to_check)
                    if number_match:
                        temp_number = number_match.group(1)
                        # Clean the number itself
                        temp_number = clean_ocr_digits(temp_number)
                        # Validate it's actually 3-4 digits
                        if re.match(r'^\d{3,4}$', temp_number):
                            temp_name = extract_name_after_number(ocr_text, temp_number, log, args)
                            break
                    else:
                        temp_number = None
                        temp_name = None
                
                    if temp_name or not found_number:
                        found_number = temp_number
                        found_name = temp_name
                        best_ocr_text = ocr_text
                        log.write(f"Found number #{found_number} with EasyOCR\n")
                    
                        if found_name:
                            log.write(f"SUCCESS: Number + name found with EasyOCR!\n")
                            return found_number, found_name, ocr_text
            
                # Keep track of EasyOCR text even if no match
                if not found_number and not best_ocr_text:
                    best_ocr_text = ocr_text
    
        # Return best partial result if we found at least a number
        if found_number:
            log.write(f"PARTIAL SUCCESS: Found number #{found_number}" + (f" and name '{found_name}'" if found_name else " (no name)") + "\n")
            return found_number, found_name or "", best_ocr_text
        
        # No results found
        log.write("NO SUCCESS: No number found in any OCR attempt\n")
        return None, None, best_ocr_text or ""
    
    except Exception as e:
        # Critical error in OCR processing
        log.write(f"CRITICAL ERROR in OCR processing: {str(e)}\n")
        return None, None, f"Error: {str(e)}"

def extract_name_after_number(ocr_text, number, log, args=None):
    """Extract name after the number from OCR text with optional fuzzy matching"""
    # Try different symbol variations to find the number
    symbols_to_try = ['#', '8', '€', ';', ':', 'S', '5', 'B', '&']
    
    after_number = ""
    for symbol in symbols_to_try:
        pattern_with_symbol = f"{symbol}{number}"
        if pattern_with_symbol in ocr_text:
            after_number = ocr_text.split(pattern_with_symbol)[-1]
            log.write(f"Found number using symbol '{symbol}': {symbol}{number}\n")
            break
    
    if not after_number:
        # Fallback: look for just the number
        if number in ocr_text:
            after_number = ocr_text.split(number)[-1]
            log.write(f"Found number without symbol: {number}\n")
    
    if after_number:
        lines = after_number.strip().split('\n')
        if lines and lines[0].strip():
            potential_name = lines[0].strip()
            potential_name = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', potential_name)
            if potential_name and len(potential_name) > 1:
                log.write(f"Raw extracted name: {potential_name}\n")
                
                # Apply fuzzy matching if enabled
                if args and not args.no_fuzzy:
                    log.write(f"Applying fuzzy matching to: '{potential_name}'\n")
                    fuzzy_name = fuzzy_match_name(potential_name, args.fuzzy_threshold)
                    if fuzzy_name != potential_name:
                        log.write(f"Fuzzy matched '{potential_name}' -> '{fuzzy_name}'\n")
                        return fuzzy_name
                    else:
                        log.write(f"No fuzzy match found for '{potential_name}'\n")
                
                return potential_name
    return None

def main():
    # Initialize colorama for Windows compatibility
    init(autoreset=True)
    
    parser = argparse.ArgumentParser(
        description='OCR-based image processing for Cheesecake images',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  python main.py                           # Use defaults
  python main.py --source my_images        # Custom source directory
  python main.py --scale 3                 # Scale images 3x for better OCR
  python main.py --psm 8                   # Try single PSM mode only
  python main.py --pattern "Cake.*#.*(\\d+)" # Custom regex pattern
  python main.py --no-preprocess           # Skip image preprocessing
        ''')
    
    parser.add_argument('--source', '-s', default='source_images_sample',
                       help='Source directory containing PNG files (default: source_images_sample)')
    parser.add_argument('--output', '-o', 
                       help='Output directory (default: output_images/timestamp)')
    parser.add_argument('--pattern', '-p',
                       help='Custom regex pattern (must have 2 capture groups: number and name)')
    parser.add_argument('--scale', type=int, default=2, choices=range(1, 6),
                       help='Image scaling factor for OCR (1-5, default: 2)')
    parser.add_argument('--psm', type=int, choices=[3, 4, 6, 8, 11, 13],
                       help='Single PSM mode to use (default: try multiple)')
    parser.add_argument('--no-preprocess', action='store_true',
                       help='Skip image preprocessing (grayscale, scaling)')
    parser.add_argument('--oem', type=int, default=3, choices=[0, 1, 2, 3],
                       help='OCR Engine Mode (0-3, default: 3)')
    parser.add_argument('--quiet', '-q', action='store_true',
                       help='Suppress verbose output (default is verbose)')
    parser.add_argument('--ocr-engine', choices=['tesseract', 'easyocr', 'both'], default='tesseract',
                       help='OCR engine to use: tesseract, easyocr, or both (default: tesseract)')
    parser.add_argument('--easy-width-ths', type=float, default=0.7,
                       help='EasyOCR text width threshold (0.0-1.0, default: 0.7)')
    parser.add_argument('--easy-height-ths', type=float, default=0.7,
                       help='EasyOCR text height threshold (0.0-1.0, default: 0.7)')
    parser.add_argument('--easy-paragraph', action='store_true',
                       help='EasyOCR paragraph mode - better for multi-line text')
    parser.add_argument('--easy-confidence', type=float, default=0.1,
                       help='EasyOCR minimum confidence threshold (0.0-1.0, default: 0.1)')
    parser.add_argument('--easy-gpu', action='store_true',
                       help='Force EasyOCR to use GPU (default: CPU only for stability)')
    parser.add_argument('--fuzzy-threshold', type=float, default=0.6,
                       help='Name fuzzy matching threshold (0.0-1.0, default: 0.6)')
    parser.add_argument('--no-fuzzy', action='store_true',
                       help='Disable fuzzy name matching')
    
    args = parser.parse_args()
    
    # Validate OCR engine availability
    if args.ocr_engine in ['easyocr', 'both'] and not EASYOCR_AVAILABLE:
        print(f"{Fore.RED}Error: EasyOCR is not available. Run 'uv sync' to install it or use --ocr-engine tesseract")
        return 1
    
    # Setup directories
    SOURCE_DIR = args.source
    DATE_TIME = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    OUTPUT_DIR = args.output if args.output else os.path.join('output_images', DATE_TIME)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Setup pattern
    if args.pattern:
        try:
            pattern = re.compile(args.pattern, re.IGNORECASE)
            print(f"Using custom pattern: {args.pattern}")
        except re.error as e:
            print(f"Error in custom pattern: {e}")
            return 1
    else:
        # Default permissive pattern - very flexible for "Cheesecake" spelling
        # The word "Cheesecake" can be heavily misspelled - we just look for something starting with C/Ch
        # Focus is on finding the 3-4 digit number and the name that follows (name is optional)
        # Accepts both newlines AND spaces between number and name
        pattern = re.compile(r"\w*\s*[#8€;:S5B&]?\s*([0-9gq@boOQlIi|]{3,4})(?:\s+(.+))?", re.IGNORECASE | re.DOTALL)

    # Display run parameters
    print(f"{Fore.CYAN}{Style.BRIGHT}OCR Image Processing - Parameters:{Style.RESET_ALL}")
    print(f"{Fore.CYAN}Source directory: {Fore.WHITE}{SOURCE_DIR}")
    print(f"{Fore.CYAN}Output directory: {Fore.WHITE}{OUTPUT_DIR}")
    print(f"{Fore.CYAN}Image scaling: {Fore.WHITE}{args.scale}x")
    print(f"{Fore.CYAN}PSM mode: {Fore.WHITE}{'single (' + str(args.psm) + ')' if args.psm else 'multiple (6,3,4,8,11,13)'}")
    print(f"{Fore.CYAN}OEM mode: {Fore.WHITE}{args.oem}")
    print(f"{Fore.CYAN}Preprocessing: {Fore.WHITE}{'disabled' if args.no_preprocess else 'enabled'}")
    print(f"{Fore.CYAN}Pattern: {Fore.WHITE}{args.pattern if args.pattern else 'default permissive'}")
    print(f"{Fore.CYAN}Verbose output: {Fore.WHITE}{'disabled' if args.quiet else 'enabled'}")
    print(f"{Fore.CYAN}OCR engine: {Fore.WHITE}{args.ocr_engine}")
    print(f"{Fore.CYAN}Fuzzy matching: {Fore.WHITE}{'disabled' if args.no_fuzzy else f'enabled (threshold: {args.fuzzy_threshold})'}")
    print()

    # Statistics tracking
    start_time = time.time()
    copied_count = 0
    skipped_count = 0
    error_count = 0
    total_files = 0

    # Create log file
    log_file = os.path.join(OUTPUT_DIR, 'ocr_analysis.log')
    log = open(log_file, 'w', encoding='utf-8')
    log.write(f"OCR Analysis Log - {datetime.now()}\n")
    log.write(f"Source: {SOURCE_DIR}\n")
    log.write(f"Output: {OUTPUT_DIR}\n")
    log.write(f"Scale: {args.scale}\n")
    log.write(f"PSM: {'single mode ' + str(args.psm) if args.psm else 'multiple modes'}\n")
    log.write(f"OEM: {args.oem}\n")
    log.write(f"Preprocessing: {'disabled' if args.no_preprocess else 'enabled'}\n")
    log.write(f"OCR Engine: {args.ocr_engine}\n")
    if args.ocr_engine in ['easyocr', 'both']:
        log.write(f"EasyOCR Settings: width_ths={args.easy_width_ths}, height_ths={args.easy_height_ths}, paragraph={args.easy_paragraph}, confidence={args.easy_confidence}\n")
    log.write(f"Fuzzy Matching: {'disabled' if args.no_fuzzy else f'enabled (threshold: {args.fuzzy_threshold})'}\n")
    log.write("\n")
    
    # Initialize EasyOCR reader if needed
    easyocr_reader = None
    if args.ocr_engine in ['easyocr', 'both'] and EASYOCR_AVAILABLE:
        try:
            print(f"{Fore.CYAN}Initializing EasyOCR reader...")
            # Force CPU mode for stability unless GPU explicitly requested
            gpu_mode = args.easy_gpu
            easyocr_reader = easyocr.Reader(['en'], gpu=gpu_mode, verbose=False)
            print(f"{Fore.GREEN}EasyOCR reader initialized ({'GPU' if gpu_mode else 'CPU'} mode)!")
        except Exception as e:
            print(f"{Fore.RED}Failed to initialize EasyOCR: {e}")
            print(f"{Fore.YELLOW}Falling back to Tesseract only...")
            if args.ocr_engine == 'easyocr':
                args.ocr_engine = 'tesseract'
            elif args.ocr_engine == 'both':
                args.ocr_engine = 'tesseract'

    for filename in os.listdir(SOURCE_DIR):
        if not filename.lower().endswith('.png'):
            continue
        
        total_files += 1
        file_path = os.path.join(SOURCE_DIR, filename)

        try:
            # Check for hardcoded file mappings first
            if filename in FILE_MAPPINGS:
                new_filename = FILE_MAPPINGS[filename]
                out_file_path = os.path.join(OUTPUT_DIR, new_filename)
                shutil.copy(file_path, out_file_path)
                copied_count += 1
                log.write(f"\n{'='*60}\n")
                log.write(f"FILE: {filename}\n")
                log.write(f"HARDCODED MAPPING: {new_filename}\n")
                log.write(f"FINAL RESULT: SUCCESS - Copied using hardcoded mapping\n")
                if not args.quiet:
                    print(f'{Fore.GREEN}Copied (hardcoded): {Fore.YELLOW}{filename}{Fore.GREEN} -> {new_filename}')
                continue
            
            img = Image.open(file_path)
            
            # Image preprocessing for better OCR
            if not args.no_preprocess:
                # Convert to grayscale and increase contrast
                img = img.convert('L')
                
                # Scale up the image for better OCR
                if args.scale > 1:
                    img = img.resize((img.width * args.scale, img.height * args.scale), Image.LANCZOS)
            
            # Multi-engine OCR strategy
            log.write(f"\n{'='*60}\n")
            log.write(f"FILE: {filename}\n")
            
            # Try OCR engines
            found_number, found_name, best_ocr_text = try_ocr_engines(
                img, args, log, filename, pattern, easyocr_reader
            )
            
            # Create match-like object for compatibility
            if found_number:
                class FakeMatch:
                    def __init__(self, number, name):
                        self.number = number
                        self.name = name
                    def group(self, n):
                        return self.number if n == 1 else (self.name or "")
                
                match = FakeMatch(found_number, found_name)
                ocr_text = best_ocr_text
            else:
                match = None
                ocr_text = best_ocr_text
            if not match:
                skipped_count += 1
                log.write(f"FINAL RESULT: SKIPPED - No pattern match found\n")
                if not args.quiet:
                    print(f'{Fore.RED}Pattern not found in {Fore.YELLOW}{filename}{Fore.RED}, skipping. OCR text: {Fore.WHITE}{repr(ocr_text.strip())}')
                continue

            number = match.group(1)
            # Clean any misread digits in the number
            number = clean_ocr_digits(number)
            name_phrase = match.group(2).strip().replace(' ', '_') if match.group(2) else ""
            
            if name_phrase:
                # Remove unwanted characters from name_phrase (make filename-safe)
                name_phrase = re.sub(r'[^a-zA-Z0-9_-]', '', name_phrase)
                # Truncate to 20 characters if too long
                if len(name_phrase) > 20:
                    name_phrase = name_phrase[:20]
                    log.write(f"Name truncated to 20 chars: {name_phrase}\n")
                new_filename = f'{number}_{name_phrase}.png'
            else:
                # No name found - use original filename
                new_filename = f'{number}_{filename}'
                log.write(f"No name found - using original filename\n")
            
            out_file_path = os.path.join(OUTPUT_DIR, new_filename)
            shutil.copy(file_path, out_file_path)
            copied_count += 1
            log.write(f"FINAL RESULT: SUCCESS - Copied as {new_filename}\n")
            log.write(f"Extracted: Number={number}, Name={name_phrase}\n")
            if not args.quiet:
                print(f'{Fore.GREEN}Copied: {Fore.YELLOW}{filename}{Fore.GREEN} -> {new_filename} {Fore.WHITE}OCR: {repr(best_ocr_text.strip())}')

        except Exception as e:
            error_count += 1
            log.write(f"ERROR: {str(e)}\n")
            print(f'Error processing {filename}: {e}')

    # Close log file
    log.close()

    # Display statistics
    end_time = time.time()
    elapsed_time = end_time - start_time

    print("\n" + "="*50)
    print("PROCESSING COMPLETE")
    print("="*50)
    print(f"Time elapsed: {elapsed_time:.2f} seconds")
    print(f"Total PNG files processed: {total_files}")
    print(f"Successfully copied: {copied_count}")
    print(f"Skipped (pattern not found): {skipped_count}")
    print(f"Errors: {error_count}")
    if total_files > 0:
        success_rate = (copied_count / total_files) * 100
        print(f"Success rate: {success_rate:.1f}%")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Log file: {log_file}")
    print("="*50)
    
    return 0


if __name__ == "__main__":
    exit(main())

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
    
    parser.add_argument('--source', '-s', default='source_images',
                       help='Source directory containing PNG files (default: source_images)')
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
    
    args = parser.parse_args()
    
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
            # Default permissive pattern
        pattern = re.compile(r"[CGH]?h?e{1,2}s{0,2}e?c{1,2}a?k?e?\s*#\s*(\d+)\s*[\r\n]+([^\r\n]+)", re.IGNORECASE)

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
    log.write(f"Preprocessing: {'disabled' if args.no_preprocess else 'enabled'}\n\n")

    for filename in os.listdir(SOURCE_DIR):
        if not filename.lower().endswith('.png'):
            continue
        
        total_files += 1
        file_path = os.path.join(SOURCE_DIR, filename)

        try:
            img = Image.open(file_path)
            
            # Image preprocessing for better OCR
            if not args.no_preprocess:
                # Convert to grayscale and increase contrast
                img = img.convert('L')
                
                # Scale up the image for better OCR
                if args.scale > 1:
                    img = img.resize((img.width * args.scale, img.height * args.scale), Image.LANCZOS)
            
            # Try OCR configurations
            if args.psm:
                # Use single PSM mode
                config = f'--oem {args.oem} --psm {args.psm}'
                ocr_text = pytesseract.image_to_string(img, config=config)
                
                log.write(f"\n{'='*60}\n")
                log.write(f"FILE: {filename}\n")
                log.write(f"Single OCR (psm {args.psm}): {repr(ocr_text)}\n")
                
                if pattern.search(ocr_text):
                    log.write(f"SUCCESS: Pattern matched with psm {args.psm}!\n")
                else:
                    log.write(f"Pattern NOT matched with psm {args.psm}\n")
            else:
                # Try multiple PSM modes
                config = f'--oem {args.oem} --psm 6'
                ocr_text = pytesseract.image_to_string(img, config=config)
                
                log.write(f"\n{'='*60}\n")
                log.write(f"FILE: {filename}\n")
                log.write(f"Initial OCR (psm 6): {repr(ocr_text)}\n")
                
                # If first attempt fails, try with different PSM modes
                if not pattern.search(ocr_text):
                    log.write(f"Pattern NOT matched with psm 6\n")
                    for psm in [3, 4, 8, 11, 13]:
                        config = f'--oem {args.oem} --psm {psm}'
                        ocr_text_alt = pytesseract.image_to_string(img, config=config)
                        log.write(f"OCR attempt (psm {psm}): {repr(ocr_text_alt)}\n")
                        if pattern.search(ocr_text_alt):
                            log.write(f"SUCCESS: Pattern matched with psm {psm}!\n")
                            ocr_text = ocr_text_alt
                            break
                        else:
                            log.write(f"Pattern NOT matched with psm {psm}\n")
                else:
                    log.write(f"SUCCESS: Pattern matched with initial psm 6!\n")
            
            match = pattern.search(ocr_text)
            if not match:
                skipped_count += 1
                log.write(f"FINAL RESULT: SKIPPED - No pattern match found\n")
                if not args.quiet:
                    print(f'{Fore.RED}Pattern not found in {Fore.YELLOW}{filename}{Fore.RED}, skipping. OCR text: {Fore.WHITE}{repr(ocr_text.strip())}')
                continue

            number = match.group(1)
            name_phrase = match.group(2).strip().replace(' ', '_')
            # Remove unwanted characters from name_phrase (make filename-safe)
            name_phrase = re.sub(r'[^a-zA-Z0-9_-]', '', name_phrase)

            new_filename = f'{number}_{name_phrase}.png'
            out_file_path = os.path.join(OUTPUT_DIR, new_filename)
            shutil.copy(file_path, out_file_path)
            copied_count += 1
            log.write(f"FINAL RESULT: SUCCESS - Copied as {new_filename}\n")
            log.write(f"Extracted: Number={number}, Name={name_phrase}\n")
            if not args.quiet:
                print(f'{Fore.GREEN}Copied: {Fore.YELLOW}{filename}{Fore.GREEN} -> {new_filename}')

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

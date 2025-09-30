#!/usr/bin/env python3
"""
Extract Image Directories from ShareGPT4V JSON

This script reads the ShareGPT4V JSON file and extracts all unique image directories
that are referenced in the dataset.

Usage:
    python extract_image_dirs.py [options]

Options:
    --json-file: Path to ShareGPT4V JSON file (default: datasets/sharegpt4v/Lin-Chen_ShareGPT4V/sharegpt4v_instruct_gpt4-vision_cap100k.json)
    --output: Output file to save directories (default: sharegpt4v_image_dirs.txt)
    --stats: Show statistics about image directories
"""

import argparse
import json
import sys
from pathlib import Path
from collections import Counter
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def extract_image_directories(json_file_path, output_file=None, show_stats=False):
    """Extract all unique image directories from ShareGPT4V JSON file."""
    
    json_path = Path(json_file_path)
    if not json_path.exists():
        logger.error(f"JSON file not found: {json_path}")
        return False
    
    logger.info(f"Reading ShareGPT4V JSON file: {json_path}")
    
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        logger.error(f"Failed to read JSON file: {e}")
        return False
    
    if not isinstance(data, list):
        logger.error("JSON file should contain a list of entries")
        return False
    
    logger.info(f"Processing {len(data)} entries...")
    
    # Extract image directories
    image_dirs = set()
    image_paths = []
    
    for entry in data:
        if 'image' in entry:
            image_path = entry['image']
            image_paths.append(image_path)
            
            # Extract directory from image path
            # e.g., "coco/train2017/000000000009.jpg" -> "coco/train2017"
            image_dir = str(Path(image_path).parent)
            image_dirs.add(image_dir)
    
    # Convert to sorted list
    image_dirs_list = sorted(list(image_dirs))
    
    logger.info(f"Found {len(image_dirs_list)} unique image directories")
    
    # Show statistics if requested
    if show_stats:
        logger.info("\n" + "="*80)
        logger.info("IMAGE DIRECTORY STATISTICS")
        logger.info("="*80)
        
        # Count images per directory
        dir_counts = Counter()
        for image_path in image_paths:
            image_dir = str(Path(image_path).parent)
            dir_counts[image_dir] += 1
        
        # Create table header
        logger.info(f"{'Directory':<50} {'Images':<15} {'Percentage':<10}")
        logger.info("-" * 80)
        
        # Sort by image count (descending)
        sorted_dirs = sorted(dir_counts.items(), key=lambda x: x[1], reverse=True)
        
        for directory, count in sorted_dirs:
            percentage = (count / len(image_paths)) * 100
            logger.info(f"{directory:<50} {count:>12,} {percentage:>8.1f}%")
        
        logger.info("-" * 80)
        logger.info(f"{'TOTAL':<50} {len(image_paths):>12,} {'100.0%':>8}")
        logger.info(f"Total directories: {len(image_dirs_list)}")
        logger.info("="*80)
    
    # Save to output file if specified
    if output_file:
        output_path = Path(output_file)
        try:
            # Save as CSV table
            csv_path = output_path.with_suffix('.csv')
            with open(csv_path, 'w', encoding='utf-8') as f:
                f.write("Directory,Images,Percentage\n")
                
                # Count images per directory
                dir_counts = Counter()
                for image_path in image_paths:
                    image_dir = str(Path(image_path).parent)
                    dir_counts[image_dir] += 1
                
                # Sort by image count (descending)
                sorted_dirs = sorted(dir_counts.items(), key=lambda x: x[1], reverse=True)
                
                for directory, count in sorted_dirs:
                    percentage = (count / len(image_paths)) * 100
                    f.write(f'"{directory}",{count},{percentage:.1f}\n')
            
            logger.info(f"Image directories table saved to: {csv_path}")
            
            # Also save simple list
            with open(output_path, 'w', encoding='utf-8') as f:
                for directory in image_dirs_list:
                    f.write(f"{directory}\n")
            logger.info(f"Image directories list saved to: {output_path}")
            
        except Exception as e:
            logger.error(f"Failed to save output file: {e}")
            return False
    
    # Print directories to stdout in table format
    logger.info("\nImage directories found:")
    print("\n" + "="*60)
    print(f"{'#':<3} {'Image Directory':<50}")
    print("="*60)
    for i, directory in enumerate(image_dirs_list, 1):
        print(f"{i:<3} {directory:<50}")
    print("="*60)
    print(f"Total: {len(image_dirs_list)} directories")
    
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Extract image directories from ShareGPT4V JSON file"
    )
    parser.add_argument(
        '--json-file',
        default='datasets/sharegpt4v/Lin-Chen_ShareGPT4V/sharegpt4v_instruct_gpt4-vision_cap100k.json',
        help='Path to ShareGPT4V JSON file'
    )
    parser.add_argument(
        '--output',
        default='sharegpt4v_image_dirs.txt',
        help='Output file to save directories'
    )
    parser.add_argument(
        '--stats',
        action='store_true',
        help='Show statistics about image directories'
    )
    
    args = parser.parse_args()
    
    try:
        success = extract_image_directories(
            json_file_path=args.json_file,
            output_file=args.output,
            show_stats=args.stats
        )
        
        if success:
            logger.info("Image directory extraction completed successfully")
            return 0
        else:
            logger.error("Image directory extraction failed")
            return 1
            
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

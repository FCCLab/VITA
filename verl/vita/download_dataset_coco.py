#!/usr/bin/env python3
"""
COCO Dataset Downloader

This script downloads the COCO dataset (images and annotations) from the official sources.
Supports downloading different COCO versions and subsets.

Usage:
    python download_dataset_coco.py [options]

Options:
    --output-dir: Directory to save downloaded files (default: ./coco_dataset)
    --version: COCO version (2014, 2017) (default: 2017)
    --subset: Dataset subset (train, val, test, annotations) (default: all)
    --max-workers: Number of parallel downloads (default: 4)
    --extract: Extract zip files after download
    --verify: Verify downloaded files
    --dry-run: Show what would be downloaded without actually downloading
"""

import argparse
import os
import sys
import time
import zipfile
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from tqdm import tqdm
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('coco_download.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class COCODownloader:
    def __init__(self, output_dir, version=2017, max_workers=4, extract=False, verify=False):
        self.output_dir = Path(output_dir)
        self.version = version
        self.max_workers = max_workers
        self.extract = extract
        self.verify = verify
        
        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # COCO dataset URLs
        self.coco_urls = {
            2014: {
                'train_images': 'http://images.cocodataset.org/zips/train2014.zip',
                'val_images': 'http://images.cocodataset.org/zips/val2014.zip',
                'test_images': 'http://images.cocodataset.org/zips/test2014.zip',
                'annotations': 'http://images.cocodataset.org/annotations/annotations_trainval2014.zip'
            },
            2017: {
                'train_images': 'http://images.cocodataset.org/zips/train2017.zip',
                'val_images': 'http://images.cocodataset.org/zips/val2017.zip',
                'test_images': 'http://images.cocodataset.org/zips/test2017.zip',
                'annotations': 'http://images.cocodataset.org/annotations/annotations_trainval2017.zip'
            }
        }
        
        # Statistics
        self.stats = {
            'total_files': 0,
            'downloaded': 0,
            'skipped': 0,
            'failed': 0,
            'extracted': 0,
            'verified': 0
        }
    
    def get_download_list(self, subset='all'):
        """Get list of files to download based on subset."""
        if subset == 'all':
            return list(self.coco_urls[self.version].items())
        elif subset in self.coco_urls[self.version]:
            return [(subset, self.coco_urls[self.version][subset])]
        else:
            raise ValueError(f"Invalid subset: {subset}. Available: {list(self.coco_urls[self.version].keys())}")
    
    def get_file_size(self, url):
        """Get file size from URL without downloading."""
        try:
            response = requests.head(url, timeout=30)
            if response.status_code == 200:
                return int(response.headers.get('content-length', 0))
        except Exception as e:
            logger.debug(f"Could not get file size for {url}: {e}")
        return 0
    
    def check_extraction_status(self, filepath):
        """Check if a downloaded file has been extracted."""
        if not filepath.exists():
            return False, "File not found"
        
        filename = filepath.stem  # Remove .zip extension
        
        # Special handling for annotations file
        if 'annotations' in filename:
            # Annotations extract to 'annotations' directory in the same level
            extract_dir = self.output_dir / "annotations"
        else:
            # Other files extract to directories with the same name in the same level
            extract_dir = self.output_dir / filename
        
        if extract_dir.exists() and any(extract_dir.iterdir()):
            return True, f"Extracted to {extract_dir}"
        else:
            return False, "Not extracted"

    def download_file(self, name, url):
        """Download a single file with progress tracking."""
        filename = url.split('/')[-1]
        filepath = self.output_dir / filename
        
        # Check if file already exists
        if filepath.exists():
            # Check extraction status
            is_extracted, extract_msg = self.check_extraction_status(filepath)
            if is_extracted:
                logger.info(f"Skipping {filename} (already exists and extracted)")
            else:
                logger.info(f"Skipping {filename} (already exists but not extracted)")
                # Auto-extract if not extracted and extraction is enabled
                if filename.endswith('.zip') and self.extract:
                    logger.info(f"Auto-extracting {filename}...")
                    if self.extract_zip_file(filepath):
                        logger.info(f"Auto-extracted {filename}")
                    else:
                        logger.warning(f"Failed to auto-extract {filename}")
            self.stats['skipped'] += 1
            return True, filename, f"Already exists - {extract_msg}"
        
        try:
            logger.info(f"Downloading {filename}...")
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()
            
            # Get total size
            total_size = int(response.headers.get('content-length', 0))
            
            # Download with progress bar
            with open(filepath, 'wb') as f:
                with tqdm(
                    total=total_size,
                    unit='B',
                    unit_scale=True,
                    desc=filename,
                    leave=False
                ) as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            pbar.update(len(chunk))
            
            logger.info(f"Downloaded {filename}")
            self.stats['downloaded'] += 1
            return True, filename, "Downloaded successfully"
            
        except Exception as e:
            logger.error(f"Failed to download {filename}: {e}")
            self.stats['failed'] += 1
            return False, filename, str(e)
    
    def extract_zip_file(self, filepath):
        """Extract a zip file."""
        try:
            # Extract to the same directory level as the compressed file
            extract_dir = self.output_dir
            extract_dir.mkdir(exist_ok=True)
            
            logger.info(f"Extracting {filepath.name}...")
            with zipfile.ZipFile(filepath, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            
            logger.info(f"Extracted {filepath.name}")
            self.stats['extracted'] += 1
            return True
        except Exception as e:
            logger.error(f"Failed to extract {filepath.name}: {e}")
            return False
    
    def verify_file(self, filepath):
        """Basic file verification."""
        try:
            if filepath.stat().st_size == 0:
                logger.error(f"File {filepath.name} is empty")
                return False
            
            # Try to open as zip file to verify integrity
            if filepath.suffix == '.zip':
                with zipfile.ZipFile(filepath, 'r') as zip_ref:
                    # Just try to read the file list to verify
                    zip_ref.namelist()
            
            logger.info(f"Verified {filepath.name}")
            self.stats['verified'] += 1
            return True
        except Exception as e:
            logger.error(f"Verification failed for {filepath.name}: {e}")
            return False
    
    def download_all(self, subset='all', dry_run=False):
        """Download all files with parallel processing."""
        files_to_download = self.get_download_list(subset)
        self.stats['total_files'] = len(files_to_download)
        
        if dry_run:
            logger.info("DRY RUN - Files that would be downloaded:")
            for name, url in files_to_download:
                filename = url.split('/')[-1]
                filepath = self.output_dir / filename
                status = "EXISTS" if filepath.exists() else "NEW"
                size = self.get_file_size(url)
                size_str = f" ({size / (1024**3):.1f} GB)" if size > 0 else ""
                
                # Check extraction status
                if filepath.exists():
                    is_extracted, extract_msg = self.check_extraction_status(filepath)
                    extract_status = "EXTRACTED" if is_extracted else "NOT_EXTRACTED"
                    logger.info(f"  {filename} ({status}, {extract_status}){size_str} - {url}")
                else:
                    logger.info(f"  {filename} ({status}){size_str} - {url}")
            return
        
        logger.info(f"Starting download of {len(files_to_download)} files with {self.max_workers} workers")
        logger.info(f"COCO {self.version} dataset")
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all download tasks
            future_to_file = {
                executor.submit(self.download_file, name, url): (name, url)
                for name, url in files_to_download
            }
            
            # Process completed downloads
            for future in as_completed(future_to_file):
                name, url = future_to_file[future]
                try:
                    success, filename, message = future.result()
                    if success:
                        # Post-download processing
                        filepath = self.output_dir / filename
                        
                        if self.verify:
                            self.verify_file(filepath)
                        
                        # Auto-extract zip files if extraction is enabled
                        if filename.endswith('.zip') and self.extract:
                            logger.info(f"Auto-extracting {filename}...")
                            if self.extract_zip_file(filepath):
                                logger.info(f"Auto-extracted {filename}")
                            else:
                                logger.warning(f"Failed to auto-extract {filename}")
                            
                except Exception as e:
                    logger.error(f"Error processing {name}: {e}")
                    self.stats['failed'] += 1
    
    def extract_all_files(self):
        """Extract all zip files that haven't been extracted yet."""
        logger.info("\n" + "="*50)
        logger.info("EXTRACTING FILES")
        logger.info("="*50)
        
        zip_files = list(self.output_dir.glob("*.zip"))
        if not zip_files:
            logger.info("No zip files found in output directory")
            return
        
        extracted_count = 0
        already_extracted_count = 0
        failed_count = 0
        
        for zip_file in zip_files:
            is_extracted, extract_msg = self.check_extraction_status(zip_file)
            if is_extracted:
                logger.info(f"✓ {zip_file.name} - Already extracted")
                already_extracted_count += 1
            else:
                logger.info(f"Extracting {zip_file.name}...")
                if self.extract_zip_file(zip_file):
                    extracted_count += 1
                else:
                    failed_count += 1
        
        logger.info(f"\nSummary: {extracted_count} newly extracted, {already_extracted_count} already extracted, {failed_count} failed")
        logger.info("="*50)

    def check_all_extraction_status(self):
        """Check extraction status of all downloaded files."""
        logger.info("\n" + "="*50)
        logger.info("EXTRACTION STATUS CHECK")
        logger.info("="*50)
        
        zip_files = list(self.output_dir.glob("*.zip"))
        if not zip_files:
            logger.info("No zip files found in output directory")
            return
        
        extracted_count = 0
        not_extracted_count = 0
        
        for zip_file in zip_files:
            is_extracted, extract_msg = self.check_extraction_status(zip_file)
            if is_extracted:
                logger.info(f"✓ {zip_file.name} - {extract_msg}")
                extracted_count += 1
            else:
                logger.info(f"✗ {zip_file.name} - {extract_msg}")
                not_extracted_count += 1
        
        logger.info(f"\nSummary: {extracted_count} extracted, {not_extracted_count} not extracted")
        logger.info("="*50)

    def print_summary(self):
        """Print download summary statistics."""
        logger.info("\n" + "="*50)
        logger.info("COCO DATASET DOWNLOAD SUMMARY")
        logger.info("="*50)
        logger.info(f"Version: COCO {self.version}")
        logger.info(f"Total files: {self.stats['total_files']}")
        logger.info(f"Downloaded: {self.stats['downloaded']}")
        logger.info(f"Skipped: {self.stats['skipped']}")
        logger.info(f"Failed: {self.stats['failed']}")
        if self.extract:
            logger.info(f"Extracted: {self.stats['extracted']}")
        if self.verify:
            logger.info(f"Verified: {self.stats['verified']}")
        logger.info("="*50)
        
        # Check extraction status
        self.check_all_extraction_status()


def main():
    parser = argparse.ArgumentParser(description="Download COCO dataset")
    parser.add_argument('--output-dir', default='./datasets/coco',
                       help='Directory to save downloaded files (default: ./datasets/coco)')
    parser.add_argument('--version', type=int, choices=[2014, 2017], default=2017,
                       help='COCO version (default: 2017)')
    parser.add_argument('--subset', default='all',
                       help='Dataset subset: train, val, test, annotations, or all (default: all)')
    parser.add_argument('--max-workers', type=int, default=4,
                       help='Number of parallel downloads (default: 4)')
    parser.add_argument('--extract', action='store_true', default=True,
                       help='Extract zip files after download (default: True)')
    parser.add_argument('--no-extract', action='store_true',
                       help='Disable automatic extraction of zip files')
    parser.add_argument('--verify', action='store_true',
                       help='Verify downloaded files')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be downloaded without actually downloading')
    parser.add_argument('--check-extraction', action='store_true',
                       help='Check extraction status of existing files without downloading')
    parser.add_argument('--extract-existing', action='store_true',
                       help='Extract all existing zip files that have not been extracted')
    
    args = parser.parse_args()
    
    try:
        # Handle extraction logic
        extract_enabled = args.extract and not args.no_extract
        
        downloader = COCODownloader(
            output_dir=args.output_dir,
            version=args.version,
            max_workers=args.max_workers,
            extract=extract_enabled,
            verify=args.verify
        )
        
        # Check extraction status only
        if args.check_extraction:
            downloader.check_all_extraction_status()
            return 0
        
        # Extract existing files only
        if args.extract_existing:
            downloader.extract_all_files()
            return 0
        
        # Start download process
        start_time = time.time()
        downloader.download_all(subset=args.subset, dry_run=args.dry_run)
        end_time = time.time()
        
        # Print summary
        downloader.print_summary()
        
        if not args.dry_run:
            logger.info(f"Total time: {end_time - start_time:.2f} seconds")
        
        return 0 if downloader.stats['failed'] == 0 else 1
        
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

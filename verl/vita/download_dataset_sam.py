#!/usr/bin/env python3
"""
Complete SAM Dataset Manager

This script reads sam.txt, builds a table, checks file existence, downloads missing files, and extracts them.
All functionality in a single file.

Usage:
    python download_dataset.py [options]

Options:
    --input-file: Path to sam.txt file (default: sam.txt)
    --output-dir: Directory to save downloaded files (default: ./dataset)
    --max-workers: Number of parallel downloads (default: 4)
    --resume: Resume interrupted downloads
    --extract: Extract tar files after download
    --verify: Verify downloaded files
    --dry-run: Show what would be downloaded without actually downloading
    --build-table: Build table from sam.txt and show summary
"""

import argparse
import os
import sys
import time
import hashlib
import tarfile
import pandas as pd
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse
import requests
from tqdm import tqdm
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('download.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class DatasetDownloader:
    def __init__(self, input_file, output_dir, max_workers=4, resume=False, extract=False, verify=False):
        self.input_file = Path(input_file)
        self.output_dir = Path(output_dir)
        self.max_workers = max_workers
        self.resume = resume
        self.extract = extract
        self.verify = verify
        
        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Statistics
        self.stats = {
            'total_files': 0,
            'downloaded': 0,
            'skipped': 0,
            'failed': 0,
            'extracted': 0,
            'verified': 0
        }
        
        # Table data
        self.table_data = []
        
    def parse_sam_file(self):
        """Parse the sam.txt file and return list of (filename, url) tuples."""
        if not self.input_file.exists():
            raise FileNotFoundError(f"Input file not found: {self.input_file}")
        
        files_to_download = []
        self.table_data = []
        
        with open(self.input_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
        # Skip header line
        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
                
            parts = line.split('\t')
            if len(parts) >= 2:
                filename = parts[0].strip()
                url = parts[1].strip()
                
                # Check if file exists locally
                filepath = self.output_dir / filename
                exists = filepath.exists()
                
                # Add to table data
                self.table_data.append({
                    'file_name': filename,
                    'cdn_link': url,
                    'exists_locally': exists,
                    'status': 'EXISTS' if exists else 'MISSING',
                    'downloaded': False,
                    'extracted': False
                })
                
                files_to_download.append((filename, url))
            else:
                logger.warning(f"Invalid line format: {line}")
        
        self.stats['total_files'] = len(files_to_download)
        logger.info(f"Found {len(files_to_download)} files to download")
        return files_to_download
    
    def build_table(self):
        """Build and save table from sam.txt data."""
        if not self.table_data:
            self.parse_sam_file()
        
        df = pd.DataFrame(self.table_data)
        
        # Print summary
        logger.info(f"Total files: {len(df)}")
        logger.info(f"Existing files: {df['exists_locally'].sum()}")
        logger.info(f"Missing files: {(~df['exists_locally']).sum()}")
        
        # Save table
        df.to_csv('sam_table.csv', index=False)
        logger.info("Table saved to sam_table.csv")
        
        # Show first 10 rows
        logger.info("\nFirst 10 rows:")
        print(df.head(10).to_string(index=False))
        
        # Show summary by status
        logger.info("\nSummary by status:")
        print(df['status'].value_counts())
        
        return df
    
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
        
        filename = filepath.stem  # Remove .tar extension
        extract_dir = self.output_dir / "extracted" / filename
        
        if extract_dir.exists() and any(extract_dir.iterdir()):
            return True, f"Extracted to {extract_dir}"
        else:
            return False, "Not extracted"

    def download_file(self, filename, url):
        """Download a single file with progress tracking and resume support."""
        filepath = self.output_dir / filename
        
        # Check if file already exists and is complete
        if filepath.exists() and not self.resume:
            file_size = filepath.stat().st_size
            remote_size = self.get_file_size(url)
            
            if remote_size > 0 and file_size == remote_size:
                # Check extraction status
                is_extracted, extract_msg = self.check_extraction_status(filepath)
                if is_extracted:
                    logger.info(f"Skipping {filename} (already exists and extracted)")
                else:
                    logger.info(f"Skipping {filename} (already exists but not extracted)")
                    # Auto-extract if not extracted and extraction is enabled
                    if filename.endswith('.tar') and self.extract:
                        logger.info(f"Auto-extracting {filename}...")
                        if self.extract_tar_file(filepath):
                            logger.info(f"Auto-extracted {filename}")
                        else:
                            logger.warning(f"Failed to auto-extract {filename}")
                self.stats['skipped'] += 1
                return True, filename, f"Already exists - {extract_msg}"
        
        try:
            # Prepare for resume download
            resume_header = {}
            initial_pos = 0
            
            if self.resume and filepath.exists():
                initial_pos = filepath.stat().st_size
                resume_header = {'Range': f'bytes={initial_pos}-'}
                logger.info(f"Resuming download of {filename} from byte {initial_pos}")
            
            # Start download
            response = requests.get(url, headers=resume_header, stream=True, timeout=30)
            response.raise_for_status()
            
            # Get total size
            total_size = int(response.headers.get('content-length', 0))
            if initial_pos > 0:
                total_size += initial_pos
            
            # Download with progress bar
            mode = 'ab' if initial_pos > 0 else 'wb'
            with open(filepath, mode) as f:
                with tqdm(
                    total=total_size,
                    initial=initial_pos,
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
    
    def extract_tar_file(self, filepath):
        """Extract a tar file."""
        try:
            extract_dir = self.output_dir / "extracted" / filepath.stem
            extract_dir.mkdir(parents=True, exist_ok=True)
            
            with tarfile.open(filepath, 'r') as tar:
                tar.extractall(extract_dir)
            
            logger.info(f"Extracted {filepath.name}")
            self.stats['extracted'] += 1
            return True
        except Exception as e:
            logger.error(f"Failed to extract {filepath.name}: {e}")
            return False
    
    def verify_file(self, filepath):
        """Basic file verification (check if file is not empty and can be opened)."""
        try:
            if filepath.stat().st_size == 0:
                logger.error(f"File {filepath.name} is empty")
                return False
            
            # Try to open as tar file to verify integrity
            if filepath.suffix == '.tar':
                with tarfile.open(filepath, 'r') as tar:
                    # Just try to read the first member to verify
                    next(iter(tar.getmembers()))
            
            logger.info(f"Verified {filepath.name}")
            self.stats['verified'] += 1
            return True
        except Exception as e:
            logger.error(f"Verification failed for {filepath.name}: {e}")
            return False
    
    def download_all(self, files_to_download, dry_run=False):
        """Download all files with parallel processing."""
        if dry_run:
            logger.info("DRY RUN - Files that would be downloaded:")
            for filename, url in files_to_download:
                filepath = self.output_dir / filename
                status = "EXISTS" if filepath.exists() else "NEW"
                logger.info(f"  {filename} ({status}) - {url}")
            return
        
        logger.info(f"Starting download of {len(files_to_download)} files with {self.max_workers} workers")
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all download tasks
            future_to_file = {
                executor.submit(self.download_file, filename, url): (filename, url)
                for filename, url in files_to_download
            }
            
            # Process completed downloads
            for future in as_completed(future_to_file):
                filename, url = future_to_file[future]
                try:
                    success, file, message = future.result()
                    if success:
                        # Update table data
                        for item in self.table_data:
                            if item['file_name'] == filename:
                                item['downloaded'] = True
                                item['status'] = 'DOWNLOADED'
                                break
                        
                        # Post-download processing
                        filepath = self.output_dir / filename
                        
                        if self.verify:
                            self.verify_file(filepath)
                        
                        # Auto-extract tar files if extraction is enabled
                        if filename.endswith('.tar') and self.extract:
                            logger.info(f"Auto-extracting {filename}...")
                            if self.extract_tar_file(filepath):
                                logger.info(f"Auto-extracted {filename}")
                            else:
                                logger.warning(f"Failed to auto-extract {filename}")
                            # Update table data
                            for item in self.table_data:
                                if item['file_name'] == filename:
                                    item['extracted'] = True
                                    break
                            
                except Exception as e:
                    logger.error(f"Error processing {filename}: {e}")
                    self.stats['failed'] += 1
    
    def print_summary(self):
        """Print download summary statistics."""
        logger.info("\n" + "="*50)
        logger.info("DOWNLOAD SUMMARY")
        logger.info("="*50)
        logger.info(f"Total files: {self.stats['total_files']}")
        logger.info(f"Downloaded: {self.stats['downloaded']}")
        logger.info(f"Skipped: {self.stats['skipped']}")
        logger.info(f"Failed: {self.stats['failed']}")
        if self.extract:
            logger.info(f"Extracted: {self.stats['extracted']}")
        if self.verify:
            logger.info(f"Verified: {self.stats['verified']}")
        logger.info("="*50)


def main():
    parser = argparse.ArgumentParser(description="Download SAM dataset files")
    parser.add_argument('--input-file', default='sam.txt', 
                       help='Path to sam.txt file (default: sam.txt)')
    parser.add_argument('--output-dir', default='./datasets/sam',
                       help='Directory to save downloaded files (default: ./datasets/sam)')
    parser.add_argument('--max-workers', type=int, default=4,
                       help='Number of parallel downloads (default: 4)')
    parser.add_argument('--resume', action='store_true',
                       help='Resume interrupted downloads')
    parser.add_argument('--extract', action='store_true', default=True,
                       help='Extract tar files after download (default: True)')
    parser.add_argument('--no-extract', action='store_true',
                       help='Disable automatic extraction of tar files')
    parser.add_argument('--verify', action='store_true',
                       help='Verify downloaded files')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be downloaded without actually downloading')
    
    args = parser.parse_args()
    
    try:
        # Handle extraction logic
        extract_enabled = args.extract and not args.no_extract
        
        downloader = DatasetDownloader(
            input_file=args.input_file,
            output_dir=args.output_dir,
            max_workers=args.max_workers,
            resume=args.resume,
            extract=extract_enabled,
            verify=args.verify
        )
        
        # Parse input file
        files_to_download = downloader.parse_sam_file()
        
        if not files_to_download:
            logger.error("No files found to download")
            return 1
        
        # Start download process
        start_time = time.time()
        downloader.download_all(files_to_download, dry_run=args.dry_run)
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

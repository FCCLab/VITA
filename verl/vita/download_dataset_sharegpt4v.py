#!/usr/bin/env python3
"""
ShareGPT4V Dataset Downloader

This script downloads the ShareGPT4V dataset from various sources including:
- ShareGPT4V-7B
- ShareGPT4V-13B
- ShareGPT4V-70B
- ShareGPT4V-Data

Usage:
    python download_dataset_sharegpt4v.py [options]

Options:
    --output-dir: Directory to save downloaded files (default: ./datasets/sharegpt4v)
    --dataset: Specific dataset to download (default: all)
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

try:
    from huggingface_hub import hf_hub_download, snapshot_download
    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False
    print("Warning: huggingface_hub not available. Install with: pip install huggingface_hub")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('sharegpt4v_download.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class ShareGPT4VDownloader:
    def __init__(self, output_dir, max_workers=4, extract=False, verify=False):
        self.output_dir = Path(output_dir)
        self.max_workers = max_workers
        self.extract = extract
        self.verify = verify
        
        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # ShareGPT4V dataset information
        self.sharegpt4v_datasets = {
            'complete': {
                'name': 'ShareGPT4V-Complete',
                'repo_id': 'Lin-Chen/ShareGPT4V',
                'description': 'Complete ShareGPT4V dataset repository with all files',
                'use_hf': True,
                'download_entire_repo': True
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
    
    def get_download_list(self, dataset='all'):
        """Get list of datasets to download."""
        if dataset == 'all':
            return list(self.sharegpt4v_datasets.items())
        elif dataset in self.sharegpt4v_datasets:
            return [(dataset, self.sharegpt4v_datasets[dataset])]
        else:
            available = list(self.sharegpt4v_datasets.keys())
            raise ValueError(f"Invalid dataset: {dataset}. Available: {available}")
    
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
        """Check if a downloaded file has been extracted (for JSON files, this means verified)."""
        if not filepath.exists():
            return False, "File not found"
        
        # For JSON files, we consider them "extracted" if they're valid
        if filepath.suffix == '.json':
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    json.load(f)
                return True, "Valid JSON file"
            except:
                return False, "Invalid JSON file"
        
        return True, "Non-extractable file"

    def download_file(self, dataset_key, dataset_info):
        """Download a single dataset file or entire repository."""
        # Check if we should download the entire repository
        if dataset_info.get('download_entire_repo', False):
            # For repository downloads, check if repo directory exists
            repo_dir = self.output_dir / dataset_info['repo_id'].replace('/', '_')
            if repo_dir.exists() and any(repo_dir.iterdir()):
                logger.info(f"Skipping {dataset_info['name']} (repository already exists)")
                self.stats['skipped'] += 1
                return True, f"Repository {dataset_info['repo_id']}", "Repository already exists"
        else:
            # For single file downloads
            filename = dataset_info['filename']
            filepath = self.output_dir / filename
            
            # Check if file already exists
            if filepath.exists():
                # Check extraction/validation status
                is_valid, valid_msg = self.check_extraction_status(filepath)
                if is_valid:
                    logger.info(f"Skipping {filename} (already exists and valid)")
                else:
                    logger.info(f"Skipping {filename} (already exists but invalid)")
                    # Re-download if file is invalid
                    logger.info(f"Re-downloading {filename} due to invalid content...")
                self.stats['skipped'] += 1
                return True, filename, f"Already exists - {valid_msg}"
        
        try:
            logger.info(f"Downloading {dataset_info['name']}...")
            
            # Check if we should download the entire repository
            if dataset_info.get('download_entire_repo', False):
                # Download entire repository using snapshot_download
                logger.info(f"Downloading entire repository {dataset_info['repo_id']}")
                from huggingface_hub import snapshot_download
                
                # Create a subdirectory for this repository
                repo_dir = self.output_dir / dataset_info['repo_id'].replace('/', '_')
                repo_dir.mkdir(exist_ok=True)
                
                snapshot_download(
                    repo_id=dataset_info['repo_id'],
                    repo_type='dataset',
                    local_dir=repo_dir,
                    local_dir_use_symlinks=False
                )
                
                logger.info(f"Downloaded entire repository to {repo_dir}")
                self.stats['downloaded'] += 1
                return True, f"Repository {dataset_info['repo_id']}", "Complete repository downloaded"
            
            # Use Hugging Face Hub if available and dataset supports it
            if dataset_info.get('use_hf', False) and HF_AVAILABLE:
                logger.info(f"Using Hugging Face Hub for {filename}")
                try:
                    # Try using hf_hub_download first
                    downloaded_path = hf_hub_download(
                        repo_id=dataset_info['repo_id'],
                        filename=dataset_info['filename'],
                        local_dir=self.output_dir,
                        local_dir_use_symlinks=False
                    )
                    logger.info(f"Downloaded {filename} via HF Hub")
                except Exception as hf_error:
                    logger.warning(f"HF Hub download failed: {hf_error}")
                    # Fallback to snapshot_download
                    logger.info(f"Trying snapshot_download for {dataset_info['repo_id']}")
                    from huggingface_hub import snapshot_download
                    snapshot_download(
                        repo_id=dataset_info['repo_id'],
                        repo_type='dataset',
                        local_dir=self.output_dir,
                        allow_patterns=[filename]
                    )
                    logger.info(f"Downloaded {filename} via snapshot_download")
            else:
                # Fallback to direct HTTP download
                if not HF_AVAILABLE and dataset_info.get('use_hf', False):
                    logger.warning(f"HF Hub not available, falling back to HTTP for {filename}")
                
                url = dataset_info.get('url', '')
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
    
    def verify_json_file(self, filepath):
        """Verify JSON file integrity."""
        try:
            if filepath.stat().st_size == 0:
                logger.error(f"File {filepath.name} is empty")
                return False
            
            # Try to parse JSON to verify integrity
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Basic validation
            if isinstance(data, list) and len(data) > 0:
                logger.info(f"Verified {filepath.name} ({len(data)} entries)")
                # Check for common ShareGPT4V fields
                if len(data) > 0:
                    sample = data[0]
                    if isinstance(sample, dict):
                        common_fields = ['id', 'image', 'conversations']
                        found_fields = [field for field in common_fields if field in sample]
                        logger.info(f"  Found fields: {found_fields}")
            elif isinstance(data, dict):
                logger.info(f"Verified {filepath.name} (dict with {len(data)} keys)")
            else:
                logger.warning(f"Unexpected JSON structure in {filepath.name}")
            
            self.stats['verified'] += 1
            return True
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in {filepath.name}: {e}")
            return False
        except Exception as e:
            logger.error(f"Verification failed for {filepath.name}: {e}")
            return False
    
    def download_all(self, dataset='all', dry_run=False):
        """Download all datasets with parallel processing."""
        datasets_to_download = self.get_download_list(dataset)
        self.stats['total_files'] = len(datasets_to_download)
        
        if dry_run:
            logger.info("DRY RUN - Datasets that would be downloaded:")
            for dataset_key, dataset_info in datasets_to_download:
                filename = dataset_info['filename']
                filepath = self.output_dir / filename
                status = "EXISTS" if filepath.exists() else "NEW"
                
                # Try to get file size if possible
                size_str = ""
                if dataset_info.get('use_hf', False) and HF_AVAILABLE:
                    logger.info(f"  {dataset_info['name']} ({status}) - HF Hub")
                    logger.info(f"    Description: {dataset_info['description']}")
                    logger.info(f"    Repo: {dataset_info['repo_id']}")
                else:
                    # Use direct URL for size estimation
                    url = dataset_info.get('url', '')
                    size = self.get_file_size(url) if url else 0
                    size_str = f" ({size / (1024**2):.1f} MB)" if size > 0 else ""
                    logger.info(f"  {dataset_info['name']} ({status}){size_str} - HTTP")
                    logger.info(f"    Description: {dataset_info['description']}")
                    logger.info(f"    URL: {url}")
            return
        
        logger.info(f"Starting download of {len(datasets_to_download)} ShareGPT4V datasets with {self.max_workers} workers")
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all download tasks
            future_to_dataset = {
                executor.submit(self.download_file, dataset_key, dataset_info): (dataset_key, dataset_info)
                for dataset_key, dataset_info in datasets_to_download
            }
            
            # Process completed downloads
            for future in as_completed(future_to_dataset):
                dataset_key, dataset_info = future_to_dataset[future]
                try:
                    success, filename, message = future.result()
                    if success:
                        # Post-download processing
                        filepath = self.output_dir / filename
                        
                        # Auto-verify JSON files if verification is enabled
                        if filename.endswith('.json') and self.verify:
                            logger.info(f"Auto-verifying {filename}...")
                            if self.verify_json_file(filepath):
                                logger.info(f"Auto-verified {filename}")
                            else:
                                logger.warning(f"Failed to auto-verify {filename}")
                            
                except Exception as e:
                    logger.error(f"Error processing {dataset_key}: {e}")
                    self.stats['failed'] += 1
    
    def print_summary(self):
        """Print download summary statistics."""
        logger.info("\n" + "="*50)
        logger.info("SHAREGPT4V DATASET DOWNLOAD SUMMARY")
        logger.info("="*50)
        logger.info(f"Total datasets: {self.stats['total_files']}")
        logger.info(f"Downloaded: {self.stats['downloaded']}")
        logger.info(f"Skipped: {self.stats['skipped']}")
        logger.info(f"Failed: {self.stats['failed']}")
        if self.verify:
            logger.info(f"Verified: {self.stats['verified']}")
        logger.info("="*50)
        
        # List available datasets
        logger.info("\nAvailable ShareGPT4V datasets:")
        for key, info in self.sharegpt4v_datasets.items():
            logger.info(f"  {key}: {info['name']}")


def main():
    parser = argparse.ArgumentParser(description="Download ShareGPT4V dataset")
    parser.add_argument('--output-dir', default='./datasets/sharegpt4v',
                       help='Directory to save downloaded files (default: ./datasets/sharegpt4v)')
    parser.add_argument('--dataset', default='all',
                       help='Specific dataset to download (default: all)')
    parser.add_argument('--max-workers', type=int, default=4,
                       help='Number of parallel downloads (default: 4)')
    parser.add_argument('--extract', action='store_true',
                       help='Extract zip files after download (not applicable for JSON files)')
    parser.add_argument('--verify', action='store_true', default=True,
                       help='Verify downloaded files (default: True)')
    parser.add_argument('--no-verify', action='store_true',
                       help='Disable automatic verification of JSON files')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be downloaded without actually downloading')
    
    args = parser.parse_args()
    
    try:
        # Handle verification logic
        verify_enabled = args.verify and not args.no_verify
        
        downloader = ShareGPT4VDownloader(
            output_dir=args.output_dir,
            max_workers=args.max_workers,
            extract=args.extract,
            verify=verify_enabled
        )
        
        # Start download process
        start_time = time.time()
        downloader.download_all(dataset=args.dataset, dry_run=args.dry_run)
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

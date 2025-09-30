#!/usr/bin/env python3
"""
LLaVA Dataset Downloader

This script downloads the LLaVA dataset from various sources including:
- LLaVA-Instruct-150K
- LLaVA-CC3M-Pretrain-595K
- LLaVA-CC3M-Pretrain-558K
- LLaVA-Pretrain-CC3M-595K
- LLaVA-Pretrain-CC3M-558K

Usage:
    python download_dataset_llava.py [options]

Options:
    --output-dir: Directory to save downloaded files (default: ./datasets/llava)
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
        logging.FileHandler('llava_download.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class LLaVADownloader:
    def __init__(self, output_dir, max_workers=4, extract=False, verify=False):
        self.output_dir = Path(output_dir)
        self.max_workers = max_workers
        self.extract = extract
        self.verify = verify
        
        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # LLaVA dataset information - only working repositories
        self.llava_datasets = {
            'instruct_150k': {
                'name': 'LLaVA-Instruct-150K',
                'repo_id': 'liuhaotian/LLaVA-Instruct-150K',
                'description': 'LLaVA-Instruct-150K instruction-following dataset',
                'use_hf': True,
                'download_entire_repo': True
            },
            'cc3m_pretrain_595k': {
                'name': 'LLaVA-CC3M-Pretrain-595K',
                'repo_id': 'liuhaotian/LLaVA-CC3M-Pretrain-595K',
                'description': 'LLaVA-CC3M-Pretrain-595K dataset with images and chat data',
                'use_hf': True,
                'download_entire_repo': True
            },
            'instruct_150k_with_images': {
                'name': 'LLaVA-Instruct-150K-With-Images',
                'repo_id': 'adamo1139/llava-instruct-150k-with-images',
                'description': 'LLaVA-Instruct-150K dataset with images included',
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
            return list(self.llava_datasets.items())
        elif dataset in self.llava_datasets:
            return [(dataset, self.llava_datasets[dataset])]
        else:
            available = list(self.llava_datasets.keys())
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
            
            else:
                # Single file downloads are not supported - only repository downloads
                logger.error(f"Single file downloads not supported. Dataset {dataset_info['name']} must use 'download_entire_repo': True")
                self.stats['failed'] += 1
                return False, dataset_info['name'], "Single file downloads not supported"
            
        except Exception as e:
            logger.error(f"Failed to download {dataset_info['name']}: {e}")
            self.stats['failed'] += 1
            return False, dataset_info['name'], str(e)
    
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
                # Check if repository already exists
                repo_dir = self.output_dir / dataset_info['repo_id'].replace('/', '_')
                status = "EXISTS" if repo_dir.exists() and any(repo_dir.iterdir()) else "NEW"
                
                if dataset_info.get('use_hf', False) and HF_AVAILABLE:
                    logger.info(f"  {dataset_info['name']} ({status}) - HF Hub")
                    logger.info(f"    Description: {dataset_info['description']}")
                    logger.info(f"    Repo: {dataset_info['repo_id']}")
                else:
                    logger.info(f"  {dataset_info['name']} ({status}) - HTTP")
                    logger.info(f"    Description: {dataset_info['description']}")
            return
        
        logger.info(f"Starting download of {len(datasets_to_download)} LLaVA datasets with {self.max_workers} workers")
        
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
                    success, result_name, message = future.result()
                    if success:
                        # Post-download processing for repository downloads
                        if "Repository" in result_name:
                            logger.info(f"Repository download completed: {result_name}")
                        else:
                            # Legacy single file processing (should not happen)
                            logger.warning(f"Unexpected single file download: {result_name}")
                            
                except Exception as e:
                    logger.error(f"Error processing {dataset_key}: {e}")
                    self.stats['failed'] += 1
    
    def print_summary(self):
        """Print download summary statistics."""
        logger.info("\n" + "="*50)
        logger.info("LLAVA DATASET DOWNLOAD SUMMARY")
        logger.info("="*50)
        logger.info(f"Total datasets: {self.stats['total_files']}")
        logger.info(f"Downloaded: {self.stats['downloaded']}")
        logger.info(f"Skipped: {self.stats['skipped']}")
        logger.info(f"Failed: {self.stats['failed']}")
        if self.verify:
            logger.info(f"Verified: {self.stats['verified']}")
        logger.info("="*50)
        
        # List available datasets
        logger.info("\nAvailable LLaVA datasets:")
        for key, info in self.llava_datasets.items():
            logger.info(f"  {key}: {info['name']}")


def main():
    parser = argparse.ArgumentParser(description="Download LLaVA dataset")
    parser.add_argument('--output-dir', default='./datasets/llava',
                       help='Directory to save downloaded files (default: ./datasets/llava)')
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
        
        downloader = LLaVADownloader(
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

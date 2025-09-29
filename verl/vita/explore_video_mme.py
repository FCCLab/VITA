#!/usr/bin/env python3
"""
Script to explore and read samples from the Video-MME dataset

Video-MME: The First-Ever Comprehensive Evaluation Benchmark of Multi-modal LLMs in Video Analysis
- 900 videos with 254 hours total duration
- 2,700 human-annotated question-answer pairs
- 6 primary visual domains with 30 subfields
- Duration ranges from 11 seconds to 1 hour
- Includes subtitles and audio modalities

Reference: https://github.com/MME-Benchmarks/Video-MME
"""

import os
import sys
import pandas as pd
import json
import zipfile
from pathlib import Path
import random

def explore_video_mme_dataset():
    """Explore the Video-MME dataset structure and content"""
    
    dataset_path = "/workspace/verl/vita/datasets/video-mme"
    
    print("=== Video-MME Dataset Explorer ===")
    print(f"Dataset path: {dataset_path}")
    
    # Check if dataset exists
    if not os.path.exists(dataset_path):
        print(f"❌ Dataset path not found: {dataset_path}")
        return
    
    # List all files in the dataset directory
    print("\n📁 Dataset directory contents:")
    for item in os.listdir(dataset_path):
        item_path = os.path.join(dataset_path, item)
        if os.path.isdir(item_path):
            print(f"  📂 {item}/")
        else:
            size = os.path.getsize(item_path)
            size_mb = size / (1024 * 1024)
            print(f"  📄 {item} ({size_mb:.1f} MB)")
    
    # Read the parquet file
    parquet_path = os.path.join(dataset_path, "videomme", "test-00000-of-00001.parquet")
    
    if os.path.exists(parquet_path):
        print(f"\n📊 Reading parquet file: {parquet_path}")
        
        try:
            # Read the parquet file
            df = pd.read_parquet(parquet_path)
            
            print(f"✅ Successfully loaded dataset")
            print(f"   - Total samples: {len(df)}")
            print(f"   - Columns: {list(df.columns)}")
            
            # Display basic statistics
            print(f"\n📈 Dataset Statistics:")
            print(f"   - Video IDs: {df['video_id'].nunique()} unique")
            print(f"   - Domains: {df['domain'].nunique()} unique")
            print(f"   - Task types: {df['task_type'].nunique()} unique")
            print(f"   - Sub categories: {df['sub_category'].nunique()} unique")
            
            # Show unique values for categorical columns
            print(f"\n🏷️  Unique Domains (6 primary visual domains):")
            for domain in df['domain'].unique():
                count = len(df[df['domain'] == domain])
                print(f"   - {domain}: {count} samples")
            
            print(f"\n🎯 Unique Task Types:")
            for task_type in df['task_type'].unique():
                count = len(df[df['task_type'] == task_type])
                print(f"   - {task_type}: {count} samples")
            
            # Analyze video duration distribution
            print(f"\n⏱️  Video Duration Analysis:")
            duration_counts = df['duration'].value_counts()
            print(f"   - Duration categories: {len(duration_counts)}")
            for duration, count in duration_counts.head(10).items():
                print(f"   - {duration}: {count} samples")
            
            # Analyze sub-categories (30 subfields)
            print(f"\n📂 Sub-categories (30 subfields):")
            subcat_counts = df['sub_category'].value_counts()
            print(f"   - Total sub-categories: {len(subcat_counts)}")
            for subcat, count in subcat_counts.head(15).items():
                print(f"   - {subcat}: {count} samples")
            
            # Show sample data
            print(f"\n📝 Sample Data (5 random samples):")
            sample_indices = random.sample(range(len(df)), min(5, len(df)))
            
            for i, idx in enumerate(sample_indices):
                sample = df.iloc[idx]
                print(f"\n--- Sample {i+1} ---")
                print(f"Video ID: {sample['video_id']}")
                print(f"Domain: {sample['domain']}")
                print(f"Sub Category: {sample['sub_category']}")
                print(f"Task Type: {sample['task_type']}")
                print(f"Question: {sample['question']}")
                print(f"Options: {sample['options']}")
                print(f"Answer: {sample['answer']}")
                print(f"Duration: {sample['duration']}")
                if 'url' in sample and pd.notna(sample['url']):
                    print(f"URL: {sample['url']}")
            
            # Show question length statistics
            question_lengths = df['question'].str.len()
            print(f"\n📏 Question Length Statistics:")
            print(f"   - Average length: {question_lengths.mean():.1f} characters")
            print(f"   - Min length: {question_lengths.min()} characters")
            print(f"   - Max length: {question_lengths.max()} characters")
            
            # Show answer distribution
            print(f"\n🎯 Answer Distribution:")
            answer_counts = df['answer'].value_counts()
            for answer, count in answer_counts.head(10).items():
                print(f"   - '{answer}': {count} samples")
            
            return df
            
        except Exception as e:
            print(f"❌ Error reading parquet file: {e}")
            return None
    else:
        print(f"❌ Parquet file not found: {parquet_path}")
        return None

def explore_subtitle_data():
    """Explore the subtitle.zip file if it exists"""
    
    dataset_path = "/workspace/verl/vita/datasets/video-mme"
    subtitle_zip = os.path.join(dataset_path, "subtitle.zip")
    
    if os.path.exists(subtitle_zip):
        print(f"\n📄 Exploring subtitle.zip:")
        
        try:
            with zipfile.ZipFile(subtitle_zip, 'r') as zip_ref:
                file_list = zip_ref.namelist()
                print(f"   - Contains {len(file_list)} files")
                
                # Show first few files
                print(f"   - First 10 files:")
                for file in file_list[:10]:
                    print(f"     * {file}")
                
                if len(file_list) > 10:
                    print(f"     ... and {len(file_list) - 10} more files")
                
                # Try to read a sample subtitle file
                if file_list:
                    sample_file = file_list[0]
                    print(f"\n📝 Sample subtitle file content ({sample_file}):")
                    try:
                        with zip_ref.open(sample_file) as f:
                            content = f.read().decode('utf-8', errors='ignore')
                            # Show first 500 characters
                            print(content[:500])
                            if len(content) > 500:
                                print("... (truncated)")
                    except Exception as e:
                        print(f"   Error reading sample file: {e}")
                        
        except Exception as e:
            print(f"❌ Error reading subtitle.zip: {e}")
    else:
        print(f"\n📄 subtitle.zip not found")

def explore_video_chunks():
    """Explore the video chunk files"""
    
    dataset_path = "/workspace/verl/vita/datasets/video-mme"
    
    print(f"\n🎬 Video Chunks:")
    video_chunks = [f for f in os.listdir(dataset_path) if f.startswith('videos_chunked_') and f.endswith('.zip')]
    
    if video_chunks:
        print(f"   - Found {len(video_chunks)} video chunk files")
        
        # Show total size
        total_size = 0
        for chunk in video_chunks:
            chunk_path = os.path.join(dataset_path, chunk)
            size = os.path.getsize(chunk_path)
            total_size += size
            size_gb = size / (1024**3)
            print(f"   - {chunk}: {size_gb:.2f} GB")
        
        total_size_gb = total_size / (1024**3)
        print(f"   - Total video data: {total_size_gb:.2f} GB")
        
        # Explore one chunk as an example
        if video_chunks:
            sample_chunk = video_chunks[0]
            sample_chunk_path = os.path.join(dataset_path, sample_chunk)
            
            print(f"\n🔍 Exploring {sample_chunk}:")
            try:
                with zipfile.ZipFile(sample_chunk_path, 'r') as zip_ref:
                    file_list = zip_ref.namelist()
                    print(f"   - Contains {len(file_list)} video files")
                    
                    # Show first few video files
                    video_files = [f for f in file_list if f.lower().endswith(('.mp4', '.avi', '.mov', '.mkv'))]
                    print(f"   - Video files: {len(video_files)}")
                    
                    if video_files:
                        print(f"   - First 5 video files:")
                        for video in video_files[:5]:
                            print(f"     * {video}")
                        
            except Exception as e:
                print(f"   Error exploring chunk: {e}")
    else:
        print(f"   - No video chunk files found")

def save_sample_data(df, num_samples=10):
    """Save sample data to a JSON file for further analysis"""
    
    if df is None:
        print("❌ No data to save")
        return
    
    output_path = "/workspace/verl/vita/video_mme_samples.json"
    
    # Get random samples
    sample_indices = random.sample(range(len(df)), min(num_samples, len(df)))
    samples = df.iloc[sample_indices]
    
    # Convert to dictionary format
    sample_data = []
    for idx, row in samples.iterrows():
        sample_dict = {
            'video_id': row['video_id'],
            'domain': row['domain'],
            'sub_category': row['sub_category'],
            'task_type': row['task_type'],
            'question': row['question'],
            'options': row['options'] if isinstance(row['options'], list) else list(row['options']),
            'answer': row['answer'],
            'duration': row['duration'],
            'url': row.get('url', ''),
            'question_id': row.get('question_id', '')
        }
        sample_data.append(sample_dict)
    
    # Save to JSON
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(sample_data, f, indent=2, ensure_ascii=False)
        
        print(f"\n💾 Saved {len(sample_data)} samples to: {output_path}")
        
    except Exception as e:
        print(f"❌ Error saving samples: {e}")

def create_evaluation_samples(df, num_samples=5):
    """Create evaluation-ready samples following Video-MME format"""
    
    if df is None:
        print("❌ No data to create evaluation samples")
        return
    
    print(f"\n🎯 Creating Video-MME Evaluation Samples:")
    
    # Get random samples
    sample_indices = random.sample(range(len(df)), min(num_samples, len(df)))
    samples = df.iloc[sample_indices]
    
    evaluation_samples = []
    
    for idx, row in samples.iterrows():
        # Create evaluation format following Video-MME structure
        eval_sample = {
            'video_id': row['video_id'],
            'question_id': row.get('question_id', ''),
            'domain': row['domain'],
            'sub_category': row['sub_category'],
            'task_type': row['task_type'],
            'duration': row['duration'],
            'question': row['question'],
            'options': row['options'] if isinstance(row['options'], list) else list(row['options']),
            'answer': row['answer'],
            'url': row.get('url', ''),
            # Video-MME specific fields
            'video_duration_type': categorize_duration(row['duration']),
            'has_subtitles': True,  # Video-MME includes subtitles
            'evaluation_prompt': create_evaluation_prompt(row)
        }
        evaluation_samples.append(eval_sample)
    
    # Save evaluation samples
    eval_output_path = "/workspace/verl/vita/video_mme_evaluation_samples.json"
    try:
        with open(eval_output_path, 'w', encoding='utf-8') as f:
            json.dump(evaluation_samples, f, indent=2, ensure_ascii=False)
        
        print(f"✅ Created {len(evaluation_samples)} evaluation samples")
        print(f"💾 Saved to: {eval_output_path}")
        
        # Show sample evaluation prompt
        if evaluation_samples:
            print(f"\n📝 Sample Evaluation Prompt:")
            print("=" * 50)
            print(evaluation_samples[0]['evaluation_prompt'])
            print("=" * 50)
        
    except Exception as e:
        print(f"❌ Error saving evaluation samples: {e}")

def categorize_duration(duration_str):
    """Categorize video duration into short/medium/long based on Video-MME criteria"""
    try:
        # Parse duration string (assuming format like "2:30" or "45s")
        if ':' in duration_str:
            parts = duration_str.split(':')
            if len(parts) == 2:
                minutes = int(parts[0])
                seconds = int(parts[1])
                total_seconds = minutes * 60 + seconds
            else:
                total_seconds = int(parts[0]) * 60  # assume minutes
        elif 's' in duration_str:
            total_seconds = int(duration_str.replace('s', ''))
        else:
            total_seconds = int(duration_str)
        
        # Categorize based on Video-MME criteria:
        # Short: < 2min, Medium: 4min~15min, Long: 30min~60min
        if total_seconds < 120:  # < 2 minutes
            return "short"
        elif total_seconds <= 900:  # <= 15 minutes
            return "medium"
        else:  # > 15 minutes
            return "long"
    except:
        return "unknown"

def create_evaluation_prompt(row):
    """Create evaluation prompt following Video-MME format"""
    
    # Video-MME evaluation prompt format:
    prompt = f"""This video's subtitles are listed below:
[Subtitles] 
Select the best answer to the following multiple-choice question based on the video. Respond with only the letter (A, B, C, or D) of the correct option. 
{row['question']}
"""
    
    # Add options
    options = row['options'] if isinstance(row['options'], list) else list(row['options'])
    for i, option in enumerate(options):
        letter = chr(65 + i)  # A, B, C, D
        prompt += f"{letter}. {option}\n"
    
    prompt += "The best answer is:"
    
    return prompt

def main():
    """Main function to explore the Video-MME dataset"""
    
    print("🎬 Video-MME Dataset Explorer")
    print("=" * 50)
    
    # Explore the main dataset
    df = explore_video_mme_dataset()
    
    # Explore subtitle data
    explore_subtitle_data()
    
    # Explore video chunks
    explore_video_chunks()
    
    # Save sample data
    if df is not None:
        save_sample_data(df, num_samples=20)
        create_evaluation_samples(df, num_samples=5)
    
    print(f"\n✅ Dataset exploration complete!")
    print(f"\n💡 Next steps:")
    print(f"   - Use the saved samples in video_mme_samples.json for analysis")
    print(f"   - Use video_mme_evaluation_samples.json for model evaluation")
    print(f"   - Extract video chunks for video processing")
    print(f"   - Use subtitle data for text analysis")
    print(f"   - Follow Video-MME evaluation pipeline for benchmarking")
    print(f"\n📚 Reference: https://github.com/MME-Benchmarks/Video-MME")

if __name__ == "__main__":
    main()

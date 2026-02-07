#!/usr/bin/env python3
import boto3
import argparse
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

def get_functions_by_runtime(lambda_client, old_runtime):
    """Get all Lambda functions with specified runtime."""
    functions = []
    paginator = lambda_client.get_paginator('list_functions')
    
    for page in paginator.paginate():
        for func in page['Functions']:
            if func['Runtime'] == old_runtime:
                functions.append(func['FunctionName'])
    
    return functions

def update_function_runtime(lambda_client, function_name, new_runtime, dry_run=False):
    """Update a single Lambda function's runtime."""
    try:
        if dry_run:
            print(f"[DRY RUN] Would update: {function_name}")
            return {'status': 'success', 'function': function_name}
        
        lambda_client.update_function_configuration(
            FunctionName=function_name,
            Runtime=new_runtime
        )
        print(f"✓ Updated: {function_name}")
        return {'status': 'success', 'function': function_name}
    
    except Exception as e:
        print(f"✗ Failed: {function_name} - {str(e)}")
        return {'status': 'failed', 'function': function_name, 'error': str(e)}

def main():
    parser = argparse.ArgumentParser(description='Update Lambda runtimes at scale')
    parser.add_argument('--old-runtime', required=True, help='Current runtime (e.g., python3.8)')
    parser.add_argument('--new-runtime', required=True, help='Target runtime (e.g., python3.11)')
    parser.add_argument('--region', default='us-east-1', help='AWS region')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without applying')
    parser.add_argument('--batch-size', type=int, default=10, help='Number of concurrent updates')
    parser.add_argument('--delay', type=float, default=0.5, help='Delay between batches (seconds)')
    
    args = parser.parse_args()
    
    lambda_client = boto3.client('lambda', region_name=args.region)
    
    print(f"Scanning for functions with runtime: {args.old_runtime}")
    functions = get_functions_by_runtime(lambda_client, args.old_runtime)
    
    if not functions:
        print("No functions found with specified runtime.")
        return
    
    print(f"\nFound {len(functions)} functions to update")
    
    if args.dry_run:
        print("\n=== DRY RUN MODE ===")
    
    results = {'success': [], 'failed': []}
    
    with ThreadPoolExecutor(max_workers=args.batch_size) as executor:
        futures = {
            executor.submit(update_function_runtime, lambda_client, func, args.new_runtime, args.dry_run): func 
            for func in functions
        }
        
        for future in as_completed(futures):
            result = future.result()
            if result['status'] == 'success':
                results['success'].append(result['function'])
            else:
                results['failed'].append(result)
            
            time.sleep(args.delay)
    
    print(f"\n=== Summary ===")
    print(f"Successful: {len(results['success'])}")
    print(f"Failed: {len(results['failed'])}")
    
    if results['failed']:
        print("\nFailed functions:")
        for fail in results['failed']:
            print(f"  - {fail['function']}: {fail['error']}")

if __name__ == '__main__':
    main()

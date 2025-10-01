#!/usr/bin/env python3
"""
Network Drive Scanner
Scans a network drive for folders containing EngOnly subfolders with SO_ prefixed folders.
"""

import os
import sys
from pathlib import Path
import argparse
from typing import List, Set


def scan_for_so_folders(network_path: str) -> List[str]:
    """
    Scan network drive for main folders that contain EngOnly subfolders with SO_ prefixed folders.
    
    Args:
        network_path: Path to the network drive to scan
        
    Returns:
        List of main folder names that contain the specified structure
    """
    matching_folders = []
    network_path = Path(network_path)
    
    if not network_path.exists():
        print(f"Error: Network path '{network_path}' does not exist or is not accessible.")
        return []
    
    if not network_path.is_dir():
        print(f"Error: '{network_path}' is not a directory.")
        return []
    
    print(f"Scanning network drive: {network_path}")
    print("-" * 50)
    
    try:
        # Get all folders in the network drive
        main_folders = [item for item in network_path.iterdir() if item.is_dir()]
        print(f"Found {len(main_folders)} main folders to scan...")
        
        for main_folder in main_folders:
            try:
                print(f"Checking: {main_folder.name}", end=" ... ")
                
                # Check if EngOnly folder exists
                engonly_path = main_folder / "EngOnly"
                
                if engonly_path.exists() and engonly_path.is_dir():
                    # Look for folders beginning with SO_ inside EngOnly
                    so_folders = []
                    try:
                        for item in engonly_path.iterdir():
                            if item.is_dir() and item.name.startswith("SO_"):
                                so_folders.append(item.name)
                    except PermissionError:
                        print("Permission denied accessing EngOnly")
                        continue
                    except Exception as e:
                        print(f"Error accessing EngOnly: {e}")
                        continue
                    
                    if so_folders:
                        matching_folders.append(main_folder.name)
                        print(f"✓ Found {len(so_folders)} SO_ folder(s): {', '.join(so_folders)}")
                    else:
                        print("EngOnly exists but no SO_ folders found")
                else:
                    print("No EngOnly folder")
                    
            except PermissionError:
                print("Permission denied")
                continue
            except Exception as e:
                print(f"Error: {e}")
                continue
    
    except PermissionError:
        print(f"Error: Permission denied accessing '{network_path}'")
        return []
    except Exception as e:
        print(f"Error scanning network path: {e}")
        return []
    
    return matching_folders


def main():
    """Main function to run the network drive scanner."""
    parser = argparse.ArgumentParser(
        description="Scan network drive for folders with EngOnly/SO_ structure",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python network_drive_scanner.py \\\\server\\share
  python network_drive_scanner.py Z:\\
  python network_drive_scanner.py "\\\\192.168.1.100\\shared"
        """
    )
    
    parser.add_argument(
        "network_path",
        help="Path to the network drive to scan (e.g., \\\\server\\share or Z:\\)"
    )
    
    parser.add_argument(
        "--output",
        "-o",
        help="Output file to save results (optional)"
    )
    
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose output"
    )
    
    args = parser.parse_args()
    
    # Scan for matching folders
    matching_folders = scan_for_so_folders(args.network_path)
    
    # Display results
    print("\n" + "=" * 60)
    print("SCAN RESULTS")
    print("=" * 60)
    
    if matching_folders:
        print(f"\nFound {len(matching_folders)} main folder(s) with EngOnly/SO_ structure:")
        print()
        for i, folder in enumerate(matching_folders, 1):
            print(f"{i:3d}. {folder}")
        
        # Save to file if specified
        if args.output:
            try:
                output_path = Path(args.output)
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write("Network Drive Scanner Results\n")
                    f.write(f"Scanned Path: {args.network_path}\n")
                    f.write(f"Found {len(matching_folders)} matching folders:\n\n")
                    for folder in matching_folders:
                        f.write(f"{folder}\n")
                print(f"\nResults saved to: {output_path}")
            except Exception as e:
                print(f"Error saving to file: {e}")
    else:
        print("\nNo folders found with the specified EngOnly/SO_ structure.")
    
    print(f"\nScan completed.")


if __name__ == "__main__":
    main()

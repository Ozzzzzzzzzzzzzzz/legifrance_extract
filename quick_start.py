#!/usr/bin/env python3
"""
Quick Start Examples for Legifrance Extraction
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

# Example configurations for common use cases

def create_custom_config_recent_laws():
    """Create config for extracting recent laws and decrees"""
    config = {
        "extraction_profiles": {
            "recent_laws": {
                "description": "Extract laws and decrees from the last 90 days",
                "collections": ["JORF", "LODA"],
                "filters": {
                    "datePublication": {
                        "start": (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d"),
                        "end": datetime.now().strftime("%Y-%m-%d")
                    },
                    "typeSigle": ["LOI", "DECRET", "ORDONNANCE"]
                },
                "max_documents": 500
            }
        }
    }
    
    with open("config_recent_laws.json", "w") as f:
        json.dump(config, f, indent=2)
    
    print("Created config_recent_laws.json")
    print("Run: python advanced_extractor.py --config config_recent_laws.json --profile recent_laws")


def create_custom_config_environmental_law():
    """Create config for environmental law extraction"""
    config = {
        "extraction_profiles": {
            "environmental": {
                "description": "Extract environmental and climate law documents",
                "collections": ["CODE", "LODA", "JORF", "CETAT"],
                "query": "environnement climat écologie biodiversité pollution énergie renouvelable transition écologique",
                "filters": {
                    "datePublication": {
                        "start": "2020-01-01",
                        "end": datetime.now().strftime("%Y-%m-%d")
                    }
                },
                "max_documents": 1000
            }
        }
    }
    
    with open("config_environmental.json", "w") as f:
        json.dump(config, f, indent=2)
    
    print("Created config_environmental.json")
    print("Run: python advanced_extractor.py --config config_environmental.json --profile environmental")


def create_custom_config_labor_code():
    """Create config for extracting the Labor Code"""
    config = {
        "extraction_profiles": {
            "labor_code": {
                "description": "Extract the complete Labor Code (Code du travail)",
                "collections": ["CODE"],
                "filters": {
                    "textId": "LEGITEXT000006072050",  # Labor Code ID
                    "etatArticle": "VIGUEUR"  # Only active articles
                },
                "max_documents": None  # Get all articles
            }
        }
    }
    
    with open("config_labor_code.json", "w") as f:
        json.dump(config, f, indent=2)
    
    print("Created config_labor_code.json")
    print("Run: python advanced_extractor.py --config config_labor_code.json --profile labor_code")


def create_custom_config_cnil_gdpr():
    """Create config for GDPR/CNIL decisions"""
    config = {
        "extraction_profiles": {
            "gdpr_cnil": {
                "description": "Extract CNIL decisions related to GDPR",
                "collections": ["CNIL"],
                "query": "RGPD données personnelles protection privacy traitement",
                "filters": {
                    "datePublication": {
                        "start": "2018-05-25",  # GDPR enforcement date
                        "end": datetime.now().strftime("%Y-%m-%d")
                    }
                },
                "max_documents": 500
            }
        }
    }
    
    with open("config_gdpr.json", "w") as f:
        json.dump(config, f, indent=2)
    
    print("Created config_gdpr.json")
    print("Run: python advanced_extractor.py --config config_gdpr.json --profile gdpr_cnil")


def test_basic_extraction():
    """Test extraction with a minimal set of documents"""
    print("\n" + "="*60)
    print("QUICK TEST - Extract 5 documents from each collection")
    print("="*60)
    
    import subprocess
    
    # Run basic extractor in test mode
    cmd = ["python", "legifrance_extractor.py", "--test-mode", "--max-documents", "5"]
    
    print(f"Running: {' '.join(cmd)}")
    print("This will extract 5 documents from each collection for testing...")
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        print(result.stdout)
        if result.returncode != 0:
            print("Error:", result.stderr)
    except subprocess.TimeoutExpired:
        print("Test extraction timed out after 5 minutes")
    except FileNotFoundError:
        print("Make sure Python is installed and legifrance_extractor.py is in the current directory")


def analyze_excel_documentation():
    """Analyze the Excel documentation to show available fields"""
    try:
        import pandas as pd
        
        excel_file = "/mnt/user-data/uploads/description-des-tris-et-filtres-de-l-api.xlsx"
        
        print("\n" + "="*60)
        print("AVAILABLE COLLECTIONS AND FIELDS FROM API DOCUMENTATION")
        print("="*60)
        
        # Read all sheets
        all_sheets = pd.read_excel(excel_file, sheet_name=None)
        
        # Collections with search capabilities
        search_collections = ['JORF', 'CODE', 'LODA', 'CIRC', 'CONSTIT', 
                             'CETAT', 'JURI', 'JUFI', 'KALI', 'ACCO', 'CNIL']
        
        for collection in search_collections:
            if collection in all_sheets or collection.lower() in [s.lower() for s in all_sheets.keys()]:
                print(f"\n{collection}:")
                print("-" * 40)
                
                # Find the sheet (case-insensitive)
                sheet_name = collection
                for sheet in all_sheets.keys():
                    if sheet.upper() == collection.upper() or sheet == collection:
                        sheet_name = sheet
                        break
                
                if sheet_name in all_sheets:
                    df = all_sheets[sheet_name]
                    
                    # Extract search fields
                    search_fields = []
                    filters = []
                    
                    for _, row in df.iterrows():
                        if pd.notna(row.iloc[1]):
                            value = str(row.iloc[1])
                            if value.isupper() and len(value) > 2:
                                if 'filtre' in str(row.iloc[0]).lower() or 'Nom du filtre' in str(row.iloc[0]):
                                    # This is a filter
                                    if pd.notna(row.iloc[0]) and 'Nom du filtre' not in str(row.iloc[0]):
                                        filters.append(f"  - {row.iloc[0]}: {value}")
                                else:
                                    # This is a search field
                                    if pd.notna(row.iloc[0]) and 'champ' not in str(row.iloc[0]).lower():
                                        search_fields.append(f"  - {row.iloc[0]}: {value}")
                    
                    if search_fields:
                        print("Search Fields:")
                        for field in search_fields[:10]:  # Limit to first 10
                            print(field)
                    
                    if filters:
                        print("\nFilters:")
                        for filter_item in filters[:10]:  # Limit to first 10
                            print(filter_item)
        
    except ImportError:
        print("pandas not installed. Run: pip install pandas openpyxl")
    except Exception as e:
        print(f"Error analyzing Excel file: {e}")


def main():
    """Main menu for quick start examples"""
    print("\n" + "="*60)
    print("LEGIFRANCE EXTRACTOR - QUICK START EXAMPLES")
    print("="*60)
    
    print("\nSelect an option:")
    print("1. Run a quick test (5 documents per collection)")
    print("2. Create config for recent laws and decrees")
    print("3. Create config for environmental law")
    print("4. Create config for Labor Code extraction")
    print("5. Create config for GDPR/CNIL decisions")
    print("6. Show available collections and fields")
    print("7. Create all example configs")
    print("0. Exit")
    
    while True:
        choice = input("\nEnter your choice (0-7): ").strip()
        
        if choice == "1":
            test_basic_extraction()
            break
        elif choice == "2":
            create_custom_config_recent_laws()
            break
        elif choice == "3":
            create_custom_config_environmental_law()
            break
        elif choice == "4":
            create_custom_config_labor_code()
            break
        elif choice == "5":
            create_custom_config_cnil_gdpr()
            break
        elif choice == "6":
            analyze_excel_documentation()
            break
        elif choice == "7":
            print("\nCreating all example configurations...")
            create_custom_config_recent_laws()
            create_custom_config_environmental_law()
            create_custom_config_labor_code()
            create_custom_config_cnil_gdpr()
            print("\nAll configurations created!")
            break
        elif choice == "0":
            print("Exiting...")
            break
        else:
            print("Invalid choice. Please enter a number between 0 and 7.")
    
    print("\n" + "="*60)
    print("NEXT STEPS:")
    print("="*60)
    print("\n1. Install dependencies:")
    print("   pip install -r requirements.txt")
    print("\n2. Run a test extraction:")
    print("   python legifrance_extractor.py --test-mode")
    print("\n3. Use an extraction profile:")
    print("   python advanced_extractor.py --profile recent")
    print("\n4. Check the README.md for detailed documentation")
    print("="*60)


if __name__ == "__main__":
    main()

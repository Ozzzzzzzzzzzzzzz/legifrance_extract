#!/usr/bin/env python3
"""
Legifrance API Legal Text Extractor
Extracts all available legal texts from the French Legifrance API
"""

import requests
import json
import time
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging
from pathlib import Path
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('legifrance_extraction.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class LegiFranceExtractor:
    """Main extractor class for Legifrance API"""
    
    # API Configuration
    BASE_URL = "https://api.piste.gouv.fr/dila/legifrance-beta/lf-engine-app/"
    
    # Define all available collections (fonds) from the documentation
    COLLECTIONS = {
        'JORF': {
            'name': 'Journal Officiel',
            'search_fields': ['ALL', 'TITLE', 'NOR', 'NUM', 'NUM_ARTICLE', 'ARTICLE', 'VISA', 'NOTICE', 'VISA_NOTICE'],
            'filters': {
                'datePublication': 'DATE_PUBLICATION',
                'dateSignature': 'DATE_SIGNATURE',
                'typeSigle': 'TYPE_SIGLE',
                'facetteTypologie': 'TYPE_TYPOLOGIE',
                'facetteMinisteres': 'MINISTERES',
                'dateVersion': 'DATE_VERSION'
            },
            'consult_endpoint': 'consult/jorf',
            'id_field': 'textCid'
        },
        'CODE': {
            'name': 'Codes',
            'search_fields': ['ALL', 'TITLE', 'TABLE', 'NUM_ARTICLE', 'ARTICLE'],
            'filters': {
                'etatArticle': 'ARTICLE_LEGAL_STATUS',
                'dateVersion': 'DATE_VERSION'
            },
            'consult_endpoint': 'consult/code',
            'id_field': 'textId',
            'requires_date': True
        },
        'LODA': {
            'name': 'Textes consolidés (Lois et Décrets)',
            'search_fields': ['ALL', 'TITLE', 'NOR', 'NUM', 'NUM_ARTICLE', 'ARTICLE', 'VISA', 'NOTICE', 'VISA_NOTICE'],
            'filters': {
                'datePublication': 'DATE_PUBLICATION',
                'dateSignature': 'DATE_SIGNATURE',
                'typeSigle': 'TYPE_SIGLE',
                'natureText': 'NATURE_TEXTE',
                'facetteMinisteres': 'MINISTERES',
                'etatTexte': 'LEGAL_STATUS',
                'etatArticle': 'ARTICLE_LEGAL_STATUS',
                'dateVersion': 'DATE_VERSION'
            },
            'consult_endpoint': 'consult/lawDecree',
            'id_field': 'textId',
            'requires_date': True
        },
        'CIRC': {
            'name': 'Circulaires',
            'search_fields': ['ALL', 'TITLE', 'NOR', 'RESUME_CIRC', 'TEXTE_REF'],
            'filters': {
                'dateMEL': 'DATE_MEL',
                'dateSignature': 'DATE_SIGNATURE',
                'facetteMinisteres': 'MINISTERES',
                'facetteStatut': 'STATUT'
            },
            'consult_endpoint': 'consult/circulaire',
            'id_field': 'id'
        },
        'CONSTIT': {
            'name': 'Constitution',
            'search_fields': ['ALL', 'TITLE', 'NUM_DEC', 'TEXTE'],
            'filters': {
                'natureConstit': 'NATURE_CONSTIT',
                'natureNormeAutre': 'NATURE_NORME_AUTRE',
                'dateDecision': 'DATE_DECISION'
            },
            'consult_endpoint': 'consult/constit',
            'id_field': 'textId'
        },
        'CETAT': {
            'name': 'Conseil d\'État',
            'search_fields': ['ALL', 'TITLE', 'NUM_DEC', 'ABSTRATS', 'TEXTE', 'RESUMES'],
            'filters': {
                'juridiction': 'JURIDICTION_NATURE',
                'dateDecision': 'DATE_DECISION'
            },
            'consult_endpoint': 'consult/cetat',
            'id_field': 'textId'
        },
        'JURI': {
            'name': 'Juridictions judiciaires',
            'search_fields': ['ALL', 'TITLE', 'ABSTRATS', 'NUM_AFFAIRE', 'TEXTE', 'RESUMES'],
            'filters': {
                'juridictionJudiciaire': 'JURIDICTION_JUDICIAIRE',
                'dateDecision': 'DATE_DECISION',
                'facetteMatiere': 'MATIERE'
            },
            'consult_endpoint': 'consult/juri',
            'id_field': 'textId'
        },
        'JUFI': {
            'name': 'Juridictions financières',
            'search_fields': ['ALL', 'TITLE', 'NUM_DEC', 'ABSTRATS', 'TEXTE'],
            'filters': {
                'publiRecueil': 'PUBLICATION_RECUEIL',
                'juridiction': 'JURIDICTION_NATURE',
                'dateDecision': 'DATE_DECISION'
            },
            'consult_endpoint': 'consult/jufi',
            'id_field': 'textId'
        },
        'KALI': {
            'name': 'Conventions collectives',
            'search_fields': ['ALL', 'TITLE', 'IDCC', 'MOTS_CLES', 'ARTICLE'],
            'filters': {
                'etatTexte': 'LEGAL_STATUS',
                'etatArticle': 'ARTICLE_LEGAL_STATUS',
                'idcc': 'IDCC'
            },
            'consult_endpoints': {
                'text': 'consult/kaliText',
                'cont': 'consult/kaliCont'
            },
            'id_field': 'id'
        },
        'ACCO': {
            'name': 'Accords d\'entreprise',
            'search_fields': ['ALL', 'TITLE', 'RAISON_SOCIALE', 'IDCC'],
            'filters': {
                'theme': 'THEME',
                'syndicat': 'SIGNATAIRE',
                'dateSignature': 'DATE_SIGNATURE'
            },
            'consult_endpoint': 'consult/acco',
            'id_field': 'id'
        },
        'CNIL': {
            'name': 'CNIL',
            'search_fields': ['ALL', 'TITLE', 'NOR', 'TEXTE', 'NUM_DELIB'],
            'filters': {
                'facetteNature': 'TYPE',
                'datePublication': 'DATE_PUBLICATION'
            },
            'consult_endpoint': 'consult/cnil',
            'id_field': 'textId'
        }
    }
    
    def __init__(self, api_key: Optional[str] = None, output_dir: str = "legifrance_data"):
        """
        Initialize the extractor
        
        Args:
            api_key: Optional API key if required
            output_dir: Directory to save extracted data
        """
        self.api_key = api_key
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Session for connection pooling
        self.session = requests.Session()
        if api_key:
            self.session.headers['Authorization'] = f'Bearer {api_key}'
        self.session.headers['User-Agent'] = 'LegiFrance-Extractor/1.0'
        
        # Rate limiting
        self.rate_limit_delay = 0.5  # seconds between requests
        self.last_request_time = 0
        
        # Statistics
        self.stats = {
            'total_documents': 0,
            'successful_extractions': 0,
            'failed_extractions': 0,
            'errors': []
        }
    
    def _rate_limit(self):
        """Implement rate limiting"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit_delay:
            time.sleep(self.rate_limit_delay - elapsed)
        self.last_request_time = time.time()
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None, 
                     method: str = 'GET', max_retries: int = 3) -> Optional[Dict]:
        """
        Make HTTP request with retry logic
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            method: HTTP method
            max_retries: Maximum number of retries
            
        Returns:
            JSON response or None if failed
        """
        url = urljoin(self.BASE_URL, endpoint)
        
        for attempt in range(max_retries):
            try:
                self._rate_limit()
                
                if method == 'GET':
                    response = self.session.get(url, params=params, timeout=30)
                elif method == 'POST':
                    response = self.session.post(url, json=params, timeout=30)
                else:
                    raise ValueError(f"Unsupported method: {method}")
                
                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 429:  # Rate limited
                    wait_time = int(response.headers.get('Retry-After', 60))
                    logger.warning(f"Rate limited. Waiting {wait_time} seconds...")
                    time.sleep(wait_time)
                elif response.status_code >= 500:  # Server error
                    logger.warning(f"Server error {response.status_code}. Retrying...")
                    time.sleep(2 ** attempt)
                else:
                    logger.error(f"Request failed: {response.status_code} - {response.text}")
                    return None
                    
            except requests.exceptions.RequestException as e:
                logger.error(f"Request exception on attempt {attempt + 1}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                    
        return None
    
    def search_collection(self, collection_key: str, 
                         search_query: str = "*",
                         filters: Optional[Dict] = None,
                         page_size: int = 100,
                         max_pages: Optional[int] = None) -> List[Dict]:
        """
        Search a specific collection
        
        Args:
            collection_key: Key of the collection to search
            search_query: Search query (default: "*" for all)
            filters: Additional filters to apply
            page_size: Number of results per page
            max_pages: Maximum number of pages to retrieve
            
        Returns:
            List of search results
        """
        collection = self.COLLECTIONS.get(collection_key)
        if not collection:
            logger.error(f"Unknown collection: {collection_key}")
            return []
        
        logger.info(f"Searching {collection['name']} collection...")
        
        results = []
        page = 1
        total_pages = 1
        
        while page <= total_pages and (max_pages is None or page <= max_pages):
            # Build search parameters
            params = {
                'fond': collection_key,
                'recherche': search_query,
                'typePagination': 'DEFAULT',
                'pageNumber': page,
                'pageSize': page_size,
                'sort': 'PERTINENCE',
                'facette': 'true'
            }
            
            # Add filters if provided
            if filters:
                params.update(filters)
            
            # Make search request
            response = self._make_request('search', params=params)
            
            if not response:
                logger.error(f"Failed to search {collection_key} page {page}")
                break
            
            # Extract results
            if 'results' in response:
                page_results = response.get('results', [])
                results.extend(page_results)
                logger.info(f"Retrieved {len(page_results)} results from page {page}")
                
                # Update pagination info
                total_results = response.get('totalResultNumber', 0)
                total_pages = (total_results + page_size - 1) // page_size
                
                if page == 1:
                    logger.info(f"Total results for {collection_key}: {total_results}")
            else:
                logger.warning(f"No results field in response for {collection_key}")
                break
            
            page += 1
            
        logger.info(f"Total documents found in {collection_key}: {len(results)}")
        return results
    
    def get_document_content(self, collection_key: str, document_id: str, 
                           additional_params: Optional[Dict] = None) -> Optional[Dict]:
        """
        Retrieve full content of a document
        
        Args:
            collection_key: Collection key
            document_id: Document identifier
            additional_params: Additional parameters required by some endpoints
            
        Returns:
            Document content or None if failed
        """
        collection = self.COLLECTIONS.get(collection_key)
        if not collection:
            return None
        
        # Prepare parameters
        params = {}
        
        # Handle different endpoint structures
        if 'consult_endpoints' in collection:  # Special case for KALI
            endpoint = collection['consult_endpoints'].get('text', 'consult/kaliText')
        else:
            endpoint = collection.get('consult_endpoint')
        
        if not endpoint:
            logger.error(f"No consult endpoint for {collection_key}")
            return None
        
        # Set the ID parameter
        id_field = collection.get('id_field', 'id')
        params[id_field] = document_id
        
        # Add date if required (for CODE and LODA)
        if collection.get('requires_date'):
            params['date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Add any additional parameters
        if additional_params:
            params.update(additional_params)
        
        # Make request
        content = self._make_request(endpoint, params=params)
        
        if content:
            self.stats['successful_extractions'] += 1
        else:
            self.stats['failed_extractions'] += 1
            
        return content
    
    def save_document(self, collection_key: str, document_id: str, 
                      content: Dict, metadata: Optional[Dict] = None):
        """
        Save document to file
        
        Args:
            collection_key: Collection key
            document_id: Document identifier
            content: Document content
            metadata: Additional metadata
        """
        # Create collection directory
        collection_dir = self.output_dir / collection_key
        collection_dir.mkdir(exist_ok=True)
        
        # Prepare document data
        document_data = {
            'id': document_id,
            'collection': collection_key,
            'extracted_at': datetime.now().isoformat(),
            'content': content
        }
        
        if metadata:
            document_data['metadata'] = metadata
        
        # Save as JSON
        filename = collection_dir / f"{document_id.replace('/', '_')}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(document_data, f, ensure_ascii=False, indent=2)
        
        self.stats['total_documents'] += 1
    
    def extract_collection(self, collection_key: str, 
                          max_documents: Optional[int] = None,
                          filters: Optional[Dict] = None):
        """
        Extract all documents from a collection
        
        Args:
            collection_key: Collection to extract
            max_documents: Maximum number of documents to extract
            filters: Filters to apply to search
        """
        logger.info(f"Starting extraction for {collection_key}")
        
        # Search for documents
        search_results = self.search_collection(
            collection_key, 
            filters=filters,
            max_pages=None if max_documents is None else (max_documents // 100) + 1
        )
        
        if not search_results:
            logger.warning(f"No results found for {collection_key}")
            return
        
        # Limit results if needed
        if max_documents:
            search_results = search_results[:max_documents]
        
        logger.info(f"Extracting {len(search_results)} documents from {collection_key}")
        
        # Extract each document
        for i, result in enumerate(search_results, 1):
            try:
                # Extract document ID
                doc_id = result.get('id') or result.get('cid') or result.get('nor')
                
                if not doc_id:
                    logger.warning(f"No ID found for document in {collection_key}")
                    continue
                
                logger.info(f"[{i}/{len(search_results)}] Extracting {doc_id}")
                
                # Get full content
                content = self.get_document_content(collection_key, doc_id)
                
                if content:
                    # Save document
                    self.save_document(
                        collection_key,
                        doc_id,
                        content,
                        metadata=result
                    )
                else:
                    logger.warning(f"Failed to retrieve content for {doc_id}")
                    
            except Exception as e:
                logger.error(f"Error processing document: {e}")
                self.stats['errors'].append(str(e))
                continue
    
    def extract_all_collections(self, collections: Optional[List[str]] = None,
                               max_per_collection: Optional[int] = None):
        """
        Extract documents from all or specified collections
        
        Args:
            collections: List of collection keys to extract (None for all)
            max_per_collection: Maximum documents per collection
        """
        if collections is None:
            collections = list(self.COLLECTIONS.keys())
        
        logger.info(f"Starting extraction for {len(collections)} collections")
        
        for collection_key in collections:
            try:
                self.extract_collection(collection_key, max_documents=max_per_collection)
            except Exception as e:
                logger.error(f"Failed to extract {collection_key}: {e}")
                self.stats['errors'].append(f"{collection_key}: {str(e)}")
    
    def generate_report(self):
        """Generate extraction report"""
        report_file = self.output_dir / "extraction_report.json"
        
        report = {
            'extraction_date': datetime.now().isoformat(),
            'statistics': self.stats,
            'collections_processed': []
        }
        
        # Add collection statistics
        for collection_key in self.COLLECTIONS:
            collection_dir = self.output_dir / collection_key
            if collection_dir.exists():
                doc_count = len(list(collection_dir.glob('*.json')))
                report['collections_processed'].append({
                    'collection': collection_key,
                    'document_count': doc_count
                })
        
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"Report saved to {report_file}")
        
        # Print summary
        print("\n" + "="*60)
        print("EXTRACTION SUMMARY")
        print("="*60)
        print(f"Total documents extracted: {self.stats['total_documents']}")
        print(f"Successful extractions: {self.stats['successful_extractions']}")
        print(f"Failed extractions: {self.stats['failed_extractions']}")
        print(f"Errors encountered: {len(self.stats['errors'])}")
        print("="*60)


def main():
    """Main execution function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Extract legal texts from Legifrance API')
    parser.add_argument('--collections', nargs='+', 
                       help='Specific collections to extract (default: all)')
    parser.add_argument('--max-documents', type=int, 
                       help='Maximum documents per collection')
    parser.add_argument('--output-dir', default='legifrance_data',
                       help='Output directory (default: legifrance_data)')
    parser.add_argument('--api-key', help='API key if required')
    parser.add_argument('--test-mode', action='store_true',
                       help='Test mode: extract only 10 documents per collection')
    
    args = parser.parse_args()
    
    # Initialize extractor
    extractor = LegiFranceExtractor(
        api_key=args.api_key,
        output_dir=args.output_dir
    )
    
    # Set limits for test mode
    if args.test_mode:
        max_docs = 10
        logger.info("Running in test mode - extracting 10 documents per collection")
    else:
        max_docs = args.max_documents
    
    # Start extraction
    try:
        extractor.extract_all_collections(
            collections=args.collections,
            max_per_collection=max_docs
        )
    finally:
        # Generate report
        extractor.generate_report()


if __name__ == "__main__":
    main()

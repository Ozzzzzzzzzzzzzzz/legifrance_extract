#!/usr/bin/env python3
"""
Advanced Legifrance Extractor with Parallel Processing and Multiple Export Formats
"""

import json
import sqlite3
import csv
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from datetime import datetime, timedelta
import pandas as pd
from pathlib import Path
import logging
from typing import Dict, List, Optional, Any, Tuple
import time
import hashlib
from dataclasses import dataclass, asdict
import threading
from queue import Queue
import requests
from urllib.parse import urljoin

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class Document:
    """Data class for legal documents"""
    id: str
    collection: str
    title: Optional[str]
    date_published: Optional[str]
    date_extracted: str
    content: Dict
    metadata: Dict
    url: Optional[str] = None
    hash: Optional[str] = None
    
    def calculate_hash(self):
        """Calculate content hash for deduplication"""
        content_str = json.dumps(self.content, sort_keys=True)
        self.hash = hashlib.sha256(content_str.encode()).hexdigest()
        return self.hash


class AdvancedLegiFranceExtractor:
    """Advanced extractor with parallel processing and multiple export formats"""
    
    def __init__(self, config_file: str = "config.json"):
        """Initialize with configuration file"""
        with open(config_file, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.base_url = self.config['api_settings']['base_url']
        self.session = self._create_session()
        
        # Thread-safe queue for documents
        self.document_queue = Queue()
        
        # Statistics
        self.stats = {
            'start_time': None,
            'end_time': None,
            'documents_processed': 0,
            'documents_failed': 0,
            'collections_processed': {},
            'duplicates_found': 0
        }
        
        # Deduplication set
        self.seen_hashes = set()
        self.lock = threading.Lock()
    
    def _create_session(self) -> requests.Session:
        """Create HTTP session with retry adapter"""
        session = requests.Session()
        session.headers['User-Agent'] = 'AdvancedLegiFranceExtractor/2.0'
        
        # Add retry adapter
        from requests.adapters import HTTPAdapter
        from requests.packages.urllib3.util.retry import Retry
        
        retry_strategy = Retry(
            total=self.config['api_settings']['rate_limit']['retry_attempts'],
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    def parse_date_filter(self, date_str: str) -> str:
        """Parse date string to ISO format"""
        if date_str == 'today':
            return datetime.now().strftime('%Y-%m-%d')
        elif date_str.endswith('_days_ago'):
            days = int(date_str.split('_')[0])
            date = datetime.now() - timedelta(days=days)
            return date.strftime('%Y-%m-%d')
        else:
            return date_str
    
    def search_with_pagination(self, collection: str, query: str = "*",
                              filters: Optional[Dict] = None,
                              max_results: Optional[int] = None) -> List[Dict]:
        """Search with automatic pagination"""
        results = []
        page = 1
        page_size = self.config['api_settings']['rate_limit']['batch_size']
        
        while True:
            params = {
                'fond': collection,
                'recherche': query,
                'pageNumber': page,
                'pageSize': page_size,
                'typePagination': 'DEFAULT',
                'sort': 'PERTINENCE'
            }
            
            if filters:
                # Parse date filters
                for key, value in filters.items():
                    if isinstance(value, dict):
                        if 'start' in value:
                            params[f'{key}Start'] = self.parse_date_filter(value['start'])
                        if 'end' in value:
                            params[f'{key}End'] = self.parse_date_filter(value['end'])
                    else:
                        params[key] = value
            
            try:
                # Rate limiting
                time.sleep(1 / self.config['api_settings']['rate_limit']['requests_per_second'])
                
                response = self.session.get(
                    urljoin(self.base_url, 'search'),
                    params=params,
                    timeout=self.config['api_settings']['timeout_seconds']
                )
                
                if response.status_code == 200:
                    data = response.json()
                    page_results = data.get('results', [])
                    results.extend(page_results)
                    
                    logger.info(f"{collection}: Retrieved {len(page_results)} results from page {page}")
                    
                    # Check if we have more pages
                    total_results = data.get('totalResultNumber', 0)
                    if len(results) >= total_results or not page_results:
                        break
                    
                    # Check max_results limit
                    if max_results and len(results) >= max_results:
                        results = results[:max_results]
                        break
                    
                    page += 1
                else:
                    logger.error(f"Search failed: {response.status_code}")
                    break
                    
            except Exception as e:
                logger.error(f"Search error: {e}")
                break
        
        return results
    
    def fetch_document_content(self, collection: str, doc_id: str,
                              doc_metadata: Dict) -> Optional[Document]:
        """Fetch full document content"""
        # Determine endpoint based on collection
        endpoint_map = {
            'JORF': 'consult/jorf',
            'CODE': 'consult/code',
            'LODA': 'consult/lawDecree',
            'CIRC': 'consult/circulaire',
            'CONSTIT': 'consult/constit',
            'CETAT': 'consult/cetat',
            'JURI': 'consult/juri',
            'JUFI': 'consult/jufi',
            'KALI': 'consult/kaliText',
            'ACCO': 'consult/acco',
            'CNIL': 'consult/cnil'
        }
        
        endpoint = endpoint_map.get(collection)
        if not endpoint:
            logger.error(f"Unknown collection endpoint: {collection}")
            return None
        
        # Prepare parameters
        params = self._prepare_consult_params(collection, doc_id)
        
        try:
            # Rate limiting
            time.sleep(1 / self.config['api_settings']['rate_limit']['requests_per_second'])
            
            response = self.session.get(
                urljoin(self.base_url, endpoint),
                params=params,
                timeout=self.config['api_settings']['timeout_seconds']
            )
            
            if response.status_code == 200:
                content = response.json()
                
                # Create document object
                doc = Document(
                    id=doc_id,
                    collection=collection,
                    title=doc_metadata.get('titre') or doc_metadata.get('title'),
                    date_published=doc_metadata.get('datePublication'),
                    date_extracted=datetime.now().isoformat(),
                    content=content,
                    metadata=doc_metadata,
                    url=response.url
                )
                
                # Calculate hash for deduplication
                doc.calculate_hash()
                
                # Check for duplicates
                with self.lock:
                    if doc.hash in self.seen_hashes:
                        self.stats['duplicates_found'] += 1
                        logger.debug(f"Duplicate found: {doc_id}")
                        return None
                    self.seen_hashes.add(doc.hash)
                
                return doc
            else:
                logger.error(f"Failed to fetch {doc_id}: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching {doc_id}: {e}")
            return None
    
    def _prepare_consult_params(self, collection: str, doc_id: str) -> Dict:
        """Prepare parameters for consult endpoint"""
        params = {}
        
        # Map ID field based on collection
        id_field_map = {
            'JORF': 'textCid',
            'CODE': 'textId',
            'LODA': 'textId',
            'CIRC': 'id',
            'CONSTIT': 'textId',
            'CETAT': 'textId',
            'JURI': 'textId',
            'JUFI': 'textId',
            'KALI': 'id',
            'ACCO': 'id',
            'CNIL': 'textId'
        }
        
        id_field = id_field_map.get(collection, 'id')
        params[id_field] = doc_id
        
        # Add date for collections that require it
        if collection in ['CODE', 'LODA']:
            params['date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        return params
    
    def process_collection_parallel(self, collection: str, profile: Dict,
                                   max_workers: int = 10) -> List[Document]:
        """Process collection with parallel document fetching"""
        logger.info(f"Processing collection: {collection}")
        
        # Search for documents
        filters = profile.get('filters', {})
        max_docs = profile.get('max_documents')
        
        search_results = self.search_with_pagination(
            collection,
            query=profile.get('query', '*'),
            filters=filters,
            max_results=max_docs
        )
        
        logger.info(f"Found {len(search_results)} documents in {collection}")
        
        # Fetch documents in parallel
        documents = []
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all fetch tasks
            future_to_doc = {}
            for result in search_results:
                doc_id = result.get('id') or result.get('cid') or result.get('nor')
                if doc_id:
                    future = executor.submit(
                        self.fetch_document_content,
                        collection,
                        doc_id,
                        result
                    )
                    future_to_doc[future] = doc_id
            
            # Process completed tasks
            for future in as_completed(future_to_doc):
                doc_id = future_to_doc[future]
                try:
                    document = future.result()
                    if document:
                        documents.append(document)
                        self.stats['documents_processed'] += 1
                        
                        # Update collection stats
                        if collection not in self.stats['collections_processed']:
                            self.stats['collections_processed'][collection] = 0
                        self.stats['collections_processed'][collection] += 1
                        
                        logger.debug(f"Successfully fetched: {doc_id}")
                    else:
                        self.stats['documents_failed'] += 1
                        
                except Exception as e:
                    logger.error(f"Error processing {doc_id}: {e}")
                    self.stats['documents_failed'] += 1
        
        logger.info(f"Completed {collection}: {len(documents)} documents fetched")
        return documents
    
    def export_to_json(self, documents: List[Document], output_dir: Path):
        """Export documents to JSON files"""
        if not self.config['export_formats']['json']['enabled']:
            return
        
        json_dir = output_dir / 'json'
        json_dir.mkdir(parents=True, exist_ok=True)
        
        for doc in documents:
            collection_dir = json_dir / doc.collection
            collection_dir.mkdir(exist_ok=True)
            
            filename = collection_dir / f"{doc.id.replace('/', '_')}.json"
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(
                    asdict(doc),
                    f,
                    ensure_ascii=False,
                    indent=2 if self.config['export_formats']['json']['pretty_print'] else None
                )
    
    def export_to_csv(self, documents: List[Document], output_dir: Path):
        """Export document metadata to CSV"""
        if not self.config['export_formats']['csv']['enabled']:
            return
        
        csv_dir = output_dir / 'csv'
        csv_dir.mkdir(parents=True, exist_ok=True)
        
        # Group by collection
        collections = {}
        for doc in documents:
            if doc.collection not in collections:
                collections[doc.collection] = []
            collections[doc.collection].append(doc)
        
        # Export each collection
        for collection, docs in collections.items():
            filename = csv_dir / f"{collection}.csv"
            
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                fieldnames = ['id', 'title', 'date_published', 'date_extracted', 'url', 'hash']
                
                if self.config['export_formats']['csv']['include_content']:
                    fieldnames.append('content_summary')
                
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                
                for doc in docs:
                    row = {
                        'id': doc.id,
                        'title': doc.title,
                        'date_published': doc.date_published,
                        'date_extracted': doc.date_extracted,
                        'url': doc.url,
                        'hash': doc.hash
                    }
                    
                    if self.config['export_formats']['csv']['include_content']:
                        # Add truncated content summary
                        content_str = str(doc.content)[:500]
                        row['content_summary'] = content_str
                    
                    writer.writerow(row)
    
    def export_to_sqlite(self, documents: List[Document], output_dir: Path):
        """Export documents to SQLite database"""
        if not self.config['export_formats']['sqlite']['enabled']:
            return
        
        db_path = output_dir / self.config['export_formats']['sqlite']['database_name']
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                collection TEXT,
                title TEXT,
                date_published TEXT,
                date_extracted TEXT,
                content TEXT,
                metadata TEXT,
                url TEXT,
                hash TEXT UNIQUE
            )
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_collection ON documents(collection)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_date_published ON documents(date_published)
        ''')
        
        # Insert documents
        for doc in documents:
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO documents
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    doc.id,
                    doc.collection,
                    doc.title,
                    doc.date_published,
                    doc.date_extracted,
                    json.dumps(doc.content, ensure_ascii=False),
                    json.dumps(doc.metadata, ensure_ascii=False),
                    doc.url,
                    doc.hash
                ))
            except sqlite3.IntegrityError:
                logger.debug(f"Document already in database: {doc.id}")
        
        conn.commit()
        conn.close()
        
        logger.info(f"Exported to SQLite: {db_path}")
    
    def run_extraction(self, profile_name: str, output_dir: str = "legifrance_output"):
        """Run extraction based on profile"""
        self.stats['start_time'] = datetime.now()
        
        profile = self.config['extraction_profiles'].get(profile_name)
        if not profile:
            logger.error(f"Profile not found: {profile_name}")
            return
        
        logger.info(f"Starting extraction with profile: {profile_name}")
        logger.info(f"Description: {profile['description']}")
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Determine collections to process
        if profile['collections'] == 'all':
            collections = [
                'JORF', 'CODE', 'LODA', 'CIRC', 'CONSTIT', 
                'CETAT', 'JURI', 'JUFI', 'KALI', 'ACCO', 'CNIL'
            ]
        else:
            collections = profile['collections']
        
        all_documents = []
        
        # Process each collection
        for collection in collections:
            try:
                documents = self.process_collection_parallel(
                    collection,
                    profile,
                    max_workers=10
                )
                all_documents.extend(documents)
            except Exception as e:
                logger.error(f"Failed to process {collection}: {e}")
        
        # Export to various formats
        logger.info("Exporting documents...")
        self.export_to_json(all_documents, output_path)
        self.export_to_csv(all_documents, output_path)
        self.export_to_sqlite(all_documents, output_path)
        
        self.stats['end_time'] = datetime.now()
        
        # Generate report
        self.generate_report(output_path)
    
    def generate_report(self, output_dir: Path):
        """Generate extraction report"""
        duration = self.stats['end_time'] - self.stats['start_time']
        
        report = {
            'extraction_summary': {
                'start_time': self.stats['start_time'].isoformat(),
                'end_time': self.stats['end_time'].isoformat(),
                'duration_seconds': duration.total_seconds(),
                'documents_processed': self.stats['documents_processed'],
                'documents_failed': self.stats['documents_failed'],
                'duplicates_found': self.stats['duplicates_found'],
                'success_rate': (self.stats['documents_processed'] / 
                               (self.stats['documents_processed'] + self.stats['documents_failed']) * 100
                               if (self.stats['documents_processed'] + self.stats['documents_failed']) > 0 else 0)
            },
            'collections': self.stats['collections_processed'],
            'performance': {
                'documents_per_second': self.stats['documents_processed'] / duration.total_seconds()
                if duration.total_seconds() > 0 else 0
            }
        }
        
        report_file = output_dir / 'extraction_report.json'
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
        
        # Print summary
        print("\n" + "="*70)
        print("EXTRACTION COMPLETED")
        print("="*70)
        print(f"Duration: {duration}")
        print(f"Documents processed: {self.stats['documents_processed']}")
        print(f"Documents failed: {self.stats['documents_failed']}")
        print(f"Duplicates found: {self.stats['duplicates_found']}")
        print(f"Success rate: {report['extraction_summary']['success_rate']:.2f}%")
        print(f"Performance: {report['performance']['documents_per_second']:.2f} docs/sec")
        print("\nCollections processed:")
        for collection, count in self.stats['collections_processed'].items():
            print(f"  - {collection}: {count} documents")
        print("="*70)


def main():
    """Main execution"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Advanced Legifrance Extractor')
    parser.add_argument('--profile', default='full',
                       choices=['full', 'recent', 'codes_only', 'jurisprudence', 'labor_law'],
                       help='Extraction profile to use')
    parser.add_argument('--config', default='config.json',
                       help='Configuration file path')
    parser.add_argument('--output', default='legifrance_output',
                       help='Output directory')
    
    args = parser.parse_args()
    
    extractor = AdvancedLegiFranceExtractor(config_file=args.config)
    extractor.run_extraction(args.profile, args.output)


if __name__ == "__main__":
    main()

# Legifrance API Legal Text Extractor

A comprehensive Python toolkit for extracting all legal texts from the French Legifrance API, including laws, decrees, court decisions, collective agreements, and more.

## 📚 Supported Collections

Based on the official API documentation, this extractor supports:

- **JORF** - Journal Officiel de la République Française (Official Journal)
- **CODE** - Legal codes (Civil, Criminal, Labor, etc.)
- **LODA** - Consolidated texts (Laws and Decrees)
- **CIRC** - Administrative circulars
- **CONSTIT** - Constitutional texts and decisions
- **CETAT** - Conseil d'État (Administrative Supreme Court) decisions
- **JURI** - Judicial court decisions
- **JUFI** - Financial jurisdiction decisions
- **KALI** - Collective labor agreements
- **ACCO** - Company agreements
- **CNIL** - Data protection authority decisions

## 🚀 Features

### Basic Extractor (`legifrance_extractor.py`)
- Extract documents from all collections
- Automatic pagination handling
- Rate limiting and retry logic
- Progress tracking and logging
- JSON export format
- Extraction statistics and reporting

### Advanced Extractor (`advanced_extractor.py`)
- **Parallel Processing**: Multi-threaded document fetching for faster extraction
- **Multiple Export Formats**: JSON, CSV, SQLite database
- **Extraction Profiles**: Pre-configured extraction scenarios
- **Deduplication**: Automatic detection and removal of duplicate documents
- **Date-based Filtering**: Extract documents from specific time periods
- **Search Queries**: Target specific legal topics
- **Performance Metrics**: Detailed extraction statistics

## 📦 Installation

1. Clone or download the scripts
2. Install required dependencies:

```bash
pip install -r requirements.txt
```

## 🔧 Configuration

The `config.json` file allows you to customize:
- API settings (rate limits, timeouts)
- Extraction profiles
- Export formats
- Date ranges
- Search queries
- Field mappings

### Available Extraction Profiles

- **full**: Extract all documents from all collections
- **recent**: Extract documents from the last 30 days
- **codes_only**: Extract all legal codes
- **jurisprudence**: Extract all court decisions
- **labor_law**: Extract labor law related documents

## 📖 Usage

### Basic Extraction

#### Extract all documents (test mode - 10 docs per collection):
```bash
python legifrance_extractor.py --test-mode
```

#### Extract specific collections:
```bash
python legifrance_extractor.py --collections JORF CODE LODA --max-documents 100
```

#### Full extraction (WARNING: This will take a very long time):
```bash
python legifrance_extractor.py
```

### Advanced Extraction

#### Use a predefined profile:
```bash
# Extract recent documents (last 30 days)
python advanced_extractor.py --profile recent

# Extract only legal codes
python advanced_extractor.py --profile codes_only

# Extract all jurisprudence
python advanced_extractor.py --profile jurisprudence
```

#### Custom configuration:
```bash
python advanced_extractor.py --config my_config.json --output my_output_dir
```

## 📊 Output Structure

### Basic Extractor Output
```
legifrance_data/
├── JORF/
│   ├── JORFTEXT000001234567.json
│   ├── JORFTEXT000001234568.json
│   └── ...
├── CODE/
│   ├── LEGITEXT000006070721.json
│   └── ...
├── extraction_report.json
└── legifrance_extraction.log
```

### Advanced Extractor Output
```
legifrance_output/
├── json/
│   ├── JORF/
│   ├── CODE/
│   └── ...
├── csv/
│   ├── JORF.csv
│   ├── CODE.csv
│   └── ...
├── legifrance.db (SQLite database)
├── extraction_report.json
└── legifrance_extraction.log
```

## 📝 Document Structure

Each extracted document contains:
- **id**: Unique identifier
- **collection**: Source collection
- **title**: Document title
- **date_published**: Publication date
- **date_extracted**: Extraction timestamp
- **content**: Full document content
- **metadata**: Additional metadata from search results
- **url**: API URL used for extraction
- **hash**: Content hash for deduplication

## ⚡ Performance Tips

1. **Start with Test Mode**: Always test with a small number of documents first
2. **Use Profiles**: Leverage predefined profiles for common extraction scenarios
3. **Parallel Processing**: The advanced extractor uses multi-threading (10 workers by default)
4. **Rate Limiting**: Configured to respect API limits (2 requests/second by default)
5. **Incremental Extraction**: Use date filters to extract only new documents

## 🔍 Search Examples

### Extract environmental law texts:
```python
# Modify config.json search_queries section
"environmental_law": {
  "query": "environnement climat écologie transition énergétique",
  "collections": ["CODE", "LODA", "JORF"]
}
```

### Extract GDPR-related documents:
```python
"gdpr": {
  "query": "RGPD données personnelles protection privacy",
  "collections": ["CNIL", "JORF", "CETAT"]
}
```

## 📈 Monitoring Progress

The scripts provide detailed logging:
- Console output for real-time progress
- Log file for detailed debugging
- Extraction report with statistics

Example report:
```json
{
  "extraction_summary": {
    "documents_processed": 1500,
    "documents_failed": 23,
    "duplicates_found": 47,
    "success_rate": 98.5,
    "documents_per_second": 2.3
  },
  "collections": {
    "JORF": 500,
    "CODE": 300,
    "LODA": 700
  }
}
```

## ⚠️ Important Notes

1. **API Access**: Some endpoints may require authentication. Add your API key if needed:
   ```bash
   python legifrance_extractor.py --api-key YOUR_API_KEY
   ```

2. **Large Datasets**: The complete Legifrance database contains millions of documents. Full extraction will take days/weeks and require significant storage.

3. **Legal Compliance**: Ensure you comply with Legifrance's terms of service and any applicable data usage regulations.

4. **Rate Limiting**: The scripts implement automatic rate limiting. Do not bypass these limits to avoid being blocked.

## 🐛 Troubleshooting

### Common Issues

1. **Connection Errors**: Check your internet connection and API endpoint availability
2. **Rate Limiting**: Reduce requests per second in config.json
3. **Memory Issues**: Process collections sequentially instead of in parallel
4. **Storage Issues**: Ensure sufficient disk space (several GB may be required)

### Debug Mode

Enable debug logging:
```python
logging.basicConfig(level=logging.DEBUG)
```

## 📚 Further Customization

### Adding New Collections

Edit the `COLLECTIONS` dictionary in the extractor:
```python
'NEW_COLLECTION': {
    'name': 'New Collection Name',
    'search_fields': ['ALL', 'TITLE'],
    'filters': {...},
    'consult_endpoint': 'consult/new',
    'id_field': 'id'
}
```

### Custom Export Formats

Implement new export methods in the `AdvancedLegiFranceExtractor` class:
```python
def export_to_xml(self, documents: List[Document], output_dir: Path):
    # Your XML export implementation
    pass
```

## 📄 License

This tool is provided as-is for educational and research purposes. Ensure compliance with Legifrance's terms of service.

## 🤝 Contributing

Contributions are welcome! Please submit issues and pull requests for bug fixes and enhancements.

## 📮 Support

For questions about the Legifrance API, consult the official documentation at:
https://api.gouv.fr/les-api/api_legifrance

For issues with this extractor, please open an issue on the project repository.

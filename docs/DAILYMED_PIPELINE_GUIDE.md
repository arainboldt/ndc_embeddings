# DailyMed Ingestion Pipeline Guide

This guide provides detailed information about the DailyMed Structured Product Labeling (SPL) ingestion pipeline.

## Overview

The DailyMed pipeline downloads bulk SPL XML archives, parses drug label sections using LOINC codes, and populates the `indications` and `contraindications` tables by matching labels to existing drugs via NDC codes.

## Prerequisites

1. **Install dependencies:**
   ```bash
   uv sync
   # or
   poetry install
   ```

2. **Run FDA NDC ingestion first:**
   The DailyMed pipeline requires existing drugs in the database to match against.
   ```bash
   kedro run --pipeline fda_ndc_ingestion
   ```

## Quick Start

### Test with Limited Files

For initial testing, it's recommended to process only a subset of files:

1. **Edit `conf/base/parameters.yml`:**
   ```yaml
   dailymed:
     max_files: 100  # Process only 100 XML files
     keep_raw_xml: false  # Clean up after processing
   ```

2. **Run the pipeline:**
   ```bash
   kedro run --pipeline dailymed_ingestion
   ```

### Full Production Run

For a complete ingestion of all DailyMed drug labels:

1. **Edit `conf/base/parameters.yml`:**
   ```yaml
   dailymed:
     max_files: null  # Process all files
     keep_raw_xml: false  # or true if you want to keep raw XML
   ```

2. **Run the pipeline:**
   ```bash
   kedro run --pipeline dailymed_ingestion
   ```

   **Note:** Full processing takes several hours and requires ~10-15 GB of disk space during processing.

## Pipeline Configuration

### Parameters (`conf/base/parameters.yml`)

```yaml
dailymed:
  # Download URLs for DailyMed SPL archives
  archive_urls:
    - "https://dailymed.nlm.nih.gov/dailymed/download-full-data/dm_spl_release_human_rx_part1.zip"
    - "https://dailymed.nlm.nih.gov/dailymed/download-full-data/dm_spl_release_human_rx_part2.zip"
    - "https://dailymed.nlm.nih.gov/dailymed/download-full-data/dm_spl_release_human_rx_part3.zip"
  
  # Directories
  output_dir: "data/01_raw/dailymed"
  extract_dir: "data/01_raw/dailymed_extracted"
  
  # Processing options
  batch_size: 100
  max_files: null  # Set to a number (e.g., 100) for testing
  keep_raw_xml: false  # Set to true to keep XML files after processing
  
  # LOINC codes for label sections
  sections:
    indications: "34067-9"  # Indications and Usage
    contraindications: "34070-3"  # Contraindications
    warnings: "34072-9"  # Warnings and Precautions
    adverse_reactions: "34084-4"  # Adverse Reactions
  
  # Matching options
  ndc_format_normalize: true  # Normalize NDC codes (remove hyphens)
```

## Architecture

### Pipeline Flow

1. **Download Archives** (`download_dailymed_archives`)
   - Downloads ZIP files from DailyMed
   - Saves to `data/01_raw/dailymed/`

2. **Extract Archives** (`extract_dailymed_archives`)
   - Extracts all ZIP files
   - Creates directory structure with XML files

3. **Load Drug Mapping** (`load_ndc_drugs_for_matching`)
   - Queries database for all drugs with NDC codes
   - Creates in-memory NDC → drug_id mapping

4. **Parse XML Files** (`parse_dailymed_xml_files`)
   - Iterates through all XML files
   - Parses SPL XML structure
   - Extracts sections by LOINC codes
   - Matches to drugs via NDC codes
   - Returns DataFrames with parsed data

5. **Save to Database** (`save_indications_to_database`, `save_contraindications_to_database`)
   - Inserts/updates indications and contraindications
   - Links records to drugs via `drug_id`

6. **Cleanup** (`cleanup_raw_xml`)
   - Removes raw XML files (if `keep_raw_xml: false`)
   - Saves disk space

### XML Parsing

The SPL XML files use LOINC codes to identify standardized sections:

```xml
<section>
  <code code="34067-9" codeSystem="2.16.840.1.113883.6.1"/>
  <title>INDICATIONS AND USAGE</title>
  <text>
    <paragraph>This drug is indicated for...</paragraph>
  </text>
</section>
```

**LOINC Codes Used:**
- `34067-9`: Indications and Usage
- `34070-3`: Contraindications
- `34072-9`: Warnings and Precautions
- `34084-4`: Adverse Reactions

### NDC Matching

NDC codes are extracted from SPL files and matched to drugs:

```xml
<code code="12345-678-90" codeSystem="2.16.840.1.113883.6.69"/>
```

The pipeline normalizes NDC formats by removing hyphens for consistent matching.

## Database Schema

### Indications Table

Records are stored in the `indications` table:

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| drug_id | Integer | Foreign key to drugs table |
| description | Text | Full text of the section |
| indication_type | String | Type: 'primary', 'warning', 'adverse_reaction' |
| source | String | Set to 'dailymed' |

### Contraindications Table

Records are stored in the `contraindications` table:

| Column | Type | Description |
|--------|------|-------------|
| id | Integer | Primary key |
| drug_id | Integer | Foreign key to drugs table |
| description | Text | Full text of contraindications |
| severity | String | Set to 'absolute' |
| source | String | Set to 'dailymed' |

## Troubleshooting

### Issue: No drugs found for matching

**Cause:** FDA NDC pipeline hasn't been run.

**Solution:**
```bash
kedro run --pipeline fda_ndc_ingestion
```

### Issue: Download fails or times out

**Cause:** Network issues or DailyMed server unavailable.

**Solution:**
- Retry the pipeline (it will resume from where it left off)
- Check DailyMed website for maintenance schedules
- Verify URLs in `parameters.yml` are still valid

### Issue: Out of disk space

**Cause:** Extracted XML files are very large.

**Solution:**
- Set `keep_raw_xml: false` in configuration
- Clear `data/01_raw/dailymed_extracted/` directory
- Process in smaller batches using `max_files` parameter

### Issue: Some labels not matched to drugs

**Cause:** NDC codes in SPL files don't match any drugs in database.

**Solution:**
- This is expected (not all labels correspond to drugs in FDA NDC database)
- The pipeline logs how many records couldn't be matched
- Consider expanding drug database or using alternative matching strategies

## Performance

### Typical Processing Times

- **Test run (100 files):** ~2-5 minutes
- **Full run (all files):** ~2-4 hours (depends on system specs)

### Resource Usage

- **Disk space:** 
  - Downloads: ~3-5 GB per archive
  - Extracted: ~8-12 GB total
  - Final data: ~500 MB - 1 GB
- **Memory:** ~1-2 GB RAM
- **Network:** ~10-15 GB download

## Verification

After running the pipeline, verify the data:

```python
import pandas as pd
from ndc_embeddings.database.operations import DatabaseManager

# Connect to database
db = DatabaseManager("sqlite:///data/03_primary/drug_database.db")

# Check indication counts
with db.get_session() as session:
    from ndc_embeddings.database.schema import Indication, Contraindication
    
    indication_count = session.query(Indication).count()
    contraindication_count = session.query(Contraindication).count()
    
    print(f"Indications: {indication_count}")
    print(f"Contraindications: {contraindication_count}")
    
    # Sample some records
    sample = session.query(Indication).limit(5).all()
    for ind in sample:
        print(f"\nDrug ID: {ind.drug_id}")
        print(f"Type: {ind.indication_type}")
        print(f"Description: {ind.description[:200]}...")
```

## Advanced Usage

### Custom Section Extraction

To extract additional SPL sections, modify the `sections` configuration:

```yaml
dailymed:
  sections:
    indications: "34067-9"
    contraindications: "34070-3"
    warnings: "34072-9"
    adverse_reactions: "34084-4"
    dosage: "34068-7"  # Dosage and Administration
    clinical_pharmacology: "34090-1"  # Clinical Pharmacology
```

Then update the database schema and parsing logic to handle the new sections.

### Processing Specific Archives Only

To process only certain archives, edit the `archive_urls` list:

```yaml
dailymed:
  archive_urls:
    - "https://dailymed.nlm.nih.gov/dailymed/download-full-data/dm_spl_release_human_rx_part1.zip"
    # Comment out parts 2 and 3 for faster testing
```

### Reprocessing Data

To reprocess DailyMed data:

1. Clear intermediate data:
   ```bash
   rm -rf data/01_raw/dailymed*
   rm -f data/02_intermediate/dailymed_*
   ```

2. Run pipeline again:
   ```bash
   kedro run --pipeline dailymed_ingestion
   ```

The database operations use upsert logic, so existing records will be updated.

## Integration with Embeddings

After ingestion, the indications and contraindications are automatically included in drug embeddings:

```bash
# Generate embeddings including DailyMed data
kedro run --pipeline embedding
```

The embedding pipeline concatenates all drug information including indications and contraindications into the text representation.

## Data Quality Notes

- **Coverage:** Not all drugs in FDA NDC have corresponding DailyMed labels
- **Matching:** ~60-80% of labels typically match to drugs via NDC codes
- **Text Quality:** Section text includes medical terminology and may contain HTML-like formatting
- **Updates:** Run periodically to get updated drug labels from DailyMed

## Support

For issues or questions:
1. Check the logs in Kedro output
2. Review the console output for warnings
3. Verify configuration in `parameters.yml`
4. Check `DATA_SOURCES.md` for additional context


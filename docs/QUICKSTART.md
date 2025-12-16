# Quick Start Guide

This guide will help you get the FDA NDC drug database up and running in minutes.

## Step 1: Environment Setup

```bash
# Navigate to project directory
cd /path/to/ndc_embeddings

# Install dependencies with UV
uv sync

# Activate virtual environment
source .venv/bin/activate
```

## Step 2: Verify Installation

Check that everything is installed correctly:

```bash
python -c "import kedro; import sqlalchemy; import pandas; print('All dependencies installed!')"
```

## Step 3: Run FDA NDC Ingestion

Download and load FDA drug data:

```bash
kedro run --pipeline fda_ndc_ingestion
```

Expected output:
```
Downloading from https://download.open.fda.gov/drug/ndc/...
Extracting...
Parsing FDA NDC data...
Parsed 150,000+ drug records
Saving to database...
Inserted X new records
```

## Step 4: Generate Embeddings

Create embeddings using the mock provider (no API key needed):

```bash
kedro run --pipeline embedding
```

Expected output:
```
Loading drugs from database...
Creating text representations...
Generating embeddings...
Saved embeddings to data/08_reporting/embeddings.jsonl
```

## Step 5: Inspect the Results

### Check the Database

```bash
# Install sqlite3 if needed
sqlite3 data/03_primary/drug_database.db
```

```sql
-- Count total drugs
SELECT COUNT(*) FROM drugs;

-- View sample drugs
SELECT ndc_code, brand_name, generic_name FROM drugs LIMIT 5;

-- Check active compounds
SELECT name, smiles FROM active_compounds LIMIT 5;
```

### Check the Embeddings

```bash
# View first few embeddings
head -n 3 data/08_reporting/embeddings.jsonl | python -m json.tool
```

## Next Steps

### Use a Real Embedding Provider

1. Get an API key from your preferred provider (Gemini, Grok, OpenAI)

2. Add it to `conf/local/credentials.yml`:
   ```yaml
   embedding:
     api_key: "your-api-key-here"
   ```

3. Update `conf/base/parameters.yml`:
   ```yaml
   embedding:
     provider: "gemini"  # or grok, openai
     model: "text-embedding-004"
   ```

4. Re-run the embedding pipeline:
   ```bash
   kedro run --pipeline embedding
   ```

### Add More Data Sources

Follow the guide in README.md to integrate:
- PubChem for chemical structures
- PubMed for literature references
- ClinicalTrials.gov for clinical trials

### Explore the Data

Use Python to work with the data:

```python
import sqlite3
import json

# Load database
conn = sqlite3.connect('data/03_primary/drug_database.db')
drugs = pd.read_sql('SELECT * FROM drugs', conn)

# Load embeddings
with open('data/08_reporting/embeddings.jsonl') as f:
    embeddings = [json.loads(line) for line in f]

# Do something interesting!
print(f"Found {len(drugs)} drugs and {len(embeddings)} embeddings")
```

## Troubleshooting

### Pipeline Not Found

If you get "Pipeline not found" errors:
- Check that YAML files are in `conf/base/pipelines/`
- Verify YAML syntax is correct
- Ensure node functions are importable

### Import Errors

If you get import errors:
- Make sure you're in the virtual environment
- Run `uv sync` again
- Check that all dependencies installed successfully

### Database Errors

If you get database errors:
- Delete `data/03_primary/drug_database.db` and try again
- Check file permissions
- Ensure SQLite is installed

### Download Failures

If FDA data download fails:
- Check your internet connection
- Verify the URL in `conf/base/parameters.yml` is current
- Try downloading manually and placing in `data/01_raw/`

## Getting Help

- Check the main README.md for detailed documentation
- Review configuration files in `conf/base/`
- Examine the database schema in `src/ndc_embeddings/database/schema.py`
- Look at example code in `src/ndc_embeddings/pipelines/`


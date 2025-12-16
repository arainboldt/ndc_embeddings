"""DailyMed SPL (Structured Product Labeling) data source parser."""

import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

import pandas as pd
from rich.console import Console
from rich.progress import Progress, track

console = Console()

# LOINC codes for specific drug label sections
LOINC_SECTIONS = {
    "indications": "34067-9",  # Indications and Usage
    "contraindications": "34070-3",  # Contraindications
    "warnings": "34072-9",  # Warnings and Precautions
    "adverse_reactions": "34084-4",  # Adverse Reactions
}

# NDC code system identifier in SPL
NDC_CODE_SYSTEM = "2.16.840.1.113883.6.69"
# LOINC code system identifier in SPL
LOINC_CODE_SYSTEM = "2.16.840.1.113883.6.1"


def normalize_ndc(ndc_code: str) -> str:
    """
    Normalize NDC code format by removing hyphens and padding.
    
    NDC codes can be in various formats:
    - 5-4-2 (12345-6789-01)
    - 4-4-2 (1234-5678-90)
    - 5-3-2 (12345-678-90)
    
    This function removes hyphens for consistent matching.
    
    Args:
        ndc_code: NDC code in any format
        
    Returns:
        Normalized NDC code (digits only)
    """
    return re.sub(r'[^0-9]', '', ndc_code)


def clean_html_tags(text: str) -> str:
    """
    Remove HTML/XML tags from text content.
    
    SPL section text often contains nested HTML-like tags.
    This function strips them to get clean text.
    
    Args:
        text: Text possibly containing HTML/XML tags
        
    Returns:
        Clean text without tags
    """
    if not text:
        return ""
    
    # Remove XML tags
    text = re.sub(r'<[^>]+>', ' ', text)
    
    # Replace multiple spaces with single space
    text = re.sub(r'\s+', ' ', text)
    
    # Remove leading/trailing whitespace
    text = text.strip()
    
    return text


def extract_text_from_element(element: ET.Element) -> str:
    """
    Extract all text content from an XML element and its children.
    
    Args:
        element: XML element
        
    Returns:
        Concatenated text content
    """
    if element is None:
        return ""
    
    # Get text from this element and all children
    text_parts = []
    
    # Get direct text
    if element.text:
        text_parts.append(element.text)
    
    # Get text from children recursively
    for child in element:
        child_text = extract_text_from_element(child)
        if child_text:
            text_parts.append(child_text)
        # Get tail text (text after child element)
        if child.tail:
            text_parts.append(child.tail)
    
    full_text = ' '.join(text_parts)
    return clean_html_tags(full_text)


def parse_spl_xml(xml_path: Path) -> Optional[ET.Element]:
    """
    Parse an SPL XML file.
    
    Args:
        xml_path: Path to XML file
        
    Returns:
        Root element of parsed XML, or None if parsing fails
    """
    try:
        tree = ET.parse(xml_path)
        return tree.getroot()
    except ET.ParseError as e:
        console.print(f"[yellow]Warning: Failed to parse {xml_path}: {e}[/yellow]")
        return None
    except Exception as e:
        console.print(f"[yellow]Warning: Error reading {xml_path}: {e}[/yellow]")
        return None


def extract_section_by_loinc(root: ET.Element, loinc_code: str) -> Optional[str]:
    """
    Extract section text by LOINC code from SPL XML.
    
    SPL files use LOINC codes to identify standardized sections.
    This function finds the section with the specified LOINC code
    and extracts its text content.
    
    Args:
        root: Root element of parsed SPL XML
        loinc_code: LOINC code for the section (e.g., "34067-9")
        
    Returns:
        Section text content, or None if not found
    """
    # Define namespace if present
    # SPL files may use HL7 v3 namespace
    namespaces = {
        'hl7': 'urn:hl7-org:v3',
    }
    
    # Try without namespace first
    sections = root.findall('.//section')
    
    for section in sections:
        # Find code element within this section
        code_elem = section.find('.//code')
        
        if code_elem is not None:
            code_attr = code_elem.get('code')
            code_system = code_elem.get('codeSystem')
            
            # Check if this is the LOINC code we're looking for
            if code_attr == loinc_code and (code_system is None or LOINC_CODE_SYSTEM in code_system):
                # Extract text from the <text> element
                text_elem = section.find('.//text')
                if text_elem is not None:
                    return extract_text_from_element(text_elem)
    
    return None


def extract_ndc_codes_from_spl(root: ET.Element) -> List[str]:
    """
    Extract all NDC codes from an SPL XML file.
    
    NDC codes are found in <code> elements with the NDC code system.
    They can appear in product and package sections.
    
    Args:
        root: Root element of parsed SPL XML
        
    Returns:
        List of NDC codes found in the document
    """
    ndc_codes = []
    
    # Find all code elements
    for code_elem in root.findall('.//code'):
        code_system = code_elem.get('codeSystem', '')
        
        # Check if this is an NDC code
        if NDC_CODE_SYSTEM in code_system:
            code_value = code_elem.get('code')
            if code_value:
                ndc_codes.append(code_value)
    
    return ndc_codes


def parse_single_spl_file(
    xml_path: Path,
    sections_config: Dict[str, str],
    ndc_normalize: bool = True
) -> Optional[Dict[str, Any]]:
    """
    Parse a single SPL XML file and extract relevant sections.
    
    Args:
        xml_path: Path to SPL XML file
        sections_config: Dictionary mapping section names to LOINC codes
        ndc_normalize: Whether to normalize NDC codes
        
    Returns:
        Dictionary with extracted data, or None if parsing fails
    """
    root = parse_spl_xml(xml_path)
    
    if root is None:
        return None
    
    # Extract NDC codes
    ndc_codes = extract_ndc_codes_from_spl(root)
    
    if not ndc_codes:
        # Skip files without NDC codes (can't link to drugs)
        return None
    
    # Normalize NDC codes if requested
    if ndc_normalize:
        ndc_codes = [normalize_ndc(ndc) for ndc in ndc_codes]
    
    # Extract all configured sections
    sections_data = {}
    for section_name, loinc_code in sections_config.items():
        section_text = extract_section_by_loinc(root, loinc_code)
        sections_data[section_name] = section_text
    
    return {
        'ndc_codes': ndc_codes,
        'sections': sections_data,
        'xml_file': str(xml_path.name),
    }


def batch_process_xml_files(
    xml_dir: Path,
    sections_config: Dict[str, str],
    batch_size: int = 100,
    ndc_normalize: bool = True,
    max_files: Optional[int] = None
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Process multiple SPL XML files in batches.
    
    Args:
        xml_dir: Directory containing XML files
        sections_config: Dictionary mapping section names to LOINC codes
        batch_size: Number of files to process at once
        ndc_normalize: Whether to normalize NDC codes
        max_files: Maximum number of files to process (for testing)
        
    Returns:
        Tuple of (indications_df, contraindications_df)
    """
    # Find all XML files
    xml_files = list(xml_dir.glob('**/*.xml'))
    
    if max_files:
        xml_files = xml_files[:max_files]
    
    console.print(f"[blue]Found {len(xml_files)} XML files to process[/blue]")
    
    # Collect records for indications and contraindications
    indication_records = []
    contraindication_records = []
    
    # Process files with progress bar
    with Progress() as progress:
        task = progress.add_task("[cyan]Processing SPL files...", total=len(xml_files))
        
        for xml_path in xml_files:
            parsed_data = parse_single_spl_file(xml_path, sections_config, ndc_normalize)
            
            if parsed_data:
                ndc_codes = parsed_data['ndc_codes']
                sections = parsed_data['sections']
                xml_file = parsed_data['xml_file']
                
                # Process each NDC code found in this label
                for ndc_code in ndc_codes:
                    # Process indications-related sections
                    if sections.get('indications'):
                        indication_records.append({
                            'ndc_code': ndc_code,
                            'description': sections['indications'],
                            'indication_type': 'primary',
                            'source': 'dailymed',
                            'source_file': xml_file,
                        })
                    
                    if sections.get('warnings'):
                        indication_records.append({
                            'ndc_code': ndc_code,
                            'description': sections['warnings'],
                            'indication_type': 'warning',
                            'source': 'dailymed',
                            'source_file': xml_file,
                        })
                    
                    if sections.get('adverse_reactions'):
                        indication_records.append({
                            'ndc_code': ndc_code,
                            'description': sections['adverse_reactions'],
                            'indication_type': 'adverse_reaction',
                            'source': 'dailymed',
                            'source_file': xml_file,
                        })
                    
                    # Process contraindications
                    if sections.get('contraindications'):
                        contraindication_records.append({
                            'ndc_code': ndc_code,
                            'description': sections['contraindications'],
                            'severity': 'absolute',
                            'source': 'dailymed',
                            'source_file': xml_file,
                        })
            
            progress.update(task, advance=1)
    
    # Create DataFrames
    indications_df = pd.DataFrame(indication_records)
    contraindications_df = pd.DataFrame(contraindication_records)
    
    console.print(f"[green]Extracted {len(indications_df)} indication records[/green]")
    console.print(f"[green]Extracted {len(contraindications_df)} contraindication records[/green]")
    
    return indications_df, contraindications_df


def download_dailymed_archives(
    archive_urls: List[str],
    output_dir: str
) -> List[str]:
    """
    Download DailyMed SPL archive ZIP files.
    
    Args:
        archive_urls: List of URLs to download
        output_dir: Directory to save files
        
    Returns:
        List of downloaded file paths
    """
    from ndc_embeddings.pipelines.ingestion.nodes import download_file
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    downloaded_files = []
    
    for i, url in enumerate(archive_urls):
        filename = f"dm_spl_release_part{i+1}.zip"
        file_path = output_path / filename
        
        console.print(f"[blue]Downloading archive {i+1}/{len(archive_urls)}...[/blue]")
        download_file(url, str(file_path))
        downloaded_files.append(str(file_path))
    
    return downloaded_files


def extract_dailymed_archives(
    archive_paths: List[str],
    extract_dir: str
) -> str:
    """
    Extract DailyMed SPL archive ZIP files.
    
    Args:
        archive_paths: List of ZIP file paths
        extract_dir: Directory to extract to
        
    Returns:
        Path to extraction directory
    """
    extract_path = Path(extract_dir)
    extract_path.mkdir(parents=True, exist_ok=True)
    
    console.print(f"[blue]Extracting {len(archive_paths)} archives...[/blue]")
    
    for archive_path in track(archive_paths, description="Extracting archives"):
        with zipfile.ZipFile(archive_path, 'r') as zip_ref:
            zip_ref.extractall(extract_path)
    
    console.print(f"[green]Extracted all archives to {extract_dir}[/green]")
    
    return str(extract_path)


def load_ndc_drugs_from_database(db_manager) -> Dict[str, int]:
    """
    Load all drugs from database and create NDC -> drug_id mapping.
    
    Args:
        db_manager: DatabaseManager instance
        
    Returns:
        Dictionary mapping normalized NDC codes to drug IDs
    """
    from ndc_embeddings.database.operations import get_all_drugs
    
    console.print("[blue]Loading drugs from database for matching...[/blue]")
    
    with db_manager.get_session() as session:
        drugs = get_all_drugs(session)
    
    # Create mapping from normalized NDC to drug_id
    ndc_to_drug_id = {}
    for drug in drugs:
        if drug.ndc_code:
            normalized_ndc = normalize_ndc(drug.ndc_code)
            ndc_to_drug_id[normalized_ndc] = drug.id
    
    console.print(f"[green]Loaded {len(ndc_to_drug_id)} drugs with NDC codes[/green]")
    
    return ndc_to_drug_id


def parse_dailymed_xml_files(
    extract_dir: str,
    ndc_to_drug_id: Dict[str, int],
    config: Dict[str, Any]
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Parse DailyMed SPL XML files and link to database drugs.
    
    Args:
        extract_dir: Directory containing extracted XML files
        ndc_to_drug_id: Mapping from NDC codes to drug IDs
        config: DailyMed configuration
        
    Returns:
        Tuple of (indications_df, contraindications_df) with drug_id column
    """
    sections_config = config.get('sections', LOINC_SECTIONS)
    batch_size = config.get('batch_size', 100)
    ndc_normalize = config.get('ndc_format_normalize', True)
    
    # For testing, limit number of files
    max_files = config.get('max_files', None)
    
    # Process XML files
    indications_df, contraindications_df = batch_process_xml_files(
        Path(extract_dir),
        sections_config,
        batch_size=batch_size,
        ndc_normalize=ndc_normalize,
        max_files=max_files
    )
    
    # Add drug_id column by matching NDC codes
    console.print("[blue]Linking records to database drugs...[/blue]")
    
    def add_drug_id(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            df['drug_id'] = []
            return df
        
        df['drug_id'] = df['ndc_code'].map(ndc_to_drug_id)
        
        # Filter out records that couldn't be matched
        before_count = len(df)
        df = df[df['drug_id'].notna()].copy()
        df['drug_id'] = df['drug_id'].astype(int)
        after_count = len(df)
        
        if before_count > after_count:
            console.print(f"[yellow]Warning: {before_count - after_count} records could not be matched to drugs[/yellow]")
        
        return df
    
    indications_df = add_drug_id(indications_df)
    contraindications_df = add_drug_id(contraindications_df)
    
    console.print(f"[green]Linked {len(indications_df)} indication records to drugs[/green]")
    console.print(f"[green]Linked {len(contraindications_df)} contraindication records to drugs[/green]")
    
    return indications_df, contraindications_df


def cleanup_raw_xml_files(extract_dir: str, keep_raw_xml: bool, archive_dir: Optional[str] = None):
    """
    Clean up raw XML files after processing.
    
    Args:
        extract_dir: Directory containing extracted XML files
        keep_raw_xml: Whether to keep the raw files
        archive_dir: If keeping files, compress them to this directory
    """
    extract_path = Path(extract_dir)
    
    if not keep_raw_xml:
        console.print(f"[blue]Cleaning up raw XML files from {extract_dir}...[/blue]")
        
        # Remove extracted directory
        import shutil
        if extract_path.exists():
            shutil.rmtree(extract_path)
        
        console.print("[green]Raw XML files cleaned up[/green]")
    else:
        console.print("[blue]Keeping raw XML files as configured[/blue]")
        
        if archive_dir:
            # TODO: Implement compression to archive directory
            console.print(f"[yellow]Archive directory specified but compression not yet implemented[/yellow]")


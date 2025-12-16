"""Base classes for extensible ingestion architecture."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from pathlib import Path

import pandas as pd
from pydantic import BaseModel, Field


class SourceConfig(BaseModel):
    """Configuration for a data source."""
    
    source_name: str = Field(..., description="Unique name for the data source")
    source_type: str = Field(..., description="Type of source (api, file, database, etc.)")
    enabled: bool = Field(default=True, description="Whether this source is enabled")
    
    # Connection/access configuration
    url: Optional[str] = Field(default=None, description="URL for API or file download")
    api_key: Optional[str] = Field(default=None, description="API key if required")
    
    # Processing configuration
    batch_size: int = Field(default=100, description="Batch size for processing")
    rate_limit: Optional[int] = Field(default=None, description="Rate limit (requests per second)")
    
    # Output configuration
    output_format: str = Field(default="dataframe", description="Output format (dataframe, json, etc.)")
    
    class Config:
        extra = "allow"  # Allow additional fields for source-specific config


class BaseIngestionSource(ABC):
    """
    Abstract base class for all data ingestion sources.
    
    This class defines the interface that all data sources must implement.
    Each data source should subclass this and implement the abstract methods.
    """
    
    def __init__(self, config: SourceConfig):
        """
        Initialize the ingestion source.
        
        Args:
            config: Source configuration
        """
        self.config = config
        self.source_name = config.source_name
        self._validate_config()
    
    def _validate_config(self) -> None:
        """
        Validate the source configuration.
        
        Override this method to add source-specific validation.
        Raises:
            ValueError: If configuration is invalid
        """
        if not self.config.source_name:
            raise ValueError("source_name is required")
    
    @abstractmethod
    def fetch(self) -> Any:
        """
        Fetch raw data from the source.
        
        This method should retrieve data from the external source
        (API, file, database, etc.) and return it in its raw form.
        
        Returns:
            Raw data from the source
            
        Raises:
            Exception: If fetching fails
        """
        pass
    
    @abstractmethod
    def parse(self, raw_data: Any) -> pd.DataFrame:
        """
        Parse raw data into a structured format.
        
        This method should transform the raw data into a pandas DataFrame
        with a consistent schema that matches the database structure.
        
        Args:
            raw_data: Raw data from the source
            
        Returns:
            Parsed data as a DataFrame
            
        Raises:
            Exception: If parsing fails
        """
        pass
    
    @abstractmethod
    def validate(self, parsed_data: pd.DataFrame) -> bool:
        """
        Validate the parsed data.
        
        This method should check that the parsed data meets quality
        standards and has the expected schema.
        
        Args:
            parsed_data: Parsed DataFrame
            
        Returns:
            True if validation passes, False otherwise
            
        Raises:
            ValueError: If validation fails critically
        """
        pass
    
    def ingest(self) -> pd.DataFrame:
        """
        Complete ingestion workflow: fetch, parse, and validate.
        
        This is the main entry point for ingesting data from a source.
        It orchestrates the fetch, parse, and validate steps.
        
        Returns:
            Validated DataFrame ready for database insertion
            
        Raises:
            Exception: If any step fails
        """
        # Fetch raw data
        raw_data = self.fetch()
        
        # Parse into structured format
        parsed_data = self.parse(raw_data)
        
        # Validate
        if not self.validate(parsed_data):
            raise ValueError(f"Data validation failed for source: {self.source_name}")
        
        return parsed_data
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(source_name='{self.source_name}')>"


class FileIngestionSource(BaseIngestionSource):
    """Base class for file-based ingestion sources."""
    
    def fetch(self) -> Path:
        """
        Fetch/download the file.
        
        Returns:
            Path to the downloaded/local file
        """
        if self.config.url:
            # Download from URL
            from ndc_embeddings.pipelines.ingestion.nodes import download_file
            
            output_path = f"data/01_raw/{self.source_name}_download"
            return Path(download_file(self.config.url, output_path))
        else:
            raise ValueError("url is required for FileIngestionSource")
    
    @abstractmethod
    def parse(self, raw_data: Path) -> pd.DataFrame:
        """Parse the file into a DataFrame."""
        pass
    
    def validate(self, parsed_data: pd.DataFrame) -> bool:
        """Basic validation: check that DataFrame is not empty."""
        if parsed_data.empty:
            raise ValueError(f"Parsed data is empty for source: {self.source_name}")
        return True


class APIIngestionSource(BaseIngestionSource):
    """Base class for API-based ingestion sources."""
    
    def _get_headers(self) -> Dict[str, str]:
        """
        Get HTTP headers for API requests.
        
        Returns:
            Dictionary of headers
        """
        headers = {
            "User-Agent": "ndc-embeddings/0.1.0",
            "Accept": "application/json",
        }
        
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        
        return headers
    
    @abstractmethod
    def fetch(self) -> Any:
        """Fetch data from the API."""
        pass
    
    @abstractmethod
    def parse(self, raw_data: Any) -> pd.DataFrame:
        """Parse API response into a DataFrame."""
        pass
    
    def validate(self, parsed_data: pd.DataFrame) -> bool:
        """Basic validation: check that DataFrame is not empty."""
        if parsed_data.empty:
            raise ValueError(f"Parsed data is empty for source: {self.source_name}")
        return True


class DatabaseIngestionSource(BaseIngestionSource):
    """Base class for database-based ingestion sources."""
    
    @abstractmethod
    def fetch(self) -> Any:
        """Query data from the database."""
        pass
    
    @abstractmethod
    def parse(self, raw_data: Any) -> pd.DataFrame:
        """Parse database results into a DataFrame."""
        pass
    
    def validate(self, parsed_data: pd.DataFrame) -> bool:
        """Basic validation: check that DataFrame is not empty."""
        if parsed_data.empty:
            raise ValueError(f"Parsed data is empty for source: {self.source_name}")
        return True


# Example implementation template
class ExampleSource(FileIngestionSource):
    """
    Example implementation of a custom ingestion source.
    
    This serves as a template for creating new data sources.
    """
    
    def parse(self, raw_data: Path) -> pd.DataFrame:
        """
        Parse the example file.
        
        Args:
            raw_data: Path to the file
            
        Returns:
            Parsed DataFrame
        """
        # Example: parse a CSV file
        # df = pd.read_csv(raw_data)
        # return df
        
        raise NotImplementedError("Implement parse() for your specific source")
    
    def validate(self, parsed_data: pd.DataFrame) -> bool:
        """
        Validate the parsed data.
        
        Args:
            parsed_data: Parsed DataFrame
            
        Returns:
            True if valid
        """
        # Call parent validation
        super().validate(parsed_data)
        
        # Add custom validation logic
        # required_columns = ['ndc_code', 'brand_name']
        # missing = set(required_columns) - set(parsed_data.columns)
        # if missing:
        #     raise ValueError(f"Missing required columns: {missing}")
        
        return True


"""
Document processing functions for text extraction and bibliography detection.
"""

import os
import re
import json
import requests
from urllib.parse import urlparse
from typing import List, Dict, Any

from langchain_community.document_loaders import PyPDFLoader, UnstructuredWordDocumentLoader
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

import config
from state import GraphState


def extract_text(state: GraphState) -> GraphState:
    """
    Extract raw text from a single document with improved error handling.
    
    DESIGN DECISION: Use LangChain document loaders instead of LLM for text extraction because:
    - Document parsing is deterministic - PDFs and Word docs have known formats
    - LLMs can't directly read binary files, they need text input
    - LangChain loaders are optimized for performance and handle edge cases
    - This is infrastructure code that should be fast and reliable
    - LLMs will be used later for intelligent text analysis
    """
    doc_path = state['current_doc']
    print(f"---NODE: EXTRACTING TEXT FROM: {os.path.basename(doc_path)}---")
    
    try:
        if doc_path.endswith(".pdf"):
            loader = PyPDFLoader(doc_path)
        elif doc_path.endswith(".docx"):
            loader = UnstructuredWordDocumentLoader(doc_path)
        else:
            raise ValueError(f"Unsupported file format: {doc_path}")
        
        docs = loader.load()
        text = " ".join([page.page_content for page in docs])
        
        # Clean up text
        text = re.sub(r'\s+', ' ', text).strip()
        
        if len(text) < 100:
            raise ValueError("Document appears to be too short or empty")
            
        state['current_text'] = text
        print(f"Successfully extracted {len(text)} characters")
        
        # Extract hyperlinks from the text
        hyperlinks = extract_hyperlinks(text)
        if hyperlinks:
            print(f"Found {len(hyperlinks)} hyperlinks")
            state['hyperlinks'] = hyperlinks
        
    except Exception as e:
        error_msg = f"Error extracting text from {doc_path}: {e}"
        print(error_msg)
        state['current_text'] = ""
        state['processing_errors'].append(error_msg)
        
    return state


def find_bibliography(state: GraphState, llm: ChatOpenAI) -> GraphState:
    """
    Use LLM to find and parse the bibliography section with improved extraction.
    
    DESIGN DECISION: Use LLM for bibliography detection because:
    - Citation formats are highly variable and non-standard
    - Students use mixed languages, informal styles, and creative formats
    - LLMs excel at pattern recognition in unstructured text
    - Traditional regex/parsing would miss many citation types
    - LLMs can understand context and identify citations even in messy text
    - This is exactly the type of "fuzzy" problem LLMs solve well
    """
    print("---NODE: FINDING BIBLIOGRAPHY---")
    text = state['current_text']
    
    if not text:
        print("Skipping bibliography search due to empty text.")
        state['bibliography'] = []
        return state
        
    # Use a sophisticated prompt for flexible citation extraction
    system_prompt = """You are an expert academic librarian specializing in multilingual citation analysis. 
    Your task is to identify and extract ALL types of citations from academic documents.
    
    You are analyzing the END of the document where bibliographies are typically located.
    
    IMPORTANT: This document may contain:
    - Non-standard citation styles
    - Hebrew and English text mixed
    - Hyperlinks/URLs as citations
    - Quoted text as citations
    - Informal citation formats
    - Any reference to external sources
    
    Look for ANY of the following:
    - Traditional bibliography sections (References, Bibliography, Works Cited)
    - Hyperlinks to articles, papers, websites
    - Quoted text that references sources
    - Author names followed by titles or links
    - Any mention of external sources, papers, books, websites
    
    Return a JSON array where each citation is an object with:
    - "text": the complete citation text (or URL if it's a hyperlink)
    - "type": the citation format (URL, Quote, Traditional, Hebrew, Mixed, Unknown)
    - "confidence": your confidence in this being a real citation (0.0-1.0)
    - "language": the primary language (Hebrew, English, Mixed)
    - "source_type": the type of source (Article, Book, Website, Paper, Other)
    
    Be INCLUSIVE - include any reference to external sources, even if informal.
    If no citations are found, return an empty array: []"""
    
    user_prompt = (
        f"Extract ALL citations and references from this academic document:\n\n"
        f"Text (last {config.BIBLIOGRAPHY_TEXT_LENGTH} characters from end of document):\n"
        f"{text[-config.BIBLIOGRAPHY_TEXT_LENGTH:]}\n\n"
        f"Find ANY reference to external sources including:\n"
        f"- Traditional citations\n"
        f"- Hyperlinks/URLs\n"
        f"- Quoted text referencing sources\n"
        f"- Author mentions with titles\n"
        f"- Hebrew and English mixed citations\n\n"
        f"Return only valid JSON array of citation objects."
    )
    
    try:
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        response = llm.invoke(messages)
        
        # Clean the response content (remove markdown code blocks if present)
        content = response.content.strip()
        if content.startswith('```json'):
            content = content[7:]  # Remove ```json
        if content.startswith('```'):
            content = content[3:]   # Remove ```
        if content.endswith('```'):
            content = content[:-3]  # Remove closing ```
        content = content.strip()
        
        # Parse JSON response
        bibliography_data = json.loads(content)
        
        if isinstance(bibliography_data, list):
            # Validate and clean the bibliography entries
            cleaned_bibliography = []
            for entry in bibliography_data:
                if isinstance(entry, dict) and 'text' in entry:
                    cleaned_entry = {
                        'text': entry['text'].strip(),
                        'type': entry.get('type', 'Unknown'),
                        'confidence': min(max(entry.get('confidence', 0.5), 0.0), 1.0),
                        'language': entry.get('language', 'Unknown'),
                        'source_type': entry.get('source_type', 'Unknown')
                    }
                    if cleaned_entry['text'] and len(cleaned_entry['text']) > 5:
                        cleaned_bibliography.append(cleaned_entry)
            
            state['bibliography'] = cleaned_bibliography
            print(f"Found {len(cleaned_bibliography)} citations")
            
            # Print summary of citation types found
            citation_types = {}
            languages = {}
            for citation in cleaned_bibliography:
                citation_types[citation['type']] = citation_types.get(citation['type'], 0) + 1
                languages[citation['language']] = languages.get(citation['language'], 0) + 1
            
            if citation_types:
                print(f"  Citation types: {dict(citation_types)}")
            if languages:
                print(f"  Languages: {dict(languages)}")
        else:
            state['bibliography'] = []
            
    except json.JSONDecodeError as e:
        print(f"Failed to parse bibliography JSON: {e}")
        state['bibliography'] = []
    except Exception as e:
        error_msg = f"Error finding bibliography: {e}"
        print(error_msg)
        state['processing_errors'].append(error_msg)
        state['bibliography'] = []

    return state


def ingest_documents(documents_path: str) -> List[str]:
    """
    Find all supported document files in the target folder.
    
    DESIGN DECISION: Use traditional file system operations instead of LLM because:
    - File discovery is deterministic - we know what file extensions to look for
    - LLMs can't access the file system directly
    - This is a simple pattern matching task (file extensions)
    - Performance: file system operations should be instant
    - No intelligence needed - just find files with .pdf and .docx extensions
    """
    print("---NODE: INGESTING DOCUMENTS---")
    all_files = []
    for root, _, files in os.walk(documents_path):
        for file in files:
            if file.endswith(config.SUPPORTED_FORMATS):
                all_files.append(os.path.join(root, file))
    
    print(f"Found {len(all_files)} documents to process")
    return all_files


def extract_hyperlinks(text: str) -> List[Dict[str, Any]]:
    """
    Extract and analyze hyperlinks from document text.
    
    DESIGN DECISION: Use regex + HTTP requests instead of LLM for hyperlink processing because:
    - URL detection is deterministic - we know the pattern (http/https)
    - LLMs can't make HTTP requests to check if links work
    - This is infrastructure code that needs to be fast and reliable
    - We need actual network connectivity testing, not text analysis
    - LLMs would be overkill for simple regex matching and HTTP status checking
    """
    # Regex to find URLs
    url_pattern = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
    urls = re.findall(url_pattern, text)
    
    hyperlinks = []
    for url in urls:
        try:
            # Parse URL
            parsed = urlparse(url)
            domain = parsed.netloc
            
            # Check if URL is accessible
            status = check_url_accessibility(url)
            
            hyperlinks.append({
                'url': url,
                'domain': domain,
                'is_accessible': status['accessible'],
                'status_code': status['status_code'],
                'response_time': status['response_time'],
                'is_academic': is_academic_domain(domain),
                'error': status.get('error', '')
            })
        except Exception as e:
            hyperlinks.append({
                'url': url,
                'domain': 'unknown',
                'is_accessible': False,
                'status_code': 0,
                'response_time': 0,
                'is_academic': False,
                'error': str(e)
            })
    
    return hyperlinks


def check_url_accessibility(url: str, timeout: int = 10) -> Dict[str, Any]:
    """
    Check if a URL is accessible and return status information.
    
    DESIGN DECISION: Use HTTP requests instead of LLM because:
    - URL accessibility is a network operation, not a text analysis problem
    - LLMs can't make actual HTTP requests
    - We need real response codes, timing, and error handling
    - This is infrastructure code that must be fast and reliable
    - Network operations require traditional programming, not AI
    """
    try:
        response = requests.head(url, timeout=timeout, allow_redirects=True)
        return {
            'accessible': response.status_code < 400,
            'status_code': response.status_code,
            'response_time': response.elapsed.total_seconds(),
            'error': ''
        }
    except requests.exceptions.Timeout:
        return {
            'accessible': False,
            'status_code': 408,
            'response_time': timeout,
            'error': 'Request timeout'
        }
    except requests.exceptions.ConnectionError:
        return {
            'accessible': False,
            'status_code': 0,
            'response_time': 0,
            'error': 'Connection error'
        }
    except Exception as e:
        return {
            'accessible': False,
            'status_code': 0,
            'response_time': 0,
            'error': str(e)
        }


def is_academic_domain(domain: str) -> bool:
    """
    Check if a domain appears to be academic/educational.
    
    DESIGN DECISION: Use pattern matching instead of LLM because:
    - Academic domains follow predictable patterns (.edu, university names)
    - This is a simple classification task with known rules
    - LLMs would be overkill for basic string matching
    - Performance: pattern matching is instant vs. API calls
    - Deterministic: same domain always gives same result
    """
    academic_indicators = [
        '.edu', '.ac.', 'university', 'college', 'institute', 'school',
        'jstor', 'springer', 'elsevier', 'ieee', 'acm', 'arxiv',
        'researchgate', 'scholar', 'pubmed', 'doi.org'
    ]
    
    domain_lower = domain.lower()
    return any(indicator in domain_lower for indicator in academic_indicators)

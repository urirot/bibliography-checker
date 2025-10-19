"""
State definitions for the Bibliography Checker workflow.
"""

from typing import List, Dict, Any, TypedDict


class GraphState(TypedDict):
    """
    State structure for the LangGraph workflow.
    
    DESIGN DECISION: Use TypedDict instead of LLM-generated state because:
    - State structure is deterministic and well-defined
    - TypedDict provides type safety and IDE support
    - LLMs would be overkill for simple data structure definition
    - Performance: state passing should be fast and reliable
    - This is infrastructure code that needs to be predictable
    - Clear contracts between workflow nodes prevent errors
    """
    documents_path: str
    doc_results: List[Dict[str, Any]]
    current_doc: str 
    current_text: str
    bibliography: List[Dict[str, Any]]
    hyperlinks: List[Dict[str, Any]]
    processing_errors: List[str]


def create_initial_doc_result(document_path: str) -> Dict[str, Any]:
    """
    Create an initial document result structure.
    
    DESIGN DECISION: Use traditional Python for data structure creation because:
    - Data structure initialization is deterministic
    - LLMs would be overkill for simple object creation
    - Performance: object creation should be instant
    - This is infrastructure code that should be reliable
    - Clear, predictable data structures prevent bugs
    - No intelligence needed - just create default values
    """
    return {
        'document': document_path, 
        'status': 'Processing', 
        'invalid_sources': [],
        'valid_sources': [],
        'bibliography_count': 0,
        'verification_confidence': 0.0,
        'hyperlinks': [],
        'broken_links': [],
        'academic_links': [],
        'processing_time': '',
        'errors': []
    }


def create_initial_state(documents_path: str, all_files: List[str]) -> GraphState:
    """
    Create the initial state for the workflow.
    
    DESIGN DECISION: Use traditional Python for state initialization because:
    - State setup is deterministic and well-defined
    - LLMs would be overkill for simple data aggregation
    - Performance: state creation should be instant
    - This is infrastructure code that needs to be reliable
    - Clear, predictable initialization prevents workflow errors
    - No intelligence needed - just organize known data
    """
    return {
        'documents_path': documents_path,
        'doc_results': [create_initial_doc_result(doc) for doc in all_files],
        'current_doc': '',
        'current_text': '',
        'bibliography': [],
        'hyperlinks': [],
        'processing_errors': []
    }

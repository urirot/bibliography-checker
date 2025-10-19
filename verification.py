"""
Citation verification functions using web search.
"""

import re
import time
from typing import Dict, Any, List

from langchain_community.utilities import GoogleSearchAPIWrapper
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

import config
from state import GraphState


def google_search(query: str, num_results: int = 5) -> str:
    """
    Perform Google search using SERPAPI with automatic fallback on rate limits.
    
    DESIGN DECISION: Use external search API as a "tool" instead of LLM because:
    - LLMs have training data cutoff and can't access real-time information
    - We need current, live search results to verify citations
    - Search APIs provide structured, up-to-date data
    - This is a data retrieval operation, not content generation
    - LLMs are used later to ANALYZE the search results, not to search
    """
    import os
    
    # Try SERPAPI first (if key available)
    serpapi_key = os.environ.get("SERPAPI_KEY")
    if serpapi_key and serpapi_key != "your_serpapi_key_here":
        try:
            # Use SERPAPI directly instead of LangChain wrapper to avoid configuration issues
            import requests
            params = {
                'q': query,
                'api_key': serpapi_key,
                'engine': 'google',
                'num': num_results
            }
            response = requests.get('https://serpapi.com/search', params=params)
            
            if response.status_code == 200:
                data = response.json()
                results = []
                
                # Extract organic results
                if 'organic_results' in data:
                    for result in data['organic_results']:
                        title = result.get('title', '')
                        snippet = result.get('snippet', '')
                        link = result.get('link', '')
                        results.append(f"Title: {title}\nSnippet: {snippet}\nLink: {link}")
                
                if results:
                    return "\n\n".join(results)
                else:
                    print("⚠️  SERPAPI returned no organic results, trying fallback...")
            else:
                print(f"⚠️  SERPAPI HTTP error {response.status_code}, trying fallback...")
                
        except Exception as e:
            error_msg = str(e).lower()
            if any(term in error_msg for term in ['rate limit', 'quota', 'limit exceeded', 'too many requests']):
                print("⚠️  SERPAPI rate limit reached - falling back to basic Google search")
            else:
                print(f"⚠️  SERPAPI error: {e}")
                print("   Falling back to basic Google search...")
    
    # Fallback to basic Google search
    return basic_google_search(query, num_results)


def basic_google_search(query: str, num_results: int = 5) -> str:
    """
    Basic Google search without API key (fallback method).
    
    DESIGN DECISION: Use web scraping as fallback instead of LLM because:
    - LLMs can't directly access web search results
    - We need actual URLs and snippets, not generated content
    - This is data retrieval, not content analysis
    - Provides backup when paid APIs are unavailable
    - LLMs will analyze the scraped results later
    """
    try:
        from googlesearch import search as basic_search
        
        results = []
        # Remove the pause parameter that was causing issues
        for url in basic_search(query, num_results=num_results):
            results.append(url)
            if len(results) >= num_results:
                break
        
        if results:
            # Create a more structured response for LLM analysis
            formatted_results = []
            for i, url in enumerate(results, 1):
                formatted_results.append(f"Result {i}: {url}")
            return "\n".join(formatted_results)
        else:
            return "No search results found"
        
    except Exception as e:
        print(f"Basic search error: {e}")
        # Return a mock result for testing instead of complete failure
        return f"Search failed for query: {query[:50]}... - Error: {str(e)[:100]}"


def verify_sources(state: GraphState, llm: ChatOpenAI) -> GraphState:
    """
    Use web search to verify each citation with improved verification logic.
    
    DESIGN DECISION: Orchestrate verification workflow with traditional Python because:
    - Loop control and state management don't need LLM intelligence
    - Performance: iterating through citations should be fast
    - Clear separation: use tools for search, LLMs for analysis
    - Error handling and aggregation are better done with traditional code
    - LLMs are used as specialized analyzers, not workflow controllers
    """
    print("---NODE: VERIFYING SOURCES---")
    bib_entries = state['bibliography']
    valid_sources = []
    invalid_sources = []
    
    if not bib_entries:
        print("No bibliography found to verify.")
        return state

    for i, entry in enumerate(bib_entries):
        citation_text = entry['text'] if isinstance(entry, dict) else entry
        citation_type = entry.get('type', 'Unknown') if isinstance(entry, dict) else 'Unknown'
        citation_language = entry.get('language', 'Unknown') if isinstance(entry, dict) else 'Unknown'
        
        print(f"  Verifying citation {i+1}/{len(bib_entries)} ({citation_type}, {citation_language}): {citation_text[:60]}...")
        
        # Use appropriate verification strategy based on citation type
        verification_result = verify_single_citation(citation_text, citation_type, llm)
        
        # Store complete verification details for both valid and invalid sources
        source_details = {
            'text': citation_text,
            'confidence': verification_result['confidence'],
            'reason': verification_result.get('reason', 'No reason provided'),
            'evidence': verification_result.get('evidence', 'No evidence provided'),
            'search_results': verification_result.get('search_results', {}),
            'citation_type': citation_type,
            'citation_language': citation_language
        }
        
        if verification_result['is_valid']:
            valid_sources.append(source_details)
        else:
            invalid_sources.append(source_details)

    # Calculate overall verification confidence
    total_citations = len(bib_entries)
    if total_citations > 0:
        verification_confidence = len(valid_sources) / total_citations
    else:
        verification_confidence = 0.0

    # Analyze hyperlinks if present
    hyperlinks = state.get('hyperlinks', [])
    broken_links = [link for link in hyperlinks if not link['is_accessible']]
    academic_links = [link for link in hyperlinks if link['is_academic']]
    
    # Update the results for the current document
    doc_path = state['current_doc']
    for result in state['doc_results']:
        if result['document'] == doc_path:
            result['invalid_sources'] = invalid_sources
            result['valid_sources'] = valid_sources
            result['bibliography_count'] = total_citations
            result['verification_confidence'] = verification_confidence
            result['hyperlinks'] = hyperlinks
            result['broken_links'] = broken_links
            result['academic_links'] = academic_links
            
            # Update status to include link information
            link_status = ""
            if broken_links:
                link_status = f" ({len(broken_links)} broken links)"
            
            if not bib_entries:
                result['status'] = f'No Bibliography Found{link_status}'
            elif invalid_sources:
                result['status'] = f'Invalid Sources Found ({len(invalid_sources)}/{total_citations}){link_status}'
            else:
                result['status'] = f'All Sources Valid ({total_citations}){link_status}'
            break
            
    return state


def extract_url_from_citation(citation_text: str) -> str:
    """
    Extract URL from citation text if present.
    
    DESIGN DECISION: Use regex instead of LLM because:
    - URL patterns are deterministic and well-defined
    - LLMs would be overkill for simple pattern matching
    - Performance: regex is instant vs. API calls
    - This is a utility function that should be fast and reliable
    - No intelligence needed - just find http/https patterns
    """
    import re
    # Look for URLs in the citation text
    url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
    urls = re.findall(url_pattern, citation_text)
    return urls[0] if urls else None


def verify_single_citation(citation_text: str, citation_type: str, llm: ChatOpenAI) -> Dict[str, Any]:
    """
    Verify a single citation using intelligent search and LLM analysis.
    
    DESIGN DECISION: Use LLM for citation verification because:
    - Determining if a citation is real requires complex reasoning
    - Need to understand context, academic standards, and source credibility
    - LLMs excel at analyzing text relationships and making nuanced judgments
    - This is exactly the type of "fuzzy" problem that benefits from AI
    - Traditional rule-based systems would miss many edge cases
    - LLMs can understand academic writing patterns and citation norms
    """
    try:
        # Check if citation contains a URL (only once)
        url_in_citation = extract_url_from_citation(citation_text)
        
        # Choose search strategy based on citation type and URL presence
        if url_in_citation:
            # If there's a URL in the citation, search the URL directly
            search_query = url_in_citation
        elif citation_type == 'URL':
            # For URL citations without http prefix, add it
            search_query = citation_text if citation_text.startswith(('http://', 'https://')) else f'https://{citation_text}'
        elif citation_type in ['Hebrew', 'Mixed']:
            # For Hebrew/mixed, use broader search terms
            search_query = citation_text
        else:
            # For traditional citations, use exact match
            search_query = citation_text
        
        # Perform Google search
        search_result = google_search(search_query, num_results=5)
        
        # Use LLM to analyze the search result with citation type context
        # Pass the URL information to avoid re-extracting it
        analysis_result = analyze_search_results_with_llm(
            citation_text, citation_type, search_result, llm, url_in_citation
        )
        
        return analysis_result
        
    except Exception as e:
        return {
            'is_valid': False,
            'confidence': 0.0,
            'reason': f"Verification error: {e}",
            'search_results': {}
        }


def analyze_search_results_with_llm(citation_text: str, citation_type: str, search_result: str, 
                                          llm: ChatOpenAI, url_in_citation: str = None) -> Dict[str, Any]:
    """
    Use LLM to analyze search results and determine citation validity.
    
    DESIGN DECISION: Use LLM for search result analysis because:
    - Need to understand if search results match the citation
    - Requires complex reasoning about academic sources and credibility
    - LLMs can identify patterns, inconsistencies, and red flags
    - This is semantic analysis - understanding meaning and relationships
    - Traditional keyword matching would be too simplistic
    - LLMs can make nuanced judgments about source quality and relevance
    
    Args:
        url_in_citation: Pre-extracted URL from citation (optional, for efficiency)
    """
    # Use provided URL or extract it if not provided (fallback for backward compatibility)
    if url_in_citation is None:
        url_in_citation = extract_url_from_citation(citation_text)
    
    system_prompt = f"""You are an expert academic librarian specializing in multilingual citation verification. 
    Your task is to analyze search results and determine if a citation appears to be legitimate.
    
    CITATION TYPE: {citation_type}
    {'URL DETECTED: ' + url_in_citation if url_in_citation else ''}
    
    Consider these factors:
    1. Do the search results contain information that matches the citation?
    2. Are the sources reputable (academic journals, publishers, databases)?
    3. Do the author names, titles, and publication details align?
    4. Are there any red flags (broken links, suspicious domains, mismatched information)?
    
    SPECIAL CONSIDERATIONS:
    - For URLs: Check if the link is accessible and points to legitimate content. If searching a URL directly, look for the actual webpage content.
    - For Hebrew citations: Consider Hebrew academic sources and databases
    - For Mixed language: Verify both Hebrew and English components
    - For Quotes: Check if the quoted text matches real sources
    - For Traditional: Standard academic citation verification
    
    IMPORTANT: Be REASONABLE in your assessment:
    - If search results show related academic content that matches the citation, consider it VALID
    - If the citation appears in academic databases or reputable sources and matches the citation, it's likely VALID
    - Only flag as INVALID if there are clear red flags or no relevant results or the search results do not match the citation
    
    Return a JSON object with:
    - "is_valid": true/false
    - "confidence": 0.0-1.0 (confidence in your assessment)
    - "reason": brief explanation of your decision - include the reason why you are flagging the citation as valid or invalid
    - "evidence": specific details from search results that support your conclusion
    
    Be BALANCED - lean towards VALID unless there's clear evidence of invalidity."""
    
    # Ensure search_result is a string for prompt construction
    search_result_for_prompt = str(search_result) if search_result else ""
    
    user_prompt = (
        f"Analyze these search results for the citation:\n\n"
        f"CITATION TO VERIFY:\n{citation_text}\n\n"
        f"SEARCH RESULTS:\n{search_result_for_prompt[:2000]}\n\n"
        f"Based on these search results, is this citation legitimate? Return only valid JSON."
    )

    try:
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        response = llm.invoke(messages)
        
        # Parse LLM response
        import json
        analysis = json.loads(response.content)
        
        # Validate and clean the response
        is_valid = analysis.get('is_valid', False)
        confidence = max(0.0, min(1.0, analysis.get('confidence', 0.0)))
        
        # Ensure reason and evidence are strings to prevent type errors
        reason_raw = analysis.get('reason', 'LLM analysis completed')
        if isinstance(reason_raw, str):
            reason = reason_raw
        elif isinstance(reason_raw, (list, dict)):
            reason = str(reason_raw)
        else:
            reason = str(reason_raw) if reason_raw else 'LLM analysis completed'
            
        evidence_raw = analysis.get('evidence', 'No specific evidence provided')
        if isinstance(evidence_raw, str):
            evidence = evidence_raw
        elif isinstance(evidence_raw, (list, dict)):
            evidence = str(evidence_raw)
        else:
            evidence = str(evidence_raw) if evidence_raw else 'No specific evidence provided'
        
        # Additional validation based on search result quality and LLM evidence
        search_result_str = search_result_for_prompt
        
        if any(phrase in search_result_str.lower() for phrase in [
            "no search results found", 
            "search failed", 
            "no good duckduckgo search results found"
        ]):
            # Search failed - likely invalid
            if confidence > 0.3:  # Override if LLM is too confident with no results
                confidence = 0.1
                is_valid = False
                reason = "No search results found"
        elif "result 1:" in search_result_str.lower() or "title:" in search_result_str.lower():
            # We have search results, but respect the LLM's analysis of whether they match
            # Evidence is now guaranteed to be a string from the type conversion above
            evidence_lower = evidence.lower()
            
            # Check if the LLM's evidence clearly indicates the results don't match
            if any(negative_phrase in evidence_lower for negative_phrase in [
                "none of the search results mention",
                "search results do not align", 
                "no matching sources found",
                "results do not match",
                "titles and snippets provided do not align",
                "does not align with the citation",
                "no relevant results",
                "unable to find a match"
            ]):
                # LLM found results but determined they don't match - respect this judgment
                is_valid = False
                confidence = min(confidence, 0.3)  # Lower confidence for mismatched results
                reason = f"Search results found but do not match citation: {reason}"
            elif confidence < 0.3 and not is_valid:
                # Only give a small confidence boost if LLM was very uncertain and said invalid
                confidence = min(0.4, confidence + 0.1)
                # Don't automatically flip to valid - respect the LLM's original judgment
        
        return {
            'is_valid': is_valid,
            'confidence': confidence,
            'reason': reason,
            'evidence': evidence,
            'search_results': {
                'search_length': len(search_result_str),
                'has_doi_isbn': bool(re.search(r'(doi|isbn)', citation_text, re.IGNORECASE))
            }
        }
        
    except json.JSONDecodeError as e:
        # Fallback to simple analysis if LLM response is malformed
        return fallback_analysis(citation_text, citation_type, search_result)
    except Exception as e:
        return {
            'is_valid': False,
            'confidence': 0.0,
            'reason': f"LLM analysis error: {e}",
            'evidence': "Analysis failed",
            'search_results': {}
        }


def fallback_analysis(citation_text: str, citation_type: str, search_result: str) -> Dict[str, Any]:
    """
    Fallback analysis when LLM analysis fails.
    
    DESIGN DECISION: Use simple heuristics as fallback instead of retrying LLM because:
    - LLM failures might be due to rate limits or API issues
    - Simple heuristics provide reasonable defaults when AI is unavailable
    - Better to have some result than complete failure
    - Heuristics are fast and don't require API calls
    - Provides graceful degradation when AI services are down
    """
    # Check if we have actual search results
    has_good_results = (
        "no search results found" not in search_result.lower() and 
        "search failed" not in search_result.lower() and 
        len(search_result) > 50 and
        ("result 1:" in search_result.lower() or "title:" in search_result.lower())
    )
    
    # Calculate confidence - be more lenient
    confidence = 0.7 if has_good_results else 0.2
    
    # Lower the threshold for fallback analysis
    is_valid = confidence >= 0.5  # Lower threshold than config
    
    reason = ""
    if not is_valid:
        if not has_good_results:
            reason = "No search results found"
        elif confidence < 0.5:
            reason = f"Low confidence ({confidence:.2f}) - insufficient evidence"
    else:
        reason = "Search results suggest citation is legitimate"
    
    return {
        'is_valid': is_valid,
        'confidence': confidence,
        'reason': reason,
        'evidence': "Fallback analysis used",
        'search_results': {
            'search_length': len(search_result),
            'has_doi_isbn': bool(re.search(r'(doi|isbn)', citation_text, re.IGNORECASE))
        }
    }

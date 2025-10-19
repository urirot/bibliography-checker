"""
Reporting functions for generating comprehensive analysis reports.
"""

import os
import json
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any

import config


def generate_reports(all_doc_results: List[Dict[str, Any]]) -> None:
    """
    Generate comprehensive reports for the professor.
    
    DESIGN DECISION: Use Pandas + traditional Python instead of LLM for report generation because:
    - Report formatting is deterministic - we know exactly what output we want
    - LLMs would be overkill for simple data aggregation and CSV generation
    - Performance: data processing should be fast and reliable
    - Pandas provides excellent CSV handling and data manipulation
    - This is infrastructure code that should work consistently
    - LLMs are used for analysis, not for formatting results
    """
    timestamp = datetime.now().strftime(config.REPORT_TIMESTAMP_FORMAT)
    
    # Create summary report
    summary_data = []
    for result in all_doc_results:
        doc_name = os.path.basename(result['document'])
        
        # Create invalid citations list with first 5 words only
        invalid_citations_list = []
        for invalid_source in result.get('invalid_sources', []):
            citation_text = invalid_source.get('text', '')
            reason = invalid_source.get('reason', 'Unknown issue')
            # Get first 5 words
            first_five_words = ' '.join(citation_text.split()[:5])
            invalid_citations_list.append(f"{first_five_words} (Reason: {reason})")
        
        summary_data.append({
            'Student Document': doc_name,
            'Status': result['status'],
            'Total Citations': result['bibliography_count'],
            'Valid Citations': len(result.get('valid_sources', [])),
            'Invalid Citations Count': len(result.get('invalid_sources', [])),
            'Invalid Citations': '\n\n'.join(invalid_citations_list) if invalid_citations_list else 'None',
            'Total Links': len(result.get('hyperlinks', [])),
            'Broken Links': len(result.get('broken_links', [])),
            'Academic Links': len(result.get('academic_links', [])),
            'Verification Confidence': f"{result.get('verification_confidence', 0.0):.1%}",
            'Processing Time': result.get('processing_time', 'N/A'),
            'Errors': len(result.get('errors', []))
        })
    
    summary_df = pd.DataFrame(summary_data)
    
    print("\n\n" + "="*80)
    print("📊 BIBLIOGRAPHY VERIFICATION REPORT")
    print("="*80)
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total Documents Processed: {len(all_doc_results)}")
    print("\n📋 SUMMARY:")
    print(summary_df.to_string(index=False))
    
    # Save CSV report
    csv_path = f"bibliography_report_{timestamp}.csv"
    summary_df.to_csv(csv_path, index=False)
    print(f"\n💾 Summary report saved to: {csv_path}")
    
    # Generate and save detailed JSON report
    json_path = f"bibliography_report_{timestamp}.json"
    generate_json_report(all_doc_results, json_path)
    print(f"💾 Detailed JSON report saved to: {json_path}")
    
    # Print key insights
    print_key_insights(all_doc_results)


def print_key_insights(all_doc_results: List[Dict[str, Any]]) -> None:
    """
    Print key insights and statistics.
    
    DESIGN DECISION: Use traditional Python for statistics instead of LLM because:
    - Statistical calculations are deterministic and well-defined
    - LLMs would be overkill for simple counting and averaging
    - Performance: math operations should be instant
    - This is data processing, not content generation
    - Clear, predictable output is better than potentially creative LLM responses
    - Statistics are facts, not interpretations that need AI
    """
    print("\n🔍 KEY INSIGHTS:")
    total_docs = len(all_doc_results)
    docs_with_issues = sum(1 for r in all_doc_results if r.get('invalid_sources'))
    docs_no_bibliography = sum(1 for r in all_doc_results if 'No Bibliography' in r['status'])
    avg_confidence = sum(r.get('verification_confidence', 0) for r in all_doc_results) / total_docs if total_docs > 0 else 0
    
    print(f"  • {docs_with_issues}/{total_docs} documents have citation issues")
    print(f"  • {docs_no_bibliography}/{total_docs} documents lack proper bibliographies")
    print(f"  • Average verification confidence: {avg_confidence:.1%}")
    
    if docs_with_issues > 0:
        print(f"\n⚠️  Documents requiring attention:")
        for result in all_doc_results:
            if result.get('invalid_sources'):
                doc_name = os.path.basename(result['document'])
                invalid_count = len(result['invalid_sources'])
                print(f"    - {doc_name}: {invalid_count} potentially invalid citations")


def generate_json_report(all_doc_results: List[Dict[str, Any]], json_path: str) -> None:
    """
    Generate a detailed JSON report with full verification details including reasons and evidence.
    
    DESIGN DECISION: Use traditional Python JSON serialization instead of LLM because:
    - JSON formatting is deterministic and well-defined
    - LLMs would be overkill for simple data structure serialization
    - Performance: JSON serialization should be fast and reliable
    - This is data export, not content generation
    - We want exact preservation of verification details and evidence
    """
    # Prepare detailed JSON structure
    detailed_report = {
        'report_metadata': {
            'generated_at': datetime.now().isoformat(),
            'total_documents': len(all_doc_results),
            'tool_version': 'Bibliography Checker v1.0'
        },
        'documents': []
    }
    
    for result in all_doc_results:
        doc_name = os.path.basename(result['document'])
        
        # Format verification details for valid sources
        valid_sources_detailed = []
        for source in result.get('valid_sources', []):
            valid_sources_detailed.append({
                'text': source.get('text', ''),
                'confidence': source.get('confidence', 0.0),
                'reason': source.get('reason', 'No reason provided'),
                'evidence': source.get('evidence', 'No evidence provided'),
                'citation_type': source.get('citation_type', 'Unknown'),
                'citation_language': source.get('citation_language', 'Unknown'),
                'search_results_metadata': source.get('search_results', {})
            })
        
        # Format verification details for invalid sources
        invalid_sources_detailed = []
        for source in result.get('invalid_sources', []):
            invalid_sources_detailed.append({
                'text': source.get('text', ''),
                'confidence': source.get('confidence', 0.0),
                'reason': source.get('reason', 'No reason provided'),
                'evidence': source.get('evidence', 'No evidence provided'),
                'citation_type': source.get('citation_type', 'Unknown'),
                'citation_language': source.get('citation_language', 'Unknown'),
                'search_results_metadata': source.get('search_results', {})
            })
        
        # Format hyperlink analysis
        hyperlinks_detailed = []
        for link in result.get('hyperlinks', []):
            hyperlinks_detailed.append({
                'url': link.get('url', ''),
                'domain': link.get('domain', ''),
                'is_accessible': link.get('is_accessible', False),
                'status_code': link.get('status_code', 0),
                'response_time': link.get('response_time', 0),
                'is_academic': link.get('is_academic', False),
                'error': link.get('error', '')
            })
        
        # Create document entry with full details
        doc_entry = {
            'document_name': doc_name,
            'document_path': result.get('document', ''),
            'status': result.get('status', ''),
            'bibliography_count': result.get('bibliography_count', 0),
            'verification_confidence': result.get('verification_confidence', 0.0),
            'processing_time': result.get('processing_time', ''),
            'total_hyperlinks': len(result.get('hyperlinks', [])),
            'broken_links_count': len(result.get('broken_links', [])),
            'academic_links_count': len(result.get('academic_links', [])),
            'valid_sources': {
                'count': len(valid_sources_detailed),
                'sources': valid_sources_detailed
            },
            'invalid_sources': {
                'count': len(invalid_sources_detailed),
                'sources': invalid_sources_detailed
            },
            'hyperlinks_analysis': {
                'total_links': len(hyperlinks_detailed),
                'broken_links': len([l for l in hyperlinks_detailed if not l['is_accessible']]),
                'academic_links': len([l for l in hyperlinks_detailed if l['is_academic']]),
                'links': hyperlinks_detailed
            },
            'errors': result.get('errors', [])
        }
        
        detailed_report['documents'].append(doc_entry)
    
    # Save JSON report
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(detailed_report, f, indent=2, ensure_ascii=False)

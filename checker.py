"""
Bibliography Checker - Main Application
A tool to verify academic citations in student papers using LangGraph and LLMs.
"""

import os
import argparse
import logging
from datetime import datetime

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END

from config import (
    MODEL_NAME, TEMPERATURE, DEFAULT_PAPERS_FOLDER, SUPPORTED_FORMATS,
    ENABLE_LANGSMITH_TRACING, LANGSMITH_PROJECT, ENABLE_OPENAI_LOGGING, VERBOSE_MODE
)
from state import create_initial_state
from document_processing import ingest_documents, extract_text, find_bibliography
from verification import verify_sources
from reporting import generate_reports


def setup_logging():
    """
    Setup logging and tracing for the application.
    
    DESIGN DECISION: Use traditional Python logging instead of LLM-based logging because:
    - Logging is infrastructure code that needs to be reliable and fast
    - LLMs would be overkill for simple string formatting and file I/O
    - Standard logging provides better performance and debugging tools
    - LangSmith integration allows us to trace LLM calls separately
    """
    # Setup basic logging
    log_level = logging.INFO if VERBOSE_MODE else logging.WARNING
    
    # Create formatter
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # Setup console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    
    # Setup file handler for API logs
    if ENABLE_OPENAI_LOGGING:
        file_handler = logging.FileHandler('api_calls.log')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)
    
    if ENABLE_OPENAI_LOGGING:
        root_logger.addHandler(file_handler)
        print("📝 API calls will be saved to: api_calls.log")
    
    # Enable LangSmith tracing if configured
    if ENABLE_LANGSMITH_TRACING:
        try:
            # Set environment variables for LangSmith tracing
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGCHAIN_PROJECT"] = LANGSMITH_PROJECT
            
            # Check if LangSmith API key is available
            langsmith_key = os.environ.get("LANGSMITH_API_KEY")
            if langsmith_key:
                os.environ["LANGCHAIN_API_KEY"] = langsmith_key
                print(f"🔍 LangSmith tracing enabled for project: {LANGSMITH_PROJECT}")
                print(f"   View traces at: https://smith.langchain.com/projects")
                print(f"   API Key: {langsmith_key[:20]}...")
            else:
                print("⚠️  LangSmith API key not found in environment variables")
                print("   Make sure LANGSMITH_API_KEY is set in your .env file")
        except Exception as e:
            print(f"⚠️  Could not enable LangSmith tracing: {e}")
    
    # Enable OpenAI logging if configured
    if ENABLE_OPENAI_LOGGING:
        try:
            # Enable OpenAI API logging
            logging.getLogger("openai").setLevel(logging.DEBUG)
            logging.getLogger("httpx").setLevel(logging.DEBUG)
            
            # Also enable requests logging for better visibility
            logging.getLogger("requests").setLevel(logging.DEBUG)
            logging.getLogger("urllib3").setLevel(logging.DEBUG)
            
            print("📊 OpenAI API logging enabled")
            print("   Check OpenAI platform at: https://platform.openai.com/usage")
            print("   API logs at: https://platform.openai.com/logs")
        except Exception as e:
            print(f"⚠️  Could not enable OpenAI logging: {e}")


def build_workflow(llm):
    """
    Build the LangGraph workflow.
    
    DESIGN DECISION: Use LangGraph for orchestration because:
    - Complex multi-step process needs state management
    - Each node has clear responsibilities (extract -> find -> verify)
    - StateGraph provides automatic state passing between nodes
    - Allows for easy debugging and monitoring of each step
    - Can easily add conditional logic or parallel processing later
    """
    from state import GraphState
    workflow = StateGraph(GraphState)
    
    # Add nodes
    workflow.add_node("extract", extract_text)
    workflow.add_node("find_bib", lambda state: find_bibliography(state, llm))
    workflow.add_node("verify", lambda state: verify_sources(state, llm))
    
    # Set up the flow
    workflow.set_entry_point("extract")
    workflow.add_edge("extract", "find_bib")
    workflow.add_edge("find_bib", "verify")
    workflow.add_edge("verify", END)
    
    return workflow.compile()


def run_checker(docs_path: str):
    """
    Main function to orchestrate the bibliography checking process.
    
    DESIGN DECISION: Keep orchestration logic in traditional Python because:
    - File I/O and basic control flow don't need LLM intelligence
    - Performance-critical operations (looping through docs) stay fast
    - Clear separation: LLMs handle content analysis, Python handles workflow
    - Error handling and timing are better done with traditional code
    """
    # Initialize LLM
    load_dotenv()
    llm = ChatOpenAI(model=MODEL_NAME, temperature=TEMPERATURE)
    
    # Get all documents to process
    all_files = ingest_documents(docs_path)
    
    if not all_files:
        print(f"❌ No supported documents found in {docs_path}")
        print(f"   Supported formats: {', '.join(SUPPORTED_FORMATS)}")
        return
    
    # Initialize results
    initial_state = create_initial_state(docs_path, all_files)
    all_doc_results = initial_state['doc_results']
    
    # Build workflow
    workflow_app = build_workflow(llm)
    
    # Process each document
    for doc_info in all_doc_results:
        doc_path = doc_info['document']
        print(f"\n{'='*20}\nProcessing: {os.path.basename(doc_path)}\n{'='*20}")
        
        # Track processing time
        start_time = datetime.now()
        
        # Set up current document state
        current_doc_state = {
            "documents_path": docs_path,
            "current_doc": doc_path,
            "doc_results": all_doc_results,
            "current_text": "",
            "bibliography": [],
            "hyperlinks": [],
            "processing_errors": []
        }
        
        # Run the workflow
        final_state_for_doc = workflow_app.invoke(current_doc_state)
        all_doc_results = final_state_for_doc['doc_results']
        
        # Update processing time
        processing_time = datetime.now() - start_time
        for result in all_doc_results:
            if result['document'] == doc_path:
                result['processing_time'] = str(processing_time).split('.')[0]
                break
    
    # Generate reports
    generate_reports(all_doc_results)


def main():
    """
    Main entry point with command line argument parsing.
    
    DESIGN DECISION: Use argparse instead of LLM for CLI because:
    - CLI parsing is deterministic and well-defined
    - LLMs would be unnecessary overhead for simple flag parsing
    - Standard library provides better error handling and help text
    - Performance: CLI parsing should be instant, not require API calls
    """
    parser = argparse.ArgumentParser(
        description="Bibliography Checker - Verify academic citations in student papers"
    )
    parser.add_argument(
        "--folder", "-f", 
        default=DEFAULT_PAPERS_FOLDER,
        help=f"Folder containing student papers (default: {DEFAULT_PAPERS_FOLDER})"
    )
    parser.add_argument(
        "--verbose", "-v", 
        action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--trace", "-t",
        action="store_true", 
        help="Enable LangSmith tracing and OpenAI logging"
    )
    
    args = parser.parse_args()
    
    # Update config based on command line args
    if args.verbose:
        import config
        config.VERBOSE_MODE = True
    if args.trace:
        import config
        config.ENABLE_LANGSMITH_TRACING = True
        config.ENABLE_OPENAI_LOGGING = True
    
    papers_folder = args.folder
    
    # Setup logging and tracing
    setup_logging()
    
    # Create folder if it doesn't exist
    if not os.path.exists(papers_folder):
        print(f"📁 Creating folder '{papers_folder}'. Please add your student papers there.")
        os.makedirs(papers_folder)
        print(f"   Supported formats: {', '.join(SUPPORTED_FORMATS)}")
        print(f"   Run again after adding documents.")
        return
    
    print("🚀 Starting Bibliography Checker...")
    print(f"📂 Processing documents from: {papers_folder}")
    print(f"🤖 Using model: {MODEL_NAME}")
    print("-" * 50)
    
    try:
        run_checker(papers_folder)
        print("\n✅ Bibliography verification completed successfully!")
    except KeyboardInterrupt:
        print("\n⚠️  Process interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()

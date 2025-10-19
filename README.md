# 📚 Bibliography Checker

An intelligent tool to verify academic citations in student papers using LangGraph and LLMs. This tool helps professors quickly identify potentially fabricated or invalid references in student submissions.

## ✨ Features

- **Multi-format Support**: Processes PDF and Word (.docx) documents
- **Intelligent Multilingual Citation Extraction**: Uses advanced LLM prompts to find and parse all types of citations:
  - Traditional academic citations (APA, MLA, etc.)
  - Hebrew and mixed-language citations
  - Hyperlinks and URLs as citations
  - Quoted text referencing sources
  - Non-standard citation formats
- **Intelligent Multi-strategy Verification**: Employs multiple search approaches with LLM analysis:
  - Full citation text search
  - Author + title component search  
  - DOI/ISBN identifier search
  - **LLM-powered result analysis** to determine citation legitimacy
- **Hyperlink Detection & Validation**: Automatically finds and checks all URLs in documents:
  - Extracts all hyperlinks from text
  - Tests link accessibility (broken link detection)
  - Identifies academic domains (.edu, JSTOR, IEEE, etc.)
  - Reports response times and error details
- **Confidence Scoring**: Provides confidence levels for each citation verification
- **Comprehensive Reporting**: Generates both summary and detailed reports
- **Professor-friendly Output**: Clear, actionable insights for grading

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- OpenAI API key
- Required packages (see Installation)

### Installation

1. **Clone or download** this repository
2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up your OpenAI API key**:
   ```bash
   # Create a .env file in the project root
   echo "OPENAI_API_KEY=your_api_key_here" > .env
   ```

### Usage

1. **Add student papers** to the `student_papers` folder (or specify a different folder)

2. **Run the checker**:
   ```bash
   python checker.py
   ```

3. **View results** in the generated reports:
   - `bibliography_report_YYYYMMDD_HHMMSS.csv` - Summary table
   - `detailed_bibliography_report_YYYYMMDD_HHMMSS.txt` - Full analysis

### Command Line Options

```bash
python checker.py --help

Options:
  -f, --folder FOLDER    Specify folder with student papers (default: student_papers)
  -v, --verbose         Enable verbose error output
```

## 📊 Understanding the Output

### Summary Report (CSV)
- **Student Document**: Filename of the paper
- **Status**: Overall verification status (includes broken link count)
- **Total Citations**: Number of citations found
- **Valid Citations**: Number of verified citations
- **Invalid Citations Count**: Number of problematic citations
- **Invalid Citations**: List of problematic citations (first 5 words + reason, separated by double newlines)
- **Total Links**: Number of hyperlinks found
- **Broken Links**: Number of inaccessible URLs
- **Academic Links**: Number of academic/educational URLs
- **Verification Confidence**: Overall confidence percentage
- **Processing Time**: Time taken to process the document

### Status Meanings
- **All Sources Valid**: All citations appear to be legitimate
- **Invalid Sources Found**: Some citations couldn't be verified
- **No Bibliography Found**: Document lacks a proper bibliography section

## ⚙️ Configuration

Customize settings by editing the `config.py` file directly:

### Logging and Tracing

Enable detailed logging and tracing for debugging and monitoring:

```bash
# Enable verbose output
python checker.py --verbose

# Enable tracing (LangSmith + OpenAI logging)
python checker.py --trace

# Both verbose and tracing
python checker.py --verbose --trace
```

**LangSmith Tracing**: View detailed traces of all LLM calls at [smith.langchain.com](https://smith.langchain.com/projects)

**OpenAI Logging**: See API requests/responses in the console

### Search Configuration

The system uses Google Search for citation verification with two options:

**Option 1: SERPAPI (Recommended)**
- More reliable and faster
- Returns rich content snippets
- Get free API key: https://serpapi.com/
- Add to `.env`: `SERPAPI_KEY=your_key_here`

**Option 2: Basic Google Search (Fallback)**
- Works without API key
- May be slower and less reliable
- Used automatically if no SERPAPI key is found

### Configuration Options
- Confidence thresholds
- Bibliography text length (default: 5,000 characters from end)
- Output preferences
- Model settings

## 🔍 How It Works

### 1. Document Ingestion
- Scans specified folder for PDF and Word documents
- Handles multiple document formats

### 2. Text Extraction
- Extracts clean text from documents
- Handles various document structures

### 3. Bibliography Detection
- **Smart text selection**: Analyzes the last 5,000 characters where bibliographies are typically located
- **Multilingual LLM extraction**: Uses advanced prompts to identify all types of citations
- **Flexible citation recognition**: Handles Hebrew, English, mixed-language, URLs, quotes, and non-standard formats
- **Intelligent categorization**: Classifies citations by type, language, and source type
- Returns structured citation data with confidence scores and metadata

### 4. Citation Verification
- **Type-aware Search**: Adapts search strategy based on citation type (URL, Hebrew, Traditional, etc.)
- **Multilingual LLM Analysis**: Expert evaluation of search results with language-specific considerations
- **Smart Decision Making**: AI determines if citations are real or fabricated with type-specific logic
- **Enhanced Evidence**: Provides detailed evidence with citation type and language context

### 5. Report Generation
- Creates professor-friendly summaries
- Provides actionable insights
- Exports data in multiple formats

## 🎯 Best Practices

### For Professors
1. **Review flagged citations**: Low confidence doesn't always mean fake
2. **Check DOI/ISBN matches**: These provide highest confidence
3. **Consider citation style**: Some styles are harder to verify than others
4. **Use as screening tool**: Combine with manual review for best results

### For Students
1. **Use real citations**: This tool will catch fabricated references
2. **Include DOIs when available**: Improves verification confidence
3. **Follow citation style guides**: Proper formatting aids verification
4. **Verify your own citations**: Ensure they're accessible online

## 🛠️ Technical Details

### Architecture
- **LangGraph**: Orchestrates the verification workflow
- **OpenAI GPT-4o-mini**: Powers citation extraction and analysis
- **Google Search (SERPAPI)**: Provides high-quality web-based citation verification with fallback to basic search
- **Pandas**: Handles data processing and reporting

### Modular Structure
The codebase is organized into focused modules:
- `checker.py` - Main application and CLI interface
- `config.py` - Configuration settings and constants
- `state.py` - State definitions and data structures
- `document_processing.py` - Text extraction and bibliography detection
- `verification.py` - Citation verification logic
- `reporting.py` - Report generation and formatting

### Workflow
```
Document → Text Extraction → Bibliography Detection → Citation Verification → Reporting
```

### Error Handling
- Graceful failure for individual documents
- Comprehensive error logging
- Continues processing remaining documents
- Modular error handling in each component

## 🔧 Troubleshooting

### Common Issues

**"No good DuckDuckGo Search results found"**
- This is normal for some legitimate citations
- Check if citation has DOI/ISBN for higher confidence
- Consider lowering confidence threshold in config

**"Failed to parse bibliography JSON"**
- Document may have unusual bibliography format
- Try processing a simpler document first
- Check if document is corrupted

**"Document appears to be too short"**
- Document may be mostly images or corrupted
- Ensure document contains actual text content

### Getting Help

1. Run with `--verbose` flag for detailed error information
2. Check that your OpenAI API key is valid and has sufficient credits
3. Ensure documents are not password-protected
4. Verify internet connection for search functionality

## 📈 Future Enhancements

- Support for more document formats (RTF, ODT)
- Integration with academic databases (Google Scholar, CrossRef)
- Citation style-specific verification rules
- Batch processing for large document sets
- Web interface for easier use

## 📄 License

This project is for educational and academic use. Please ensure compliance with OpenAI's usage policies and academic integrity guidelines.

---

**Happy grading! 📝✨**

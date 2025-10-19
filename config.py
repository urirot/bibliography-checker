"""
Configuration settings for the Bibliography Checker.
"""

# LLM Settings
MODEL_NAME = "gpt-4o-mini"
TEMPERATURE = 0

# Logging and Tracing Settings
ENABLE_LANGSMITH_TRACING = True  # Set to False if you don't want LangSmith tracing
LANGSMITH_PROJECT = "bibliography-checker"  # Project name in LangSmith
ENABLE_OPENAI_LOGGING = True  # Enable OpenAI API request/response logging
VERBOSE_MODE = False  # Enable detailed console output

# Verification Settings
CONFIDENCE_THRESHOLD = 0.7  # Minimum confidence for considering a citation valid
BIBLIOGRAPHY_TEXT_LENGTH = 5000  # Characters from end of document to analyze for bibliography


# File Settings
DEFAULT_PAPERS_FOLDER = "student_papers"
SUPPORTED_FORMATS = (".pdf", ".docx")

# Report Settings
REPORT_TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S"
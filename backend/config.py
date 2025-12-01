"""Configuration for the LLM Council Ranking Members."""

import os

from dotenv import load_dotenv

load_dotenv()

# OpenRouter API key
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

# Council members - list of OpenRouter model identifiers
# Using cheaper models for cost efficiency
COUNCIL_MODELS = [
    # "openai/gpt-4o-mini",
    "google/gemini-2.0-flash-exp:free",
    # "anthropic/claude-3.5-haiku",
    "meta-llama/llama-3.3-70b-instruct:free",  # Updated from deprecated 3.1-8b model
    "google/gemma-3-27b-it:free",
    "meituan/longcat-flash-chat:free",
    "openai/gpt-oss-20b:free",
]

# Chair model - synthesizes final response
# Uncomment the line below to use a paid model instead
# CHAIR_MODEL = "openai/gpt-4o-mini"
CHAIR_MODEL = "openai/gpt-oss-20b:free"

# OpenRouter API endpoint
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Data directory for conversation storage
DATA_DIR = "data/conversations"

# Available models for selection
AVAILABLE_MODELS = [
    # Free models
    "google/gemini-2.0-flash-exp:free",
    "meta-llama/llama-3.3-70b-instruct:free",  # Updated from deprecated 3.1-8b model
    "google/gemma-3-27b-it:free",
    "meituan/longcat-flash-chat:free",
    "openai/gpt-oss-20b:free",
    # Paid models
    "openai/gpt-4o-mini",
    "openai/gpt-4o",
    "anthropic/claude-3.5-haiku",
    "anthropic/claude-3.5-sonnet",
    "google/gemini-pro",
]

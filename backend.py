# Filename: backend.py

import os
import re
import io
import json
import asyncio
import hashlib
import tempfile
from datetime import datetime
from typing import List, Dict, Optional, Any, Union
from dataclasses import dataclass, asdict
from enum import Enum
import logging

# FastAPI imports
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, BackgroundTasks, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, validator
from contextlib import asynccontextmanager

# Document processing
import docx2txt
import fitz  # PyMuPDF
from pptx import Presentation
import pandas as pd
from bs4 import BeautifulSoup
import requests

# NLP & ML
from transformers import pipeline
import torch
from sentence_transformers import SentenceTransformer
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans

# Rate limiting & caching
from functools import lru_cache
import time

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ----------------------------- Configuration -----------------------------

class Config:
    """Application configuration"""
    # Model settings
    SUMMARIZATION_MODEL = "facebook/bart-large-cnn"
    QA_MODEL = "deepset/roberta-large-squad2"
    EMBEDDING_MODEL = "all-MiniLM-L6-v2"

    # Processing settings
    MAX_CHUNK_SIZE = 3000
    OVERLAP_SIZE = 200
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    CACHE_TTL = 3600  # 1 hour

    # Device configuration
    DEVICE = 0 if torch.cuda.is_available() else -1

    # Supported formats
    SUPPORTED_EXTENSIONS = {
        '.txt', '.pdf', '.docx', '.pptx', '.md', '.html', '.htm', '.csv', '.json'
    }


# ----------------------------- Enums & Data Classes -----------------------------

class DocumentType(str, Enum):
    """Document type enumeration"""
    LEGAL = "legal"
    ACADEMIC = "academic"
    TECHNICAL = "technical"
    NEWS = "news"
    GENERAL = "general"
    MEDICAL = "medical"
    FINANCIAL = "financial"


class SummaryStyle(str, Enum):
    """Summary style options"""
    CONCISE = "concise"  # Brief overview
    DETAILED = "detailed"  # Comprehensive summary
    BULLET_POINTS = "bullets"  # Key points format
    EXECUTIVE = "executive"  # Executive summary style
    NARRATIVE = "narrative"  # Story-like flow


@dataclass
class ProcessingMetadata:
    """Metadata for document processing"""
    document_id: str
    filename: Optional[str]
    file_size: int
    processing_time: float
    chunks_processed: int
    timestamp: str
    document_type: DocumentType


# ----------------------------- Pydantic Models -----------------------------

class SummarizeRequest(BaseModel):
    """Request model for text summarization"""
    text: str = Field(..., min_length=10, max_length=500000, description="Text to summarize")
    style: SummaryStyle = Field(default=SummaryStyle.DETAILED, description="Summary style")
    max_length: Optional[int] = Field(default=None, ge=50, le=1000, description="Maximum summary length")
    min_length: Optional[int] = Field(default=None, ge=20, le=500, description="Minimum summary length")
    focus_topics: Optional[List[str]] = Field(default=None, description="Topics to focus on")
    language: Optional[str] = Field(default="auto", description="Target language (auto-detect if not specified)")

    @validator('min_length')
    def validate_lengths(cls, v, values):
        if v and values.get('max_length') and v >= values['max_length']:
            raise ValueError('min_length must be less than max_length')
        return v


class QARequest(BaseModel):
    """Request model for question answering"""
    question: str = Field(..., min_length=3, max_length=500, description="Question to answer")
    document: str = Field(..., min_length=10, max_length=500000, description="Context document")
    top_k: int = Field(default=3, ge=1, le=10, description="Number of answers to return")
    confidence_threshold: float = Field(default=0.3, ge=0.0, le=1.0, description="Minimum confidence score")


class AnalyzeRequest(BaseModel):
    """Request model for document analysis"""
    text: str = Field(..., min_length=10, description="Text to analyze")
    analysis_types: List[str] = Field(default=["summary", "keywords", "sentiment"],
                                      description="Types of analysis to perform")
    document_type: DocumentType = Field(default=DocumentType.GENERAL, description="Document category")


class BatchSummarizeRequest(BaseModel):
    """Request model for batch processing"""
    documents: List[SummarizeRequest] = Field(..., max_items=10, description="List of documents to summarize")
    priority: bool = Field(default=False, description="High priority processing")


class SearchRequest(BaseModel):
    """Semantic search request"""
    query: str = Field(..., min_length=3, description="Search query")
    documents: List[str] = Field(..., description="Documents to search through")
    top_n: int = Field(default=5, ge=1, le=20, description="Number of results")


class SummaryResponse(BaseModel):
    """Response model for summarization"""
    summary: str
    metadata: Dict[str, Any]
    key_points: List[str]
    word_count: Dict[str, int]
    processing_time: float


class QAResponse(BaseModel):
    """Response model for Q&A"""
    answers: List[Dict[str, Any]]
    best_answer: Dict[str, Any]
    context_used: str
    confidence: float


class AnalysisResponse(BaseModel):
    """Comprehensive analysis response"""
    summary: str
    keywords: List[Dict[str, float]]
    entities: List[Dict[str, str]]
    sentiment: Dict[str, float]
    readability: Dict[str, float]
    topics: List[str]
    metadata: Dict[str, Any]


# ----------------------------- Model Manager -----------------------------

class ModelManager:
    """Singleton pattern for managing ML models"""
    _instance = None
    _models = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def load_models(self):
        """Lazy loading of models"""
        logger.info("Initializing ML models...")

        if 'summarizer' not in self._models:
            logger.info("Loading summarization model...")
            self._models['summarizer'] = pipeline(
                "summarization",
                model=Config.SUMMARIZATION_MODEL,
                device=Config.DEVICE,
                batch_size=4 if Config.DEVICE != -1 else 1
            )

        if 'qa' not in self._models:
            logger.info("Loading Q&A model...")
            self._models['qa'] = pipeline(
                "question-answering",
                model=Config.QA_MODEL,
                device=Config.DEVICE
            )

        if 'embedder' not in self._models:
            logger.info("Loading embedding model...")
            self._models['embedder'] = SentenceTransformer(
                Config.EMBEDDING_MODEL,
                device='cuda' if torch.cuda.is_available() else 'cpu'
            )

        if 'sentiment' not in self._models:
            logger.info("Loading sentiment model...")
            self._models['sentiment'] = pipeline(
                "sentiment-analysis",
                model="distilbert-base-uncased-finetuned-sst-2-english",
                device=Config.DEVICE
            )

        logger.info("All models loaded successfully!")
        return self._models

    def get_model(self, name: str):
        """Get a specific model"""
        return self._models.get(name)

    def unload_models(self):
        """Unload models to free memory"""
        self._models.clear()
        torch.cuda.empty_cache() if torch.cuda.is_available() else None


model_manager = ModelManager()


# ----------------------------- Text Processing Utilities -----------------------------

class TextProcessor:
    """Advanced text processing utilities"""

    @staticmethod
    def generate_document_id(text: str) -> str:
        """Generate unique document ID"""
        return hashlib.md5(text.encode()).hexdigest()[:12]

    @staticmethod
    def clean_text(text: str) -> str:
        """Clean and normalize text"""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove special characters but keep sentence structure
        text = re.sub(r'[^\w\s.,;:!?()-]', '', text)
        return text.strip()

    @staticmethod
    def intelligent_chunking(text: str, max_length: int = Config.MAX_CHUNK_SIZE,
                             overlap: int = Config.OVERLAP_SIZE) -> List[str]:
        """
        Intelligent text chunking with semantic boundaries preservation
        """
        # Split into sentences first
        sentences = re.split(r'(?<=[.!?])\s+', text)
        chunks = []
        current_chunk = []
        current_length = 0

        for sentence in sentences:
            sentence_length = len(sentence)

            if current_length + sentence_length > max_length and current_chunk:
                # Save current chunk
                chunks.append(' '.join(current_chunk))
                # Keep overlap sentences for context
                overlap_sentences = current_chunk[-2:] if len(current_chunk) > 2 else current_chunk
                current_chunk = overlap_sentences + [sentence]
                current_length = sum(len(s) for s in current_chunk)
            else:
                current_chunk.append(sentence)
                current_length += sentence_length

        if current_chunk:
            chunks.append(' '.join(current_chunk))

        return chunks

    @staticmethod
    def extract_keywords_tfidf(text: str, top_n: int = 10) -> List[Dict[str, float]]:
        """Extract keywords using TF-IDF"""
        try:
            vectorizer = TfidfVectorizer(max_features=100, stop_words='english', ngram_range=(1, 2))
            tfidf_matrix = vectorizer.fit_transform([text])
            feature_names = vectorizer.get_feature_names_out()
            scores = tfidf_matrix.toarray()[0]

            # Get top keywords
            top_indices = scores.argsort()[-top_n:][::-1]
            keywords = [
                {"term": feature_names[i], "score": float(scores[i])}
                for i in top_indices if scores[i] > 0
            ]
            return keywords
        except Exception:
            return []

    @staticmethod
    def calculate_readability(text: str) -> Dict[str, float]:
        """Calculate readability metrics"""
        sentences = re.split(r'[.!?]+', text)
        words = text.split()
        syllables = sum(max(1, len(re.findall(r'[aeiouAEIOU]', word))) for word in words)

        if len(sentences) == 0 or len(words) == 0:
            return {"flesch_reading_ease": 0, "flesch_kincaid_grade": 0, "avg_sentence_length": 0}

        avg_sentence_length = len(words) / len(sentences)
        avg_syllables_per_word = syllables / len(words)

        # Flesch Reading Ease
        flesch = 206.835 - (1.015 * avg_sentence_length) - (84.6 * avg_syllables_per_word)

        # Flesch-Kincaid Grade Level
        fk_grade = (0.39 * avg_sentence_length) + (11.8 * avg_syllables_per_word) - 15.59

        return {
            "flesch_reading_ease": round(flesch, 2),
            "flesch_kincaid_grade": round(fk_grade, 2),
            "avg_sentence_length": round(avg_sentence_length, 2),
            "avg_syllables_per_word": round(avg_syllables_per_word, 2),
            "total_words": len(words),
            "total_sentences": len(sentences)
        }

    @staticmethod
    def extract_entities(text: str) -> List[Dict[str, str]]:
        """Simple entity extraction using regex patterns"""
        entities = []

        # Email pattern
        emails = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
        for email in emails:
            entities.append({"text": email, "type": "EMAIL", "label": "contact"})

        # URL pattern
        urls = re.findall(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', text)
        for url in urls:
            entities.append({"text": url, "type": "URL", "label": "reference"})

        # Date pattern
        dates = re.findall(
            r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b',
            text, re.IGNORECASE)
        for date in dates:
            entities.append({"text": date, "type": "DATE", "label": "temporal"})

        # Money pattern
        money = re.findall(r'\$\d+(?:,\d{3})*(?:\.\d{2})?|\d+(?:,\d{3})*(?:\.\d{2})?\s*(?:USD|EUR|GBP)', text)
        for m in money:
            entities.append({"text": m, "type": "MONEY", "label": "financial"})

        return entities


# ----------------------------- Document Extractors -----------------------------

class DocumentExtractor:
    """Handle various document formats"""

    @staticmethod
    async def extract_from_pdf(file_path: str) -> str:
        """Extract text from PDF with structure preservation"""
        doc = fitz.open(file_path)
        text_parts = []

        for page_num, page in enumerate(doc):
            text = page.get_text("text")
            # Add page markers for long documents
            if len(doc) > 5:
                text_parts.append(f"\n--- Page {page_num + 1} ---\n")
            text_parts.append(text)

        doc.close()
        return "\n".join(text_parts)

    @staticmethod
    async def extract_from_docx(file_path: str) -> str:
        """Extract text from DOCX"""
        return docx2txt.process(file_path)

    @staticmethod
    async def extract_from_pptx(file_path: str) -> str:
        """Extract text from PowerPoint"""
        prs = Presentation(file_path)
        text_parts = []

        for slide_num, slide in enumerate(prs.slides, 1):
            text_parts.append(f"\n--- Slide {slide_num} ---\n")
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    text_parts.append(shape.text)

        return "\n".join(text_parts)

    @staticmethod
    async def extract_from_csv(file_path: str) -> str:
        """Convert CSV to readable text format"""
        df = pd.read_csv(file_path)
        # Create a summary of the data
        summary = f"CSV Dataset Summary:\n"
        summary += f"Rows: {len(df)}, Columns: {len(df.columns)}\n\n"
        summary += f"Columns: {', '.join(df.columns)}\n\n"
        summary += "Sample Data (first 5 rows):\n"
        summary += df.head().to_string()
        summary += "\n\nStatistical Summary:\n"
        summary += df.describe().to_string()
        return summary

    @staticmethod
    async def extract_from_html(file_path: str) -> str:
        """Extract text from HTML"""
        with open(file_path, 'r', encoding='utf-8') as f:
            soup = BeautifulSoup(f.read(), 'html.parser')
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            return soup.get_text(separator='\n', strip=True)

    @staticmethod
    async def extract_text(file_path: str, filename: str) -> str:
        """Route to appropriate extractor based on file extension"""
        ext = os.path.splitext(filename)[1].lower()

        extractors = {
            '.pdf': DocumentExtractor.extract_from_pdf,
            '.docx': DocumentExtractor.extract_from_docx,
            '.pptx': DocumentExtractor.extract_from_pptx,
            '.csv': DocumentExtractor.extract_from_csv,
            '.html': DocumentExtractor.extract_from_html,
            '.htm': DocumentExtractor.extract_from_html,
        }

        if ext in ['.txt', '.md', '.json']:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()

        extractor = extractors.get(ext)
        if extractor:
            return await extractor(file_path)

        raise HTTPException(status_code=400, detail=f"Unsupported file format: {ext}")


# ----------------------------- FastAPI Application -----------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("Starting up Document AI API...")
    model_manager.load_models()
    yield
    # Shutdown
    logger.info("Shutting down...")
    model_manager.unload_models()


app = FastAPI(
    title="Document AI API",
    description="""
    Advanced Document Processing API with AI-powered summarization, Q&A, and analysis.

    Features:
    - Multi-format document support (PDF, DOCX, PPTX, CSV, HTML, TXT, MD, JSON)
    - Intelligent chunking with context preservation
    - Semantic search capabilities
    - Batch processing
    - Sentiment analysis
    - Keyword extraction
    - Readability metrics
    """,
    version="4.0.0",
    lifespan=lifespan
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer(auto_error=False)


# ----------------------------- API Endpoints -----------------------------

@app.get("/", tags=["Health"])
async def root():
    """Root endpoint with API information"""
    return {
        "name": "Document AI API",
        "version": "4.0.0",
        "status": "operational",
        "models_loaded": list(model_manager._models.keys()),
        "gpu_available": torch.cuda.is_available(),
        "endpoints": {
            "summarize": "/summarize",
            "summarize_file": "/summarize-file",
            "analyze": "/analyze",
            "ask": "/ask",
            "search": "/semantic-search",
            "batch": "/batch-summarize",
            "health": "/health"
        }
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "models": {
            "summarizer": model_manager.get_model('summarizer') is not None,
            "qa": model_manager.get_model('qa') is not None,
            "embedder": model_manager.get_model('embedder') is not None,
            "sentiment": model_manager.get_model('sentiment') is not None
        },
        "gpu": torch.cuda.is_available(),
        "memory_usage": torch.cuda.memory_allocated() if torch.cuda.is_available() else 0
    }


@app.post("/summarize", response_model=SummaryResponse, tags=["Summarization"])
async def summarize_text(request: SummarizeRequest):
    """
    Summarize text with customizable style and parameters
    """
    start_time = time.time()

    try:
        # Clean text
        text = TextProcessor.clean_text(request.text)
        if not text or len(text) < 50:
            raise HTTPException(status_code=400, detail="Text too short for summarization")

        # Generate document ID for caching potential
        doc_id = TextProcessor.generate_document_id(text)

        # Intelligent chunking
        chunks = TextProcessor.intelligent_chunking(text)

        # Adjust parameters based on style
        style_params = {
            SummaryStyle.CONCISE: {"max_length": 100, "min_length": 30},
            SummaryStyle.DETAILED: {"max_length": 250, "min_length": 80},
            SummaryStyle.BULLET_POINTS: {"max_length": 150, "min_length": 40},
            SummaryStyle.EXECUTIVE: {"max_length": 200, "min_length": 60},
            SummaryStyle.NARRATIVE: {"max_length": 300, "min_length": 100}
        }

        params = style_params.get(request.style, style_params[SummaryStyle.DETAILED])
        if request.max_length:
            params["max_length"] = request.max_length
        if request.min_length:
            params["min_length"] = request.min_length

        # Process chunks
        summarizer = model_manager.get_model('summarizer')
        summaries = []

        for chunk in chunks:
            summary = summarizer(
                chunk,
                max_length=params["max_length"],
                min_length=params["min_length"],
                do_sample=False,
                truncation=True
            )
            summaries.append(summary[0]['summary_text'])

        # Combine summaries
        final_summary = " ".join(summaries)

        # Extract key points (simple sentence extraction)
        sentences = re.split(r'(?<=[.!?])\s+', final_summary)
        key_points = [s.strip() for s in sentences[:5] if len(s.strip()) > 20]

        # Calculate metrics
        word_count = {
            "original": len(text.split()),
            "summary": len(final_summary.split()),
            "compression_ratio": round(len(final_summary.split()) / len(text.split()), 3)
        }

        processing_time = time.time() - start_time

        metadata = ProcessingMetadata(
            document_id=doc_id,
            filename=None,
            file_size=len(text),
            processing_time=processing_time,
            chunks_processed=len(chunks),
            timestamp=datetime.utcnow().isoformat(),
            document_type=DocumentType.GENERAL
        )

        return SummaryResponse(
            summary=final_summary,
            metadata=asdict(metadata),
            key_points=key_points,
            word_count=word_count,
            processing_time=round(processing_time, 3)
        )

    except Exception as e:
        logger.error(f"Summarization error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/summarize-file", response_model=SummaryResponse, tags=["Summarization"])
async def summarize_file(
        background_tasks: BackgroundTasks,
        file: UploadFile = File(...),
        style: SummaryStyle = Form(SummaryStyle.DETAILED),
        max_length: Optional[int] = Form(None),
        min_length: Optional[int] = Form(None)
):
    """
    Upload and summarize a document file
    """
    start_time = time.time()

    try:
        # Validate file
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")

        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in Config.SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported format. Supported: {Config.SUPPORTED_EXTENSIONS}"
            )

        # Check file size
        content = await file.read()
        if len(content) > Config.MAX_FILE_SIZE:
            raise HTTPException(status_code=413, detail="File too large (max 50MB)")

        # Save temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            # Extract text
            text = await DocumentExtractor.extract_text(tmp_path, file.filename)

            if not text or len(text.strip()) < 50:
                raise HTTPException(status_code=400, detail="Could not extract sufficient text from document")

            # Create summarize request
            req = SummarizeRequest(
                text=text,
                style=style,
                max_length=max_length,
                min_length=min_length
            )

            # Process
            response = await summarize_text(req)
            response.metadata["filename"] = file.filename
            response.metadata["file_size"] = len(content)

            return response

        finally:
            # Cleanup
            background_tasks.add_task(os.unlink, tmp_path)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"File processing error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analyze", response_model=AnalysisResponse, tags=["Analysis"])
async def analyze_document(request: AnalyzeRequest):
    """
    Comprehensive document analysis including summary, keywords, sentiment, and readability
    """
    start_time = time.time()

    try:
        text = TextProcessor.clean_text(request.text)
        doc_id = TextProcessor.generate_document_id(text)

        results = {}

        # Summary
        if "summary" in request.analysis_types:
            sum_req = SummarizeRequest(text=text, style=SummaryStyle.DETAILED)
            sum_resp = await summarize_text(sum_req)
            results["summary"] = sum_resp.summary

        # Keywords
        keywords = []
        if "keywords" in request.analysis_types:
            keywords = TextProcessor.extract_keywords_tfidf(text, top_n=15)

        # Sentiment
        sentiment = {"positive": 0.5, "negative": 0.5, "neutral": 0}
        if "sentiment" in request.analysis_types:
            sentiment_model = model_manager.get_model('sentiment')
            # Sample text if too long
            sample = text[:5000] if len(text) > 5000 else text
            chunks = TextProcessor.intelligent_chunking(sample, max_length=512)
            sentiments = []
            for chunk in chunks[:5]:  # Limit to first 5 chunks
                try:
                    result = sentiment_model(chunk[:512])[0]
                    sentiments.append(result)
                except:
                    continue

            if sentiments:
                pos_score = sum(1 for s in sentiments if s['label'] == 'POSITIVE') / len(sentiments)
                sentiment = {
                    "positive": round(pos_score, 3),
                    "negative": round(1 - pos_score, 3),
                    "neutral": 0.0
                }

        # Entities
        entities = TextProcessor.extract_entities(text)

        # Readability
        readability = TextProcessor.calculate_readability(text)

        # Simple topic modeling using keyword clustering
        topics = list(set([k["term"].split()[0] for k in keywords[:5]]))

        processing_time = time.time() - start_time

        return AnalysisResponse(
            summary=results.get("summary", ""),
            keywords=keywords,
            entities=entities,
            sentiment=sentiment,
            readability=readability,
            topics=topics,
            metadata={
                "document_id": doc_id,
                "document_type": request.document_type.value,
                "processing_time": round(processing_time, 3),
                "analysis_types": request.analysis_types,
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    except Exception as e:
        logger.error(f"Analysis error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ask", response_model=QAResponse, tags=["Q&A"])
async def ask_question(request: QARequest):
    """
    Answer questions based on document context with confidence scoring
    """
    try:
        question = request.question.strip()
        document = TextProcessor.clean_text(request.document)

        if not question or not document:
            raise HTTPException(status_code=400, detail="Question and document are required")

        # Semantic chunking for better context
        chunks = TextProcessor.intelligent_chunking(document, max_length=2000)

        qa_model = model_manager.get_model('qa')
        answers = []

        # Process chunks and get answers
        for chunk in chunks:
            try:
                result = qa_model(question=question, context=chunk)
                result['context'] = chunk[:200] + "..." if len(chunk) > 200 else chunk
                answers.append(result)
            except Exception as e:
                logger.warning(f"Chunk processing error: {e}")
                continue

        if not answers:
            raise HTTPException(status_code=404, detail="Could not find answer in document")

        # Sort by confidence and filter
        answers.sort(key=lambda x: x['score'], reverse=True)
        filtered_answers = [a for a in answers if a['score'] >= request.confidence_threshold]

        if not filtered_answers:
            filtered_answers = answers[:1]  # Return best even if below threshold

        # Format top k answers
        top_answers = []
        for ans in filtered_answers[:request.top_k]:
            top_answers.append({
                "answer": ans['answer'],
                "confidence": round(float(ans['score']), 4),
                "start": ans.get('start', 0),
                "end": ans.get('end', 0)
            })

        best = filtered_answers[0]

        return QAResponse(
            answers=top_answers,
            best_answer={
                "answer": best['answer'],
                "confidence": round(float(best['score']), 4)
            },
            context_used=best.get('context', chunks[0][:300]),
            confidence=round(float(best['score']), 4)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Q&A error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/semantic-search", tags=["Search"])
async def semantic_search(request: SearchRequest):
    """
    Semantic search across multiple documents using embeddings
    """
    try:
        embedder = model_manager.get_model('embedder')

        # Encode query
        query_embedding = embedder.encode(request.query, convert_to_tensor=True)

        # Encode documents
        doc_embeddings = embedder.encode(request.documents, convert_to_tensor=True)

        # Calculate similarities
        similarities = np.array(embedder.similarity(query_embedding, doc_embeddings).cpu())[0]

        # Get top results
        top_indices = similarities.argsort()[-request.top_n:][::-1]

        results = []
        for idx in top_indices:
            results.append({
                "document_index": int(idx),
                "similarity_score": round(float(similarities[idx]), 4),
                "document_preview": request.documents[idx][:200] + "..."
                if len(request.documents[idx]) > 200 else request.documents[idx]
            })

        return {
            "query": request.query,
            "results": results,
            "total_documents": len(request.documents)
        }

    except Exception as e:
        logger.error(f"Search error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/batch-summarize", tags=["Batch Processing"])
async def batch_summarize(request: BatchSummarizeRequest):
    """
    Process multiple documents in batch
    """
    results = []
    errors = []

    for i, doc in enumerate(request.documents):
        try:
            result = await summarize_text(doc)
            results.append({
                "index": i,
                "status": "success",
                "data": result
            })
        except Exception as e:
            errors.append({
                "index": i,
                "status": "error",
                "error": str(e)
            })

    return {
        "processed": len(results),
        "errors": len(errors),
        "results": results,
        "error_details": errors
    }


@app.get("/supported-formats", tags=["Utilities"])
async def get_supported_formats():
    """Get list of supported file formats"""
    return {
        "formats": list(Config.SUPPORTED_EXTENSIONS),
        "max_file_size_mb": Config.MAX_FILE_SIZE / (1024 * 1024),
        "max_text_length": 500000
    }


# ----------------------------- Error Handlers -----------------------------

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(f"Global error: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "type": type(exc).__name__}
    )

# ----------------------------- Run Command -----------------------------
# uvicorn backend:app --host 0.0.0.0 --port 8000 --workers 2
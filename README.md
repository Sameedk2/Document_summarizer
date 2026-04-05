<h1 align="center"> Document Summarizer </h1>
<p align="center"> Transforming Complex Codebases and Technical Documentation into Professional Repository Personas </p>

<p align="center">
  <img alt="Build" src="https://img.shields.io/badge/Build-Passing-brightgreen?style=for-the-badge">
  <img alt="Issues" src="https://img.shields.io/badge/Issues-0%20Open-blue?style=for-the-badge">
  <img alt="Contributions" src="https://img.shields.io/badge/Contributions-Welcome-orange?style=for-the-badge">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge">
</p>
<!-- 
  **Note:** These are static placeholder badges. Replace them with your project's actual badges.
  You can generate your own at https://shields.io
-->

## 📌 Table of Contents

- [🚀 Overview](#-overview)
- [✨ Key Features](#-key-features)
- [🛠️ Tech Stack & Architecture](#-tech-stack--architecture)
- [📁 Project Structure](#-project-structure)
- [🚀 Getting Started](#-getting-started)
- [🔧 Usage](#-usage)
- [🤝 Contributing](#-contributing)
- [📝 License](#-license)

---

## 🚀 Overview

**Document Summarizer** is an intelligent documentation architect designed to bridge the gap between complex source code and accessible, high-quality repository documentation. By leveraging state-of-the-art Natural Language Processing (NLP) and a high-performance backend, this tool transforms the daunting task of manual README creation into a seamless, automated experience. Whether you are dealing with raw text, multi-format documents, or entire repository structures, Document Summarizer extracts the core essence of your project to build a professional narrative.

> ### ⚠️ The Problem
> Creating comprehensive, professional documentation for software projects is time-consuming and often inconsistent. Developers spend hours writing README files, frequently leaving out important details or struggling to present their work professionally. Many projects suffer from poor documentation, making them less accessible to contributors and users, which ultimately leads to lower adoption rates and increased maintenance overhead.

### 💡 The Solution
Document Summarizer eliminates the documentation burden by automatically analyzing your project assets and generating professional summaries and structured content. By providing a suite of endpoints for text and file analysis, it allows developers to distill technical complexity into clear, concise, and valuable documentation. This tool provides the "Brain" for your repository's first impression, ensuring that every user and contributor understands the value proposition of your work instantly.

### 🏗️ Architecture Overview
The system is built on a robust REST API architecture using **FastAPI**, optimized for high throughput and low latency. The intelligence layer is powered by **PyTorch** and the **Hugging Face Transformers** ecosystem, utilizing a singleton `ModelManager` for efficient resource allocation. The processing pipeline integrates advanced text utilities from **scikit-learn** and specialized extractors for handling a diverse array of document formats.

---

## ✨ Key Features

Document Summarizer is not just a text compressor; it is a full-scale analytical engine tailored for documentation workflows.

*   🚀 **High-Performance API Interface:** Built with **FastAPI**, the system provides near-instantaneous responses, ensuring that your documentation generation workflow never hits a bottleneck.
*   🧠 **Intelligent Semantic Chunking:** Unlike naive text splitting, our engine preserves semantic boundaries. It understands context, ensuring that summaries are coherent and logically structured.
*   📄 **Universal Document Extraction:** Seamlessly process information from multiple sources including PDFs (**PyMuPDF**), Word documents (**docx2txt**), PowerPoint presentations (**python-pptx**), and structured data (**pandas**).
*   🔍 **Advanced Metadata Analysis:** Automatically calculate readability scores and extract key entities using regex-based patterns to provide a deep dive into the complexity of your documentation.
*   📊 **Keyword Extraction via TF-IDF:** Identifies the most significant technical terms in your repository using scikit-learn's vectorization, ensuring your README highlights what truly matters.
*   🛡️ **Resource-Efficient Model Management:** Features a lazy-loading `ModelManager` that handles large Transformer models with a singleton pattern, preventing memory leakage and optimizing GPU/CPU utilization.
*   🔄 **Batch Processing Capabilities:** Designed for scale, the API supports batch summarization requests to handle large-scale repository documentation in a single pass.

---

## 🛠️ Tech Stack & Architecture

The architecture of Document Summarizer is designed for modularity and high-speed data processing.

### **Core Technologies**

| Technology | Purpose | Why it was Chosen |
| :--- | :--- | :--- |
| **FastAPI** | Backend Framework | Offers asynchronous support and high-performance routing for ML model serving. |
| **PyTorch** | Deep Learning Core | Provides the computational backbone for running advanced NLP summarization models. |
| **Transformers** | NLP Engine | Access to state-of-the-art pre-trained models for high-quality text generation and analysis. |
| **PyMuPDF / Docx2txt** | Document Parsing | Industry-standard libraries for accurate extraction of text from binary file formats. |
| **Scikit-Learn** | Analytical Processing | Used for TF-IDF keyword extraction and statistical data processing. |
| **Pydantic** | Data Validation | Ensures strict type checking and validation for API requests and responses. |
| **Uvicorn** | ASGI Server | Provides a lightning-fast production-grade server for the FastAPI application. |

### **Internal Component Roles**
- **ModelManager:** Acts as the central nervous system, managing the lifecycle of machine learning models to ensure efficient memory usage.
- **TextProcessor:** Handles the heavy lifting of cleaning, normalizing, and chunking text to prepare it for AI analysis.
- **DocumentExtractor:** A versatile utility that detects file types and applies the correct parsing logic for a wide range of extensions.

---

## 📁 Project Structure

The project follows a streamlined, flat-hierarchy structure optimized for rapid deployment and clarity.

```
Sameedk2-Document_summarizer-4455af9/
├── 📁 .idea/                          # IDE configuration files
│   ├── 📁 inspectionProfiles/         # Code quality profile settings
│   │   └── 📄 profiles_settings.xml   # XML configuration for code inspections
│   ├── 📄 .gitignore                  # Git exclusion rules for IDE files
│   ├── 📄 Document_summarizer.iml      # IntelliJ project module file
│   ├── 📄 misc.xml                    # Project-wide settings
│   ├── 📄 modules.xml                 # Module definitions
│   └── 📄 vcs.xml                     # Version control mapping
├── 📄 backend.py                      # Main application logic and FastAPI endpoints
├── 📄 index.html                      # Entry point for the web interface
└── 📄 requirements.txt                # Comprehensive list of Python dependencies
```

---

## 🚀 Getting Started

### Prerequisites

- **Python:** Version 3.9 through 3.12 is required.
- **Package Manager:** `pip` (standard with Python installation).

### Installation

1.  **Clone the Repository**
    ```bash
    git clone https://github.com/[your-username]/Document_summarizer.git
    cd Document_summarizer
    ```

2.  **Create a Virtual Environment**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows use `venv\Scripts\activate`
    ```

3.  **Install Dependencies**
    The project relies on several high-performance libraries. Ensure your environment is up to date.
    ```bash
    pip install --upgrade pip
    pip install -r requirements.txt
    ```

4.  **Verify Model Compatibility**
    The system will download the required Transformer models on the first run. Ensure you have a stable internet connection.

---

## 🔧 Usage

Document Summarizer operates as a RESTful service. Below are the primary ways to interact with the system.

### **Running the Server**
Start the application using Uvicorn:
```bash
uvicorn backend:app --reload --port 8000
```

### **API Endpoints & Actions**

The API provides 9 distinct endpoints (including health and metadata checks). Here are the primary routes:

#### **1. Health Check**
Verify the status of the API and the availability of ML models.
- **Method:** `GET`
- **Endpoint:** `/health`
- **Benefit:** Ensures the system is ready to process documents before initiating large jobs.

#### **2. Text Summarization**
Generate a concise summary of raw text content.
- **Method:** `POST`
- **Endpoint:** `/summarize`
- **Payload Example:**
  ```json
  {
    "text": "Your long technical content here...",
    "style": "professional",
    "max_length": 150
  }
  ```

#### **3. File-Based Summarization**
Upload documents directly to receive a summary of their contents.
- **Method:** `POST`
- **Endpoint:** `/summarize-file`
- **Supported Formats:** `.pdf`, `.docx`, `.pptx`, `.txt`, `.xlsx`, `.csv`.
- **Benefit:** Allows you to summarize whitepapers, design docs, or spreadsheets into README sections.

#### **4. Deep Document Analysis**
Extract more than just a summary. Get keywords, readability scores, and metadata.
- **Method:** `POST`
- **Endpoint:** `/analyze`
- **Benefit:** Provides the technical "DNA" of your project, useful for creating "Technical Specifications" sections in documentation.

### **Manual Interaction**
You can access the automated Swagger documentation provided by FastAPI at:
`http://localhost:8000/docs`

---

## 🤝 Contributing

We welcome contributions to improve Document Summarizer! Your input helps make this project better for the developer community.

### How to Contribute

1. **Fork the repository** - Click the 'Fork' button at the top right of this page.
2. **Create a feature branch** 
   ```bash
   git checkout -b feature/amazing-feature
   ```
3. **Make your changes** - Improve code, documentation, or NLP features.
4. **Test thoroughly** - Ensure all FastAPI endpoints respond correctly.
   ```bash
   pytest tests/
   ```
5. **Commit your changes** - Write clear, descriptive commit messages.
   ```bash
   git commit -m 'Add: Implementation of semantic keyword filtering'
   ```
6. **Push to your branch**
   ```bash
   git push origin feature/amazing-feature
   ```
7. **Open a Pull Request** - Submit your changes for review.

### Development Guidelines

- ✅ **Style:** Follow PEP 8 guidelines for Python code.
- 📝 **Documentation:** Add docstrings to any new functions in `backend.py`.
- 🧪 **Testing:** Write tests for any new endpoints or processing logic.
- 🎯 **Atomic Commits:** Keep changes focused on a single logical improvement.

### Ideas for Contributions
- 🐛 **Bug Fixes:** Optimization of the `DocumentExtractor` for edge-case PDF formats.
- ✨ **New Features:** Support for more document types or different summarization styles (e.g., "Bullet Points").
- ⚡ **Performance:** Further optimization of the TF-IDF extraction logic.

---

## 📝 License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for complete details.

### What this means:

- ✅ **Commercial use:** You can use this project commercially.
- ✅ **Modification:** You can modify the code to fit your needs.
- ✅ **Distribution:** You can distribute this software freely.
- ✅ **Private use:** You can use this project privately within your organization.
- ⚠️ **Liability:** The software is provided "as is", without warranty of any kind.
- ⚠️ **Trademark:** This license does not grant any trademark rights.

---

<p align="center">Made with ❤️ by the Document Summarizer Team</p>
<p align="center">
  <a href="#">⬆️ Back to Top</a>
</p>

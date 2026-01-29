Trelpha is a sophisticated web application that detects fake news and misinformation using a hybrid approach combining:
Artificial Intelligence - Semantic similarity analysis using sentence transformers
Natural Language Processing - NLTK for claim extraction and text analysis
Rule-Based Heuristics - Domain reputation, content quality, keyword detection
Multi-Source Verification - Cross-references claims against trusted sources
External APIs - Google Fact Check, NewsAPI integration
The ProblemIn today's digital age, misinformation spreads faster than facts. Users need a reliable tool to:

✅ Verify news articles before sharing
✅ Identify clickbait and sensationalized content
✅ Check source credibility
✅ Make informed decisions about what to trust
The SolutionTrelpha provides:

0-100% Credibility Score - Easy-to-understand rating
AI Verdict - Clear classification (Highly Credible, Questionable, Fake)
Evidence-Based Analysis - Shows why the score was given
Source Attribution - Links to verification sources
User-Friendly Interface - Beautiful, responsive design
✨ Features🔍 Core Analysis Features1. Multiple Input Methods

URL Analysis - Analyze any news article URL
Text Analysis - Paste article text directly
YouTube Support - Extract and analyze video transcripts
Batch Processing - Check multiple articles quickly
2. Advanced AI Analysis

Semantic Similarity - Compare claims with trusted sources using sentence transformers
Claim Extraction - Automatically identify key claims using NLP
Multi-Source Verification - Cross-check against 5+ sources per claim
Context Understanding - Analyze writing style and structure
3. Domain Reputation System

Trusted Domains - BBC, Reuters, CNN, NYT, .gov, .edu (bonus points)
Fake News Sites - WorldNewsDailyReport, NationalReport, etc. (severe penalty)
Unknown Sites - Neutral evaluation with content-based scoring
4. Content Quality Analysis

Length Analysis - Penalizes thin content, rewards detailed articles
Grammar Check - Proper punctuation and sentence structure
Source Attribution - Looks for "according to", "reported", "said"
Keyword Detection - Flags clickbait phrases like "SHOCKING!", "YOU WON'T BELIEVE!"
👤 User Management1. Free Tier

5 free article checks
No registration required
Full analysis features
Perfect for casual users
2. Registered Users

Unlimited article checks
Save analysis history (future feature)
Personalized dashboard (future feature)
Priority processing (future feature)
🛠️ Technology Stack
Backend

Python (3.8+) – Core programming language

Flask (3.0.0) – Web framework

Web Scraping & Data Collection

BeautifulSoup4 (4.12.2) – HTML parsing & scraping

Requests (2.31.0) – HTTP requests

Selenium (4.15.0) – Dynamic content scraping

WebDriver Manager (4.0.1) – Chrome driver management

YouTube Transcript API (0.6.1) – Video transcript extraction

Natural Language Processing & AI

NLTK (3.8.1) – Text preprocessing & NLP tasks

Sentence Transformers (2.2.2) – Semantic similarity analysis

from flask import Flask, render_template, request, redirect, url_for, session, flash
from urllib.parse import urlparse
from datetime import datetime
from bs4 import BeautifulSoup
import os, csv, requests, re, json, hashlib
import nltk
nltk.download("punkt", quiet=True)

from nltk.tokenize import sent_tokenize
from sentence_transformers import SentenceTransformer, util

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

from youtube_transcript_api import YouTubeTranscriptApi

app = Flask(__name__)
app.secret_key = "trelpha-secret-key-2024"

GOOGLE_FACTCHECK_KEY = os.environ.get("GOOGLE_FACTCHECK_KEY")
GOOGLE_SEARCH_KEY = os.environ.get("GOOGLE_SEARCH_KEY")
GOOGLE_CX = os.environ.get("GOOGLE_CX")
NEWSAPI_KEY = os.environ.get("NEWSAPI_KEY")

FREE_LIMIT = 5
semantic_model = SentenceTransformer("all-MiniLM-L6-v2")

FAKE_NEWS_DOMAINS = [
    "worldnewsdailyreport.com", "nationalreport.net", "empirenews.net",
    "theonion.com", "dailymash.co.uk", "borowitzreport.com", "babylonbee.com",
    "huzlers.com", "8shit.net", "react365.com", "newswatch33.com"
]

TRUSTED_DOMAINS = [
    "bbc.co.uk", "bbc.com", "reuters.com", "apnews.com", "nytimes.com",
    "washingtonpost.com", "theguardian.com", "cnn.com", "npr.org",
    "gov", "edu", "who.int", "cdc.gov", "nih.gov"
]

SUSPICIOUS_KEYWORDS = [
    "shocking", "unbelievable", "you won't believe", "mind-blowing", 
    "doctors hate", "one weird trick", "miracle cure", "secret revealed",
    "going viral", "breaking news:", "exposed", "conspiracy"
]

USERS_FILE = "users.json"
REPORTS_FILE = "reports.csv"

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f, indent=2)

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, hashed):
    return hash_password(password) == hashed

def check_for_keywords(text):
    text_lower = text.lower()
    count = sum(1 for keyword in SUSPICIOUS_KEYWORDS if keyword in text_lower)
    return count

def check_domain_reputation(domain):
    domain = domain.lower()
    if any(fake in domain for fake in FAKE_NEWS_DOMAINS):
        return -60, 0
    if any(trusted in domain for trusted in TRUSTED_DOMAINS):
        if any(x in domain for x in ['.gov', '.edu', 'who.int', 'cdc.gov']):
            return +30, 3
        return +20, 2
    return -5, 1

def analyze_content_quality(text, title):
    score = 0
    if len(text) < 200:
        score -= 30
    elif len(text) < 500:
        score -= 15
    elif len(text) > 1000:
        score += 15
    
    exclamation_count = title.count('!')
    if exclamation_count > 2:
        score -= 20
    elif exclamation_count > 0:
        score -= 10
    
    keyword_count = check_for_keywords(text + " " + title)
    score -= (keyword_count * 8)
    
    return score

def calculate_credibility_score(domain, text, title):
    base_score = 50
    domain_modifier, trust_level = check_domain_reputation(domain)
    base_score += domain_modifier
    content_score = analyze_content_quality(text, title)
    base_score += content_score
    
    if len(text) > 200:
        period_count = text.count('.')
        if period_count < len(text) / 500:
            base_score -= 10
    
    source_indicators = ['according to', 'reported', 'said']
    has_sources = sum(1 for i in source_indicators if i in text.lower())
    if has_sources == 0 and len(text) > 300:
        base_score -= 10
    elif has_sources > 2:
        base_score += 10
    
    return max(0, min(100, base_score))

def scrape_article(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        r = requests.get(url, timeout=10, headers=headers)
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = " ".join(p.get_text() for p in soup.find_all("p"))
        title = soup.title.string if soup.title else "Article"
        if len(text.strip()) < 200:
            return None, None, "Article appears empty"
        return title.strip(), text.strip(), None
    except Exception as e:
        return None, None, str(e)

def scrape_with_selenium(url):
    try:
        options = webdriver.ChromeOptions()
        options.add_argument("--headless")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        driver.get(url)
        driver.implicitly_wait(5)
        text = driver.find_element(By.TAG_NAME, "body").text
        driver.quit()
        if len(text.strip()) < 200:
            return None, None, "Page blocked"
        return "Dynamic Page", text, None
    except Exception as e:
        return None, None, f"Selenium failed: {e}"

def extract_youtube_id(url):
    match = re.search(r"(?:v=|\/)([0-9A-Za-z_-]{11})", url)
    return match.group(1) if match else None

def scrape_youtube_transcript(url):
    try:
        video_id = extract_youtube_id(url)
        if not video_id:
            return None, None, "Invalid YouTube URL"
        transcript = YouTubeTranscriptApi.get_transcript(video_id)
        text = " ".join([t["text"] for t in transcript])
        if len(text.strip()) < 100:
            return None, None, "Transcript unavailable"
        return "YouTube Transcript", text, None
    except Exception as e:
        return None, None, f"YouTube error: {e}"

def fact_check_claim(query):
    if not GOOGLE_FACTCHECK_KEY:
        return 0
    try:
        url = "https://factchecktools.googleapis.com/v1alpha1/claims:search"
        params = {"query": query, "key": GOOGLE_FACTCHECK_KEY}
        r = requests.get(url, params=params, timeout=10).json()
        return len(r.get("claims", []))
    except:
        return 0

def check_newsapi(title):
    if not NEWSAPI_KEY:
        return 0
    try:
        url = "https://newsapi.org/v2/everything"
        params = {"q": title[:100], "apiKey": NEWSAPI_KEY, "pageSize": 5}
        r = requests.get(url, params=params, timeout=10).json()
        return len(r.get("articles", []))
    except:
        return 0

def extract_claims(text):
    return [s for s in sent_tokenize(text) if len(s) > 40][:5]

def google_search(query, num=5):
    if not GOOGLE_SEARCH_KEY or not GOOGLE_CX:
        return []
    try:
        url = "https://www.googleapis.com/customsearch/v1"
        params = {"key": GOOGLE_SEARCH_KEY, "cx": GOOGLE_CX, "q": query, "num": num}
        r = requests.get(url, params=params, timeout=10).json()
        return r.get("items", [])
    except:
        return []

def source_weight(link):
    link = link.lower()
    if ".gov" in link or ".edu" in link:
        return 1.0
    if any(s in link for s in ["bbc","reuters","cnn"]):
        return 0.9
    return 0.6

def semantic_similarity(a, b):
    e1 = semantic_model.encode(a, convert_to_tensor=True)
    e2 = semantic_model.encode(b[:500], convert_to_tensor=True)
    return float(util.cos_sim(e1, e2)[0][0])

def evidence_check(text):
    results = []
    for c in extract_claims(text):
        sources = google_search(c)
        sims, trust = [], []
        for s in sources:
            try:
                page = requests.get(s["link"], timeout=5, headers={'User-Agent': 'Mozilla/5.0'})
                soup = BeautifulSoup(page.text, "html.parser")
                body = soup.get_text(" ", strip=True)[:1000]
                sims.append(semantic_similarity(c, body))
                trust.append(source_weight(s["link"]))
            except:
                continue
        if sims:
            results.append({
                "claim": c,
                "similarity": round(sum(sims)/len(sims),3),
                "trust": round(sum(trust)/len(trust),3),
                "sources": [s["link"] for s in sources]
            })
    return results

def credibility_from_evidence(results):
    if not results:
        return 0
    sim_avg = sum(r["similarity"] for r in results) / len(results)
    trust_avg = sum(r["trust"] for r in results) / len(results)
    high_agreement = sum(1 for r in results if r["similarity"] > 0.7) / len(results)
    medium_agreement = sum(1 for r in results if r["similarity"] > 0.5) / len(results)
    evidence_score = (0.4 * sim_avg + 0.3 * high_agreement + 0.2 * trust_avg + 0.1 * medium_agreement) * 100
    return round(evidence_score, 2)

def get_ai_verdict(score):
    if score >= 80:
        return "✅ Highly Credible"
    elif score >= 70:
        return "✓ Likely Reliable"
    elif score >= 55:
        return "⚠ Mixed Signals"
    elif score >= 40:
        return "⚠ Questionable"
    elif score >= 25:
        return "❌ Likely Misleading"
    else:
        return "❌ HIGH RISK - Fake"

@app.route("/", methods=["GET","POST"])
def index():
    if "usage_count" not in session:
        session["usage_count"] = 0
        session["user_id"] = os.urandom(8).hex()

    if request.method == "POST":
        if session["usage_count"] >= FREE_LIMIT and not session.get("logged_in"):
            flash("Free limit reached! Please login.", "warning")
            return redirect(url_for("login"))

        url = request.form.get("url","").strip()
        raw = request.form.get("raw_text","").strip()

        if not url and not raw:
            flash("Please enter a URL or text", "danger")
            return redirect(url_for("index"))

        if url:
            if not url.startswith("http"):
                url = "https://" + url
            if "youtube.com" in url or "youtu.be" in url:
                title, text, error = scrape_youtube_transcript(url)
            else:
                title, text, error = scrape_article(url)
                if error or not text:
                    title, text, error = scrape_with_selenium(url)
            if error:
                flash(f"Error: {error}", "danger")
                return redirect(url_for("index"))
            domain = urlparse(url).netloc.replace("www.","")
        else:
            title, text = "User Input", raw
            domain = "user_input"

        base = calculate_credibility_score(domain, text, title)
        evidence = evidence_check(text)
        ev_score = credibility_from_evidence(evidence)
        fact_hits = fact_check_claim(title)
        newsapi_hits = check_newsapi(title)

        if evidence and len(evidence) > 0:
            score = (0.5 * base + 0.5 * ev_score)
        else:
            score = base * 0.85
        
        if fact_hits > 0:
            score -= 30
        
        if newsapi_hits > 3:
            score += 5
        
        domain_modifier, trust_level = check_domain_reputation(domain)
        if trust_level == 0:
            score = min(score, 20)
        elif trust_level == 3:
            score = max(score, 70)
        
        score = max(0, min(100, round(score, 2)))
        ai_result = get_ai_verdict(score)

        session["usage_count"] += 1
        
        return render_template("result.html",
            title=title, 
            text=text[:2000],
            domain=domain,
            credibility_score=score, 
            factcheck_hits=fact_hits,
            newsapi_hits=newsapi_hits,
            ai_result=ai_result,
            is_suspicious=check_for_keywords(text + " " + title) > 0,
            evidence=evidence)

    return render_template("index.html", 
                         usage_count=session.get("usage_count", 0),
                         logged_in=session.get("logged_in", False))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        users = load_users()
        if username in users and verify_password(password, users[username]["password"]):
            session["logged_in"] = True
            session["username"] = username
            session["usage_count"] = 0
            flash("Login successful!", "success")
            return redirect(url_for("index"))
        else:
            flash("Invalid credentials", "danger")
    return render_template("login.html")

@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()
        
        if len(username) < 3:
            flash("Username must be at least 3 characters", "danger")
            return render_template("signup.html")
        if len(password) < 6:
            flash("Password must be at least 6 characters", "danger")
            return render_template("signup.html")
        if password != confirm_password:
            flash("Passwords do not match", "danger")
            return render_template("signup.html")
        
        users = load_users()
        if username in users:
            flash("Username already exists", "danger")
            return render_template("signup.html")
        
        users[username] = {
            "password": hash_password(password),
            "email": email,
            "created_at": datetime.now().isoformat()
        }
        save_users(users)
        flash("Account created! Please login.", "success")
        return redirect(url_for("login"))
    return render_template("signup.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out", "success")
    return redirect(url_for("index"))

@app.route("/report", methods=["POST"])
def report():
    file_exists = os.path.isfile(REPORTS_FILE)
    with open(REPORTS_FILE,"a",newline="",encoding="utf-8") as f:
        w = csv.writer(f)
        if not file_exists:
            w.writerow(["url","reason","user_id","timestamp"])
        w.writerow([
            request.form.get("url", ""),
            request.form.get("reason", ""),
            session.get("user_id", "unknown"),
            datetime.now().isoformat()
        ])
    flash("Report submitted", "success")
    return redirect(url_for("index"))

@app.route("/admin")
def admin():
    if not session.get("logged_in") or session.get("username") != "admin":
        flash("Admin access required", "danger")
        return redirect(url_for("login"))
    reports = []
    if os.path.exists(REPORTS_FILE):
        with open(REPORTS_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            reports = list(reader)
    return render_template("admin.html", reports=reports)

if __name__ == "__main__":
    if not os.path.exists(USERS_FILE):
        default_users = {
            "admin": {
                "password": hash_password("admin123"),
                "email": "admin@trelpha.com",
                "created_at": datetime.now().isoformat()
            }
        }
        save_users(default_users)
    app.run(debug=True, use_reloader=False)
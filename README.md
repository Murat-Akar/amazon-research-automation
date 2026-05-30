# Amazon Product Research Automation

An AI-powered automation system for Amazon FBA private label product research. Replaces hours of manual work by automatically scraping Amazon New Releases, running Helium 10 Xray analysis, and scoring products using business-logic rules.

## What It Does

Private label sellers need to find profitable product niches before sourcing from manufacturers. The traditional workflow involves manually browsing Amazon New Releases, running Helium 10 Xray on each product, and evaluating market data — a process that can take hours per research session.

This system automates that entire pipeline:

1. **Scrapes Amazon New Releases** across configurable categories
2. **Runs Helium 10 Xray** automatically via browser automation (no API needed)
3. **Filters products** using hard rules (eliminates hazmat, food, supplements) and soft rules (price range, rating)
4. **Scores each market** across 6 dimensions and outputs ranked opportunities

The system scores rather than decides — the final call stays with the human.

## Architecture

```
Amazon New Releases → Product Queue → Filter Engine → Xray Analysis → Scoring → Dashboard
     (Playwright)       (SQLite)     (Business Rules)   (H10 Browser     (6-dim)   (React)
                                                          Automation)
```

**Backend:** Python 3.11, FastAPI, SQLAlchemy, SQLite  
**Scraping:** Playwright (headed mode, anti-bot measures)  
**Browser Automation:** Real Chrome with Helium 10 extension (PyAutoGUI + Claude Vision for UI parsing)  
**Frontend:** React (Vite), Tailwind CSS, Recharts  
**APIs:** Keepa (price/BSR history), Anthropic Claude (vision-based screen parsing)

## Key Technical Features

### Helium 10 Xray Automation
Helium 10 has no public API at the Platinum tier — the only way to automate it is browser automation. The system launches real Chrome (not Playwright's bundled browser) with the H10 extension loaded, automates the login flow, triggers Xray on each product, and parses the results.

### New Entrant Viability Metric
Standard market analysis looks at average review count. This system uses a more useful signal: **what is the median revenue of sellers with 0–75 reviews in this market?** If low-review sellers aren't making money, it's not a viable entry point regardless of the market's overall revenue.

### Smart Filtering
Categories like Food, Hazmat, Supplements, and Chemicals are eliminated before any paid API calls are made. This minimizes Keepa and Claude API costs.

### Rate Limiting
Self-imposed rate limiting (10 pages/minute max, randomized 2–5s delays, exponential backoff on retry) to avoid triggering Amazon and Helium 10 bot detection.

## Scoring Dimensions

| Dimension | What It Measures |
|---|---|
| Demand Score | Monthly search volume + trend direction |
| Competition Score | Average review count of top 10 sellers (lower = better) |
| Entry Score | Median revenue of low-review sellers (0–75 reviews) |
| Margin Score | Estimated ROI based on DDP cost and Amazon fees |
| Sourcing Score | Supplier availability and MOQ on Alibaba |
| Risk Score | Market stability, seasonality, IP risk |

**Target ROI:** 120–135% (`ROI = Net Profit / DDP × 100`)

## Setup

### Prerequisites
- Python 3.11+
- Node.js 18+
- Google Chrome with Helium 10 extension installed (Platinum plan required)
- Keepa API key (~$54/month)
- Anthropic API key (for vision parsing)

### Installation

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/amazon-research-automation.git
cd amazon-research-automation

# Install Python dependencies
pip install -e .

# Install frontend dependencies
cd frontend && npm install && cd ..

# Configure environment
cp .env.example .env
# Edit .env and fill in your API keys and Helium 10 credentials
```

### Running

```bash
# Initialize categories
python scripts/seed_categories.py

# Start backend (in one terminal)
uvicorn backend.main:app --reload

# Start frontend (in another terminal)
cd frontend && npm run dev

# Run a scan manually
python scripts/run_full_scan.py tools --pages 2

# Or trigger via API
curl -X POST http://localhost:8000/api/scan/start \
  -H "Content-Type: application/json" \
  -d '{"category_slug": "tools-home-improvement"}'
```

## Configuration

All settings are managed via `.env` (copy from `.env.example`):

- **Filter thresholds** — min/max price, rating, review count
- **Scraper behavior** — delays, retry count, pages per minute
- **API keys** — Keepa, Anthropic
- **Helium 10** — extension path, login credentials

Filter settings can also be updated at runtime via the API (`/api/settings`).

## Project Status

| Phase | Description | Status |
|---|---|---|
| Faz 1 | Amazon scraping + database | Done |
| Faz 2 | AI classification + filtering | Done |
| Faz 3 | Helium 10 Xray automation | Done |
| Faz 4 | Scoring engine | In progress |
| Faz 5 | React dashboard | In progress |

## Disclaimer

This tool is for personal research use. Use it responsibly and in accordance with Amazon's and Helium 10's terms of service. Rate limiting is built in but the user is responsible for their own usage.

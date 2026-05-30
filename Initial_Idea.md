# AI-Powered Amazon Product Research System

## 1. Project Overview

This project is an advanced, AI-assisted Amazon product research system designed to replicate and scale a proven manual workflow used for identifying profitable private label opportunities.

The goal is **NOT** to fully automate decision-making, but to build a system that:

* Automates repetitive research steps
* Filters and analyzes large volumes of products
* Produces high-quality, pre-evaluated opportunities
* Allows human decision-making at the final stage

This system should behave like a **junior analyst working at extreme speed**, not a fully autonomous business operator.

---

## 2. Developer Context

The developer of this project:

* Is a beginner/intermediate programmer
* Has strong business intuition (Amazon FBA, product research)
* Is willing to invest significant time to build a high-quality system
* Wants **production-level thinking**, not beginner shortcuts
* Prefers **clarity, structure, and practicality over theory**

This project must be built as if:

> A senior engineer is designing the system, but keeping it understandable and maintainable.

---

## 3. Core Objective

To automate the following workflow:

### Manual Workflow (to replicate)

1. Browse Amazon New Releases
2. Filter products:

   * Price > (I want to set this value from the interface)
   * Not food (I want to set this value from the interface)
   * Not chemical (I want to set this value from the interface)
   * Prefer mechanical/simple products (I want to set this value from the interface)
3. Search product keyword on Amazon
4. Analyze using tools (Helium 10 style):

   * Search volume
   * Trend (increasing/decreasing)
   * Seasonality
   * Total demand
   * Review distribution
5. Evaluate competition:

   * High review barrier?
   * Low-review sellers succeeding?
   * Market saturation level
6. Check Alibaba:

   * Unit cost
   * MOQ
   * Supplier availability
7. Estimate profitability:

   * Amazon fees
   * Margins
8. Decide whether to pursue product

---

## 4. System Philosophy

This system must follow these principles:

### 4.1 Not Fully Autonomous

* The system should NOT blindly decide “winning products”
* It should produce **ranked, scored opportunities**

### 4.2 Data → Rules → Scoring

Everything must be structured as:

* Data collection
* Rule-based filtering
* Scoring system

### 4.3 Scalable Thinking

Design for:

* Hundreds of products per scan
* Repeatable workflows
* Future automation expansion

---

## 5. High-Level Architecture

### Layer 1 — Product Discovery

* Source: Amazon New Releases, category pages
* Extract:

  * Title
  * Price
  * Rating
  * Category
  * ASIN

### Layer 2 — Filtering Engine

Apply rules:

* Price > (I want to set this value from the interface)
* Exclude food/chemical categories (I want to set this value from the interface)
* Prefer simple/mechanical products (I want to set this value from the interface)
* Optional: AI classification for product type
* other rules (I want to set this value from the interface)

### Layer 3 — Keyword & Demand Analysis

* Extract main keyword
* Analyze:

  * Search volume
  * Trend (90/365 days, 2-3 years)
  * Seasonality
* Label:

  * Growing / Stable / Declining / Seasonal

### Layer 4 — Competition Analysis

Compute:

* Top 10 ürünün yorum sayılarının ortalaması (pazardaki rekabet seviyesini anlamak için)
* Revenue estimates (Helium 10 would give this value, but if we use another tool...)
* Review-to-revenue ratio (I want to see both the review average and the revenue average)
* Number and revenue of low-review competitors (0–40 reviews)

Define:
**New Entrant Success Indicator**
= Success of low-review sellers vs total competition

### Layer 5 — Supplier & Cost Estimation

* Search Alibaba (or equivalent)
* Estimate:

  * Unit cost range
  * MOQ
  * Supplier count
* Optional:

  * Generate RFQ draft message

### Layer 6 — Profitability Engine

Estimate:

* Selling price
* Amazon fees
* Shipping cost
* Landed cost
* Net margin

### Layer 7 — Scoring System

Each product receives:

* Demand Score
* Competition Score
* Entry Score
* Margin Score
* Sourcing Score
* Risk Score

Final Output:

* Ranked product list
* Top opportunities shortlist

---

## 6. Tooling Strategy

### 6.1 AI Agent (Core Brain)

* Claude Code (and/or some api tool and/or other tool and/or LLM) will orchestrate:

  * Data collection
  * Analysis
  * Decision logic

### 6.2 MCP (Model Context Protocol)

Used to expose internal tools:

Examples:

* `scan_new_releases(category)`
* `extract_keywords(product)`
* `analyze_market(keyword)`
* `estimate_profit(product)`
* `score_product(product_data)`

### 6.3 Browser Automation

Required for:

* Amazon scraping
* Helium 10 interaction (if used)

Tools:

* Playwright (preferred)
* Puppeteer (alternative)
* or Other tools (I want to use the best tool for the job)

### 6.4 API Integration (Optional but Recommended)

* Replace UI scraping where possible
* Improve stability and scalability

---

## 7. Key Challenges

### 7.1 No Clean API (Helium 10)

* Must rely on browser automation or alternatives
* System should be modular to replace data sources later

### 7.2 Data Reliability

* Scraped data may break
* Must include error handling and retries

### 7.3 Over-Automation Risk

* Avoid blind trust in scores
* Keep human validation step

---

## 8. Expected Output

The system should output structured data like:

```json
{
  "product": "Example Product",
  "price": 29.99,
  "keyword": "example keyword",
  "demand_score": 8.2,
  "competition_score": 6.5,
  "entry_score": 7.8,
  "margin_score": 9.1,
  "risk_score": 5.0,
  "final_score": 8.0,
  "notes": "Strong opportunity with low-review competitors succeeding"
}
```

---

## 9. Development Approach

### Phase 1 — Basic Pipeline

* Scrape Amazon
* Basic filtering
* Simple scoring

### Phase 2 — Market Analysis

* Add keyword + competition logic

### Phase 3 — Profitability Layer

* Add cost + margin calculations

### Phase 4 — AI Integration

* Use Claude for:

  * classification
  * reasoning
  * summarization

### Phase 5 — Optimization

* Speed improvements
* Better scoring models
* UI / dashboard (optional)

---

## 10. Final Goal

Build a system that:

* Replaces 70–80% of manual product research work
* Produces higher-quality opportunities faster
* Scales beyond human limitations
* Still keeps human judgment in control

---

## 11. Mindset Requirement

This project must be treated as:

* A serious system, not a side script
* A long-term asset
* A competitive advantage tool

It should be built with:

* Clean structure
* Clear logic
* Expandability in mind

---

## End of Specification

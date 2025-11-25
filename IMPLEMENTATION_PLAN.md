# CrewAI Multi-Agent Product Attribute Extraction System
## Implementation Plan

---

## Executive Summary

This plan outlines a multi-agent system using CrewAI to extract structured product attributes from 1,057 items across 60 product lines. The system will run agents in parallel, ensure data consistency, and validate extraction quality.

---

## 1. System Architecture Overview

### Agent Types

1. **Product Line Specialist Agents (60 agents)** - One per product line
   - Expert in specific product category
   - Extracts relevant attributes from descriptions
   - Returns structured data in JSON format

2. **Unit Standardization Agent (1 agent)**
   - Ensures all measurements use consistent units
   - Converts feet to inches, pounds to ounces as needed
   - Validates numeric formats

3. **Quality Control Agent (1 agent)**
   - Reviews extractions for completeness
   - Scores accuracy (0-100)
   - Flags incomplete or suspicious data

4. **Orchestrator Agent (1 agent)**
   - Manages workflow
   - Distributes work to product line agents
   - Aggregates results

---

## 2. LLM Recommendations

### Recommended Primary LLM: **GPT-4o** (OpenAI)

**Pros:**
- Superior reasoning for complex attribute extraction
- Excellent at structured output (JSON)
- Strong understanding of technical specifications
- Good at unit conversions and mathematical operations
- **Cost: ~$2.50 per 1M input tokens, $10 per 1M output tokens**

**Estimated Cost for Full Run:**
- 1,057 items × ~500 tokens per item = ~528,500 input tokens
- Plus agent communication overhead: ~200,000 tokens
- **Total estimated cost: $5-10** for one complete run

### Alternative LLMs (Tier List):

#### Tier 1 - Premium (Best Quality)
1. **GPT-4o** - Best overall, recommended
2. **Claude 3.5 Sonnet (Anthropic)** - Excellent reasoning, great at detailed analysis
3. **Gemini 1.5 Pro (Google)** - Very good, great for complex reasoning

#### Tier 2 - Cost-Effective
1. **GPT-4o-mini** - 60% cheaper, still very capable (~$2-3 for full run)
2. **Gemini 1.5 Flash** - Fast and cheap, good for repetitive tasks
3. **Claude 3 Haiku** - Budget option with decent quality

#### Tier 3 - Open Source (Free but requires hosting)
1. **Llama 3.1 70B** - Excellent open source option
2. **Mixtral 8x7B** - Good for structured extraction
3. **Qwen 2.5 72B** - Strong on technical content

### Hybrid Approach (RECOMMENDED)
- **Product Line Specialists:** GPT-4o-mini (good quality, low cost)
- **Unit Standardization:** GPT-4o-mini (simple validation)
- **Quality Control:** GPT-4o (premium reasoning for validation)
- **Orchestrator:** GPT-4o-mini or local logic

**Estimated hybrid cost: $3-5 per full run**

---

## 3. Data Schema Design

### Product Line Categories & Expected Attributes

#### High Volume Categories:

**1. CORRUGATED - STOCK (353 items)**
```json
{
  "length_inches": float,
  "width_inches": float,
  "height_inches": float,
  "ect_rating": string,  // e.g., "32ECT", "44ECT"
  "flute_type": string,  // e.g., "C", "B", "E"
  "material": string,    // e.g., "Kraft", "White"
  "units_per_bundle": int,
  "units_per_pallet": int,
  "pallet_size": string, // e.g., "48X40", "48X48"
  "print_options": string
}
```

**2. POLY - BAG (120 items)**
```json
{
  "length_inches": float,
  "width_inches": float,
  "thickness_mil": float,
  "material_type": string,  // e.g., "LDPE", "HDPE", "LLDPE"
  "closure_type": string,   // e.g., "zipper", "seal", "open"
  "color": string,
  "units_per_package": int,
  "special_features": array  // e.g., ["anti-static", "FDA approved"]
}
```

**3. STRETCH FILM - HAND (91 items)**
```json
{
  "width_inches": float,
  "gauge_thickness": int,
  "length_feet": int,
  "film_type": string,      // e.g., "Cast", "Blown"
  "color": string,
  "rolls_per_case": int,
  "cases_per_skid": int,
  "core_size_inches": float
}
```

**4. FOAM - EPE (78 items)**
```json
{
  "length_inches": float,
  "width_inches": float,
  "thickness_inches": float,
  "density": string,
  "color": string,
  "perforation": boolean,
  "sheets_per_bundle": int
}
```

**5. BUBBLE - ROLLS (63 items)**
```json
{
  "width_inches": float,
  "length_feet": float,
  "bubble_size_inches": float,
  "layers": int,
  "perforation_inches": float,
  "material": string,
  "rolls_per_pallet": int
}
```

### Medium Volume Categories (10-50 items each):
- Tape products
- Strapping materials
- Paper products
- Jansan cleaning supplies
- Edge protectors
- Mailers

### Low Volume Categories (1-10 items each):
- Equipment
- Specialty items
- Miscellaneous supplies

---

## 4. Implementation Phases

### Phase 1: Setup & Configuration (Week 1)
- [ ] Install CrewAI and dependencies
- [ ] Set up LLM API keys (OpenAI, Anthropic, Google)
- [ ] Create project structure
- [ ] Design database schema for output

### Phase 2: Core Agent Development (Week 1-2)
- [ ] Create base agent class
- [ ] Implement product line specialist agents
- [ ] Develop unit standardization agent
- [ ] Build quality control agent
- [ ] Create orchestrator agent

### Phase 3: Parallel Processing Infrastructure (Week 2)
- [ ] Implement parallel execution using CrewAI's async features
- [ ] Add rate limiting for API calls
- [ ] Create progress tracking and logging
- [ ] Build error handling and retry logic

### Phase 4: Testing & Refinement (Week 2-3)
- [ ] Test on sample data (10-20 items per product line)
- [ ] Refine prompts based on results
- [ ] Validate unit conversions
- [ ] Check QC agent accuracy

### Phase 5: Production Run (Week 3)
- [ ] Run full extraction on all 1,057 items
- [ ] Generate quality reports
- [ ] Export to structured format (JSON/CSV/Database)
- [ ] Manual review of flagged items

### Phase 6: Integration (Week 4)
- [ ] Create import scripts for e-commerce platform
- [ ] Build admin interface for reviewing/editing attributes
- [ ] Set up ongoing maintenance process

---

## 5. Technical Stack

### Required Python Packages
```
crewai==0.28.0
crewai-tools==0.2.0
openai==1.12.0
anthropic==0.18.1
google-generativeai==0.4.0
pandas==2.2.0
openpyxl==3.1.2
pydantic==2.6.0
python-dotenv==1.0.0
asyncio
aiohttp==3.9.3
tenacity==8.2.3  # For retry logic
rich==13.7.0     # For beautiful console output
```

### Project Structure
```
sonic-skylab/
├── .env                          # API keys
├── config/
│   ├── llm_config.py            # LLM configurations
│   ├── product_schemas.py        # Product attribute schemas
│   └── agent_prompts.py          # Agent system prompts
├── agents/
│   ├── base_agent.py             # Base agent class
│   ├── product_line_agents.py    # Specialist agents
│   ├── unit_standardizer.py      # Unit conversion agent
│   ├── quality_control.py        # QC agent
│   └── orchestrator.py           # Main orchestrator
├── data/
│   ├── input/
│   │   └── AgenticAI_ItemAttributes.xlsx
│   ├── output/
│   │   ├── extracted_attributes.json
│   │   ├── extracted_attributes.csv
│   │   └── quality_report.json
│   └── cache/                    # Cache LLM responses
├── utils/
│   ├── data_loader.py
│   ├── parallel_processor.py
│   ├── rate_limiter.py
│   └── logger.py
├── main.py                       # Entry point
├── test_sample.py                # Test on 10 items
└── requirements.txt
```

---

## 6. Parallel Processing Strategy

### Approach: Hybrid Parallel-Sequential

1. **Level 1 - Product Line Parallelism (Primary)**
   - Group items by product line
   - Process each product line in parallel (up to 60 concurrent)
   - Each product line agent processes all items in that line

2. **Level 2 - Item Batching (Within Product Line)**
   - For product lines with >20 items, batch into groups of 20
   - Process batches sequentially to avoid overwhelming LLM
   
3. **Level 3 - Sequential Post-Processing**
   - Unit standardization runs after all extractions
   - QC agent reviews in batches of 50 items

### Estimated Processing Time

**Sequential (baseline):** ~4-6 hours
- 1,057 items × 15 seconds per item = 4.4 hours

**Parallel (proposed):** ~15-30 minutes
- 60 product lines in parallel
- Largest product line (353 items) takes ~30 minutes
- Other lines finish faster

### Rate Limiting
- OpenAI: 10,000 TPM (tokens per minute) on pay-as-you-go
- Consider 60 concurrent requests × 500 tokens = 30,000 tokens
- Need to batch or use tier 2-3 API limits
- **Recommended: 20 concurrent agents max** to stay within limits

---

## 7. Quality Assurance Strategy

### Multi-Layer QA

1. **Agent-Level Validation**
   - Each specialist agent validates its own output
   - Required fields must be present
   - Numeric values must be positive
   - Units must be specified

2. **Unit Standardization Checks**
   - Flag conversions that seem incorrect
   - Validate ranges (e.g., box dimensions 1-200 inches)
   - Check for decimal misplacement

3. **QC Agent Scoring (0-100)**
   - **Completeness (40 points):** All expected fields present
   - **Consistency (30 points):** Values match description
   - **Format (20 points):** Proper data types and units
   - **Reasonableness (10 points):** Values in expected ranges

4. **Human Review Triggers**
   - QC score < 70: Requires human review
   - Missing critical attributes: Flag for review
   - Unusual values: Flag for verification

---

## 8. Cost & Performance Metrics

### Expected Costs (One Full Run)

| LLM Strategy | Cost | Time | Quality |
|-------------|------|------|---------|
| All GPT-4o | $8-12 | 20 min | Excellent |
| Hybrid (Recommended) | $3-5 | 25 min | Very Good |
| All GPT-4o-mini | $2-3 | 15 min | Good |
| Open Source (Llama 3.1) | $0 | 45 min | Fair-Good |

### Performance Targets
- **Extraction Accuracy:** >90% for required fields
- **QC Pass Rate:** >85% score ≥70
- **Processing Time:** <30 minutes end-to-end
- **Cost per Item:** $0.003-0.005 (half cent per item)

---

## 9. Risk Mitigation

### Potential Issues & Solutions

1. **API Rate Limits**
   - Solution: Implement exponential backoff and retry logic
   - Monitor token usage in real-time
   - Option to switch to lower-tier LLM mid-run

2. **Inconsistent Extractions**
   - Solution: Provide examples in prompts (few-shot learning)
   - Use structured output (JSON mode)
   - QC agent catches and flags issues

3. **Complex Descriptions**
   - Solution: Multi-pass extraction for difficult items
   - Specialist agents can request human clarification
   - Flag items for manual review

4. **Cost Overruns**
   - Solution: Set hard budget limits in code
   - Test on sample first
   - Cache results to avoid re-processing

5. **Data Loss**
   - Solution: Checkpoint after each product line
   - Save intermediate results to disk
   - Implement resume functionality

---

## 10. Success Criteria

### MVP (Minimum Viable Product)
- [ ] Extract attributes for top 5 product lines (600+ items)
- [ ] 80%+ extraction accuracy
- [ ] All units standardized to inches/pounds/etc.
- [ ] Basic QC scoring implemented
- [ ] Results exportable to CSV

### Full Production
- [ ] All 1,057 items processed
- [ ] 90%+ extraction accuracy
- [ ] <30 minute processing time
- [ ] Comprehensive quality reports
- [ ] Integration-ready output format

### Stretch Goals
- [ ] Web UI for reviewing/editing results
- [ ] Automatic re-processing of low-quality items
- [ ] Learning system that improves prompts over time
- [ ] Integration with e-commerce platform API

---

## 11. Next Steps - Immediate Actions

1. **Confirm LLM choice** and obtain API keys
2. **Set up development environment**
3. **Create sample dataset** (50-100 items across major categories)
4. **Build proof-of-concept** with 1-2 product lines
5. **Refine and scale** to full dataset

---

## Appendix A: Sample Agent Prompts

### Product Line Specialist (Corrugated Boxes)
```
You are an expert in corrugated packaging products. Your task is to extract 
structured attributes from product descriptions.

Required attributes:
- length_inches: Box length in inches (numeric)
- width_inches: Box width in inches (numeric)  
- height_inches: Box height in inches (numeric)
- ect_rating: Edge crush test rating (e.g., "32ECT")
- flute_type: Corrugation flute (e.g., "C", "B", "E")
- material: Material type (e.g., "Kraft", "White")

Example:
Description: "14 x 10 x 6 RSC 32ECT Kraft C Flute 25/Bdl 750/Plt"
Output:
{
  "length_inches": 14.0,
  "width_inches": 10.0,
  "height_inches": 6.0,
  "ect_rating": "32ECT",
  "flute_type": "C",
  "material": "Kraft",
  "units_per_bundle": 25,
  "units_per_pallet": 750,
  "box_style": "RSC"
}

Extract attributes from the following description and return ONLY valid JSON:
```

### Unit Standardization Agent
```
You are a quality control specialist for unit standardization. Your task is to:
1. Review extracted product attributes
2. Ensure all measurements use consistent units:
   - Lengths: inches (convert feet, mm, cm)
   - Weights: pounds (convert kg, oz)
   - Thickness: inches or mil (standardize)
3. Flag any suspicious conversions

Return the standardized data with a confidence score (0-100).
```

### Quality Control Agent
```
You are a quality control reviewer. Score each extraction on:
1. Completeness (0-40): Are all required fields present?
2. Consistency (0-30): Do values match the description?
3. Format (0-20): Correct data types and units?
4. Reasonableness (0-10): Values in expected ranges?

Provide an overall score (0-100) and list any issues found.
Recommend "ACCEPT", "REVIEW", or "REJECT" for each item.
```

---

## Appendix B: Database Schema

### Recommended PostgreSQL Schema

```sql
CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    itemcode VARCHAR(50) UNIQUE NOT NULL,
    description TEXT,
    product_line INT,
    product_line_desc VARCHAR(200),
    vendor_number INT,
    vendor_name VARCHAR(200),
    vendor_part_number VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE product_attributes (
    id SERIAL PRIMARY KEY,
    product_id INT REFERENCES products(id),
    attribute_name VARCHAR(100),
    attribute_value TEXT,
    attribute_type VARCHAR(20),  -- 'numeric', 'string', 'boolean'
    unit VARCHAR(20),             -- 'inches', 'pounds', etc.
    confidence_score FLOAT,
    extracted_by VARCHAR(100),    -- Agent name
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE quality_scores (
    id SERIAL PRIMARY KEY,
    product_id INT REFERENCES products(id),
    completeness_score INT,
    consistency_score INT,
    format_score INT,
    reasonableness_score INT,
    overall_score INT,
    recommendation VARCHAR(20),   -- 'ACCEPT', 'REVIEW', 'REJECT'
    quality_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_product_line ON products(product_line);
CREATE INDEX idx_overall_score ON quality_scores(overall_score);
```

---

## Document Version
- Version: 1.0
- Created: 2025-11-23
- Author: Antigravity AI Assistant
- Project: E-commerce Product Attribute Extraction

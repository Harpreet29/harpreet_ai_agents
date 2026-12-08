---
name: forecast-model
description: Builds a 3-year P&L forecast with assumptions, rationale, margins and Bear/Base/Bull exit valuations with IRR.
---

# 3-year financial forecast model

Create a 3-year financial forecasting model for {COMPANY} (ticker {TICKER}) using the inputs below.

**INPUTS YOU ARE GIVEN (in the data pack):**
1. Annual financial statements (latest actual year = Year 0), quarterly statements and a trailing-12-month (TTM) view built from the latest four quarters
2. Key ratios and the current market cap
3. Earnings concall transcripts or summaries, if any were attached
4. Web search results, if the search tool is available. Use it to find management guidance.

**YOUR TASK:**

1. Extract Year 0 and TTM financials from the data pack. Convert to ₹ Crores where needed and state the units.

2. Analyze the concall (or, if none is available, the latest guidance you can find) to understand:

   - Management guidance on growth

   - Industry trends and outlook

   - Margin expectations

   - Key initiatives and their impact

   - Risk factors

3. Create intelligent assumptions based on concall insights

**MODEL STRUCTURE (present every section as a Markdown table):**

**Section 1: DATA INPUTS **

- Year 0 Actuals (₹ Crores): Revenue, COGS, OpEx, D&A, Interest, Tax, PAT

- TTM Results (₹ Crores): Same line items

- Data source references

**Section 2: CONCALL INSIGHTS SUMMARY**

- Management guidance on growth

- Expected margin trends

- Key assumptions from management

- Industry outlook

**Section 3: YOUR ASSUMPTIONS**

Based on concall analysis, populate these assumptions:

- Revenue Growth Y1: [Your estimate based on concall]%

- Revenue Growth Y2: [Your estimate]%

- Revenue Growth Y3: [Your estimate]%

- COGS % of Revenue: [Your estimate]%

- OpEx % of Revenue: [Your estimate]%

- D&A % of Revenue: [Your estimate]%

- Tax Rate: [From actuals]%

- Bear P/E: [Your estimate based on sector/company]x

- Base P/E: [Your estimate]x

- Bull P/E: [Your estimate]x

**Section 4: ASSUMPTIONS RATIONALE**

For each assumption, provide 1-line reasoning:

- "Growth Y1 30%: Management guided 25-30%, factoring in order book growth"

- "COGS 40%: Historical average, management expects stable margins"

- etc.

**Section 5: INCOME STATEMENT (₹ Crores)**

- Years 0-3: Full P&L (Revenue → COGS → GP → OpEx → EBITDA → D&A → EBIT → Interest → PBT → Tax → PAT)

- Show the formula logic in a short note under each table (for example: Revenue = prior year x (1 + growth))

**Section 6: MARGIN ANALYSIS**

- Gross, EBITDA, EBIT, PAT margins across all years

**Section 7: EXIT VALUATIONS**

- Bear/Base/Bull scenarios with P/E multiples

- Exit valuations for Year 3 , with IRR calculations from today's market cap

**Section 8: SUMMARY METRICS**

- Revenue CAGR, Cumulative PAT, Average margins

**DELIVERABLE:**
A Word report containing all eight sections above as tables, with the clear one-line rationale for every assumption and an illustrative Bear / Base / Bull exit valuation. Scenario valuations are illustrative, not a recommendation or a price target. Do not produce an Excel file.

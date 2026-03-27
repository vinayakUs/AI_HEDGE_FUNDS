Here's the full pending work breakdown:
Already Built
- OHLCV ingestion (Yahoo Finance → Kafka → TimescaleDB)
- News collection (RSS feeds → Kafka)
- News scraping (trafilatura)
- Symbol extraction (Aho-Corasick)
- Sentiment scoring (FinBERT)
- Enrichment pipeline (raw.news → processed.news)
Pending (by dependency)
Phase 1: Storage & Querying
- Processed news TimescaleDB table (schema + hypertable)
- Kafka consumer: processed.news.v1 → TimescaleDB
- API: query sentiment by symbol / date range / score
Phase 2: Sentiment Signals
- Hourly/daily sentiment aggregation per symbol
- Sentiment momentum (rate of change)
- Anomaly detection (z-score spikes)
- Source credibility weighting
Phase 3: Market Correlation
- Join sentiment timeline with OHLCV candles
- Correlation analysis (Pearson/Spearman)
- Lead/lag detection (sentiment → price prediction)
Phase 4: Intelligence
- Sector-level sentiment rollup
- Market-wide sentiment index
- Combined signal scoring (sentiment + price + volume)
Phase 5: Visualization
- Sentiment overlay on price charts
- Signal indicators on frontend
- Sector heatmap
- Globe sentiment visualization
Phase 6: Advanced
- Multi-model sentiment (LLM-based)
- Backtesting engine
- Paper trading simulation
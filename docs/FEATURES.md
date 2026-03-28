# MarketMinds AI — Feature & Tech Reference

---

| # | Feature | Description | High-Level Tech |
|---|---------|-------------|-----------------|
| 1 | **Stock Search** | Search NSE/BSE stocks by name/ticker | NSE master data API, fuzzy search |
| 2 | **Live Prices** | Real-time LTP, %change, OHLC, volume | WebSocket from data vendor (TrueData/GlobalDatafeed) |
| 3 | **Charts** | Candlestick, line, with zoom/pan | TradingView Lightweight Charts widget |
| 4 | **Technical Indicators** | SMA, EMA, RSI, MACD, Bollinger Bands | Computed on frontend or lightweight backend calc |
| 5 | **Market Indices** | Nifty, Sensex, BankNifty, sector indices | Same data vendor feed, displayed as cards |
| 6 | **F&O Data** | OI, PCR, max pain, F&O ban list | NSE F&O data feed, daily updated |
| 7 | **News Aggregation** | Pull news from 50+ sources every 5 min | NewsAPI + RSS feeds + custom Python scrapers → PostgreSQL |
| 8 | **News Categorization** | Auto-tag: Political / Economic / Corporate / Geopolitical | LLM classifier or fine-tuned BERT |
| 9 | **News → Stock Mapping** | Link each article to affected stocks + direction | Named Entity Recognition (NER) + LLM extraction |
| 10 | **Breaking News Alerts** | Push notification for high-impact news on watchlist | Firebase Cloud Messaging (FCM), triggered by news classifier |
| 11 | **Stock News Timeline** | Chronological news feed per stock | Query news DB filtered by stock entity, sorted by time |
| 12 | **Source Credibility** | Rate sources 1-5 stars, flag rumors | Predefined source tier list + LLM verification |
| 13 | **Stock Sentiment Score** | 0-100 bullish/bearish gauge per stock | FinBERT or custom LLM → weighted aggregation (recency × credibility × impact) |
| 14 | **Sector Sentiment** | Heatmap of 11+ sectors | Aggregate stock-level sentiment by sector mapping |
| 15 | **Market Sentiment Index** | Overall market mood (Fear ↔ Greed) | Weighted mix: news sentiment + VIX + FII/DII flows + PCR + advance/decline |
| 16 | **Sentiment Trend Graph** | Sentiment over 7d/30d with price overlay | Time-series from sentiment DB, rendered as dual-axis chart |
| 17 | **Event Impact Predictor** | "If war → Defense ↑, Travel ↓" | LLM + historical event correlation DB + sector mapping rules |
| 18 | **AI Chat** | Ask anything about a stock, get plain language answer | RAG pipeline: embed news + price + sentiment → GPT-4 generates response |
| 19 | **Explain Price Move** | "Why did TCS fall 3%?" | Fetch recent news + sentiment shift → LLM summarizes top reasons |
| 20 | **Stock Comparison** | "HDFC vs ICICI which is better?" | Pull fundamentals + sentiment + technicals for both → LLM generates comparison |
| 21 | **Risk Assessment** | "What are risks of holding Adani?" | LLM analyzes: debt, news sentiment, geopolitical exposure, sector risk |
| 22 | **Daily Morning Briefing** | 8AM push: overnight summary, watchlist news, market mood | Cron job at 7:30AM → aggregate data → LLM writes summary → FCM push + email |
| 23 | **Weekly AI Report** | Sunday report: top movers, sentiment trends, next week outlook | Scheduled job → aggregate week data → LLM generates report |
| 24 | **Price Alerts** | Notify when stock crosses ₹X | Background worker checks price every second vs user alert conditions |
| 25 | **Sentiment Alerts** | Notify when sentiment shifts >15 points | Background worker monitors sentiment DB delta → trigger FCM |
| 26 | **Hindi Support** | UI + AI chat + news in Hindi | LLM translation layer, i18n frontend framework |
| 27 | **Portfolio Risk Score** | Import holdings, get diversification + risk score | User portfolio DB → calculate concentration, sector exposure, sentiment-weighted risk |
| 28 | **Broker Integration** | One-click trade via Zerodha/Groww | OAuth + Kite Connect API / Groww API for order placement |
| 29 | **Telegram Bot** | Chat with AI, get alerts on Telegram | Telegram Bot API + webhook to backend |
| 30 | **WhatsApp Alerts** | Sentiment/breaking news on WhatsApp | WhatsApp Business API (Meta Cloud API) |

---

## System Architecture (One-Liner)

```
Data Sources → Ingestion (Python scrapers/APIs) → PostgreSQL (news + prices) 
→ AI Pipeline (FinBERT + GPT-4) → Redis Cache → FastAPI Backend → Next.js Frontend
→ FCM Push Notifications
```

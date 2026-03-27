# Processed News System — Low-Level Design

## 1. System Overview

The Processed News System is a stream-processing pipeline that consumes raw news articles from Kafka, enriches them with metadata (symbol extraction, full-body scraping, sentiment analysis), and publishes enriched events to a downstream Kafka topic.

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Processed News System                        │
│                                                                     │
│  ┌──────────┐    ┌──────────────────────────────┐    ┌───────────┐  │
│  │  Kafka    │───▶│      EnrichmentPipeline      │───▶│  Kafka    │  │
│  │ Consumer  │    │                                │    │ Publisher │  │
│  │           │    │  ┌──────────────────────────┐  │    │           │  │
│  │ raw.news  │    │  │  SymbolEnricher          │  │    │ processed │  │
│  │   .v1     │    │  │  (Aho-Corasick matching) │  │    │   .news   │  │
│  │           │    │  ├──────────────────────────┤  │    │    .v1    │  │
│  │           │    │  │  ScraperEnricher         │  │    │           │  │
│  │           │    │  │  (full-body extraction)  │  │    │           │  │
│  │           │    │  ├──────────────────────────┤  │    │           │  │
│  │           │    │  │  SentimentEnricher       │  │    │           │  │
│  │           │    │  │  (FinBERT scoring)       │  │    │           │  │
│  │           │    │  └──────────────────────────┘  │    │           │  │
│  └──────────┘    └──────────────────────────────┘    └───────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Class Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                                    DOMAIN                                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌──────────────────────────┐         ┌──────────────────────────────┐           │
│  │     SentimentResult      │         │     ProcessedNewsEvent       │           │
│  │   @dataclass(slots=True) │         │   @dataclass(slots=True)     │           │
│  ├──────────────────────────┤    0..1 ├──────────────────────────────┤           │
│  │ - label: str             │◀────────│ - id: str                    │           │
│  │ - score: float           │         │ - source: str                │           │
│  │ - confidence: float      │         │ - headline: str              │           │
│  │ - method: str            │         │ - body_rss: str | None       │           │
│  ├──────────────────────────┤         │ - body_full: str | None      │           │
│  │ + to_dict() → dict       │         │ - url: str                   │           │
│  └──────────────────────────┘         │ - url_hash: str              │           │
│                                       │ - published_at: datetime     │           │
│                                       │ - collected_at: datetime     │           │
│                                       │ - processed_at: datetime     │           │
│                                       │ - language: str              │           │
│                                       │ - symbols: list[str] | None  │           │
│                                       │ - sectors: list[str] | None  │           │
│                                       │ - author: str | None         │           │
│                                       │ - sentiment: SR | None       │           │
│                                       ├──────────────────────────────┤           │
│                                       │ + to_dict() → dict           │           │
│                                       └──────────────────────────────┘           │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                                 ENRICHERS                                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌──────────────────────────────┐                                                │
│  │       <<Protocol>>           │                                                │
│  │        IEnricher             │                                                │
│  ├──────────────────────────────┤                                                │
│  │                              │                                                │
│  ├──────────────────────────────┤                                                │
│  │ + enrich(data: dict) → dict  │                                                │
│  └──────────────┬───────────────┘                                                │
│                 │ implements                                                      │
│      ┌──────────┼──────────────┬──────────────┐                                  │
│      ▼          ▼              ▼              │                                  │
│  ┌──────────────────┐ ┌─────────────────┐ ┌───────────────────┐                  │
│  │ SymbolEnricher   │ │ScraperEnricher  │ │SentimentEnricher  │                  │
│  ├──────────────────┤ ├─────────────────┤ ├───────────────────┤                  │
│  │- _ready: bool    │ │- _scraper:      │ │- _scorer:         │                  │
│  │                  │ │  NewsScraper    │ │  FinbertScorer    │                  │
│  │                  │ │- _min_body_len  │ │                   │                  │
│  ├──────────────────┤ ├─────────────────┤ ├───────────────────┤                  │
│  │+ enrich(data)    │ │+ enrich(data)   │ │+ enrich(data)     │                  │
│  │- _ensure_ready() │ │                 │ │                   │                  │
│  └──────────────────┘ └─────────────────┘ └───────────────────┘                  │
│                                                                                   │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                              EXTRACTORS                                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌───────────────────────────────────────┐    ┌──────────────────────┐           │
│  │         symbol_fetcher (module)       │    │   <<module-level>>   │           │
│  ├───────────────────────────────────────┤    │   _automaton:        │           │
│  │                                       │    │   AhoCorasick | None │           │
│  │ + load_symbols() → list[dict]         │    └──────────────────────┘           │
│  │ + fetch_nse_symbols() → list[dict]    │                                       │
│  │ - _parse_instruments_json() → list    │                                       │
│  │ - _fetch_index_symbols() → list       │                                       │
│  └───────────────────────────────────────┘                                       │
│                                                                                   │
│  ┌───────────────────────────────────────┐                                       │
│  │           AhoCorasick                 │    ┌──────────────────────┐           │
│  ├───────────────────────────────────────┤    │      _TrieNode       │           │
│  │ - root: _TrieNode                     │    ├──────────────────────┤           │
│  ├───────────────────────────────────────┤    │- children: dict      │           │
│  │ + add(word, value: tuple)             │◀───│- fail: _TrieNode     │           │
│  │ + build()                             │    │- outputs: list       │           │
│  │ + search(text) → list[tuple]          │    └──────────────────────┘           │
│  └───────────────────────────────────────┘                                       │
│                                                                                   │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                                 PIPELINE                                         │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌───────────────────────────────────────┐                                       │
│  │        EnrichmentPipeline             │                                       │
│  ├───────────────────────────────────────┤                                       │
│  │ - _enrichers: list[IEnricher]         │◆──────────────── IEnricher           │
│  ├───────────────────────────────────────┤                  (1..*)               │
│  │ + process(raw: dict) →                │                                       │
│  │   ProcessedNewsEvent                  │                                       │
│  └───────────────────────────────────────┘                                       │
│                                                                                   │
│  ┌───────────────────────────────────────┐                                       │
│  │     ProcessedNewsSettings             │                                       │
│  │    @dataclass(slots=True)             │                                       │
│  ├───────────────────────────────────────┤                                       │
│  │ - kafka_bootstrap_servers: str        │                                       │
│  │ - kafka_topic_in: str                 │                                       │
│  │ - kafka_topic_out: str                │                                       │
│  │ - kafka_group_id: str                 │                                       │
│  │ - scraper_enabled: bool               │                                       │
│  │ - scraper_min_body_length: int        │                                       │
│  │ - scraperapi_key: str                 │                                       │
│  │ - sentiment_enabled: bool             │                                       │
│  │ - sentiment_model_name: str           │                                       │
│  │ - sentiment_device: str               │                                       │
│  ├───────────────────────────────────────┤                                       │
│  │ + from_env() → ProcessedNewsSettings  │                                       │
│  └───────────────────────────────────────┘                                       │
│                                                                                   │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                           MESSAGING LAYER                                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌──────────────────────────────────┐    ┌──────────────────────────────────┐    │
│  │   ProcessedNewsConsumer          │    │   ProcessedNewsPublisher         │    │
│  ├──────────────────────────────────┤    ├──────────────────────────────────┤    │
│  │ - _bootstrap_servers: str        │    │ - _producer: MessageProducer     │    │
│  │ - _topic: str                    │    │ - _topic: str                    │    │
│  │ - _group_id: str                 │    ├──────────────────────────────────┤    │
│  │ - _consumer: KafkaConsumer | None│    │ + publish(event: PNE) → None     │    │
│  ├──────────────────────────────────┤    └──────────────┬───────────────────┘    │
│  │ - _ensure_connected() → KC       │                   │ uses                   │
│  │ + poll(timeout_ms) → list[dict]  │    ┌──────────────▼───────────────────┐    │
│  │ + close() → None                 │    │    <<Protocol>>                  │    │
│  └──────────────────────────────────┘    │    MessageProducer               │    │
│                                          ├──────────────────────────────────┤    │
│                                          │ + send(record: MessageRecord)    │    │
│                                          │ + flush() → None                 │    │
│                                          └──────────────────────────────────┘    │
│                                                                                   │
│  ┌──────────────────────────────────┐                                             │
│  │       MessageRecord              │                                             │
│  │      @dataclass                  │                                             │
│  ├──────────────────────────────────┤                                             │
│  │ - topic: str                     │                                             │
│  │ - key: bytes                     │                                             │
│  │ - value: bytes                   │                                             │
│  └──────────────────────────────────┘                                             │
│                                                                                   │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                              ENTRYPOINTS                                         │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                   │
│  ┌───────────────────────────────────────────────────────────────────────────┐   │
│  │                        run_processor (module)                             │   │
│  ├───────────────────────────────────────────────────────────────────────────┤   │
│  │                                                                           │   │
│  │  + main()                    ──▶ asyncio.run(run_forever())               │   │
│  │  + main_once()               ──▶ asyncio.run(run_once())                  │   │
│  │  + run_forever() → None      ──▶ continuous poll/process/publish loop     │   │
│  │  + run_once() → None         ──▶ single message processing                │   │
│  │                                                                           │   │
│  └───────────────────────────────────────────────────────────────────────────┘   │
│                                                                                   │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Relationships

```
  ┌─────────────────┐
  │    Legend        │
  ├─────────────────┤
  │ ◆─── Composition │
  │ ◇─── Aggregation │
  │ ──── Dependency  │
  │ ◀──── Implements │
  │ 0..1  Optional   │
  │ 1..*  One or many│
  └─────────────────┘

  ┌──────────────────────────────────────────────────────────────────────────┐
  │                                                                          │
  │                        run_processor                                     │
  │                             │                                            │
  │          ┌──────────────────┼──────────────────┐                         │
  │          │                  │                  │                         │
  │          ▼                  ▼                  ▼                         │
  │   ProcessedNews      EnrichmentPipeline   ProcessedNews                 │
  │     Consumer              │               Publisher                     │
  │          │                │ ◆                   │                        │
  │          │         ┌──────┴──────┐              │                        │
  │          │         │ 1..*        │              │                        │
  │          │         ▼             ▼              │                        │
  │          │   SymbolEnricher  ScraperEnricher    │                        │
  │          │   SentimentEnricher                  │                        │
  │          │         │                             │                        │
  │          │         ▼                             │                        │
  │          │   AhoCorasick ◆ _TrieNode            │                        │
  │          │                                       │                        │
  │          │         process(raw)                  │                        │
  │          │         ─────────▶                    │                        │
  │          │                  ProcessedNewsEvent ◇──  SentimentResult      │
  │          │                                       │                        │
  │          │              publish(event)           │                        │
  │          │              ───────────────▶         │                        │
  │          │                                       │                        │
  │          │                              MessageProducer ◇── MessageRecord │
  │                                                                          │
  └──────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Configuration

| Field | Env Var | Default |
|---|---|---|
| `kafka_bootstrap_servers` | `KAFKA_BOOTSTRAP_SERVERS` | `localhost:19092` |
| `kafka_topic_in` | `KAFKA_TOPIC_NEWS` | `raw.news.v1` |
| `kafka_topic_out` | `KAFKA_TOPIC_PROCESSED` | `processed.news.v1` |
| `kafka_group_id` | `KAFKA_GROUP_ID_PROCESSED` | `processed-news-group` |
| `scraper_enabled` | `SCRAPER_ENABLED` | `true` |
| `scraper_min_body_length` | `SCRAPER_MIN_BODY_LENGTH` | `500` |
| `scraperapi_key` | `SCRAPERAPI_KEY` | `""` |
| `sentiment_enabled` | `SENTIMENT_ENABLED` | `true` |
| `sentiment_model_name` | `SENTIMENT_MODEL_NAME` | `ProsusAI/finbert` |
| `sentiment_device` | `SENTIMENT_DEVICE` | `auto` |

---

## 5. Enricher Details

### 5.1 SymbolEnricher

```
Input:  { headline, body }
Output: { ..., symbols: [str], sectors: [str] }

Internal:
┌─────────────────────────────────────────────────────┐
│                  Aho-Corasick Trie                   │
│                                                      │
│  root ──▶ 't' ──▶ 'a' ──▶ 't' ──▶ 'a' outputs:     │
│                        │               ("Tata",      │
│                        ▼                "TATA.NS",   │
│                      'i' ──▶ ...       "Conglomerate")│
│                                                      │
│  With failure links for multi-pattern matching        │
└─────────────────────────────────────────────────────┘
```

- Builds automaton from NSE API symbols (cached to `data/symbols_cache.json`)
- Falls back to `data/instruments.json` if NSE unreachable
- Strips company suffixes ("Limited", "Ltd", "Inc", etc.) for matching
- Validates word boundaries to avoid partial matches

### 5.2 ScraperEnricher

```
Input:  { url, body }
Output: { ..., body_rss, body_full, author }

Logic:
  if len(body) >= min_body_length → skip scraping
  else → scrape(url) → populate body_full
```

- Delegates to `NewsScraper` from `news_system.news_scraper`
- Non-fatal: scrape failures leave `body_full = None`

### 5.3 SentimentEnricher

```
Input:  { headline, body_full | body }
Output: { ..., sentiment: SentimentResult }

Logic:
  score = FinBERT.score(headline, body)  # runs in thread
  sentiment = SentimentResult(label, score, confidence, "finbert")
```

- Uses `asyncio.to_thread()` to run blocking FinBERT inference off the event loop
- Defaults to neutral (0.0) on failure

---

## 6. Pipeline Execution

```
         raw dict
            │
            ▼
   ┌─────────────────┐
   │ SymbolEnricher  │ ── enrich ──▶ dict
   └─────────────────┘
            │
            ▼
   ┌─────────────────┐
   │ScraperEnricher  │ ── enrich ──▶ dict
   └─────────────────┘
            │
            ▼
   ┌─────────────────┐
   │SentimentEnricher│ ── enrich ──▶ dict
   └─────────────────┘
            │
            ▼
   ProcessedNewsEvent
```

- Enrichers run sequentially; failures are caught and logged
- Final dict is mapped to `ProcessedNewsEvent` via manual field extraction

---

## 7. Data Flow Per Message

```
  Kafka (raw.news.v1)
       │
       │ poll() → list[dict]
       ▼
  ProcessedNewsConsumer
       │
       │ dict: { id, source, headline, body, url, published_at, ... }
       ▼
  EnrichmentPipeline.process(raw)
       │
       │  ┌─────────────────────────────────────────────────────────┐
       │  │ Step 1: SymbolEnricher                                  │
       │  │   input:  { headline: "Tata Motors reports Q3 results" }│
       │  │   output: { ..., symbols: ["TATAMOTORS.NS"],            │
       │  │              sectors: ["Automobile"] }                   │
       │  └─────────────────────────────────────────────────────────┘
       │
       │  ┌─────────────────────────────────────────────────────────┐
       │  │ Step 2: ScraperEnricher                                 │
       │  │   input:  { body: "Tata Motors reported..." }           │
       │  │   output: { ..., body_rss: "Tata Motors...",            │
       │  │              body_full: "Full 2000-word article..." }    │
       │  └─────────────────────────────────────────────────────────┘
       │
       │  ┌─────────────────────────────────────────────────────────┐
       │  │ Step 3: SentimentEnricher                               │
       │  │   input:  { headline, body_full }                       │
       │  │   output: { ..., sentiment: SentimentResult(            │
       │  │              label="positive", score=0.87,               │
       │  │              confidence=0.95, method="finbert") }        │
       │  └─────────────────────────────────────────────────────────┘
       │
       │  Build ProcessedNewsEvent from enriched dict
       ▼
  ProcessedNewsEvent
       │
       │ publish(event) → JSON → Kafka
       ▼
  Kafka (processed.news.v1)
```

---

## 8. Entrypoints

| Function | Behavior |
|---|---|
| `main()` | Starts `run_forever()` via `asyncio.run()` |
| `main_once()` | Starts `run_once()` for single-message processing |
| `run_forever()` | Continuous poll/process/publish loop with graceful shutdown |
| `run_once()` | Same flow but exits after one message |

**Construction logic:**
```
config = ProcessedNewsSettings.from_env()
enrichers = [SymbolEnricher()]
if config.scraper_enabled: enrichers.append(ScraperEnricher(...))
if config.sentiment_enabled: enrichers.append(SentimentEnricher(...))
pipeline = EnrichmentPipeline(enrichers)
consumer = ProcessedNewsConsumer(...)
publisher = ProcessedNewsPublisher(producer, topic)
```

---

## 9. Design Patterns

### 9.1 Strategy Pattern
**Where:** `EnrichmentPipeline` + `IEnricher`

The pipeline doesn't know which enrichers it contains. Each enricher is an interchangeable strategy that transforms the data dict.

```python
pipeline = EnrichmentPipeline([SymbolEnricher(), ScraperEnricher(), SentimentEnricher()])
```

### 9.2 Chain of Responsibility Pattern
**Where:** `EnrichmentPipeline.process()`

Each enricher processes the data and passes it to the next in line.

```python
for enricher in self._enrichers:
    data = await enricher.enrich(data)
```

### 9.3 Protocol / Structural Subtyping
**Where:** `IEnricher`

Uses Python's `Protocol` instead of ABC inheritance. Any class with `async def enrich(self, data) -> dict` satisfies the interface without explicit inheritance.

### 9.4 Template Method Pattern
**Where:** `EnrichmentPipeline.process()`

The pipeline defines the skeleton algorithm (iterate → enrich → build event), while enrichers provide the specific steps.

### 9.5 Lazy Initialization
**Where:** `SymbolEnricher._ensure_ready()` and `ProcessedNewsConsumer._ensure_connected()`

Expensive resources (Aho-Corasick automaton, Kafka connection) are created only on first use.

### 9.6 Singleton Pattern (module-level)
**Where:** `_automaton` global

The Aho-Corasick automaton is built once and shared across all `SymbolEnricher` instances.

### 9.7 Data Transfer Object (DTO)
**Where:** `ProcessedNewsEvent`, `SentimentResult`

Plain dataclasses used to transfer structured data across boundaries.

### 9.8 Facade Pattern
**Where:** `ProcessedNewsConsumer`, `ProcessedNewsPublisher`

Wraps Kafka client complexity behind simple `poll()` / `publish()` interfaces.

### 9.9 Builder Pattern (implicit)
**Where:** Entrypoint assembly logic

The enricher list is assembled conditionally based on config flags.

---

## 10. Error Handling Strategy

| Layer | Strategy |
|---|---|
| Individual enricher | Catch all exceptions → log → return data unchanged |
| Pipeline | Catch enricher failures → continue to next enricher |
| Consumer poll | Catch exceptions → sleep 1s → retry |
| Publisher | Catch exceptions → re-raise (message not acked) |
| Symbol fetcher | NSE failure → fallback to local `instruments.json` |

---

## 11. Key Classes Summary

| Class | Pattern | Role |
|---|---|---|
| `ProcessedNewsSettings` | DTO | Configuration from env |
| `ProcessedNewsEvent` | DTO | Output event model |
| `SentimentResult` | DTO | Sentiment sub-model |
| `IEnricher` | Protocol / Strategy | Enrichment contract |
| `SymbolEnricher` | Strategy + Lazy Init | Ticker/sector extraction |
| `ScraperEnricher` | Strategy | Full-body scraping |
| `SentimentEnricher` | Strategy | FinBERT sentiment |
| `EnrichmentPipeline` | Chain of Resp. + Template | Orchestrates enrichers |
| `ProcessedNewsConsumer` | Facade | Kafka consumption |
| `ProcessedNewsPublisher` | Facade | Kafka production |
| `AhoCorasick` | Algorithm | Multi-pattern matching |

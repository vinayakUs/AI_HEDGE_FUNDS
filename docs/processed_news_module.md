┌─────────────────────────────────────────────────────────────────────────┐
│                        processed_news module                           │
└─────────────────────────────────────────────────────────────────────────┘
  ┌─────────────┐      ┌─────────────┐      ┌──────────────┐
  │  raw.news   │      │  Processor  │      │ processed.   │
  │  .v1        │─────▶│ (enrichment │─────▶│ news.v1      │
  │  (Kafka)    │      │  pipeline)  │      │ (Kafka)      │
  └─────────────┘      └─────────────┘      └──────┬───────┘
                                                    │
                                                    │ Listener
                                                    ▼
                                            ┌──────────────┐
                                            │ TimescaleDB  │
                                            │ processed_   │
                                            │ news table   │
                                            │ (hypertable) │
                                            └──────┬───────┘
                                                   │
                                                   │ Query
                                                   ▼
                                            ┌──────────────┐
                                            │  Flask API   │
                                            │ /sentiment   │
                                            │ /sentiment/  │
                                            │  aggregate   │
                                            │ /sentiment/  │
                                            │  symbols     │
                                            └──────────────┘


2 A.Enrichment Pipeline

  ┌──────────────┐
  │ raw.news.v1  │
  │   (Kafka)    │
  └──────┬───────┘
         │
         ▼
  ┌──────────────┐
  │   Consumer   │
  │  poll()      │
  └──────┬───────┘
         │ raw dict
         ▼
  ┌──────────────────────────────────────────────────────────┐
  │              EnrichmentPipeline                          │
  │           «Chain of Responsibility»                      │
  ├──────────────────────────────────────────────────────────┤
  │                                                          │
  │              ┌─────────────────┐                         │
  │              │   <<ABC>>       │                         │
  │              │   IEnricher     │  «Strategy»             │
  │              │─────────────────│                         │
  │              │ +enrich(data)   │                         │
  │              └────────┬────────┘                         │
  │                       │ implements                       │
  │            ┌──────────┼──────────┐                       │
  │            │          │          │                       │
  │            ▼          ▼          ▼                       │
  │      ┌───────────┐┌──────────┐┌──────────────┐          │
  │      │  Symbol   ││ Scraper  ││  Sentiment   │          │
  │      │ Enricher  ││ Enricher ││  Enricher    │          │
  │      │───────────││──────────││──────────────│          │
  │      │ Aho-      ││ Fetches  ││ FinBERT      │          │
  │      │ Corasick  ││ full     ││ scoring      │          │
  │      │ trie      ││ article  ││              │          │
  │      │ matching  ││ body     ││              │          │
  │      └─────┬─────┘└────┬─────┘└──────┬───────┘          │
  │            │           │             │                   │
  │            ▼           ▼             ▼                   │
  │         symbols     body_full     label                  │
  │         sectors     author        score                  │
  │                                  confidence              │
  │                                                          │
  └──────────────────────────┬───────────────────────────────┘
                             │
                             ▼
                    ┌────────────────┐
                    │ ProcessedNews  │
                    │    Event       │
                    ├────────────────┤
                    │ id, headline   │
                    │ url, source    │
                    │ symbols        │
                    │ sectors        │
                    │ sentiment      │
                    │  {label, score,│
                    │   confidence}  │
                    └───────┬────────┘
                            │
                            ▼
                    ┌────────────────┐
                    │   Publisher    │
                    └───────┬────────┘
                            │
                            ▼
                    ┌────────────────┐
                    │ processed.news │
                    │ .v1 (Kafka)    │
                    └────────────────┘


B. Storage (processed.news.v1 → TimescaleDB)
  ┌────────────────┐
  │ processed.news │
  │ .v1 (Kafka)    │
  └───────┬────────┘
          │
          ▼
  ┌────────────────┐
  │   Listener     │
  ├────────────────┤
  │ group: sentiment│
  │  -news-timescale│
  │  -listener      │
  │ manual commit   │
  └───────┬────────┘
          │ save_event()
          ▼
  ┌─────────────────────────────────┐
  │   TimescaleSentimentRepository  │
  │        «Repository»             │
  ├─────────────────────────────────┤
  │                                 │
  │  ensure_schema()                │
  │    → hypertable on published_at │
  │    → index on (symbols, pub_at) │
  │    → index on (label, pub_at)   │
  │                                 │
  │  save_event()                   │
  │    → INSERT ON CONFLICT UPDATE  │
  │                                 │
  │  query_events(symbol, label,    │
  │              from, to, limit)   │
  │                                 │
  │  query_aggregate(symbol, bucket)│
  │    → time_bucket() grouping     │
  │                                 │
  │  query_symbol_summary(symbol,   │
  │                      hours)     │
  └───────────────┬─────────────────┘
                  │
                  ▼
  ┌─────────────────────────────────┐
  │         TimescaleDB             │
  │      processed_news table       │
  ├─────────────────────────────────┤
  │  id          TEXT     (PK)      │
  │  published_at TIMESTAMPTZ (PK)  │
  │  source      TEXT               │
  │  headline    TEXT               │
  │  url         TEXT               │
  │  url_hash    TEXT               │
  │  symbols     TEXT[]             │
  │  sectors     TEXT[]             │
  │  sentiment_label  TEXT          │
  │  sentiment_score  FLOAT         │
  │  sentiment_confidence FLOAT     │
  │  sentiment_method TEXT          │
  ├─────────────────────────────────┤
  │  hypertable: partitioned by     │
  │              published_at       │
  └───────────────┬─────────────────┘
                  │
                  ▼
  ┌─────────────────────────────────┐
  │           Flask API             │
  ├─────────────────────────────────┤
  │                                 │
  │  GET /sentiment                 │
  │    ?symbol  &label              │
  │    &from   &to   &limit         │
  │    → list of events             │
  │                                 │
  │  GET /sentiment/aggregate       │
  │    ?symbol  &from  &to          │
  │    &bucket (1 hour, 1 day)      │
  │    → time-bucketed averages     │
  │                                 │
  │  GET /sentiment/symbols         │
  │    ?symbol  &hours              │
  │    → count breakdown +          │
  │      avg score + latest         │
  │                                 │
  └─────────────────────────────────┘
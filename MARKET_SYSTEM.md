# Market System

The market system collects stock quotes from Yahoo Finance and publishes normalized events to Kafka.

## Design

- `domain/`: quote model
- `abstractions/`: interfaces and shared contracts
- `application/`: use case and scheduler orchestration
- `implementations/`: Yahoo provider, Kafka publisher, symbol provider
- `entrypoints/`: runner entrypoint

## Listener

Use the TimescaleDB listener to consume quote events from Kafka and persist them:

```bash
market-listener
```

The listener stores quotes in the `market_quotes` hypertable in TimescaleDB.
It also upserts instrument metadata into the `instruments` table.

## Instrument Catalog

Instrument metadata is loaded from `data/instruments.json` and upserted into the configured instruments table before the collector or listener starts. The collector fetches symbols from that table, so `MARKET_SYMBOLS` is no longer used for quote collection.

Example:

```json
[
  {
    "instrument_id": 101,
    "symbol": "RELIANCE.NS",
    "name": "Reliance Industries",
    "asset_type": "equity",
    "exchange": "NSE",
    "base_currency": "INR",
    "country": "India"
  }
]
```

## Design patterns used

- Strategy: provider, publisher, and repository are swappable behind contracts
- Adapter: Yahoo and Kafka integrations are wrapped behind internal interfaces
- Repository: file persistence is abstracted from the collection use case
- Dependency inversion: the use case depends on protocols, not concrete implementations

## Run once

```bash
market-collector-once
```

## Run continuously

```bash
market-collector
```

## Kafka event topic

- `market.quotes.v1`

## Local Kafka endpoint

- Use `localhost:19092` when running the collector or listener on the host machine
- Use `redpanda:9092` only for clients running inside Docker on the same network

## Local TimescaleDB endpoint

- Use `localhost:5433` when running the listener on the host machine

## Relevant env vars

- `TIMESCALE_QUOTES_TABLE` configures the quote hypertable name
- `TIMESCALE_INSTRUMENTS_TABLE` configures the instrument metadata table name
- `INSTRUMENT_CATALOG_PATH` points to the JSON file used to seed/update instrument metadata

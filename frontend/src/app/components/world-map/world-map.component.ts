import { CommonModule } from '@angular/common';
import { AfterViewInit, Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { geoEquirectangular, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';
import { TradingChartComponent } from '../trading-chart/trading-chart.component';

interface TopologyResponse {
  objects: {
    countries: unknown;
  };
}

interface CountryProperties {
  name?: string;
}

interface RawCountryFeature {
  id?: string | number;
  properties?: CountryProperties;
  geometry: unknown;
}

interface FeatureCollectionResponse {
  features: RawCountryFeature[];
}

interface CountryPath {
  id: string;
  name: string;
  d: string;
}

interface TradePoint {
  ts: string;
  open: number;
  high: number;
  low: number;
  close: number;
  value: number;
}

interface CountryTradeResponse {
  country: string;
  matched_country: string;
  symbols: string[];
  series: TradePoint[];
  selected_symbol: string;
  cards: AssetCardPayload[];
  source: "timescale" | "none";
}

interface AssetCardPayload {
  symbol: string;
  price: number | null;
  change_pct: number | null;
}

interface AssetCard {
  symbol: string;
  price: string;
  changePct: number | null;
}

@Component({
  selector: 'app-world-map',
  standalone: true,
  imports: [CommonModule, TradingChartComponent],
  templateUrl: './world-map.component.html',
  styleUrl: './world-map.component.css',
})
export class WorldMapComponent implements OnInit {
  @ViewChild('viewport')
  private viewportRef?: ElementRef<HTMLDivElement>;

  protected readonly mapWidth = 1600;
  protected readonly mapHeight = 800;
  protected readonly minZoom = 1;
  protected readonly maxZoom = 3;
  protected readonly zoomStep = 0.1;

  protected countries: CountryPath[] = [];
  protected selectedCountryId: string | null = null;
  protected selectedCountryName = '';
  protected zoom = 1.2;
  protected isLoadingTrade = false;
  protected tradeError = '';
  protected tradeSeries: TradePoint[] = [];
  protected tradeSymbols: string[] = [];
  protected tradeSource = '';
  protected assetCards: AssetCard[] = [];
  protected selectedSymbolLabel = '';
  protected selectedAssetSymbol = '';

  protected isPanning = false;
  private panStartX = 0;
  private panStartY = 0;
  private startScrollLeft = 0;
  private startScrollTop = 0;
  private didDrag = false;

  async ngOnInit(): Promise<void> {
    await this.loadMap();
  }

  ngAfterViewInit(): void {
    const viewport = this.viewportRef?.nativeElement;
    if (!viewport) {
      return;
    }

    viewport.scrollLeft = Math.max(0, viewport.scrollWidth / 2 - viewport.clientWidth / 2);
    viewport.scrollTop = Math.max(0, viewport.scrollHeight / 2 - viewport.clientHeight / 2);
  }

  protected onSelectCountry(country: CountryPath): void {
    if (this.didDrag) {
      return;
    }

    this.selectedCountryId = country.id;
    this.selectedCountryName = country.name;
    void this.loadCountryTradeSeries(country.name);
  }

  protected setZoom(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.zoom = this.clampZoom(Number(input.value));
  }

  protected trackByCountryId(index: number, country: CountryPath): string {
    return country.id;
  }

  protected startPan(event: MouseEvent): void {
    if (event.button !== 0) {
      return;
    }

    const viewport = this.viewportRef?.nativeElement;
    if (!viewport) {
      return;
    }

    this.isPanning = true;
    this.didDrag = false;
    this.panStartX = event.clientX;
    this.panStartY = event.clientY;
    this.startScrollLeft = viewport.scrollLeft;
    this.startScrollTop = viewport.scrollTop;
  }

  protected movePan(event: MouseEvent): void {
    if (!this.isPanning) {
      return;
    }

    const viewport = this.viewportRef?.nativeElement;
    if (!viewport) {
      return;
    }

    const deltaX = event.clientX - this.panStartX;
    const deltaY = event.clientY - this.panStartY;

    if (Math.abs(deltaX) > 3 || Math.abs(deltaY) > 3) {
      this.didDrag = true;
    }

    viewport.scrollLeft = this.startScrollLeft - deltaX;
    viewport.scrollTop = this.startScrollTop - deltaY;
    event.preventDefault();
  }

  protected endPan(): void {
    this.isPanning = false;
    setTimeout(() => {
      this.didDrag = false;
    }, 0);
  }

  protected onWheelZoom(event: WheelEvent): void {
    const viewport = this.viewportRef?.nativeElement;
    if (!viewport) {
      return;
    }

    // Avoid accidental zoom when users are just scrolling.
    // Zoom is intentional only with Ctrl/Cmd + wheel.
    if (!event.ctrlKey && !event.metaKey) {
      return;
    }

    event.preventDefault();

    const oldZoom = this.zoom;
    const zoomDelta = event.deltaY < 0 ? this.zoomStep : -this.zoomStep;
    const nextZoom = this.clampZoom(oldZoom + zoomDelta);

    if (nextZoom === oldZoom) {
      return;
    }

    const rect = viewport.getBoundingClientRect();
    const cursorX = event.clientX - rect.left;
    const cursorY = event.clientY - rect.top;
    const anchorX = viewport.scrollLeft + cursorX;
    const anchorY = viewport.scrollTop + cursorY;
    const scale = nextZoom / oldZoom;

    this.zoom = nextZoom;

    setTimeout(() => {
      viewport.scrollLeft = anchorX * scale - cursorX;
      viewport.scrollTop = anchorY * scale - cursorY;
    }, 0);
  }

  private async loadMap(): Promise<void> {
    const response = await fetch('/data/countries-110m.json');
    if (!response.ok) {
      return;
    }

    const topology = (await response.json()) as TopologyResponse;
    const countryCollection = feature(
      topology,
      topology.objects.countries
    ) as FeatureCollectionResponse;
    const projection = geoEquirectangular().fitSize(
      [this.mapWidth, this.mapHeight],
      countryCollection as never
    );
    const pathGenerator = geoPath(projection);
    const countryPath = (country: RawCountryFeature): string | null =>
      pathGenerator(country as never);

    this.countries = countryCollection.features
      .map((country, index) => this.toCountryPath(country, index, countryPath))
      .filter((country): country is CountryPath => country !== null);
  }

  private async loadCountryTradeSeries(countryName: string, symbol?: string): Promise<void> {
    this.isLoadingTrade = true;
    this.tradeError = '';
    this.tradeSeries = [];
    this.tradeSymbols = [];
    this.tradeSource = '';
    if (symbol) {
      this.selectedSymbolLabel = symbol;
    }

    try {
      const params = new URLSearchParams({ name: countryName });
      if (symbol) {
        params.set('symbol', symbol);
      }
      const url = `/api/trades/country?${params.toString()}`;
      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`Trade API request failed with status ${response.status}`);
      }

      const payload = (await response.json()) as CountryTradeResponse;
      this.tradeSeries = payload.series || [];
      this.tradeSymbols = payload.symbols || [];
      this.tradeSource = payload.source || '';
      this.assetCards = this.mapAssetCards(payload.cards || []);
      this.selectedAssetSymbol = payload.selected_symbol || '';
      this.selectedSymbolLabel = payload.selected_symbol || countryName.toUpperCase();
      if (!this.tradeSeries.length) {
        this.tradeError = 'No trade data available for this country.';
      }
    } catch (error) {
      this.tradeError = 'Could not load trade graph data.';
      this.assetCards = [];
      this.selectedSymbolLabel = '';
      this.selectedAssetSymbol = '';
    } finally {
      this.isLoadingTrade = false;
    }
  }

  protected minTradeValue(): string {
    if (!this.tradeSeries.length) {
      return '';
    }
    return this.tradeSeries[this.tradeSeries.length - 1].low.toFixed(2);
  }

  protected maxTradeValue(): string {
    if (!this.tradeSeries.length) {
      return '';
    }
    return this.tradeSeries[this.tradeSeries.length - 1].high.toFixed(2);
  }

  protected latestTradeValue(): string {
    if (!this.tradeSeries.length) {
      return '--';
    }
    return this.tradeSeries[this.tradeSeries.length - 1].close.toFixed(2);
  }

  protected tradeChangePct(): string {
    if (!this.tradeSeries.length) {
      return '--';
    }

    const first = this.tradeSeries[0].open;
    const last = this.tradeSeries[this.tradeSeries.length - 1].close;
    if (!first) {
      return '--';
    }

    const change = ((last - first) / first) * 100;
    const prefix = change >= 0 ? '+' : '';
    return `${prefix}${change.toFixed(2)}%`;
  }

  protected isPositiveTrend(): boolean {
    if (!this.tradeSeries.length) {
      return false;
    }
    return this.tradeSeries[this.tradeSeries.length - 1].close >= this.tradeSeries[0].open;
  }

  protected openValue(): string {
    if (!this.tradeSeries.length) {
      return '--';
    }
    return this.tradeSeries[this.tradeSeries.length - 1].open.toFixed(2);
  }

  protected closeValue(): string {
    if (!this.tradeSeries.length) {
      return '--';
    }
    return this.tradeSeries[this.tradeSeries.length - 1].close.toFixed(2);
  }

  protected trackBySymbol(index: number, card: AssetCard): string {
    return card.symbol;
  }

  protected isAssetSelected(symbol: string): boolean {
    return this.selectedAssetSymbol === symbol;
  }

  protected onSelectAsset(symbol: string): void {
    if (!this.selectedCountryName || this.isLoadingTrade || this.selectedAssetSymbol === symbol) {
      return;
    }

    this.selectedAssetSymbol = symbol;
    void this.loadCountryTradeSeries(this.selectedCountryName, symbol);
  }

  protected formatCardChange(changePct: number | null): string {
    if (changePct === null) {
      return '--';
    }
    const prefix = changePct >= 0 ? '+' : '';
    return `${prefix}${changePct.toFixed(2)}%`;
  }

  protected countryFill(country: CountryPath): string {
    if (this.selectedCountryId === country.id) {
      return this.isPositiveTrend() ? '#0ab56d' : '#cc3e49';
    }

    const palette = ['#0d5d4c', '#0d4379', '#6f5b1a', '#146147', '#20466a'];
    const hash = this.hashCode(country.name);
    return palette[Math.abs(hash) % palette.length];
  }

  protected countryStroke(country: CountryPath): string {
    return this.selectedCountryId === country.id ? '#d8f7ff' : '#0aa9c5';
  }

  protected clearSelection(): void {
    this.selectedCountryId = null;
    this.selectedCountryName = '';
    this.tradeSeries = [];
    this.tradeSymbols = [];
    this.tradeSource = '';
    this.assetCards = [];
    this.selectedSymbolLabel = '';
    this.selectedAssetSymbol = '';
    this.tradeError = '';
    this.isLoadingTrade = false;
  }

  private toCountryPath(
    country: RawCountryFeature,
    index: number,
    pathGenerator: (featureData: RawCountryFeature) => string | null
  ): CountryPath | null {
    const d = pathGenerator(country);
    if (!d) {
      return null;
    }

    const id = String(country.id ?? index);
    const name = country.properties?.name?.trim() || 'Unknown country';

    return { id, name, d };
  }

  private clampZoom(value: number): number {
    return Math.min(this.maxZoom, Math.max(this.minZoom, value));
  }

  private mapAssetCards(cards: AssetCardPayload[]): AssetCard[] {
    return cards.map((card) => ({
      symbol: card.symbol,
      price: card.price === null ? '--' : card.price.toFixed(2),
      changePct: card.change_pct === null ? null : Number(card.change_pct.toFixed(2)),
    }));
  }

  private hashCode(value: string): number {
    let hash = 0;
    for (let index = 0; index < value.length; index += 1) {
      hash = (hash << 5) - hash + value.charCodeAt(index);
      hash |= 0;
    }
    return hash;
  }
}

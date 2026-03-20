import { CommonModule } from '@angular/common';
import {
  AfterViewInit,
  Component,
  ElementRef,
  Input,
  OnChanges,
  OnDestroy,
  SimpleChanges,
  ViewChild,
} from '@angular/core';
import {
  CandlestickSeries,
  CandlestickData,
  ColorType,
  CrosshairMode,
  IChartApi,
  ISeriesApi,
  Time,
  UTCTimestamp,
  createChart,
} from 'lightweight-charts';

interface TradePoint {
  ts: string;
  open: number;
  high: number;
  low: number;
  close: number;
  value: number;
}

@Component({
  selector: 'app-trading-chart',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './trading-chart.component.html',
  styleUrl: './trading-chart.component.css',
})
export class TradingChartComponent implements AfterViewInit, OnChanges, OnDestroy {
  @Input() series: TradePoint[] = [];

  @ViewChild('chartHost')
  private chartHostRef?: ElementRef<HTMLDivElement>;

  private chart?: IChartApi;
  private candleSeries?: ISeriesApi<'Candlestick', Time>;
  private resizeObserver?: ResizeObserver;

  ngAfterViewInit(): void {
    this.createChart();
    this.updateChartData();
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['series']) {
      this.updateChartData();
    }
  }

  ngOnDestroy(): void {
    this.resizeObserver?.disconnect();
    this.chart?.remove();
  }

  private createChart(): void {
    const container = this.chartHostRef?.nativeElement;
    if (!container) {
      return;
    }

    this.chart = createChart(container, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: '#030a21' },
        textColor: '#93add4',
      },
      grid: {
        vertLines: { color: 'rgba(98, 120, 182, 0.2)' },
        horzLines: { color: 'rgba(98, 120, 182, 0.2)' },
      },
      rightPriceScale: {
        borderColor: 'rgba(98, 120, 182, 0.42)',
      },
      timeScale: {
        borderColor: 'rgba(98, 120, 182, 0.42)',
        timeVisible: true,
        secondsVisible: false,
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: '#4b6594' },
        horzLine: { color: '#4b6594' },
      },
      localization: {
        locale: 'en-US',
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: false,
      },
      handleScale: {
        axisPressedMouseMove: true,
        mouseWheel: true,
        pinch: true,
      },
    });

    this.candleSeries = this.chart.addSeries(CandlestickSeries, {
      upColor: '#2de584',
      downColor: '#ff525b',
      borderVisible: false,
      wickUpColor: '#2de584',
      wickDownColor: '#ff525b',
      priceLineVisible: false,
    });

    this.resizeObserver = new ResizeObserver(() => {
      const rect = container.getBoundingClientRect();
      this.chart?.resize(rect.width, rect.height);
    });
    this.resizeObserver.observe(container);
  }

  private updateChartData(): void {
    if (!this.candleSeries || !this.chart) {
      return;
    }

    const candles = this.toCandles(this.series);
    this.candleSeries.setData(candles);

    if (candles.length) {
      this.chart.timeScale().fitContent();
      this.chart.timeScale().scrollToRealTime();
    }
  }

  private toCandles(series: TradePoint[]): CandlestickData<Time>[] {
    if (!series.length) {
      return [];
    }

    const sorted = [...series].sort(
      (left, right) => new Date(left.ts).getTime() - new Date(right.ts).getTime()
    );

    return sorted.map((point) => ({
      time: this.toUtcTimestamp(point.ts),
      open: point.open,
      high: point.high,
      low: point.low,
      close: point.close,
    }));
  }

  private toUtcTimestamp(value: string): UTCTimestamp {
    const milliseconds = Date.parse(value);
    const safeMilliseconds = Number.isFinite(milliseconds) ? milliseconds : Date.now();
    return Math.floor(safeMilliseconds / 1000) as UTCTimestamp;
  }
}

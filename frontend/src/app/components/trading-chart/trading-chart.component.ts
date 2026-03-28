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
  HistogramSeries,
  HistogramData,
  IChartApi,
  ISeriesApi,
  LineSeries,
  LineData,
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
  volume: number;
}

interface IndicatorToggles {
  sma: number | null;
  ema: number | null;
  bollinger: number | null;
  rsi: number | null;
  macd: boolean;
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
  @Input() indicators: IndicatorToggles = {
    sma: null,
    ema: null,
    bollinger: null,
    rsi: null,
    macd: false,
  };

  @ViewChild('chartHost')
  private chartHostRef?: ElementRef<HTMLDivElement>;

  private chart?: IChartApi;
  private candleSeries?: ISeriesApi<'Candlestick', Time>;
  private volumeSeries?: ISeriesApi<'Histogram', Time>;
  private resizeObserver?: ResizeObserver;

  private smaSeries?: ISeriesApi<'Line', Time>;
  private emaSeries?: ISeriesApi<'Line', Time>;
  private bbUpperSeries?: ISeriesApi<'Line', Time>;
  private bbLowerSeries?: ISeriesApi<'Line', Time>;
  private rsiSeries?: ISeriesApi<'Line', Time>;
  private macdLineSeries?: ISeriesApi<'Line', Time>;
  private signalLineSeries?: ISeriesApi<'Line', Time>;
  private macdHistogramSeries?: ISeriesApi<'Histogram', Time>;
  private sortedSeries: TradePoint[] = [];

  ngAfterViewInit(): void {
    this.createChart();
    this.updateChartData();
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['series'] || changes['indicators']) {
      this.updateChartData();
    }
  }

  ngOnDestroy(): void {
    this.resizeObserver?.disconnect();
    this.chart?.remove();
  }

  updateCandle(point: TradePoint): void {
    if (!this.candleSeries || !this.volumeSeries) {
      return;
    }

    const time = this.toUtcTimestamp(point.ts);
    this.candleSeries.update({
      time,
      open: point.open,
      high: point.high,
      low: point.low,
      close: point.close,
    });
    this.volumeSeries.update({
      time,
      value: point.volume ?? 0,
      color: point.close >= point.open ? 'rgba(45, 229, 132, 0.4)' : 'rgba(255, 82, 91, 0.4)',
    });

    this.updateIndicatorOnTick(point);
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

    this.volumeSeries = this.chart.addSeries(HistogramSeries, {
      color: '#26a69a',
      priceFormat: { type: 'volume' },
      priceScaleId: '',
    });
    this.volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
    });

    this.resizeObserver = new ResizeObserver(() => {
      const rect = container.getBoundingClientRect();
      this.chart?.resize(rect.width, rect.height);
    });
    this.resizeObserver.observe(container);
  }

  private updateChartData(): void {
    if (!this.candleSeries || !this.volumeSeries || !this.chart) {
      return;
    }

    this.sortedSeries = [...this.series].sort(
      (a, b) => new Date(a.ts).getTime() - new Date(b.ts).getTime()
    );
    const closes = this.sortedSeries.map(p => p.close);
    const times = this.sortedSeries.map(p => this.toUtcTimestamp(p.ts));

    const candles = this.toCandles(this.sortedSeries);
    const volumes = this.toVolumes(this.sortedSeries);
    this.candleSeries.setData(candles);
    this.volumeSeries.setData(volumes);

    this.updateIndicatorSeries(this.sortedSeries, closes, times);

    if (candles.length) {
      this.chart.timeScale().fitContent();
      this.chart.timeScale().scrollToRealTime();
    }
  }

  private updateIndicatorOnTick(point: TradePoint): void {
    if (!this.sortedSeries.length) return;

    const lastTs = this.toUtcTimestamp(this.sortedSeries[this.sortedSeries.length - 1].ts);
    const newTs = this.toUtcTimestamp(point.ts);

    if (newTs > lastTs) {
      this.sortedSeries.push(point);
    } else {
      this.sortedSeries[this.sortedSeries.length - 1] = point;
    }

    const closes = this.sortedSeries.map(p => p.close);
    const times = this.sortedSeries.map(p => this.toUtcTimestamp(p.ts));
    this.updateIndicatorSeries(this.sortedSeries, closes, times);
  }

  private updateIndicatorSeries(sorted: TradePoint[], closes: number[], times: UTCTimestamp[]): void {
    // SMA
    this.removeSeries(this.smaSeries);
    this.smaSeries = undefined;
    if (this.indicators.sma && sorted.length >= this.indicators.sma) {
      const smaData = this.calcSMA(closes, times, this.indicators.sma);
      this.smaSeries = this.chart!.addSeries(LineSeries, {
        color: '#2962FF',
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      this.smaSeries.setData(smaData);
    }

    // EMA
    this.removeSeries(this.emaSeries);
    this.emaSeries = undefined;
    if (this.indicators.ema && sorted.length >= this.indicators.ema) {
      const emaData = this.calcEMA(closes, times, this.indicators.ema);
      this.emaSeries = this.chart!.addSeries(LineSeries, {
        color: '#FF6D00',
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      this.emaSeries.setData(emaData);
    }

    // Bollinger Bands
    this.removeSeries(this.bbUpperSeries);
    this.removeSeries(this.bbLowerSeries);
    this.bbUpperSeries = undefined;
    this.bbLowerSeries = undefined;
    if (this.indicators.bollinger && sorted.length >= this.indicators.bollinger) {
      const bbData = this.calcBollingerBands(closes, times, this.indicators.bollinger);
      this.bbUpperSeries = this.chart!.addSeries(LineSeries, {
        color: 'rgba(156, 39, 176, 0.7)',
        lineWidth: 1,
        lineStyle: 2,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      this.bbUpperSeries.setData(bbData.upper);
      this.bbLowerSeries = this.chart!.addSeries(LineSeries, {
        color: 'rgba(156, 39, 176, 0.7)',
        lineWidth: 1,
        lineStyle: 2,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      this.bbLowerSeries.setData(bbData.lower);
    }

    // RSI
    this.removeSeries(this.rsiSeries);
    this.rsiSeries = undefined;
    if (this.indicators.rsi && sorted.length >= this.indicators.rsi + 1) {
      const rsiPeriod = this.indicators.rsi;
      const rsiData = this.calcRSI(closes, times, rsiPeriod);
      this.chart!.priceScale('rsi').applyOptions({
        scaleMargins: { top: 0.75, bottom: 0.15 },
        borderVisible: false,
      });
      this.rsiSeries = this.chart!.addSeries(LineSeries, {
        color: '#E040FB',
        lineWidth: 2,
        priceScaleId: 'rsi',
        priceLineVisible: false,
        lastValueVisible: false,
      });
      this.rsiSeries.setData(rsiData);
    }

    // MACD
    this.removeSeries(this.macdLineSeries);
    this.removeSeries(this.signalLineSeries);
    this.removeSeries(this.macdHistogramSeries);
    this.macdLineSeries = undefined;
    this.signalLineSeries = undefined;
    this.macdHistogramSeries = undefined;
    if (this.indicators.macd && sorted.length >= 35) {
      const macdData = this.calcMACD(closes, times);
      this.chart!.priceScale('macd').applyOptions({
        scaleMargins: { top: 0.75, bottom: 0.15 },
        borderVisible: false,
      });
      this.macdLineSeries = this.chart!.addSeries(LineSeries, {
        color: '#2196F3',
        lineWidth: 2,
        priceScaleId: 'macd',
        priceLineVisible: false,
        lastValueVisible: false,
      });
      this.macdLineSeries.setData(macdData.macd);
      this.signalLineSeries = this.chart!.addSeries(LineSeries, {
        color: '#FF9800',
        lineWidth: 2,
        priceScaleId: 'macd',
        priceLineVisible: false,
        lastValueVisible: false,
      });
      this.signalLineSeries.setData(macdData.signal);
      this.macdHistogramSeries = this.chart!.addSeries(HistogramSeries, {
        priceScaleId: 'macd',
        priceFormat: { type: 'volume' },
      });
      this.macdHistogramSeries.setData(macdData.histogram);
    }
  }

  private removeSeries(series?: ISeriesApi<any, any>): void {
    if (series && this.chart) {
      try { this.chart.removeSeries(series); } catch { /* already removed */ }
    }
  }

  // --- Indicator calculations ---

  private calcSMA(closes: number[], times: UTCTimestamp[], period: number): LineData<Time>[] {
    const result: LineData<Time>[] = [];
    let sum = 0;
    for (let i = 0; i < closes.length; i++) {
      sum += closes[i];
      if (i >= period) sum -= closes[i - period];
      if (i >= period - 1) {
        result.push({ time: times[i], value: sum / period });
      }
    }
    return result;
  }

  private calcEMA(closes: number[], times: UTCTimestamp[], period: number): LineData<Time>[] {
    const result: LineData<Time>[] = [];
    const k = 2 / (period + 1);
    let ema = closes[0];
    for (let i = 0; i < closes.length; i++) {
      if (i === 0) {
        ema = closes[0];
      } else {
        ema = closes[i] * k + ema * (1 - k);
      }
      if (i >= period - 1) {
        result.push({ time: times[i], value: ema });
      }
    }
    return result;
  }

  private calcBollingerBands(
    closes: number[], times: UTCTimestamp[], period: number
  ): { upper: LineData<Time>[]; lower: LineData<Time>[] } {
    const upper: LineData<Time>[] = [];
    const lower: LineData<Time>[] = [];
    let sum = 0;
    let sumSq = 0;
    for (let i = 0; i < closes.length; i++) {
      sum += closes[i];
      sumSq += closes[i] * closes[i];
      if (i >= period) {
        sum -= closes[i - period];
        sumSq -= closes[i - period] * closes[i - period];
      }
      if (i >= period - 1) {
        const mean = sum / period;
        const variance = sumSq / period - mean * mean;
        const std = Math.sqrt(Math.max(0, variance));
        upper.push({ time: times[i], value: mean + 2 * std });
        lower.push({ time: times[i], value: mean - 2 * std });
      }
    }
    return { upper, lower };
  }

  private calcRSI(closes: number[], times: UTCTimestamp[], period: number): LineData<Time>[] {
    const result: LineData<Time>[] = [];
    let gainSum = 0;
    let lossSum = 0;
    for (let i = 1; i < closes.length; i++) {
      const change = closes[i] - closes[i - 1];
      const gain = change > 0 ? change : 0;
      const loss = change < 0 ? -change : 0;

      if (i <= period) {
        gainSum += gain;
        lossSum += loss;
        if (i === period) {
          const avgGain = gainSum / period;
          const avgLoss = lossSum / period;
          const rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
          result.push({ time: times[i], value: 100 - 100 / (1 + rs) });
        }
      } else {
        const prev = result[result.length - 1];
        const avgGain = (gainSum * (period - 1) + gain) / period;
        const avgLoss = (lossSum * (period - 1) + loss) / period;
        gainSum = avgGain;
        lossSum = avgLoss;
        const rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
        result.push({ time: times[i], value: 100 - 100 / (1 + rs) });
      }
    }
    return result;
  }

  private calcMACD(
    closes: number[], times: UTCTimestamp[]
  ): { macd: LineData<Time>[]; signal: LineData<Time>[]; histogram: HistogramData<Time>[] } {
    const fastPeriod = 12;
    const slowPeriod = 26;
    const signalPeriod = 9;

    const fastK = 2 / (fastPeriod + 1);
    const slowK = 2 / (slowPeriod + 1);
    const sigK = 2 / (signalPeriod + 1);

    let fastEma = closes[0];
    let slowEma = closes[0];
    const macdValues: { time: UTCTimestamp; value: number }[] = [];

    for (let i = 0; i < closes.length; i++) {
      if (i === 0) {
        fastEma = closes[0];
        slowEma = closes[0];
      } else {
        fastEma = closes[i] * fastK + fastEma * (1 - fastK);
        slowEma = closes[i] * slowK + slowEma * (1 - slowK);
      }
      if (i >= slowPeriod - 1) {
        macdValues.push({ time: times[i], value: fastEma - slowEma });
      }
    }

    const macd: LineData<Time>[] = [];
    const signal: LineData<Time>[] = [];
    const histogram: HistogramData<Time>[] = [];
    let sigEma = macdValues[0]?.value ?? 0;

    for (let i = 0; i < macdValues.length; i++) {
      if (i === 0) {
        sigEma = macdValues[0].value;
      } else {
        sigEma = macdValues[i].value * sigK + sigEma * (1 - sigK);
      }
      macd.push({ time: macdValues[i].time, value: macdValues[i].value });
      if (i >= signalPeriod - 1) {
        signal.push({ time: macdValues[i].time, value: sigEma });
        const histValue = macdValues[i].value - sigEma;
        histogram.push({
          time: macdValues[i].time,
          value: histValue,
          color: histValue >= 0 ? 'rgba(33, 150, 243, 0.5)' : 'rgba(255, 152, 0, 0.5)',
        });
      }
    }

    return { macd, signal, histogram };
  }

  // --- Utility ---

  private toCandles(series: TradePoint[]): CandlestickData<Time>[] {
    return series.map((point) => ({
      time: this.toUtcTimestamp(point.ts),
      open: point.open,
      high: point.high,
      low: point.low,
      close: point.close,
    }));
  }

  private toVolumes(series: TradePoint[]): HistogramData<Time>[] {
    return series.map((point) => ({
      time: this.toUtcTimestamp(point.ts),
      value: point.volume ?? 0,
      color: point.close >= point.open ? 'rgba(45, 229, 132, 0.4)' : 'rgba(255, 82, 91, 0.4)',
    }));
  }

  private toUtcTimestamp(value: string): UTCTimestamp {
    const milliseconds = Date.parse(value);
    const safeMilliseconds = Number.isFinite(milliseconds) ? milliseconds : Date.now();
    return Math.floor(safeMilliseconds / 1000) as UTCTimestamp;
  }
}

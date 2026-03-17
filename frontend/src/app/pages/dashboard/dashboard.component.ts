import { CommonModule } from '@angular/common';
import {
  AfterViewInit,
  Component,
  ElementRef,
  NgZone,
  OnDestroy,
  ViewChild,
} from '@angular/core';
import Globe from 'globe.gl';
import { feature } from 'topojson-client';

type PolygonCoordinates = number[][][] | number[][][][];

type CountryFeature = {
  id?: string;
  properties?: {
    name?: string;
  };
  geometry?: {
    coordinates?: PolygonCoordinates;
  };
};

type GlobeControls = {
  autoRotate: boolean;
  autoRotateSpeed: number;
  enablePan: boolean;
};

type GlobeInstance = {
  width: (value: number) => GlobeInstance;
  height: (value: number) => GlobeInstance;
  backgroundColor: (value: string) => GlobeInstance;
  globeImageUrl: (value: string) => GlobeInstance;
  bumpImageUrl: (value: string) => GlobeInstance;
  polygonsData: (value: CountryFeature[]) => GlobeInstance;
  polygonAltitude: (value: number | ((polygon: CountryFeature) => number)) => GlobeInstance;
  polygonCapColor: (value: string | ((polygon: CountryFeature) => string)) => GlobeInstance;
  polygonSideColor: (value: string | ((polygon: CountryFeature) => string)) => GlobeInstance;
  polygonStrokeColor: (value: string | ((polygon: CountryFeature) => string)) => GlobeInstance;
  polygonLabel: (value: string | ((polygon: CountryFeature) => string)) => GlobeInstance;
  polygonsTransitionDuration: (value: number) => GlobeInstance;
  onPolygonHover: (value: (polygon: CountryFeature | null) => void) => GlobeInstance;
  onPolygonClick: (value: (polygon: CountryFeature) => void) => GlobeInstance;
  pointOfView: (
    value: { lat: number; lng: number; altitude: number },
    durationMs?: number
  ) => GlobeInstance;
  controls: () => GlobeControls;
};

type GlobeFactory = (container: HTMLDivElement) => GlobeInstance;

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.css',
})
export class DashboardComponent implements AfterViewInit, OnDestroy {
  @ViewChild('globeHost', { static: true }) globeHost!: ElementRef<HTMLDivElement>;

  selectedCountry = 'India';
  hoveredCountry: string | null = null;

  private globe: GlobeInstance | null = null;
  private countries: CountryFeature[] = [];
  private resizeHandler = () => this.resizeGlobe();
  private animationFrameId: number | null = null;

  constructor(private readonly ngZone: NgZone) {}

  async ngAfterViewInit(): Promise<void> {
    await this.initializeGlobe();
    window.addEventListener('resize', this.resizeHandler);
  }

  ngOnDestroy(): void {
    window.removeEventListener('resize', this.resizeHandler);
    if (this.animationFrameId !== null) {
      cancelAnimationFrame(this.animationFrameId);
    }
  }

  private async initializeGlobe(): Promise<void> {
    const response = await fetch('/data/countries-110m.json');
    const worldData = (await response.json()) as {
      objects: {
        countries: object;
      };
    };

    this.countries = feature(worldData, worldData.objects.countries)
      .features as CountryFeature[];

    const createGlobe = Globe as unknown as GlobeFactory;
    this.globe = createGlobe(this.globeHost.nativeElement)
      .backgroundColor('rgba(0,0,0,0)')
      .globeImageUrl('//unpkg.com/three-globe/example/img/earth-blue-marble.jpg')
      .bumpImageUrl('//unpkg.com/three-globe/example/img/earth-topology.png')
      .polygonsData(this.countries)
      .polygonAltitude((polygon) =>
        this.countryName(polygon) === this.selectedCountry ? 0.12 : 0.06
      )
      .polygonCapColor((polygon) => {
        if (this.countryName(polygon) === this.selectedCountry) {
          return 'rgba(245, 158, 11, 0.85)';
        }
        if (this.countryName(polygon) === this.hoveredCountry) {
          return 'rgba(56, 189, 248, 0.72)';
        }
        return 'rgba(41, 98, 255, 0.22)';
      })
      .polygonSideColor(() => 'rgba(11, 18, 32, 0.18)')
      .polygonStrokeColor((polygon) =>
        this.countryName(polygon) === this.selectedCountry
          ? 'rgba(255, 255, 255, 0.95)'
          : 'rgba(148, 163, 184, 0.45)'
      )
      .polygonLabel(
        (polygon) => `
          <div class="globe-tooltip">
            <strong>${this.countryName(polygon)}</strong>
          </div>
        `
      )
      .polygonsTransitionDuration(250)
      .onPolygonHover((polygon) => {
        this.ngZone.run(() => {
          this.hoveredCountry = polygon ? this.countryName(polygon) : null;
          this.refreshPolygons();
        });
      })
      .onPolygonClick((polygon) => {
        this.ngZone.run(() => {
          this.selectedCountry = this.countryName(polygon);
          this.refreshPolygons();
          const focusPoint = this.centroidForPolygon(polygon);
          this.globe?.pointOfView(
            { lat: focusPoint.lat, lng: focusPoint.lng, altitude: 1.8 },
            1200
          );
        });
      });

    this.resizeGlobe();

    this.animationFrameId = requestAnimationFrame(() => {
      const controls = this.globe?.controls?.();
      if (controls) {
        controls.autoRotate = true;
        controls.autoRotateSpeed = 0.45;
        controls.enablePan = false;
      }
    });

    const india = this.countries.find(
      (country) => this.countryName(country) === this.selectedCountry
    );
    if (india) {
      const focusPoint = this.centroidForPolygon(india);
      this.globe.pointOfView({ lat: focusPoint.lat, lng: focusPoint.lng, altitude: 1.9 }, 0);
    }
  }

  private refreshPolygons(): void {
    this.globe?.polygonsData(this.countries);
  }

  private resizeGlobe(): void {
    const host = this.globeHost.nativeElement;
    this.globe?.width(host.clientWidth);
    this.globe?.height(host.clientHeight);
  }

  private countryName(country: CountryFeature): string {
    return country.properties?.name ?? 'Unknown';
  }

  private centroidForPolygon(country: CountryFeature): { lat: number; lng: number } {
    const points = this.flattenCoordinates(country.geometry?.coordinates);
    if (points.length === 0) {
      return { lat: 20, lng: 78 };
    }

    const totals = points.reduce(
      (accumulator, [lng, lat]) => ({
        lat: accumulator.lat + lat,
        lng: accumulator.lng + lng,
      }),
      { lat: 0, lng: 0 }
    );

    return {
      lat: totals.lat / points.length,
      lng: totals.lng / points.length,
    };
  }

  private flattenCoordinates(coordinates: PolygonCoordinates | undefined): Array<[number, number]> {
    if (!coordinates) {
      return [];
    }

    const flattened: Array<[number, number]> = [];
    const stack: unknown[] = [...coordinates];

    while (stack.length > 0) {
      const current = stack.pop();
      if (!Array.isArray(current)) {
        continue;
      }

      if (
        current.length >= 2 &&
        typeof current[0] === 'number' &&
        typeof current[1] === 'number'
      ) {
        flattened.push([current[0], current[1]]);
        continue;
      }

      for (const item of current) {
        stack.push(item);
      }
    }

    return flattened;
  }
}

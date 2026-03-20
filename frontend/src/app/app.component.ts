import { Component } from '@angular/core';
import { WorldMapComponent } from './components/world-map/world-map.component';

@Component({
  selector: 'app-root',
  imports: [WorldMapComponent],
  template: `<app-world-map></app-world-map>`,
})
export class AppComponent {}

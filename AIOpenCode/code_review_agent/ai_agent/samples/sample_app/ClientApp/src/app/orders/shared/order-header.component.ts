import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-order-header',
  template: '<h3>{{title}}</h3>'
})
export class OrderHeaderComponent {
  @Input() title = '';
}

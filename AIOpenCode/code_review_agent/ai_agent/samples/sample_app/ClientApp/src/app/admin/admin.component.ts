import { Component } from '@angular/core';
import { OrderService } from '../orders/services/order.service';

@Component({
  selector: 'app-admin',
  template: '<h1>Admin</h1><div *ngIf="pendingCount > 50">Alert: heavy backlog</div>'
})
export class AdminComponent {
  pendingCount = 0;
  constructor(private orderService: OrderService) {}
}

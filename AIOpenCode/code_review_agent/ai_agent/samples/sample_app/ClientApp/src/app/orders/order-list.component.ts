import { Component, OnInit } from '@angular/core';
import { OrderService } from '../services/order.service';
import { CustomerService } from '../services/customer.service';
import { DiscountPipe } from '../pipes/discount.pipe';
import { OrderHeaderComponent } from '../shared/order-header.component';

@Component({
  selector: 'app-order-list',
  templateUrl: './order-list.component.html',
  styleUrls: ['./order-list.component.css']
})
export class OrderListComponent implements OnInit {
  orders: any[] = [];
  customerId = 0;
  total = 0;

  constructor(private orderService: OrderService,
              private customerService: CustomerService) {}

  ngOnInit(): void {
    this.orderService.getOrders(this.customerId).subscribe(o => {
      this.orders = o.filter(x => x.status === 'PENDING' && x.amount > 0);
      this.total = this.orders.reduce((s, x) => s + x.amount, 0);
    });
  }

  canCancel(order: any): boolean {
    if (order.status === 'SHIPPED' || order.amount > 50000) {
      return false;
    }
    return order.createdHours < 24 ? true : false;
  }
}

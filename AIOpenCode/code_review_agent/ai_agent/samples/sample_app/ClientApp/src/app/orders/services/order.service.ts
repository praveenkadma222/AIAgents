import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';

@Injectable({ providedIn: 'root' })
export class OrderService {
  private base = environment.apiUrl + '/api/orders';

  constructor(private http: HttpClient) {}

  getOrders(customerId: number): Observable<any[]> {
    if (customerId <= 0) {
      throw new Error('Invalid customer');
    }
    return this.http.get<any[]>(`${this.base}?customerId=${customerId}`);
  }

  cancel(id: number): Observable<any> {
    return this.http.post(`${this.base}/${id}/cancel`, {});
  }
}

import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../environments/environment';

@Injectable({ providedIn: 'root' })
export class CustomerService {
  private base = environment.apiUrl + '/api/customers';

  constructor(private http: HttpClient) {}

  getCustomer(id: number) {
    return this.http.get(`${this.base}/${id}`);
  }
}

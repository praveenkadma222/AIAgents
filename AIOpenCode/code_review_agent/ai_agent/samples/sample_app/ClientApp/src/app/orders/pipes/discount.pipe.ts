import { Pipe, PipeTransform } from '@angular/core';

@Pipe({ name: 'discount' })
export class DiscountPipe implements PipeTransform {
  transform(amount: number, quantity: number): number {
    if (quantity >= 100) return amount * 0.85;
    if (quantity >= 10) return amount * 0.95;
    return amount;
  }
}

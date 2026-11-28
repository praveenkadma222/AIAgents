# Angular (TypeScript) Summary - sample_app

- **Generated**: 2026-11-16 16:40:50 by code_review_agent
- **Scope**: frontend
- **Entities**: 8 | **Conditions**: 9

## Contents


### AppRoutingModule  `ClientApp/src/app/app-routing.module.ts`

*kind:* angular-module | *conditions:* 0

### AdminComponent  `ClientApp/src/app/admin/admin.component.ts`

*kind:* angular-component | *conditions:* 2

Conditions:

- line 6 **[ng-if]** pendingCount > 50
  - then: })
- line 1 **[ng-if]** pendingCount > 50

```mermaid
flowchart TD
    START([Start])
    C1{"ng-if: pendingCount &gt 50"}
    START -->|AdminComponent line 6| C1
    C2{"ng-if: pendingCount &gt 50"}
    C1 -->|AdminComponent line 1| C2
    END([End])
    C2 --> END
```

### AdminModule  `ClientApp/src/app/admin/admin.module.ts`

*kind:* angular-module | *conditions:* 0

### OrderListComponent  `ClientApp/src/app/orders/order-list.component.ts`

*kind:* angular-component | *conditions:* 4

Conditions:

- line 22 **[js-filter]** x => x.status === 'PENDING' && x.amount > 0
  - then: this.total = this.orders.reduce((s, x) => s + x.amount, 0);
- line 28 **[if]** order.status === 'SHIPPED' || order.amount > 50000
  - then: return false;
- line 4 **[ng-if]** total > 10000
  - then: <div *ngFor="let o of orders">
- line 7 **[ng-if]** canCancel(o)
  - then: </div>

```mermaid
flowchart TD
    START([Start])
    C1{"js-filter: x =&gt x.status === 'PENDING' && x.amount &gt 0"}
    START -->|OrderListComponent line 22| C1
    C2{"if: order.status === 'SHIPPED' || order.amount &gt 50000"}
    C1 -->|OrderListComponent line 28| C2
    C3{"ng-if: total &gt 10000"}
    C2 -->|OrderListComponent line 4| C3
    C4{"ng-if: canCancel(o)"}
    C3 -->|OrderListComponent line 7| C4
    END([End])
    C4 --> END
```

### DiscountPipe  `ClientApp/src/app/orders/pipes/discount.pipe.ts`

*kind:* angular-pipe | *conditions:* 2

Conditions:

- line 6 **[if]** quantity >= 100
  - then: if (quantity >= 10) return amount * 0.95;
- line 7 **[if]** quantity >= 10
  - then: return amount;

```mermaid
flowchart TD
    START([Start])
    C1{"if: quantity &gt = 100"}
    START -->|DiscountPipe line 6| C1
    C2{"if: quantity &gt = 10"}
    C1 -->|DiscountPipe line 7| C2
    END([End])
    C2 --> END
```

### CustomerService  `ClientApp/src/app/orders/services/customer.service.ts`

*kind:* angular-service | *conditions:* 0

### OrderService  `ClientApp/src/app/orders/services/order.service.ts`

*kind:* angular-service | *conditions:* 1

Conditions:

- line 13 **[if]** customerId <= 0
  - then: throw new Error('Invalid customer');

```mermaid
flowchart TD
    START([Start])
    C1{"if: customerId &lt = 0"}
    START -->|OrderService line 13| C1
    END([End])
    C1 --> END
```

### OrderHeaderComponent  `ClientApp/src/app/orders/shared/order-header.component.ts`

*kind:* angular-component | *conditions:* 0
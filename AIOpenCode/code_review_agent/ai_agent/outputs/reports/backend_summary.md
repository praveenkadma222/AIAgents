# .NET (ASP.NET Core / C#) Summary - sample_app

- **Generated**: 2026-11-16 16:40:50 by code_review_agent
- **Scope**: backend
- **Entities**: 5 | **Conditions**: 9

## Contents


### OrdersController  `Backend/Controllers/OrdersController.cs`

*kind:* cs-controller | *conditions:* 5

Conditions:

- line 21 **[if]** customerId <= 0
  - then: return BadRequest("Invalid customer id");
- line 25 **[if]** customer == null || !customer.IsActive
  - then: return NotFound();
- line 36 **[if]** order == null
  - then: if (order.Status == "SHIPPED" || order.Amount > 50000)
- line 38 **[if]** order.Status == "SHIPPED" || order.Amount > 50000
  - then: return BadRequest("Order cannot be cancelled");
- line 41 **[if]** order.CreatedHours >= 24
  - then: return BadRequest("Cancellation window expired");

```mermaid
flowchart TD
    START([Start])
    C1{"if: customerId &lt = 0"}
    START -->|OrdersController line 21| C1
    C2{"if: customer == null || !customer.IsActive"}
    C1 -->|OrdersController line 25| C2
    C3{"if: order == null"}
    C2 -->|OrdersController line 36| C3
    C4{"if: order.Status == 'SHIPPED' || order.Amount &gt 50000"}
    C3 -->|OrdersController line 38| C4
    C5{"if: order.CreatedHours &gt = 24"}
    C4 -->|OrdersController line 41| C5
    END([End])
    C5 --> END
```

### AppDbContext  `Backend/Data/AppDbContext.cs`

*kind:* cs-class | *conditions:* 0

### IOrderRepository  `Backend/Data/OrderRepository.cs`

*kind:* cs-interface | *conditions:* 1

Conditions:

- line 23 **[linq-where]** o => o.Amount > 0 && o.Amount < 1000000
  - then: public dynamic GetById(int id)

```mermaid
flowchart TD
    START([Start])
    C1{"linq-where: o =&gt o.Amount &gt 0 && o.Amount &lt 1000000"}
    START -->|IOrderRepository line 23| C1
    END([End])
    C1 --> END
```

### ICustomerRepository  `Backend/Repositories/Interfaces.cs`

*kind:* cs-interface | *conditions:* 0

### IOrderService  `Backend/Services/OrderService.cs`

*kind:* cs-interface | *conditions:* 3

Conditions:

- line 29 **[if]** o.CustomerId == customerId && o.Status == "PENDING"
  - then: var finalAmount = o.Amount;
- line 32 **[if]** o.Quantity >= 100
  - then: finalAmount = o.Amount * 0.85m;
- line 34 **[if]** o.Quantity >= 10
  - then: finalAmount = o.Amount * 0.95m;

```mermaid
flowchart TD
    START([Start])
    C1{"if: o.CustomerId == customerId && o.Status == 'PENDING'"}
    START -->|IOrderService line 29| C1
    C2{"if: o.Quantity &gt = 100"}
    C1 -->|IOrderService line 32| C2
    C3{"if: o.Quantity &gt = 10"}
    C2 -->|IOrderService line 34| C3
    END([End])
    C3 --> END
```
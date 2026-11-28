# Code Review Report - DiscountPipe

- **Target**: DiscountPipe [angular-pipe]  (ClientApp/src/app/orders/pipes/discount.pipe.ts) - resolved via name
- **Generated**: 2026-11-16 15:43:13 by code_review_agent (.NET + Angular)

## Dependency tree (text format)

```text
DiscountPipe  (angular-pipe)
```

## Business logic conditions (plain text)

```text
BUSINESS LOGIC CONDITIONS (plain text)
============================================================

ClientApp/src/app/orders/pipes/discount.pipe.ts  [DiscountPipe / angular-pipe]
------------------------------------------------------------
  line 6     [if]      quantity >= 100
           then -> if (quantity >= 10) return amount * 0.95;
  line 7     [if]      quantity >= 10
           then -> return amount;
```

## Business logic graph (Mermaid)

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

## Dependency graph (Graphviz DOT)

```dot
digraph dependencies {
    rankdir=LR;
    node [shape=box, style="rounded,filled", fillcolor="#E8F0FE"];
}
```

## Dependency diagram (PlantUML)

```plantuml
@startuml
left to right direction
skinparam linetype ortho
@enduml
```
# Team conventions (fill in once)

## Naming
- Measures: business words, Title Case, no prefixes: `Net Revenue`, `Orders YTD`.
- Hidden helper measures: start with `_`, put in display folder `_Helpers`.
- Columns shown to users: business names; technical keys hidden (`isHidden`).
- Tables: `Fact Sales`, `Dim Customer` ({or your convention}).

## DAX
- Use `DIVIDE(a, b)` instead of `a / b`.
- Use variables (`VAR … RETURN`) for anything used twice.
- Reference measures as `[Measure]`, columns as `Table[Column]`.
- Time intelligence only against the marked date table `{Dim Date}`.
- Every measure gets `formatString` and a `///` description line above it.

## Descriptions (TMDL)
```
	/// Invoiced amount excl. VAT and cancelled orders, in CHF.
	measure 'Net Revenue' = SUM('Fact Sales'[NetAmountCHF])
		formatString: #,0
```

## Source views
- Model tables load from views in schema `{rpt}` only, never from base tables.
- Column names in views match model `sourceColumn` exactly.

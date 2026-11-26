# Null handling: matching `ValidateSchema`

Read in stage 2 (evidence) and stage 5 (optional audit). Verified 2026-11-07 against `connex-sdk-node-v4` 4.3.61, `connex-aws-node-v4` `dynamo/update-item.js` and `dynamo/database.js`, and Zod 4.4.3.

## 1. Find the flag (stage 2)

Read each handler's `ValidateSchema(request, '<id>', options)` call in the slice.

| Call | What it means | Request schema |
| --- | --- | --- |
| No options, or `{ skipNullCheck: true }` (`options` of `null` also defaults to true) | `null` on an optional property is tolerated | `.nullish()` on every optional field. Required fields stay required |
| `{ skipNullCheck: false }` (today only `cds-batch` equipment) | `null` on any typed property is rejected | `.optional()`. Add `.nullable()` only where the JSON schema declares `null` |

An explicit `true` is the default spelled out, so it isn't a signal. About 426 non-test source files do it. cds-pricing never sets the option.

## 2. How the default works

- `ValidateSchema` validates the original object. Only if that fails does it collect the TYPE errors whose value is exactly `null`, remove those properties (and any parent object left empty) from a clone, and validate the clone.
- It returns `true` or throws. **The handler receives the original object with its `null`s intact**, never the clone.
- A `null` on an optional property passes, including an enum property. A `null` on a required property fails as REQUIRED. Any other error (for example an extra property) still rejects.
- Two differences from Zod. Decided: **adopt Zod's behaviour for both.** Write no handling code and no stage 0 test that pins the old behaviour, because both are bugs. In a brownfield slice, list them in "Deferred to runtime" as expected behaviour changes, so reviewers aren't surprised when parsing is switched on. A greenfield slice has no legacy callers, so there is nothing to record.
  - A PATCH `payload` containing only `null`s is rejected with `instance requires property "payload"`, because the emptied payload object is removed. This makes clearing a single field impossible unless the caller also sends a real value. Zod accepts it.
  - A `null` array element (`customerRefs: [null]`) is accepted and written. `z.array(z.string())` rejects it, which is correct: in pricing, `updateCustomersWithPricingTier` passes each element to `Customer.getCustomer`, which null-guards the ref, and the handler has already saved the tier by then, so `[null]` would save and then fail partway. A stored record that already holds a `null` element would fail a strict stored-schema parse, and shadow parsing will show that.
- Shadow parsing must run **before** `ValidateSchema` (or log in its catch) and log both outcomes. A request that `ValidateSchema` rejects, such as the only-`null`s PATCH, never reaches a shadow parse placed after it.

## 3. Where `null` ends up in stored data

The DAO client sets `convertEmptyValues: true` and `removeUndefinedValues: true`. Empty strings are stored as `NULL`, and keys whose value is `undefined` are dropped. So an optional string can read back as `null` even if nobody sent `null`. Stored and read schemas are `.nullish()`. Greenfield coerces them to `undefined` where a parse exists; brownfield leaves them nullable (S137).

## 4. Update (PATCH) request schemas (greenfield)

The pricing update handlers spread the payload over the stored record and put the whole item. So on an update:

| Payload | Result |
| --- | --- |
| Key absent | Stored value unchanged |
| `null` | `NULL` is stored (the field is cleared) |
| Key present with `undefined` | The spread overwrites the stored value, and the DAO drops the attribute (the field is removed) |

The last row is why a field-level `null` to `undefined` transform is not a no-op: Zod keeps the key, with an `undefined` value, when the input was `null`.

Decide each optional field in stage 2, record it in the slice note's "Optional fields" table (column "Clear via null?"), and have the user confirm it in the stage 2 batch.

- **Clearable.** The caller must be able to return the field to "not set", and no valid value of its type means that. Typical cases are optional free text, refs, dates and numbers.
  - Write `.nullish()` with **no transform**, so the handler receives `null` and writes it.
  - Put a comment above it: `// Send null to unset.`
  - The type is `T | null | undefined`.
- **Not clearable.** Required on create, enums and booleans with a default, and arrays (send `[]`).
  - Write `coerceToUndefined(schema)` from `zod-contracts/_common`, for example `name: coerceToUndefined(z.string())`. A `null` is accepted and treated as "no change". The helper is a plain function, not a chained Zod method: Zod has no documented way to add one. Its input type is `T | null | undefined`, its output type is `T | undefined`, and the key is optional on both sides.
  - The key stays present as `undefined`, so the handler merges with `{ ...existing, ...omitBy(payload, isUndefined) }`. A plain spread would remove the stored value.

The `// Send null to unset.` comment is the only mechanism. Decided: no `.meta()` or description for it, in keeping with the "no `.meta()` on shared schemas" rule.

## 5. Brownfield typing

Nothing parses in brownfield, so nothing coerces: handlers still receive `null` on optional fields. Describe null as it is:

- Write `.nullish()` with no transform. Don't use `coerceToUndefined` in a brownfield schema.
- Type the handler's request payload with `z.infer` of the request schema. With no transform, input and output are the same (`T | null | undefined`), so `z.input` is not needed.
- Don't change runtime code to strip or coerce null (no `omitBy(payload, isNil)`, no `?? undefined`). If a type error shows null flowing further, for example a PATCH spread that stores it, widen the downstream stored or read type to `.nullish()`.
- Record each coercion and each "clear vs no change" decision in "Deferred to runtime". When parsing is switched on for that handler, apply section 4, switch the annotation to `z.output`, and narrow the downstream types again.

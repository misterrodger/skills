---
name: zod-migration
description: Gated, progressively-loaded workflow for migrating a slice of the Command Alkon vanilla-JS Lambda estate to Zod-first type safety. Shared Zod 4 contracts go in connex-utils-node-v4 zod-contracts, then specific types in connex-dao-node-v4 .d.ts, then JSDoc and checkJs in -service, -exp (BFF and frontend), bm-yard, company-admin and setup-service. Each slice runs in greenfield mode (strict schemas parsed at runtime, OpenAPI on createDocument) or brownfield mode (the same strict schemas and types, applied as types only). Includes a type-rigor pass (optional/nullable audit, vague-type scan, upstream-first fixes), test data consolidation and a Zod-first OpenAPI createDocument swap. Use when the user asks to migrate, type, or Zod-ify a resource, endpoint, domain or slice, to move schemas or types into zod-contracts, to make DAO types specific, or to replace JSON Schema/Swagger/API.ValidateSchema with Zod.
---

# Zod migration

Move one slice of the estate to Zod-first types, so that `connex-utils-node-v4/src/zod-contracts/<domain>` is the single source of truth. Types flow from there into `connex-dao-node-v4` and the application repos. Behaviour does not change unless a correction is chosen on purpose.

## How to use this skill

Work through the stages in order. **Before starting a stage, read its reference file. Don't read ahead.** Each stage ends with a gate. Don't start the next stage until every gate line is true, and stop where a gate says to ask the user.

At the start, read [references/checklist-process.md](references/checklist-process.md) "Always", and [references/stack-map.md](references/stack-map.md).

| Stage | Read | Gate summary |
| --- | --- | --- |
| 0. Safety net | [00-safety-net.md](references/00-safety-net.md) | Route/API characterization tests are green before any schema edit |
| 1. Scope | [01-scope.md](references/01-scope.md) | **The user confirms the slice and its mode** |
| 2. Contract plan | [02-contract-plan.md](references/02-contract-plan.md) | **The user confirms the plan, any non-strict schema, and the home for each constant** |
| 3. Implement and propagate | [03-implement-and-propagate.md](references/03-implement-and-propagate.md) | Contracts are built and copied into `-dao` and every app repo, and `tsconfig` `include` is updated |
| 4. Iterate | [04-iteration.md](references/04-iteration.md) | `type-check` and tests are green in every repo in the slice |
| 5. Type rigor | [05-type-rigor.md](references/05-type-rigor.md) | Every optional/nullable field is justified, no unapproved refinements, every vague type is resolved upstream, agreed locally, or commented |
| 6. Self-review | [06-self-review.md](references/06-self-review.md) | Every line of the schemas checklist is checked, and findings are fixed, asked about, or logged |
| 7. Tests and test data | [07-tests-and-test-data.md](references/07-tests-and-test-data.md) | Fixtures are consolidated, the tests checklist is checked, and the suites are green |
| 8. OpenAPI (greenfield only) | [08-openapi.md](references/08-openapi.md) | Brownfield: the swap is logged as a follow-up. Greenfield: baseline taken, drift test green, Zod `createDocument` in place, `ValidateSchema` and `register.js` retired for the slice |

```mermaid
flowchart TD
  s0["0 Safety net"] --> s1["1 Scope and mode: confirm"]
  s1 --> s2["2 Contract plan: confirm"]
  s2 --> s3["3 Implement and propagate"]
  s3 --> s4["4 Iterate"]
  s4 --> s5["5 Type rigor"]
  s5 --> s6["6 Self-review"]
  s6 --> s7["7 Tests and test data"]
  s7 -->|greenfield| s8["8 OpenAPI"]
  s7 -->|brownfield| deferred["Log runtime parse and OpenAPI as follow-ups"]
  s5 -->|"upstream fixes"| s3
  s6 -->|"findings"| s3
  s7 -->|"schema gaps"| s3
  s8 -->|"parity gaps"| s3
```

Stages 5 to 8 can loop back to stage 3. A fixture or OpenAPI field that doesn't fit the contract **may** mean the schema is wrong. Decide which side is wrong before changing either. Each loop goes back through propagation and stage 4.

## Migration mode

Every slice has one mode. Propose it in stage 1 from the release-status evidence, and the user confirms it with the scope.

- **Greenfield.** Code in active development, unreleased or with very few users. Run the full procedure: strict schemas and types, a runtime `parse` at every boundary in the slice (handlers, BFF, DAO reads), and stage 8 swaps OpenAPI to Zod `createDocument` and retires `ValidateSchema` and `register.js`.
- **Brownfield.** Code widely in production. Do everything the same way (contracts, strict schemas, DAO `.d.ts`, JSDoc and checkJs, type rigor, self-review, tests), but apply the types only. Add no runtime `parse` or `safeParse`, leave `ValidateSchema` and the JSON schemas in place, and skip stage 8. Record each parse point, transform, loose candidate and the OpenAPI swap in the slice note's "Deferred to runtime" table. Runtime parsing comes later, once core services are well typed and deploy with aligned `-utils` and `-dao` versions (see `~/Github/planning/zod-fullstack-type-safety/LEGACY-MIGRATION-APPROACHES.md`).

## Rules that hold at every stage

- **Strict by default.** Every Zod schema is strict and applied consistently. **Ask the user before writing anything else**: loose, open `z.object`, an optional kept for compatibility, or mirroring an open legacy setting. If the user approves, the schema gets a code comment saying why and what the end state is, and a row in the slice note's strictness ledger. A loose read schema (loose at runtime, closed type) is only for core canonical objects that other services write and many services read, such as ticket, project, product, location and vehicle. Everything else stays strict.
- **Contracts first.** Define or change a schema in `zod-contracts` first, then let it flow downstream. Before writing a type in an app repo, check whether a schema already exists to extend. Compose only with `.extend`: no schema `.pick`/`.omit`/`.partial`, and no `Pick`, `Omit` or `Partial` downstream. The one sanctioned `Partial` is a test builder's `overrides` parameter.
- **Optional is a claim.** Every optional field needs evidence. Co-varying optionals are a union. Keep cross-field logic in application code, not in `.refine` or `.superRefine`.
- **Null as it is in brownfield, undefined in greenfield application code.** Request schemas follow the `skipNullCheck` flag on the handler's `ValidateSchema` call ([references/null-handling.md](references/null-handling.md)): by default `null` on an optional field is accepted, so those fields are `.nullish()`. Stored and read schemas are `.nullish()` where the DB can hold `null`. Brownfield describes null as it is: `.nullish()` with no transform, types from `z.infer`, and no runtime change to strip or coerce null. Greenfield coerces null to `undefined` at the parse boundary with `coerceToUndefined` from `zod-contracts/_common`, so application code sees `undefined` only. The greenfield exception is an update (PATCH) field the caller must be able to clear: it keeps `null` with no transform, and a comment says to send `null` to unset. No `?? null` in either mode.
- **Look for transforms.** Larger application-side transforms (projecting records up or down, reshaping, formatting) are candidates to move into the contract as `.transform`, with `z.input` and `z.output` types. Suggest them, and record them in the slice note.
- **Watch for constants.** When an enum, status list or magic string is used by more than one repo, recommend a home and ask before moving it. Greenfield constants go in `zod-contracts/<domain>`. Legacy constants go in `connex-utils-node-v4/src/constants` when the risk warrants it.
- **Metadata.** Shared schemas carry no `.meta()`. The exception is `.meta({ deprecated: true })` on deprecated properties.
- **Fix at source.** Fix type errors in the contract, `-dao` or SDK first. A new runtime guard is a last resort, and every one is reported to the user.
- **No commits, pushes, publishes, or version bumps** unless the user asks. Propagate by copying `dist` only. If the user stops or redirects work, stash rather than revert.
- **Run, don't simulate.** Report real command output and before/after error counts, and list the real bugs the typing found.

## Slice note

Every slice keeps one working note, created in stage 1 from [references/slice-note-template.md](references/slice-note-template.md). It records the confirmed scope and mode, preserved and corrected behaviour, the strictness ledger, the optional-fields and vague-types tables from stage 5, constants and transform candidates, guards added, findings from each loop, what is deferred to runtime (brownfield), and what is still legacy. Re-read it at the start of every stage. A later slice that touches the same objects reads the earlier note's ledger first.

## Background

Architecture decisions: `~/Github/planning/zod-fullstack-type-safety/ARCHITECTURE.md`. Legacy-code method: `~/Github/planning/zod-fullstack-type-safety/LEGACY-CODE-SAFETY.md`. Broader brownfield approaches: `~/Github/planning/zod-fullstack-type-safety/LEGACY-MIGRATION-APPROACHES.md`. Worked example: `~/Github/planning/zod-fullstack-type-safety/SCALE-6317-canonical-contracts.md`. The checklists in `references/` were compiled from past review feedback. The verbatim quotes and sources are in `~/Github/planning/zod-migration-skill/`.

Related skills: `jsdoc` (JSDoc and `checkJs` rules), `typescript-type-safety` (style inside `zod-contracts`), `test-code-quality`.

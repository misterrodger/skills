@cai/cds-resource-scheduler - Technical summary



John Rodger

5 min

Listen

11

Add a reaction
 

## What it is

@cai/cds-resource-scheduler is a React library that we publish on JFrog. The version at this time is approximately 0.5.x (beta). The library gives drag-and-drop delivery scheduling on a timeline. The timeline shows vehicles first.

The library shows vehicles on the Y-axis and time on the X-axis. Each delivery journey has one or more stops. The library shows each journey as a block in its correct position.

The library is a generic resource scheduler. It is a custom React build that uses dnd-kit (a drag-and-drop library). It is not an AG Grid table, Bryntum, Planby, or a different Gantt chart with dependencies. We examined these alternatives in a short investigation and did not use them.

We made the library for heavy-materials logistics. At this time, it is for mortar. Configurable constraints and validation rules let us add other materials and domains.

The timeline UI is simple on purpose. The domain owns the state, the actions, and the validation. The domain is mortar at this time, and can be concrete, aggregate, block product, or other materials in the future. In the future, we can also add other patterns, for example dependencies between rows.

The structure of the timeline is as follows:

- Each row is a vehicle.
- Each journey block has a LOAD leg, a DELIVER leg (one or more stops), and a RETURN leg. Each leg shows its geolocation and its timings. The block also shows warning and error feedback from the constraints.
- The timeline shows vehicle and driver information and hints for advice only. You cannot change them in this view. You can change the sequence of the vehicles.

 

## Problem framing

| Choice | Rationale |
| --- | --- |
| Vehicle-first, not driver-first | Planning is about routes and capacity. Driver assignment is secondary, and is separate from the legacy Driver Management (DM). |
| Journey as a main data object | A journey is a route with many stops, and the stops persist. A journey is not a derived view of loads. |
| Client-side until publish | The planner can try changes freely. The backend receives events only when the planner publishes. |
| Custom build + dnd-kit | A custom build gives us control of the domain and has no cost. In a short investigation, we compared it with AG Grid, Planby, and Bryntum. |

## Architecture

The library has three layers. Each layer depends only on the layer below it. The UI depends on the scheduling state, and the scheduling state depends on the domain. The domain has no React imports.

```text
domain/           Types, pure validation (validatePlacement, validateMerge),
                  constraint evaluation, material-specific defaults
scheduling/       React UI, reducer, hooks, dnd-kit wiring
  state/          scheduleReducer
  timeline/       TimeAxis, JourneyBlock, time/placement mapping
  vehicle-row/    Swimlanes + drop targets
  side-panel/     Unscheduled / excluded order bins
  journey-detail/ Detailed journey view, stop reorder DnD, coordinates Map (WIP)
  feedback/       Pending changes, save/publish, constraint toasts/dialogues
i18n/             messageIds + 15 locale bundles (react-intl peer)
```
 

## How it works

### Layers

- `domain/` has pure TypeScript: the data types and the validation.
- `scheduling/` has the React code: the reducer and the UI.

### State

An immutable `ScheduleState` reducer holds the state:

- The state has the vehicles with their journeys and stops, the unscheduled orders, the excluded orders, `timeRange`, `timezoneId`, and other values.
- The library sends all actions through one reducer. The reducer can undo and redo actions. Examples of actions are assign, move, merge journeys, split journeys, and reorder stops.
- After each action, the business logic in `validatePlacement` and `validateMerge` examines the action. If the action is correct, the reducer updates the state.
- If the action breaks a warning or error constraint, the library shows feedback to the user. Examples are ‘truck capacity exceeded’ and ‘time constraint exceeded’.
- The constraints are about leg timings, geolocation, vehicle capacity, product type, and other conditions.

### UI composition

- `SchedulingProvider` contains dnd-kit, the reducer, the drag routing (timeline and journey detail), and the overlays.
- The `<SchedulingBoard />` component gives a monolith layout. It has the provider and a default layout with two tabs (Timeline and Journeys).
- We use `<SchedulingBoard />` for local development, and DM uses it at this time.
- The library also gives headless components. We can use them if we want a different layout.

### Integration

- The host gives props to the library (`initialState`, `constraints`, `quantityUnit`).
- The library gives callbacks to the host (`onSave`, `onPublish`).
- The host owns the API calls and the persistence.
- The library holds the schedule state on the client until the user saves or publishes.

### Dependencies

- Peer dependencies: React, MUI, Emotion, react-intl.
- Runtime dependencies: only @dnd-kit/core and uuid.

## Public API

The library has one entry file (`src/index.ts`) with explicit named exports.

You can use the library in two ways:

- “Black-box monolith”: Use the default layout with one line of code: `<SchedulingBoard />`.
- Custom or headless: Put the provider wrapper high in the component tree. Then, put the components in the positions that you want. The components use the hooks to read and change the state.

The domain types and `SchedulerConstraints` are part of the contract. At this time, the contract has only mortar, but we can add concrete and other materials.

### Data contract (work in progress)

`ScheduleState` holds these values:

- `date`, `timezoneId`, `timeRange`, and `vehicles[]`. Each vehicle has `journeys[]`, an optional driver, and a depot if the vehicle has an assignment.
- `unscheduledOrders[]` and `excludedOrders[]` (with reason codes). These values come from the grouping API.

Each journey has these values:

- One `vehicleRef` and one `productType`. In the MVP, a journey has only one product type.
- An ordered list of stops. Each stop has a planned arrival and departure, `totalCapacityUsed` / `maxCapacity`, and `constraintStatus`. The `constraintStatus` value is about time limits and capacity limits.

The constraints are configurable. At this time, they use the mortar defaults. The constraints include:

- The maximum time and the warning time from batch to discharge, in minutes.
- The capacity warning ratio.

The validators operate during each drag-and-drop, before the reducer changes the state. The UI shows each problem that the validators find.

Example:

```tsx
<SchedulingBoard
  initialState={scheduleFromApi}
  constraints={optionalOtherConstraints}
  quantityUnit="m³"  // defaults to m³
  onSave={(state) => persistDraft(state)}
  onPublish={(state) => emitScheduleOrderEvents(state)}
/>
```
 

## Other engineering notes

- Output in two formats: The library gives ESM and CJS output with no configuration. It also gives `.d.ts` files.
- Code style: The code is functional-first and has strict quality and type checks. The reducer is the only part of the code that changes state.
- Tests: There are approximately 250 tests at this time. The tests are fast and they find important problems. Vitest unit tests (Node, no DOM) examine the pure logic. Storybook play tests and Playwright examine all the behavior in the UI.
- Developer experience: There is a full Storybook setup, a local development and demo sandbox, and strict TypeScript.
- I18n and the company theme and style integration are complete.
- The domain glossary in the README gives the terms.
- The map and the journey leg timings are for demonstration only. They are not ready for production. An algorithm in the code gives only a rough, relative estimate. The team will add the correct map in a short time.

We showed this library to Mason, Jeff, and Justin on May 8th. In general, they accepted the approach. They gave some feedback, and we included it:

- Use the generic term ‘vehicles’, not ‘trucks’.
- TypeScript is satisfactory for a library or SDK.
- Add a CODEOWNERS file (not done at this time).
- Make sure that the library has good automated test coverage.

## Work that is not complete

At this time, the library receives an optimised set of orders (a proposed delivery schedule) from the grouper API as `initialState`. The planner can change the schedule, and must save or publish the Journey object. The library must also do these tasks:

- Get the saved Journey object and the grouper API response again. The response can change (new or canceled orders), and the library must resolve the differences.
- Show driver and assignment information (read-only). The tooltip shows vehicle information and hints at this time.
- Add the correct map and map tiles, and the correct journey leg timings (for example, Google Maps, DeckGL integration, and AWS Location calls).
- Add other filters that are necessary for DM integration (for example, many locations).
- Translate the text of the validation warnings and errors and the toasts.
- Add data-testid attributes and E2E tests. The team must first agree where these go in the application.
- Add a CODEOWNERS file.

## Worth aligning on

- The resource axis: vehicles or crews.
- The server model: drafts or live data.
- The data model: journeys and stops, or loads, or flat tasks.
- The kit: headless components or a monolith.
- The time when the constraints operate, and if the constraints give errors or only warnings.
- The timeline and drag-and-drop: third-party or custom.
- Other effects that are not in the scope of this library, for example batch tickets and driver notifications.

 

 

image-20260521-112407.png
 

image-20260521-112427.png
 

 

image-20260521-112459.png
 

image-20260521-112530.png
 

(The map is not available at this time. This image is a placeholder.)

image-20260521-112607.png

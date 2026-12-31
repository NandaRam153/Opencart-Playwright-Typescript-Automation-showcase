# OpenCart Playwright TypeScript Automation

End-to-end, integration, API and hybrid test automation for the OpenCart demo storefront, built with
**Playwright** and **TypeScript**. Feature modules are split into presentation / state / services
layers, and ESLint enforces the boundaries between them.

> **Scope note for this showcase copy.** The system under test is the public OpenCart demo store at
> `https://awesomeqa.com/ui/` — a third-party site, not part of this repository. The suite needs
> outbound HTTPS to that host. `.github/workflows/` is not included here: the CI pipeline needs
> repository secrets and a token scope this copy does not carry. Everything else runs locally.

---

## What the code actually does

Six feature modules under `src/features/`, each split into three layers:

| Feature | Layers present | Responsibility |
|---|---|---|
| `catalog` | presentation, state, services | Product data, search, category listings |
| `cart` | presentation, state, services | Cart page, add-to-cart, network mocks |
| `auth` | presentation, state | Login/logout forms, credential resolution |
| `checkout` | presentation, state | Billing details, checkout flow |
| `home` | presentation, state | Header, ribbon menu, footer content |
| `wishlist` | presentation, state | Wishlist page and add-to-wishlist |

Layer rules, enforced by `eslint.config.mjs`:

| Layer | May import from |
|---|---|
| **presentation** | Same feature `state` only |
| **state** | `shared` routes/types, pw-core models |
| **services** | `shared`, same feature `state` |
| **tests** | Feature barrels (state/services) and fixtures — never presentation classes |

Features stay independent. Tests compose flows through fixtures and barrel exports, not
cross-feature internal imports.

### Test layers

`playwright.config.ts` sets `testDir: './src/tests'` and ignores `seed.spec.ts` and
`*.unit.test.ts`.

| Layer | Folder | Files | Fixture | Purpose |
|---|---|---|---|---|
| Functional | `src/tests/functional/` | 2 | `POMFixture` | UI smoke and page audits |
| Integration | `src/tests/integration/` | 5 | `POMFixture` | Cross-component flows |
| E2E | `src/tests/e2e/` | 3 | `POMFixture` | Full user journeys |
| API | `src/tests/api/` | 2 | `ApiFixture` | Pure HTTP route checks |
| Hybrid | `src/tests/hybrid/` | 3 | `POMFixture` | API setup + UI verification |

**Measured with `npx playwright test --list`: 77 test cases in 16 files** — 25 tests in each of the
`chromium`, `firefox` and `webkit` projects, plus 1 `setup` and 1 `chromium-storage-state-demo`.

Two files carry no runnable test: `functional/googleCheck.spec.ts` is a `test.skip` placeholder, and
`seed.spec.ts` is the generator scaffold, excluded by `testIgnore`.

### Shared library

`packages/pw-core/` is an npm workspace package (`@opencart-auto/pw-core`) built on `postinstall`:

- `BasePage`, `BaseComponent` — page object foundations
- `SoftAssertions` — collect multiple failures in audit/smoke checks
- `HardAssertions` — flow steps and post-action verification
- `Wait` — safe clicks and load-state synchronization
- `IProduct`, `IBillingDetails` — shared models

`packages/pw-core/dist/` is gitignored and built locally or in CI, never committed.

### Fixtures

`src/fixtures/` injects page objects and services into tests:

| File | Provides |
|---|---|
| `POMFixture.ts` | UI page objects, `sessionCartService`, `wishlistCredentials` |
| `ApiFixture.ts` | `cartService`, `catalogService` (HTTP) |
| `fixtureHelpers.ts` | `pageObject` / `service` fixture factories |
| `wishlistCredentials.ts` | Credential resolution with local skip |
| `authStorageState.ts` | Path to gitignored `storageState` JSON (ADR-008) |
| `networkMockHelpers.ts` | Route interception helpers (ADR-009) |

Hybrid tests use `sessionCartService` from `POMFixture` rather than a standalone `request`, so cart
and session cookies stay in sync with the browser.

---

## Running it

Requires Node.js 18+ and npm. Playwright **1.61.1** is installed by `npm ci`.

```bash
npm install                      # also builds pw-core via postinstall
npx playwright install chromium  # browsers
cp .env.example .env             # then edit BASE_URL / credentials
```

| Command | Description |
|---|---|
| `npm test` | All Playwright tests, headless (builds pw-core via `pretest`) |
| `npm run test:unit` | Vitest extras in `src/unit/` — no browser |
| `npm run test:headed` | Visible browser |
| `npm run test:debug` | Playwright debug mode |
| `npm run report` | Open the HTML report |
| `npm run verify:static` | Build + typecheck + lint + format check + unit tests |
| `npm run verify:sut` | HEAD check against `BASE_URL` |
| `npm run verify:api` | API tests only |
| `npm run verify:smoke` | `@smoke` tagged tests |
| `npm run verify:wishlist` | `@wishlist` E2E (needs credentials) |
| `npm run verify` | static + sut + api + smoke |
| `npm run verify:full` | static + sut + full suite |

Single file, single test, or debug:

```bash
npx playwright test src/tests/functional/HomePageFunctionalityCheck.spec.ts
npx playwright test -g "Order creation test"
npx playwright test src/tests/e2e/WishListFlow.spec.ts --debug
```

### Docker

```bash
npm run test:docker          # build image, run full suite
npm run test:docker:api      # API tests only
npm run test:docker:hybrid   # hybrid tests only
npm run test:docker:debug    # shell into the container
npm run test:docker:compose  # via Docker Compose, mounts reports
```

`CI=true` is set in the image and Compose file, which enables `retries: 2` and `workers: 1`.
Reports land in `playwright-report/` and `test-results/`.

### Configuration

`playwright.config.ts` reads `.env` from the project root and only sets keys not already in
`process.env`.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `BASE_URL` | No | `https://awesomeqa.com/ui/` | Store root |
| `TEST_USER_EMAIL` | Wishlist E2E | — | Registered demo-store user |
| `TEST_USER_PASSWORD` | Wishlist E2E | — | Password for that user |

The wishlist E2E **skips locally** when credentials are missing or still set to the
`.env.example` placeholders. No credentials are committed; `.env` is gitignored and
`.env.example` carries placeholders only.

### Browser projects

`chromium`, `firefox` and `webkit` each run the full suite with `headless: true`,
`screenshot: 'only-on-failure'`, `trace: 'retain-on-first-failure'` and a 5s action timeout.
A separate `setup` project writes `storageState`, and `chromium-storage-state-demo` consumes it —
both are kept out of the multi-browser projects via `testIgnore`.

---

## Conventions

**Assertions.** Soft assertions for audit and smoke checks that should report several failures at
once; hard assertions for flow steps and post-action verification. Use `Wait` from
`@opencart-auto/pw-core` for clicks and load-state sync.

**Locators.** Prefer role- and label-based locators (`getByRole`, `getByPlaceholder`, `getByTitle`).
Scope to containers (`#search` form, product card, table row) rather than page-wide CSS. OpenCart
icon buttons expose `data-original-title`, so use scoped selectors such as
`button[data-original-title="Add to Wish List"]` inside the product card.

**Test data.** Catalog and search terms live in `src/features/catalog/state/products.ts`. Each
`IProduct` carries `name`, `category`, `searchTerm` and `productId`; `getSearchTerm()`,
`requireProductId()` and `requireCategory()` fail fast when catalog data is incomplete.

**Routes.** `src/shared/services/routes/openCartRoutes.ts` holds `home`, `search`, `cart`,
`cartAdd`, `checkout`, `login`, `logout` and `wishlist`. `CatalogService` and `CartService` wrap the
HTTP calls and expose `assertProductInHtml`, `assertNoSearchResults` and `assertCartAddRejected`.

---

## Layout

```text
src/
  features/          catalog, cart, auth, checkout, home, wishlist
                     each: presentation · state · services
  shared/            routes and HTTP types
  fixtures/          POMFixture, ApiFixture, helpers, credentials, storageState
  tests/             functional · integration · e2e · api · hybrid
  unit/              Vitest extras (auth, catalog)
  testHelpers/
packages/pw-core/    BasePage, BaseComponent, assertions, Wait, models
docs/                ARCHITECTURE, QUALITY-GATES, VERIFICATION, CONTRIBUTING
docs/adr/            10 ADRs + index
specs/test.plan.md   Test scenarios
scripts/             sut-health-check.mjs, verify-wishlist-credentials.sh
.husky/              pre-commit (lint-staged), pre-push (verify:static)
```

---

## Documentation

| Document | Path |
|---|---|
| Architecture, diagrams, feature map | `docs/ARCHITECTURE.md` |
| CI jobs, tags, Husky hooks | `docs/QUALITY-GATES.md` |
| Pre-PR verification checklist | `docs/VERIFICATION.md` |
| Fork/PR workflow, layer rules | `docs/CONTRIBUTING.md` |
| ADR index (10 ADRs) | `docs/adr/README.md` |
| Test plan | `specs/test.plan.md` |
| Seed → generator → POM refactor | `docs/test-generation-from-seed.md` |

## License

ISC — see `package.json`.

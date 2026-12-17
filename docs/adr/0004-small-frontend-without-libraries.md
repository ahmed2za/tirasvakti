# 4. The web app uses React and little else

Status: accepted

## Context

The web app has six screens: booking, the cancel page, the KVKK notice, the owner's login, day book and settings. Every library added is one more thing to update and to explain.

## Decision

Data loading is a small `useLoad` hook around `fetch` that drops answers to requests that are no longer current. The booking flow is a pure reducer with its own tests. Translations are two files, `tr.ts` and `en.ts`, typed so a missing key fails the build. The router is about forty lines over the History API. Dates and times go through `Intl` with `timeZone: "Europe/Istanbul"`.

TanStack Query, i18next, React Router and a date library were all considered and left out: each would replace a few dozen lines that are already tested.

## Consequences

The runtime dependencies are React and the two font packages. The cost is that features those libraries give for free, such as caching between screens or plural rules, have to be written when they are needed. So far they have not been.

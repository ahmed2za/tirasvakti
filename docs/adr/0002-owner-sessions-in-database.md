# 2. Owner sessions live in the database

Status: accepted

## Context

The shop has one owner and one api process. The owner needs to stay signed in for a working week and to be able to sign out for real, for example on a shared computer.

## Decision

A login creates a random 32-byte token. The browser gets it in an HttpOnly, SameSite=Strict cookie, and the database stores its SHA-256 hash with an expiry 7 days later. Each admin request looks the hash up. Signing out deletes the row.

JWT was turned down. A JWT stays valid until it expires, so signing out would need a deny list, which is a session table again. Its main benefit, checking a token without the database, does not matter with one server that talks to the database on every request anyway.

## Consequences

Signing out and expiry take effect at once. Every admin request costs one indexed lookup, which is nothing at this size. A stolen database copy does not give working tokens, only hashes.

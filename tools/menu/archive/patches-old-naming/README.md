# Patches under the old `<city>-patch-<hash>.json` naming

These are the patch files that arrived between 2026-12-26 and 2026-12-28 for the
cities whose resolver output reused one filename pattern across two passes. The
later listing pass overwrote the earlier search-query patch on disk for each of
pune, jaipur, mumbai, kolkata, bengaluru, chennai, delhi, noida, dubai,
faridabad, gurgaon and thane, so a file here is a subset of what was actually
sent and applied, not the whole of it.

They are kept because the applied commits are the record of the rows, but these
files are the record of what the pass handed over. They are not a source to
apply from: every one of them has already been applied, and re-applying any of
them would write the same rows again against a file that has moved on.

From 2026-12-29 the resolver regenerates one consistent set with the pass named
in the filename plus a manifest of counts. That set is authoritative, and
nothing older for those cities gets applied again.

Contents: 11 venue-menu repair patches and 9 link/photo enrichment patches,
450 rows and venues in total.

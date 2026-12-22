# Releases

Official SCALE releases, one directory each (`vX.Y.Z/`), built by a person with
`scale release build vX.Y.Z` from the repository head: an immutable, checksummed snapshot of the science
kernel, the catalysis domain's schema (its manifest, the catalysis file and any frozen versions), the
skills and the spec document of every schema version, with its digest
([governance/release-process.md](../governance/release-process.md)). Nothing inside a release is edited
afterwards; `scale release verify` checks the digests.

The latest is **v0.5.0** (schema 0.8.4); v0.1.0 (schema 0.1.0) was the first. The spec digest of every schema version
is in the [README](../README.md#schema-versions), the changes in the [CHANGELOG](../CHANGELOG.md).

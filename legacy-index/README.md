# Historical repository archive

Old public repositories are preserved under `archive/<repository>/<original-branch>`, with exact commit objects and tags under `archive/<repository>/<original-tag>`. The archive index stores source and verified destination refs, and public release metadata and original assets with SHA-256 verification. Historical packages are not current supported releases. Do not run code or workflows from historical branches without reviewing their security status.

Private Skyski-Console was explicitly excluded. No GitHub secrets, private data or production configuration are transferred. Original repos are deleted only after migration verification.

The complete Git bundles retain all original refs, including the three annotated Shared Email tags whose live tag refs cannot be pushed by the workflow permission. Version branches point at the exact peeled commits; a full mirror clone from each bundle is validated against the original refs. The 13 lightweight tags are also live namespaced tags.

The historical CI evidence file records job/step status and conclusions for the 27 original runs cited by the migrated documentation. It does not reproduce raw logs, secrets, or external user data.

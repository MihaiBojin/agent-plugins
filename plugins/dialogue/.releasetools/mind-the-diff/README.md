<!-- BEGIN:mind-the-diff -->

## Fix an upgrade failure

Open the `<version>.md` file named in the error in this directory. The filename
tells you which release introduced the change. The installed version may be
newer. You do not need to know the previous version.

Find the entry that explains the failure. Use `Where` and `Detect` to check
whether it affects the user's project. For a `Review` notice, flag the callers
for inspection and leave them unchanged.

Show the proposed fix and ask any questions under `Ask first`. Wait for
approval. Apply `Change` only to confirmed matches and run `Verify` after
each fix. Stop if the cause is unclear or a check fails. Never share secrets.

<!-- END:mind-the-diff -->

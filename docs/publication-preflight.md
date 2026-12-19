# Review the local publication branch

For an existing, trusted single-course checkout with a matching origin branch, run the following from the engine repository. Replace the sample path, branch and full rollback commit with the ones from your deployment record.

```sh
python scripts/check_publication.py /path/to/course --branch main --rollback FULL_COMMIT_ID
```

This command does not fetch, switch branches, stage, upload or deploy. It compares HEAD to the locally cached upstream and verifies that the proposed rollback is in that history. It checks matching fetch and push destinations, both entry points, the cloud requirements file, course metadata and working tree cleanliness. Its report contains only commit IDs, the number of pending commits and whether it contacted the remote.

Exit 0 means the local checks passed. Exit 1 indicates an input, history or configuration problem. Exit 2 indicates a usage, access or execution problem. Check that the selected repository and branch actually match the hosted app. Confirm that the rollback was previously known to work. A commit ID alone cannot establish that.

A cached upstream can be stale. Use the existing [deployment procedure](streamlit-cloud.md) for current remote verification, course validation, media checks, backup compatibility and separate publication approval. Do not treat this report as permission to push. Ignored files, linked resources, runtime behavior and shared catalogs require separate checks.

Run `uv run pytest tests/test_publication_preflight.py` for the offline rehearsal. The disposable origin is renamed before a successful check to demonstrate that publication planning does not require network access.

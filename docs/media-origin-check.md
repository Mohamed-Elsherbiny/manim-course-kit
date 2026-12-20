# Verify external media before rollout

Use a trusted course directory and an existing public media profile. Keep the profile outside the published site. For an HTTPS origin the profile can contain `{"provider":"external","base":"https://media.example.org/edition-1"}`. The command also uses the existing GitHub Releases, S3 and Supabase URL adapters.

```sh
uv run python scripts/check_media_origin.py /path/to/course /path/to/profile.json
uv run python scripts/check_media_origin.py /path/to/course /path/to/profile.json --verify
```

The first invocation only inventories chapter MP4 and VTT files. Exit 2 indicates invalid local input, including a duplicate destination. Check the profile and bandwidth budget before using the second command. It fetches each complete object once, plus small range requests. Downloads can incur fees. No content is uploaded.

Verification compares a two-byte opening range, the full SHA-256 digest and up to 4096 bytes each at the midpoint and end. A failed transfer or comparison returns exit 1. Object positions use chapter order with MP4 first and VTT second. Exit 0 in verification mode covers byte delivery only. Verify browser CORS, playback, caption synchronization, cache behavior and the actual hosted revision separately. Keep the previous media edition available until the new deployment passes.

## Synthetic evidence

On 19 December 2026 a temporary loopback HTTPS server served a four-second MP4 padded to 6 GiB with a sparse ISO media free-space box and a 44-byte WebVTT file. Both full response bodies traversed TLS. First, middle and tail ranges matched the local bytes. Peak Python allocations tracked by tracemalloc during the check were 2,660,834 bytes including the local server. This excludes native buffers, process overhead and filesystem caching. The padding exercises transfer size, not six hours of decoding or a public CDN.

Run `uv run pytest tests/test_media_origin.py` for the lightweight regression. It checks read bounds, wrong range metadata, changed content and a missing object without a network dependency.

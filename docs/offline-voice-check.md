# Check narration before a disconnected class

Prepare a disposable course with a valid narration preview. Install the narration dependencies and verify downloaded assets first. Use the same Python environment that runs Course Kit. Disconnect the machine from the network and run the following from the repository.

```sh
python scripts/check_offline_voice.py /path/to/disposable/course --timeout 300
```

The diagnostic launches `course-kit narrate preview` in a fresh interpreter. The normal preview may write a WAV and quality report under the course build directory. Use synthetic teaching material. The parent suppresses the child’s console output and only reports categories of observed Python socket calls. It does not record hostnames, file paths or text in the event file.

- Exit 0 means the preview returned successfully without an observed Python network attempt. Listen to the result and check the report.
- Exit 1 means a monitored event occurred, even if a library caught the exception. Identify the responsible dependency separately. A DNS lookup or a loopback connection does not by itself establish telemetry.
- Exit 2 means the preview could not complete without a detected event. Check the course, environment, cached assets and timeout.

This diagnostic covers common CPython socket events during the worker run. It cannot certify native libraries, child processes, interpreter startup or the rest of Studio. Keep the operating system disconnected for an offline rehearsal. Never treat this script as a sandbox. Record the platform, installed versions, exit code and playback outcome. Keep credentials and student content out of issue reports.

Run `uv run pytest tests/test_offline_voice.py` for synthetic checks of success, failure, a caught lookup and a direct connection. Actual voice synthesis on clean machines remains a separate test.

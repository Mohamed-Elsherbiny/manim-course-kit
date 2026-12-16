# Streamlit Community Cloud profile

Run these commands from a generated course using Python 3.12, uv and a checkout or release of course-kit that includes the deploy command. The course needs a root streamlit_app.py and a current uv.lock.

```sh
course-kit deploy init --target streamlit-cloud
course-kit deploy prepare
course-kit deploy check
```

Init creates missing cloud/streamlit_app.py and cloud/secrets.toml.example. Prepare also exports runtime dependencies to cloud/requirements.txt using the locked project without default groups or the project itself. The entry point imports local code from src. The factory uses default groups for local rendering and tests, so these defaults remain available to authors. Choose a published kit version or an accessible Git revision for deployment. Editable local dependencies cannot travel with the app.

Check compares the export and checks every chapter for a nonempty local MP4, WebVTT and timing file. It writes no profile files. Run prepare again after updating the lock. The generated requirements header identifies a managed file. Back up custom requirements and reconcile their packages in pyproject.toml before moving them aside. Existing custom entry points are preserved.

## Publish the profile

1. Review the runtime export and commit the cloud entry point, requirements, project code, content and required data. Keep actual credentials in the hosting service's secrets settings.
2. Verify the deployed revision contains all required assets. The template ignores assets/video by default. For small clips intended for repository hosting, explicitly stage each approved MP4 with git add -f followed by its path. Verify with git ls-files assets/video assets/captions. Local file checks alone cannot establish that the remote has the videos.
3. Choose cloud/streamlit_app.py as the app entry point and Python 3.12. Confirm installation uses the runtime requirements. Check playback, captions, exercises and lab controls from a fresh session.

The CLI prepares and inspects local files. Publishing and hosted checks are separate steps.
